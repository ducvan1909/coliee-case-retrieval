"""Offline terminal-partial metrics/provenance, no solver or provider writes."""
import base64
from collections import Counter
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import shutil
import sqlite3

from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,read_json,write_once
from pipeline_v2.experiments.cm4_citation_p3.evaluator import evaluate

ROOT=Path(__file__).resolve().parents[3]
DIRECTORY=Path(__file__).resolve().parent
SCRATCH=Path('C:/Users/ducva/.gemini/antigravity/brain/63910777-413a-494d-aace-9c87f4b3e4dd/scratch')
NAMES=('clean_gen302.json','clean_gen303.json','clean_tel1.json','clean_tail302.json',
    'clean_native_result.json','clean_trace.jsonl','clean_stderr.log')


def require(ok,message):
    if not ok:raise ValueError(message)


def unpack_rows(rows):
    values=[]
    for seq,packed in rows:
        raw=base64.b64decode(packed['bytes'])if 'bytes'in packed else packed['text']
        values.append({'seq':seq,**json.loads(raw)})
    return values


def verify(inputs,call_result):
    g302,g303,tel=(read_json(inputs/name)for name in NAMES[:3])
    binding={'bundle_sha256':'5e2156f4de392ff75f5bec36558ff349d806663dde8ed426b7f38bd8ec7b9eb1',
        'run_id':'cpu-delta-gen272-20261130-01'}
    require(g302['binding']==g303['binding']==tel['binding']==binding,'Metadata binding differs')
    require(digest(inputs/'clean_gen302.json')==g303['parent_sha256'],'302/303 chain differs')
    require(tel['correctness_head']=={'ordinal':303,'sha256':digest(inputs/'clean_gen303.json')},'Telemetry head differs')
    descriptors=[(inputs/'clean_tail302.json',g302['tails']['work/native/session/events.sqlite3']['blob']),
        (inputs/'clean_native_result.json',g303['files']['work/native-result.json']),
        (inputs/'clean_trace.jsonl',tel['files']['work/native/trace.jsonl']),
        (inputs/'clean_stderr.log',tel['files']['work/native.stderr.log'])]
    for path,info in descriptors:
        require(path.stat().st_size==info['bytes']and digest(path)==info['sha256'],'Artifact descriptor differs: '+path.name)
    events=unpack_rows(read_json(inputs/'clean_tail302.json'))
    require([e['seq']for e in events]==[2447,2448,2449,2450],'Terminal suffix sequence differs')
    require([e['kind']for e in events]==['request_result','action_started','action_result','run_stopped']
        and events[0]['status']=='success'and events[2]['status']=='success','Terminal action boundary differs')
    final=events[-1]['final'];context=events[-2]['cm_context']
    require(final['stop_reason']=='partial'and final['stop_detail']=='external_unknown_work_remaining','Stop reason differs')
    native=read_json(inputs/'clean_native_result.json');outer=call_result['result'];result=outer['result']
    require(outer['run_id']==binding['run_id']and outer['bundle_id']==binding['bundle_sha256'][:24]
        and call_result['receipt']['call_id']=='fc-01M8PPF7FYXPV98GZHMM1DYS6B','Function result binding differs')
    require(native=={k:v for k,v in result.items()if k!='terminal_telemetry_export'},'Native/call result differs')
    require(result['status']=='partial'and result['whole_case_complete']is False
        and result['prediction']==final['prediction'],'Partial prediction differs')
    traces=[json.loads(line)for line in (inputs/'clean_trace.jsonl').read_text(encoding='utf-8').splitlines()if line.strip()]
    guard=next(row for row in reversed(traces)if row['event']=='progress_guard_checkpoint')
    require(guard['ledger_seq']==2450 and guard['usage']==result['components']['controller'],'Final trace usage differs')
    return events,context,result,guard,traces


def capture_refs(decisions):
    wanted={ref for d in decisions for key in ('a_refs','b_refs','identity_refs')for ref in d.get(key,[])}
    needles=[ref.encode()for ref in wanted];found={}
    db=ROOT/'cache/g272/restored/work/native/session/events.sqlite3'
    with closing(sqlite3.connect(db.resolve().as_uri()+'?mode=ro&immutable=1',uri=True))as connection:
        for (raw,)in connection.execute('SELECT record FROM events ORDER BY seq'):
            data=raw if isinstance(raw,bytes)else raw.encode()
            if not any(needle in data for needle in needles):continue
            event=json.loads(data);collections=[event.get(key,[])for key in ('excerpts','remaining_excerpts')]
            collections.extend((event.get(key)or{}).get('excerpts',[])for key in ('result','initial_result'))
            for records in collections:
                for record in records:
                    if record.get('ref')in wanted:found[record['ref']]=record
    for ref,record in found.items():
        raw=(ROOT/'data/task1_train_files_2026/cases'/record['case_id']).read_bytes();left,right=record['span_bytes'];span=raw[left:right]
        require(sha256(raw).hexdigest()==record['source_hash']and span.decode('utf-8')==record['text']
            and sha256(span).hexdigest()==record['text_sha256'],'Ref source provenance differs: '+ref)
    return {'records':found,'missing_refs':sorted(wanted-set(found)),
        'scope':'Resolved only against sealed gen272 catalog; refs created in later99calls may be absent, not invalid.'}


