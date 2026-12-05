"""Read-only audit of the operator-stopped c3full; never recover or call providers."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from statistics import median

from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.experiments.cm4_citation_p3 import core,continuation
from pipeline_v2.experiments.context_manager_v2.citation_contract import decisions,reduce

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
RUN=ROOT/'cache/c3full'


def read(p):return json.loads(p.read_bytes())
def digest(p):return sha256(p.read_bytes()).hexdigest()
def inventory(p):return {str(f.relative_to(p)):digest(f)for f in p.rglob('*')if f.is_file()}
def save(name,value):(OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    before=inventory(RUN);m=core.load_manifest(RUN);folder=RUN/'jobs'/m['jobs'][0]['job_id'];n=folder/'native'
    spec=read(folder/'spec.json');continuation.verify_pins(spec['continuation']['parent_pins'])
    continuation.validate_child_inherited_artifacts(spec)
    continuation.read_sealed(folder/'admission.json');continuation.read_sealed(folder/'attempts/00001/launch.json')
    assert not (folder/'result.json').exists()and not (folder/'attempts/00001/native_result.json').exists()
    events=Ledger(n/'session').read();state=RunState(events);fresh=events[507:]
    assert len(events)==870 and events[1:507]==read(folder/'seed_events.json')[1:]
    assert Counter(e['kind']for e in fresh)=={'request_admitted':91,'request_result':91,'action_started':91,'action_result':90}
    assert not state.final and not state.in_flight and not state.pending_action and state.active_action
    assert events[-1]['kind']=='action_started'and events[-1]['seq']==870
    assert state.active_action['action']['action']=='search_corpus'
    rs=[e for e in fresh if e['kind']=='request_result']
    assert all(r['status']=='success'and r['schema_validation']=='passed'and not r['error']for r in rs)
    assert all(r['transport_metadata']['finish_reason']=='stop'and r['transport_metadata']['compact_json_policy_verified']
               and r['transport_metadata']['structured_outputs_policy']==continuation.COMPACT_POLICY for r in rs)
    assert sum(r['input_tokens']for r in rs)==395328 and sum(r['output_tokens']for r in rs)==7216
    for r in rs:
        rawdir=n/'raw_requests'/r['request_id']
        for name in ('attempt.json','submission.json','provider_result.json','capture.json'):continuation.read_sealed(rawdir/name)
        raw=read(rawdir/'provider_result.json');cap=read(rawdir/'capture.json')
        assert digest(rawdir/'text.txt')==cap['text_sha256']and digest(rawdir/'provider_result.json')==cap['provider_result_sha256']
        assert raw['text']==r['raw_model_reply']==(rawdir/'text.txt').read_bytes().decode('utf-8')
    ctx=next(e['cm_context']for e in reversed(events)if e.get('cm_context'))
    canonical=reduce(ctx);labels=Counter(d['citation_relation']for d in decisions(ctx))
    assert canonical['citation_decisions']==69 and labels=={'cites_B':1,'cites_other':7,'unresolved':61}
    assert canonical['prediction']==['004268.txt']
    db=sqlite3.connect((n/'embedding_events.sqlite3').resolve().as_uri()+'?mode=ro',uri=True)
    try:embedding=[json.loads(body)for _,body in db.execute('SELECT id,body FROM events ORDER BY id')]
    finally:db.close()
    inherited_prefix=spec['continuation']['inherited_embedding_prefix'];new_embedding=embedding[len(inherited_prefix):]
    assert Counter(e['kind']for e in new_embedding)=={'search_admitted':5,'embedding_admitted':5,'embedding_returned':4,'search_returned':4}
    returned=[e for e in new_embedding if e['kind']=='embedding_returned']
    admitted=[e for e in new_embedding if e['kind']=='embedding_admitted']
    unknown=next(e for e in admitted if e['m3_request_id']not in {r['m3_request_id']for r in returned})
    assert unknown['reserved_input_tokens']==69 and unknown['m3_request_id']=='dee22e95cb2544cf84323d88ecb2a2ae'
    attempts=[];helper_pins={}
    for e in admitted:
        p=ROOT/e['m3_ledger'];helper_pins[str(p)]=digest(p)
        db=sqlite3.connect(p.resolve().as_uri()+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
        try:rows=[dict(row)for row in db.execute('SELECT * FROM attempts')]
        finally:db.close()
        for row in rows:
            row['m3_request_id']=e['m3_request_id']
            row['receipt']=json.loads(row['receipt'])if row['receipt']else None
            attempts.append(row)
    known=[r for r in attempts if r['status']=='success'];unknown_rows=[r for r in attempts if r['status']=='started']
    assert len(known)==4 and len(unknown_rows)==1 and unknown_rows[0]['receipt']is None
    assert sum(r['tokens']for r in known)==304
    parent_rank={Path(p).parts[1]for p in spec['continuation']['inherited_artifacts']if p.startswith('reranker/')}
    rank=[read(p)for p in (n/'reranker').glob('*/result.json')if p.parent.name not in parent_rank]
    assert len(rank)==4 and sum(r['input_tokens']for r in rank)==62813
    ctrl_ms=sum(r['provider_latency_ms']for r in rs)
    embed_rpc_s=sum(r['receipt']['client_elapsed_seconds']for r in known)
    rank_elapsed_s=sum(r['elapsed_seconds']for r in rank)
    known_floor={'input_tokens':395328+304+62813,'output_tokens':7216,
                 'component_latency_ms':ctrl_ms+1000*(embed_rpc_s+rank_elapsed_s)}
    prior=spec['continuation']['external_accounting']['prior_campaign']
    campaign={'known_cost_floor':{k:prior['known_cost_floor'][k]+v for k,v in known_floor.items()},
              'charged_controller_slots':prior['charged_controller_slots']+91,
              'known_controller_receipts':prior['known_controller_requests_with_usage']+91,
              'charged_embedding_slots':prior['known_embedding_requests']+5,
              'known_embedding_receipts':prior['known_embedding_requests']+4,
              'charged_rerank_slots':prior['known_reranker_requests']+4,
              'unknown_prior_controller_submissions':1,'unknown_new_embedding_attempts':1,
              'complete_cost_known':False,'embedding_unknown_reserved_input':69,
              'remaining_child_allowance':{'controller':1109,'embedding':27,'reranker':28}}
    trace=[json.loads(line)for line in (n/'trace.jsonl').open(encoding='utf-8')]
    finished=[e for e in trace if e['event']=='stage_finished']
    stages={stage:sum(e['stage_elapsed_seconds']for e in finished if e['stage']==stage)
            for stage in {e['stage']for e in finished}}
    assert stages['compile_context']==320.539
    controller_ms=sum(r['transport_elapsed_ms']for r in rs)
    # startup_seconds repeats on every request served by an instance; do not sum it 91 times.
    startup_segments=[]
    for r in rs:
        seconds=r['transport_metadata'].get('startup_seconds')
        if not startup_segments or seconds!=startup_segments[-1]['startup_seconds']:
            startup_segments.append({'first_receipt_seq':r['seq'],'startup_seconds':seconds,
                                     'first_transport_ms':r['transport_elapsed_ms']})
    timing={'trace_last_elapsed_seconds':trace[-1]['elapsed_seconds'],
        'completed_stage_seconds':stages,'controller_provider_seconds':ctrl_ms/1000,
        'controller_transport_seconds':controller_ms/1000,'embedding_client_rpc_seconds':embed_rpc_s,
        'embedding_remote_seconds':sum(r['receipt']['remote_elapsed_seconds']for r in known),
        'embedding_gpu_pool_seconds':sum(r['receipt']['gpu_model_pool_seconds']for r in known),
        'embedding_model_load_seconds':[r['receipt']['descriptor']['model_load_seconds']for r in known],
        'embedding_instance_ids':[r['receipt']['descriptor']['instance_id']for r in known],
        'rerank_elapsed_seconds':rank_elapsed_s,'rerank_inference_seconds':sum(r['inference_seconds']for r in rank),
        'controller_startup_metadata_segments':startup_segments,
        'controller_transport_minus_provider_seconds':(controller_ms-ctrl_ms)/1000,
        'embedding_rpc_minus_remote_seconds':embed_rpc_s-sum(r['receipt']['remote_elapsed_seconds']for r in known),
        'rerank_elapsed_minus_inference_seconds':rank_elapsed_s-sum(r['inference_seconds']for r in rank),
        'limits':'Residuals include boot/queue/RPC/serialization/polling/host effects; exact queue time and pure GPU time cannot be inferred by subtraction. Trace has no terminal footer; wall time until actual kill is not proven.'}
    assert before==inventory(RUN)
    save('audit.json',{'status':'PASS_READ_ONLY_INTERRUPTED_AUDIT','new_provider_calls':0,
        'events':len(events),'fresh_events':len(fresh),'fresh_controller_receipts':91,
        'fresh_action_starts':91,'fresh_completed_actions':90,'active_action_seq':870,
        'active_action_id':state.active_action['action_id'],'final':None,'safe_to_resume':False,
        'fresh_controller_input':395328,'fresh_controller_output':7216,
        'fresh_embedding_completed':4,'fresh_embedding_unknown':unknown_rows,
        'fresh_rerank_completed':4,'fresh_known_cost_floor':known_floor,'campaign':campaign,
        'citation_reducer':canonical,'citation_labels':dict(labels),
        'source_gate_statuses':dict(Counter(x['status']for x in ctx['source_gate'].values())),
        'model_source_need_active':state.active_action['action']['args']['_m6_need']['source_need_id'],
        'namespace_unchanged':True,'parent_pins_verified':True,'timing':timing,
        'remote_idle_state':'AG-reported only; not rechecked by Codex. Zero running containers does not establish interrupted attempt usage.',
        'evaluation':'Not run; no terminal closure and active uncertain helper action. Gold not opened.'})
    save('run_hashes.json',before);save('helper_hashes.json',helper_pins)
    save('decisions.json',decisions(ctx))
    print(json.dumps({'citation_labels':dict(labels),'fresh_known_cost_floor':known_floor,'campaign':campaign,'timing':timing},ensure_ascii=False))


if __name__=='__main__':main()
