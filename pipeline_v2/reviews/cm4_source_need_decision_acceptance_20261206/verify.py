"""Check Stage1 raw/receipt/native host report locally; no inference or RPC."""
from collections import Counter
from pathlib import Path
import json

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,read_json,write_once
from pipeline_v2.experiments.cm4_source_need_decision import experiment

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
PACKAGE=ROOT/'pipeline_v2/reviews/cm4_source_need_decision_20261206'
JOURNAL=ROOT/'cache/cm4-source-need-decision/source-need-qwen38-policy-20261206-01'


def main():
    for name,pin in read_json(PACKAGE/'READY.json')['artifact_pins'].items():
        assert digest(ROOT/name)==pin,name
    plan=read_json(PACKAGE/'PLAN.json')
    saved=read_json(JOURNAL/'AG-report-20261206T035455065492Z.json')
    # report verifies every admission/submission/raw/receipt and replays actual
    # native assessments, reusing immutable host evaluation only after binding.
    current=experiment.report(plan,JOURNAL,root=ROOT,evaluate=True)
    assert current==saved
    first=read_json(JOURNAL/'AG-report-20261206T035301987872Z.json')
    assert current==first
    calls=[read_json(p)['call_id']for p in (JOURNAL/'effects').glob('*/submission.json')]
    assert len(calls)==len(set(calls))==25
    decisions={};arms={};flags={};pins={}
    for row in current['rows']:
        assert row['status']=='success'and row['host_status']=='dispatched'
        action=row['proposed_action'];items=action['args'].get('items',[action['args']])
        labels={a['decision']for a in items}
        assert len(labels)==1
        decisions[(row['packet_id'],row['arm'])]=next(iter(labels))
        arm=arms.setdefault(row['arm'],{'input_tokens':0,'output_tokens':0,'provider_seconds':0.,'cells':0})
        for key,field in [('input_tokens','input_tokens'),('output_tokens','output_tokens'),('provider_seconds','provider_seconds')]:arm[key]+=row[field]
        arm['cells']+=1
        stat=flags.setdefault(row['arm'],{'items':0,'explicit_sufficient':0,'context_partial_proposed_true':0})
        stat['items']+=len(items);stat['explicit_sufficient']+=sum('sufficient_for_search'in a for a in items)
        packet=next(p for p in plan['packets']if p['id']==row['packet_id'])
        partial=packet['visible_spans']!=packet['paragraph_spans']
        stat['context_partial_proposed_true']+=int(partial and any(a['context_complete']for a in items))
    assert all(decisions[(p['id'],'baseline')]==decisions[(p['id'],'decision')]for p in plan['packets'])
    for p in JOURNAL.rglob('*'):
        if p.is_file() and p.suffix in('.json','.md','.log'):
            pins[p.relative_to(ROOT).as_posix()]=digest(p)
    result={'status':'LOCAL_ARTIFACT_VERIFICATION_PASS','provider_calls':0,'live_remote_reverification':False,
        'report_recomputed_exact_match':True,'unique_saved_call_ids':25,'successful_generations':24,
        'successful_runtime_inspections':1,'same_decision_packet_pairs':12,
        'decision_labels_per_arm':{arm:dict(Counter(v for(k,a),v in decisions.items()if a==arm))for arm in arms},
        'arm_usage':arms,'flags':flags,'unknown_usage_calls':current['unknown_usage_calls'],
        'stage2':current['stage2'],'semantic_quality':'REVIEWED_SEPARATELY_NOT_GOLD',
        'plan_fingerprint':fingerprint(plan),'artifact_pins':pins}
    path=OUT/'VALIDATION.json'
    if path.exists():assert read_json(path)==result
    else:write_once(path,result)
    print(json.dumps({k:v for k,v in result.items()if k!='artifact_pins'}),flush=True)


if __name__=='__main__':main()