def analyze(*,resume_inputs=False):
    inputs=DIRECTORY/'inputs'
    if resume_inputs:
        require(inputs.is_dir()and {p.name for p in inputs.iterdir()}==set((*NAMES,'call-result.json')),'Exact captured inputs required')
        for name in NAMES:require(digest(inputs/name)==digest(SCRATCH/name),'Captured source differs')
        require(digest(inputs/'call-result.json')==digest(ROOT/'cache/g272c/result.json'),'Captured call result differs')
    else:
        require(not inputs.exists(),'Preserve existing diagnostic artifacts; do not overwrite')
        inputs.mkdir(parents=True)
        for name in NAMES:shutil.copyfile(SCRATCH/name,inputs/name)
        shutil.copyfile(ROOT/'cache/g272c/result.json',inputs/'call-result.json')
    events,context,result,guard,traces=verify(inputs,read_json(inputs/'call-result.json'))
    before={name:digest(inputs/name)for name in(*NAMES,'call-result.json')}
    decisions=[d for group in context['candidate_conclusions'].values()for d in group.values()]
    query_rows=guard['query_review'];prediction=result['prediction']
    # Gold is opened only here, after binding a terminal partial suffix/result.
    # Incomplete outputs remain provisional; the production evaluator final_micro stays null.
    gold_path=ROOT/'data/task1_train_files_2026/clean_task1_train_labels_2026.json'
    gold=read_json(gold_path);expected=set(gold['065831.txt']);arm='citation_native_v2'
    metrics=evaluate({'query_ids':['065831.txt'],'arms':[arm]},[{'query_id':'065831.txt','arm':arm,
        'status':'partial','prediction':prediction,'execution_kind':'model','cost':result['cost'],
        'coverage':{'whole_case_complete':False,'accepted_edges_locked':False}}],gold,mode='absolute')
    shortlist={case for row in query_rows.values()for case in row['candidate_ids']}
    raw={case for row in query_rows.values()for case in row['raw_exposed']}
    decided={d['candidate_id']for d in decisions}
    stages={'shortlist':shortlist,'raw_exposed':raw,'decided':decided,'selected':set(prediction)}
    per_gold=[{'case_id':case,'stages':{name:case in ids for name,ids in stages.items()},
        'local_decisions':[d for d in decisions if d['candidate_id']==case],
        'shortlist_queries':[key for key,row in query_rows.items()if case in row['candidate_ids']]}for case in sorted(expected)]
    focus=[d for d in decisions if d['citation_relation']=='cites_B'or d['candidate_id']in expected]
    provenance=capture_refs(focus)
    funnel={'stage_counts':{name:{'unique_cases':len(ids),'gold_present':sorted(ids&expected),
        'gold_missing':sorted(expected-ids)}for name,ids in stages.items()},'per_gold':per_gold,
        'not_verified':'Full dense/BM25 union, rerank pool and payloads of all99calls were not downloaded.',
        'scope':'Gold applies to case-level prediction; a local different-source need may correctly reject a gold case.'}
    summary={'status':'VERIFIED_TERMINAL_PARTIAL_OBSERVED_EVALUATION_NOT_FINAL_F1','query_id':'065831.txt',
        'source_result_sha256':before['call-result.json'],'whole_case_complete':False,'terminal_seq':2450,
        'stop_detail':events[-1]['final']['stop_detail'],'authoritative_requests':614,'authoritative_actions':608,
        'new_controller':result['new_controller'],'campaign_known_cost_floor':result['campaign_known_cost_floor'],
        'remaining':{'controller_requests':715,'controller_actions':716,'embedding_requests':7,'reranker_requests':8},
        'decision_counts':dict(Counter(d['citation_relation']for d in decisions)),'query_review_counters':guard['query_review_counters'],
        'query_conclusion_counts':dict(Counter(row['outcome']for row in context['query_conclusions'].values())),
        'observed_metrics':metrics['arms'][arm]['observed_metrics_full_denominator'],'final_micro':metrics['arms'][arm]['final_micro'],
        'gold_source_sha256':digest(gold_path),'gold_opened_offline_only':True,'prediction':prediction,'expected':sorted(expected),
        'integrity_scope':'Native result/tail302 and telemetry hashes plus302->303 link verified; full delta chain not restored/verified.',
        'old_unknown_embedding_resend_authorized':False,'all42_cites_other_semantically_verified':False,
        'new_provider_calls':0,'source_modified':False}
    outputs={'metrics.json':metrics,'funnel.json':funnel,'provenance.json':provenance,'summary.json':summary,
        'source-hashes.json':{'inputs':before,'source_paths':{name:str(SCRATCH/name)for name in NAMES}}}
    require({name:digest(inputs/name)for name in before}==before,'Evaluation mutated frozen inputs')
    for name,value in outputs.items():write_once(DIRECTORY/name,value)
    return summary


if __name__=='__main__':
    import argparse
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--resume-inputs',action='store_true');args=parser.parse_args()
    print(json.dumps(analyze(resume_inputs=args.resume_inputs),ensure_ascii=False,indent=2))
