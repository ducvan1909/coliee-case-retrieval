"""Terminal-only offline evaluation. Gold is opened after runtime results are frozen."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path

from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.experiments.cm4_citation_p3 import core,continuation
from pipeline_v2.experiments.cm4_citation_p3.evaluator import evaluate
from pipeline_v2.experiments.cm4_citation_p3.runner import records,_read_sealed
from pipeline_v2.experiments.context_manager_v2.query_review import queries


def inventory(directory):
    return {str(p.relative_to(directory)):sha256(p.read_bytes()).hexdigest()
            for p in directory.rglob('*')if p.is_file()}


def loss_funnel(events,context,query_rows,expected,prediction):
    stages={name:set()for name in ('retrieved_union','rerank_pool','scored','shortlist','raw_read','decided','selected')}
    for e in events:
        if e['kind']!='action_result' or e.get('status')!='success':continue
        obs=(e.get('result')or{}).get('observation',{});dual=obs.get('dual_retrieval',{})
        stages['retrieved_union'].update(dual.get('case_union',[]))
        stages['rerank_pool'].update(dual.get('rerank_pool',[]))
        stages['scored'].update(row['case_id']for row in dual.get('scored_passages',[]))
        if dual:stages['shortlist'].update(row['case_id']for row in obs.get('hits',[]))
    for row in query_rows.values():stages['raw_read'].update(row['raw_exposed'])
    decisions=[d for group in context.get('candidate_conclusions',{}).values()for d in group.values()]
    stages['decided'].update(d['candidate_id']for d in decisions)
    stages['selected'].update(prediction or[])
    return {'stages':{key:{'unique_candidates':len(ids),'gold_present':sorted(ids&expected),
                               'gold_missing':sorted(expected-ids)}for key,ids in stages.items()},
            'decision_labels':dict(Counter(d['citation_relation']for d in decisions)),
            'per_gold':[{'candidate_id':case,'stages':{key:case in ids for key,ids in stages.items()},
                         'decisions':[d for d in decisions if d['candidate_id']==case]}for case in sorted(expected)],
            'scope':'Case-level union across source needs; gold does not adjudicate each local citation target.'}


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--run-dir',type=Path,required=True)
    parser.add_argument('--gold',type=Path,required=True);parser.add_argument('--out-dir',type=Path,required=True)
    a=parser.parse_args();run=a.run_dir.resolve();out=a.out_dir.resolve()
    if out.exists()or out.is_relative_to(run):raise RuntimeError('Use a fresh evaluation output outside the runtime namespace')
    m=core.load_manifest(run)
    if m['query_ids']!=['065831.txt']or m['arms']!=['citation_native_v2']:raise RuntimeError('Wrong evaluation scope')
    before=inventory(run);folder=run/'jobs'/m['jobs'][0]['job_id'];spec=core.read(folder/'spec.json')
    native=Path(spec['job_dir']);es=Ledger(native/'session').read();state=RunState(es)
    if not state.final or state.in_flight or state.pending_action or state.active_action:
        raise RuntimeError('Evaluate only after a durable terminal, quiescent checkpoint')
    outer=_read_sealed(folder/'result.json')
    attempts=sorted((folder/'attempts').glob('*/native_result.json'));result=_read_sealed(attempts[-1])
    continuation.verify_pins(spec['continuation']['parent_pins'])
    ctx=next(e['cm_context']for e in reversed(es)if e.get('cm_context'))
    query_rows=queries(es,ctx)
    decisions=[d for group in ctx.get('candidate_conclusions',{}).values()for d in group.values()]
    refs={ref for d in decisions for role in ('a_refs','b_refs','identity_refs')for ref in d[role]}
    evidence={ref:state.catalog[ref]for ref in sorted(refs)}
    source_cache={}
    for record in evidence.values():
        case=record['case_id']
        if case not in source_cache:source_cache[case]=(Path(m['source_directory'])/case).read_bytes()
        data=source_cache[case];begin,end=record['span_bytes'];span=data[begin:end]
        assert sha256(data).hexdigest()==record['source_hash']
        assert span.decode('utf-8')==record['text']and sha256(span).hexdigest()==record['text_sha256']
    raw_seals=0
    for directory in (native/'raw_requests').iterdir():
        if not directory.is_dir():continue
        for name in ('attempt.json','submission.json','capture.json','provider_result.json'):
            continuation.read_sealed(directory/name);raw_seals+=1
        capture=core.read(directory/'capture.json');raw=core.read(directory/'provider_result.json')
        text=(directory/'text.txt').read_bytes()
        assert capture['text_sha256']==sha256(text).hexdigest()and raw['text'].encode('utf-8')==text
        assert capture['provider_result_sha256']==sha256((directory/'provider_result.json').read_bytes()).hexdigest()
        # Inherited length text is retained and hashed; it is never parsed or dispatched.
    # First gold read occurs here, after terminal/pins/result validation. Never send this to a provider.
    gold=json.loads(a.gold.read_bytes());metrics=evaluate(m,records(run,m),gold,mode='absolute')
    ids=next(values for key,values in gold.items()if core._id(key)=='065831.txt')
    expected={core._id(case)for case in ids}
    funnel=loss_funnel(es,ctx,query_rows,expected,outer['prediction'])
    prior=spec['continuation']['external_accounting']['prior_campaign']
    floor=prior['known_cost_floor']
    from pipeline_v2.experiments.cm4_citation_p3.execution import _known_cost_floor
    fresh_floor=_known_cost_floor(result)
    campaign={'prior':prior,'fresh_cost':result['cost'],'fresh_known_floor':fresh_floor,
              'cumulative_native_cost':result['cumulative_native_cost'],'inherited_cost':result['inherited_cost'],
              'known_cost_floor':{key:floor[key]+fresh_floor['latency_ms'if key=='component_latency_ms'else key]for key in floor},
              'unknown_prior_usage_retained':True,'unknown_cjson1_usage':None,
              'complete_campaign_cost_known':False}
    comp=result['components']
    campaign['charged_slots']={'controller':prior['charged_controller_slots']+comp['controller']['requests'],
        'embedding':prior['known_embedding_requests']+comp['embedding']['embedding_reservations'],
        'reranker':prior['known_reranker_requests']+comp['reranker']['budget_reserved_requests']}
    campaign['fresh_unknown_cost']=result['unknown_cost']
    assert inventory(run)==before,'Offline evaluation mutated runtime namespace'
    out.mkdir(parents=True)
    for name,value in [('metrics.json',metrics),('funnel.json',funnel),('campaign_cost.json',campaign),
                       ('run_hashes.json',before),('query_status.json',query_rows),
                       ('citation_provenance.json',{'decisions':decisions,'records':evidence,
                         'refs_hash_offsets_verified':True,'raw_seals_checked':raw_seals,
                         'semantic_gold_mapping_not_adjudicated':True})]:
        (out/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':outer['status'],'whole_case_complete':result['coverage']['whole_case_complete'],
                     'metrics':metrics['arms']['citation_native_v2']['observed_metrics_full_denominator'],
                     'gold_opened_offline_only':True,'output':str(out)},ensure_ascii=False))


if __name__=='__main__':main()
