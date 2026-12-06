"""Revalidate the collected semantic-error pilot locally, without provider RPC."""
from collections import Counter
from pathlib import Path
import json

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest,write_once
from pipeline_v2.experiments.cm4_source_need_decision import experiment

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
PACKAGE=ROOT/'pipeline_v2/reviews/cm4_source_need_semantic_errors_20261206'
JOURNAL=ROOT/'cache/cm4-source-need-decision/source-need-semantic-errors-qwen38-20261206-01'


def main():
    for name,pin in read_json(PACKAGE/'READY.json')['artifact_pins'].items():
        assert digest(ROOT/name)==pin,name
    plan=read_json(PACKAGE/'PLAN.json')
    report=experiment.report(plan,JOURNAL,root=ROOT,evaluate=True)
    paths=[JOURNAL/'AG-report-20261206T044732014512Z.json',JOURNAL/'AG-report-20261206T044923719235Z.json']
    assert all(read_json(p)==report for p in paths)
    calls=[read_json(p)['call_id']for p in(JOURNAL/'effects').glob('*/submission.json')]
    assert len(calls)==len(set(calls))==25
    counts={};usage={};choices={};offscope={};pins={}
    for row in report['rows']:
        assert row['status']=='success'and row['host_status']=='dispatched'
        action=row['proposed_action'];items=action['args'].get('items',[action['args']])
        assert len(items)==1
        choices[(row['packet_id'],row['arm'])]=items[0]['decision']
        counts.setdefault(row['arm'],Counter())[items[0]['decision']]+=1
        stat=usage.setdefault(row['arm'],{'input_tokens':0,'output_tokens':0,'provider_seconds':0.})
        for key in stat:stat[key]+=row[key]
        packet=next(p for p in plan['packets']if p['id']==row['packet_id'])
        gate=list(row['effective_source_gate'].values())
        assert len(gate)==1 and gate[0]['decision']==items[0]['decision']
        span=gate[0].get('proposition',{}).get('span_bytes') or gate[0]['visible_span_bytes']
        if row['packet_id'].startswith('FP')and row['packet_id'].endswith('-H'):
            focal=packet['focal_span']
            assert not(span[0]<focal[1]and focal[0]<span[1])
            offscope.setdefault(row['arm'],[]).append(row['packet_id'])
    changed=[]
    for p in plan['packets']:
        old=choices[(p['id'],'baseline')];new=choices[(p['id'],'decision')]
        if old!=new:changed.append({'packet_id':p['id'],'baseline':old,'decision':new})
    assert counts['baseline']=={'search_needed':7,'no_search_needed':2,'need_more_context':3}
    assert counts['decision']=={'search_needed':7,'need_more_context':5}
    for p in JOURNAL.rglob('*'):
        if p.is_file()and p.suffix in('.json','.md','.log'):pins[p.relative_to(ROOT).as_posix()]=digest(p)
    result={'status':'LOCAL_ARTIFACT_VERIFICATION_PASS','provider_calls':0,'live_remote_reverification':False,
        'report_recomputed_matches_both_saved_reports':True,'plan_fingerprint':fingerprint(plan),
        'distinct_saved_call_ids':25,'success_generations':24,'runtime_inspections':1,
        'counts':{arm:dict(v)for arm,v in counts.items()},'usage':usage,'changed_decisions':changed,
        'FP_H_off_focal':offscope,'unknown_usage_calls':report['unknown_usage_calls'],
        'stage2':report['stage2'],'artifact_pins':pins,'semantic_review':'SEPARATE_REVIEW_NOT_GOLD'}
    path=OUT/'VALIDATION.json'
    if path.exists():assert read_json(path)==result
    else:write_once(path,result)
    print(json.dumps({k:v for k,v in result.items()if k!='artifact_pins'}),flush=True)


if __name__=='__main__':main()
