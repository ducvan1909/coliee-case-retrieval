"""Offline benchmark; labels only consulted by old scorer AFTER predictions."""
import argparse,hashlib,json,time,statistics,datetime
from pathlib import Path
from .detector import Detector,adapt
from pipeline_v2.experiments.cm4_q44_progress.detector import Detector as Previous,ActionBaseline,adapt as old_adapt
from pipeline_v2.experiments.cm4_q44_progress.__main__ import validate,rss,score

def sha(p):return hashlib.sha256(p.read_bytes()).hexdigest()
def read(p):return json.loads(p.read_text(encoding='utf8'))
def write(p,v):p.write_text(json.dumps(v,indent=2)+'\n',encoding='utf8',newline='\n')
def freeze(output):
    paths=sorted(Path(__file__).parent.glob('*.py'))+[output/'CONFIG.json']
    return {p.name:sha(p) for p in paths}
def replay(rows,config):
    current=Detector(**{k:config[k] for k in ('max_period','repetitions')});old=Previous(3);simple=ActionBaseline(3)
    return [dict(q44b=current.update(adapt(row)),q44=old.update(old_adapt(row)),baseline=simple.update(old_adapt(row))) for row in rows]
def main():
    parser=argparse.ArgumentParser();parser.add_argument('--input',type=Path,default=Path('pipeline_v2/reviews/cm4_q42_review_loop_audit'));parser.add_argument('--output',type=Path,default=Path('pipeline_v2/reviews/cm4_q44b_cycles'));parser.add_argument('--freeze',action='store_true');args=parser.parse_args()
    if args.output.resolve()==args.input.resolve() or args.input.resolve() in args.output.resolve().parents:raise ValueError('locked input output collision')
    oldroot=Path('pipeline_v2/reviews/cm4_q44_progress')
    for protected in (oldroot,Path('E:/r3b/p')):
        if args.output.resolve()==protected.resolve() or protected.resolve() in args.output.resolve().parents:raise ValueError('output inside protected source')
    if args.freeze:
        if (args.output/'CODE_FREEZE.json').exists():raise ValueError('freeze already exists; retain history and explicitly review amendments')
        write(args.output/'CODE_FREEZE.json',dict(frozen_utc=datetime.datetime.now(datetime.timezone.utc).isoformat(),before_historical_scoring=True,files_sha256=freeze(args.output)));print('Code/config frozen; no historical predictions run');return
    frozen=read(args.output/'CODE_FREEZE.json');assert frozen['files_sha256']==freeze(args.output),'code changed after freeze'
    started=time.perf_counter_ns();inputs=validate(args.input)
    # Immutable old Q44 package checksum root paths anchored by its output lock.
    oldroot=Path('pipeline_v2/reviews/cm4_q44_progress')
    assert sha(oldroot/'OUTPUT_LOCK.json')=='5206b4c2720771e2c31e46193847d933013915c48d812b4f1f52beb2d67193a2'
    for name,h in read(oldroot/'OUTPUT_LOCK.json')['files_sha256'].items():assert sha(Path(name))==h,name
    rows=[json.loads(s) for s in (args.input/'TIMELINE.jsonl').read_text(encoding='utf8').splitlines()];config=read(args.output/'CONFIG.json');assert len(rows)==270;load=time.perf_counter_ns()-started
    detector=Detector(config['max_period'],config['repetitions']);old=Previous(3);baseline=ActionBaseline(3);pred=[];metrics=[]
    for row in rows:
        t=time.perf_counter_ns();obs=adapt(row);adapter=time.perf_counter_ns()-t
        t=time.perf_counter_ns();c=time.process_time_ns();decision=detector.update(obs);cpu=time.process_time_ns()-c;wall=time.perf_counter_ns()-t
        older=old.update(old_adapt(row));simple=baseline.update(old_adapt(row))
        pred.append(dict(query_case_id=row['query_case_id'],search_query_id=row['search_query_id'],variant=row['variant'],attempt_id=row['attempt_id'],native_request_id=row['native_request_id'],q44b=decision,q44=older,baseline=simple))
        metrics.append(dict(session_id=row['session_id'],ordinal=row['ordinal'],cpu_ns=cpu,wall_ns=wall,adapter_wall_ns=adapter,process_working_set_bytes=rss()))
    for name,data in [('PREDICTIONS.jsonl',pred),('METRICS.jsonl',metrics)]: (args.output/name).write_text(''.join(json.dumps(v,sort_keys=True)+'\n' for v in data),encoding='utf8',newline='\n')
    # Reuse historical scorer without modifying old prototype; all labels remain post-prediction.
    sessions=read(args.input/'SESSIONS.json');benchmark={}
    for method in ('q44b','q44','baseline'):
        comparable=[dict(detector=p[method],baseline=p['baseline']) for p in pred]
        benchmark[method]=score(rows,comparable,sessions)
    write(args.output/'BENCHMARK.json',benchmark)
    expected=[{k:p[k] for k in ('q44b','q44','baseline')} for p in pred]
    invariant=all(replay(rows[:n],config)==expected[:n] for n in range(1,len(rows)+1))
    assert invariant
    old_predictions=[json.loads(s) for s in (oldroot/'PREDICTIONS.jsonl').read_text(encoding='utf8').splitlines()]
    assert len(old_predictions)==len(pred)
    assert all(p['q44']==q['detector'] and p['baseline']==q['baseline'] for p,q in zip(pred,old_predictions))
    assert frozen['files_sha256']==freeze(args.output)
    assert inputs==validate(args.input)
    write(args.output/'VALIDATION.json',dict(attempts=len(rows),sessions=len(sessions),prefixes_checked=len(rows),prefix_invariance=invariant,old_predictions_exact_match=True,input_hashes_before_after=inputs,code_freeze_sha256=sha(args.output/'CODE_FREEZE.json'),load_validate_wall_ns=load,wall_median_ns=statistics.median(m['wall_ns'] for m in metrics),wall_max_ns=max(m['wall_ns'] for m in metrics),note='CPU may quantize to zero; RSS whole process; historical durable grant proof UNKNOWN; warnings not savings'))
    print(json.dumps(dict(attempts=len(rows),prefix_invariance=invariant)))
if __name__=='__main__':main()
