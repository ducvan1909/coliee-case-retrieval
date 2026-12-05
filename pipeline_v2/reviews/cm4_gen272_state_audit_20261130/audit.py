"""Read-only gen272 ledger/payload/cache/replay audit; no provider or dispatch."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import socket
import sqlite3
from time import perf_counter
from unittest.mock import patch

from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import encode,fingerprint
from pipeline_v2.agent_harness.ledger import RunState
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained,digest,read_json,write_once
from pipeline_v2.experiments.context_manager_v2 import citation_contract,query_review
from pipeline_v2.experiments.context_manager_v2.live import LoopGuard
from pipeline_v2.experiments.context_manager_v2.model_view import restore_action
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot,default_context
from pipeline_v2.reviews.cm4_gen300_migration_audit_20261130 import audit as previous
from pipeline_v2.reviews.cm4_gen272_stopped_20261130.collect_checkpoint import SOURCE

ROOT=Path(__file__).resolve().parents[3]
DIRECTORY=Path(__file__).resolve().parent
EXPORT=ROOT/'cache/g272'
WORK=EXPORT/'restored/work'
OLD=ROOT/'cache/cm4-account-unknown-gen88-20261130/restored/work'
LAST_REQUEST='b1e586d976e5e40ab5be7fbe5143e3b4d8ddf0a64985eb57dd8cfa51fe556885'
LAST_CALL='fc-01M8PABZ8C69DVHGG58JRVC8BJ'
OLD_REQUEST='31a15d6dcb71916526cfaa2d92d57d56b249218a60a8dd10f692a39b40ec89b5'


def require(condition,message):
    if not condition:raise ValueError(message)


def read_events(path):
    with sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro&immutable=1',uri=True)as db:
        return [{'seq':seq,**json.loads(record)}for seq,record in db.execute('SELECT seq,record FROM events ORDER BY seq')]


def classify_last(events,state,request=LAST_REQUEST):
    """Require the authoritative action boundary, not a lagging trace counter."""
    admission=state.requests[request];receipt=state.receipts[request]
    starts=[e for e in events if e['kind']=='action_started'and e['request_id']==request]
    require(len(starts)==1,'Last action was not started exactly once')
    results=[e for e in events if e['kind']=='action_result'and e['action_id']==starts[0]['action_id']]
    require(len(results)==1 and results[0]['status']=='success','Last action lacks one successful result')
    require((admission['seq'],receipt['seq'],starts[0]['seq'],results[0]['seq'],events[-1]['seq'])==(2050,2051,2052,2053,2053),'Last action sequences differ')
    require(receipt['status']=='success'and receipt['received_response']and receipt['action']==starts[0]['action'],'Last receipt/action mismatch')
    require(receipt['transport_metadata']['call_id']==LAST_CALL,'Last provider call differs')
    require(not state.pending_action and not state.active_action and not state.in_flight and state.final is None,'Unexpected pending/active/inflight/final state')
    return {'request_id':request,'call_id':LAST_CALL,'admission_seq':2050,'receipt_seq':2051,
        'action_started_seq':2052,'action_result_seq':2053,'classification':'action_result_recorded',
        'canonical_action':receipt['action'],'input_tokens':receipt['input_tokens'],'output_tokens':receipt['output_tokens'],
        'pending_action':None,'active_action':None,'in_flight':None,'final':None,
        'next_step':'normal next prepare; do not replay model or completed local action',
        'resend_authorized':False,'dispatch_performed':False}


def controller(events,state,spec):
    folders=sorted((WORK/'effects').iterdir());require(len(folders)==89,'New effect count differs')
    calls=set();requests=set();rows=[];counts=Counter();relations=Counter();refs_checked=set();transport=None
    old_work=previous.WORK;previous.WORK=WORK
    try:
        for folder in folders:
            effect={name:read_json(folder/(name+'.json'))for name in ('attempt','submission','raw','returned')}
            attempt,submission,raw,returned=[effect[n]for n in ('attempt','submission','raw','returned')]
            call=submission['call_id']
            require(call not in calls and attempt['component']=='controller'and attempt['method']=='spawn','Duplicate/foreign effect')
            calls.add(call)
            require(fingerprint(attempt['payload'])==attempt['payload_sha256']and returned['raw_sha256']==digest(folder/'raw.json'),'Effect payload/raw hash differs')
            matching=[r for r in state.receipts.values()if r.get('transport_metadata',{}).get('call_id')==call]
            require(len(matching)==1,'Receipt call binding differs');receipt=matching[0];request=receipt['request_id']
            require(request not in requests,'Duplicate request');requests.add(request)
            admission=state.requests[request]
            require(admission['seq']>1697 and admission['retry_of']is None,'Foreign/retried new request')
            manifest_path=contained(WORK/'native/session',admission['cm_manifest_path']);manifest=read_json(manifest_path)
            captured=WORK/'native/raw_requests'/request
            capture={name:read_json(captured/(name+'.json'))for name in ('attempt','submission','provider_result','capture')}
            require(fingerprint(manifest)==admission['cm_manifest_sha256'],'Manifest fingerprint differs')
            require(manifest['payload_sha256']==sha256(admission['payload'].encode()).hexdigest()==capture['attempt']['payload_sha256'],'Frozen payload differs')
            require(manifest['schema_sha256']==fingerprint(manifest['schema'])==capture['attempt']['schema_sha256'],'Schema fingerprint differs')
            require(manifest['cm_prompt_spec']==admission['cm_prompt_spec']and manifest['excerpts']==admission['excerpts']
                and fingerprint(admission['excerpts'])==manifest['excerpts_sha256'],'Frozen prompt/excerpts differ')
            require(capture['attempt']['request_id']==capture['submission']['request_id']==request
                and capture['submission']['call_id']==call,'Capture request/call binding differs')
            require(capture['provider_result']==raw and capture['capture']['provider_result_sha256']==digest(captured/'provider_result.json'),'Capture raw differs')
            require(capture['capture']['text_sha256']==digest(captured/'text.txt')and
                capture['capture']['text_utf8_bytes']==(captured/'text.txt').stat().st_size,'Capture text hash/size differs')
            require((captured/'text.txt').read_text(encoding='utf-8')==raw['text']==receipt['raw_model_reply'],'Raw/receipt text differs')
            require(raw['structured_outputs_policy']==spec['expected_structured_outputs_policy']==capture['attempt']['expected_structured_outputs_policy'],'Provider output policy differs')
            if transport is None:
                transport=ModalQwenTransport(ROOT/spec['settings']['tokenizer_dir'],instructions=admission['cm_prompt_spec']['instructions'],
                    wait_seconds=None,remote_factory=lambda:(_ for _ in ()).throw(AssertionError('Provider forbidden')))
            rendered,tokens=transport.verify_frozen_request(admission['payload'].encode(),manifest['schema'],admission['cm_prompt_spec'])
            require(tokens==admission['admitted_input_tokens'],'Exact tokenizer count differs')
            require(attempt['payload']=={'args':[rendered,manifest['schema'],admission['output_token_cap']],'kwargs':{}},'Actual provider args differ')
            require(sha256(rendered.encode()).hexdigest()==receipt['transport_metadata']['rendered_prompt_sha256'],'Rendered prompt differs')
            reply=ModalQwenTransport._model_reply(raw,tokens,admission['output_token_cap'],{})
            wire=json.loads(reply.action);Draft202012Validator(manifest['schema']).validate(wire)
            action=restore_action(wire,manifest['wire_aliases'])
            expected=previous.translated_search(action,admission,manifest,spec)if action['action']=='search_cases_by_issue'else action
            require(expected==receipt['action']and receipt['status']=='success'and receipt['schema_validation']=='passed'and receipt['received_response'],'Accepted action differs')
            require(receipt['input_tokens']==raw['input_tokens']and receipt['output_tokens']==raw['output_tokens']and
                isclose(receipt['provider_latency_ms'],raw['latency_seconds']*1000,abs_tol=1e-6),'Receipt usage differs')
            starts=[e for e in events if e['kind']=='action_started'and e['request_id']==request]
            require(len(starts)==1,'Action start count differs')
            outcomes=[e for e in events if e['kind']=='action_result'and e['action_id']==starts[0]['action_id']]
            require(len(outcomes)==1 and outcomes[0]['status']=='success','Action completion count differs')
            offered={r['ref']:r for r in admission['excerpts']if r['ref']in admission['current_payload_source_refs']}
            for key in ('a_refs','identity_refs','b_refs'):
                values=action['args'].get(key,[])
                require(len(values)==len(set(values))and set(values)<=set(offered),'Duplicate/foreign role ref')
                for ref in values:
                    if ref not in refs_checked:previous.source_record(offered[ref]);refs_checked.add(ref)
            counts[action['action']]+=1
            if action['action']=='conclude_candidate':relations[action['args']['citation_relation']]+=1
            rows.append({'request_id':request,'call_id':call,'effect':folder.name,'receipt_seq':receipt['seq'],
                'action_result_seq':outcomes[0]['seq'],'action':action['action'],'input_tokens':raw['input_tokens'],
                'output_tokens':raw['output_tokens'],'provider_latency_ms':raw['latency_seconds']*1000,
                'transport_elapsed_ms':receipt['transport_elapsed_ms'],'manifest_sha256':digest(manifest_path),
                'raw_sha256':digest(folder/'raw.json'),'rendered_prompt_sha256':sha256(rendered.encode()).hexdigest()})
    finally:previous.WORK=old_work
    new_admissions={e['request_id']for e in events if e['kind']=='request_admitted'and e['seq']>1697}
    require(requests==new_admissions=={p.name for p in (WORK/'native/raw_requests').iterdir()if p.is_dir()},'New capture/admission set differs')
    totals={k:sum(r[k]for r in rows)for k in ('input_tokens','output_tokens','provider_latency_ms','transport_elapsed_ms')}
    require((totals['input_tokens'],totals['output_tokens'])==(376952,7253),'New token totals differ')
    return {'requests':89,'successful_receipts':89,'committed_actions':89,'retries':0,
        'all89_exact_payload_schema_tokenizer_capture_usage_verified':True,'role_refs_source_hash_offsets_verified':len(refs_checked),
        'action_counts':dict(counts),'raw_model_conclusion_relations_not_gold':dict(relations),'totals':totals,'rows':rows}


def replay(events):
    """Compare full reducers and runtime projection, including action-boundary guard warnings."""
    projection=RuntimeSnapshot(None);projection.valid=True
    full=RunState();context=default_context();a=LoopGuard();b=LoopGuard();warnings=[]
    require(a.observe(full,context)==b.observe(full,context),'Initial guard differs')
    model_started=False
    for event in events:
        full.apply(deepcopy(event));projection._apply(event,already_applied=False)
        if event.get('cm_context'):context=deepcopy(event['cm_context'])
        for key in ('cm_auto_query_view','cm_auto_candidate_view'):
            if event.get(key):context.update(deepcopy(event[key]))
        model_started=model_started or event['kind']=='request_admitted'
        startup=(not model_started and event['kind']=='action_result'and event.get('external_import')and full.final is None)
        normal=(not event.get('external_import')and full.final is None and(event['kind']=='action_result'or
            (event['kind']in ('request_result','request_reconciled')and event.get('cm_tool_repair'))))
        if startup or normal:
            left=a.observe(full,context);right=b.observe(projection.state,projection.context,observation=projection.guard_observation())
            require(left==right,'Guard warning/progress replay differs at '+str(event['seq']))
            warnings.append({'seq':event['seq'],**left})
    require(full.usage()==projection.state.usage()and full.final==projection.state.final,'Usage/final replay differs')
    require(full.snapshot()==projection.state.snapshot(),'RunState snapshot replay differs')
    require(context==projection.context,'Context replay differs')
    plain=query_review.trace_queries(events,context,{},checkpoint=True)
    indexed=query_review.trace_queries(projection.events,projection.context,{},checkpoint=True)
    require(plain==indexed,'Query/counter replay differs')
    summary=citation_contract.reduce(context)
    require(summary==citation_contract.reduce(projection.context),'Prediction replay differs')
    canonical=sha256(b'[')
    for index,event in enumerate(events):
        if index:canonical.update(b',')
        canonical.update(encode(event))
    canonical.update(b']');require(canonical.hexdigest()==projection.prefix_sha256,'Canonical prefix differs')
    return {'full_incremental_usage_final_state_context_query_progress_warning_prediction_prefix_parity':True,
        'canonical_prefix_sha256':projection.prefix_sha256,'query_review_counters':plain['counters'],
        'citation_summary':summary,'current_context':{k:context.get(k)for k in ('need_id','candidate_id','mode','stage')},
        'guard_boundaries_checked':len(warnings),'guard_warning_count':sum(v['warning']for v in warnings),
        'last_guard':warnings[-1]if warnings else None,'guard_results_sha256':fingerprint(warnings)}


def audit():
    started=perf_counter();meta=read_json(EXPORT/'generation.json');receipt=read_json(EXPORT/'resume-result-0001.json')
    require(digest(EXPORT/'generation.json')==(EXPORT/'generation.sha256').read_text().strip()==SOURCE.generation_sha256,'Generation pin differs')
    require(meta['ordinal']==272 and meta['binding']=={'run_id':SOURCE.run_id,'bundle_sha256':SOURCE.bundle_sha256},'Source generation binding differs')
    require(receipt['status']=='EXPORTED_SEALED_GEN272_ALL_FILES'and receipt['generation_sha256']==SOURCE.generation_sha256
        and receipt['files']==7046 and receipt['bytes']==2010031338 and receipt['latest_verified_at_start_and_end'],'Export receipt differs')
    db=WORK/'native/session/events.sqlite3';before=digest(db);events=read_events(db);state=RunState(events);usage=state.usage()
    require(len(events)==2053 and(usage['requests'],usage['actions'])==(515,509),'Authoritative DB head/count differs')
    old_events=read_events(OLD/'native/session/events.sqlite3')
    require(len(old_events)==1696 and events[1:1696]==old_events[1:],'Inherited1696 prefix changed')
    require(events[1696]['kind']=='request_aborted_before_provider'and events[1696]['seq']==1697,'Abort boundary differs')
    require(usage['unknown_receipts']==usage['verified_pre_provider_abort_requests']==1 and usage['unresolved_unknown_receipts']==0,'Unknown/abort accounting differs')
    unknown=state.receipts[OLD_REQUEST];admission=state.requests[OLD_REQUEST]
    require(unknown['status']=='unknown'and unknown['input_tokens']is None and unknown['output_tokens']is None and
        not unknown['received_response']and unknown['transport_metadata']['call_id']is None and
        (admission['admitted_input_tokens'],admission['output_token_cap'])==(2325,1024),'Old unknown/reserve changed')
    spec=read_json(WORK/'cloud-spec.json');last=classify_last(events,state);current=controller(events,state,spec)
    prior_work=previous.WORK;previous.WORK=WORK
    try:helpers=previous.helpers_and_cache(events,meta)
    finally:previous.WORK=prior_work
    parity=replay(events);caps=spec['controller_budget']
    remaining={'requests':caps['max_requests']-usage['requests'],'actions':caps['max_actions']-usage['actions'],
        'input_tokens':caps['max_input_tokens']-usage['charged_input_tokens'],
        'total_tokens':caps['max_total_tokens']-usage['charged_input_tokens']-usage['charged_output_tokens']}
    require(digest(db)==before,'Source DB mutated')
    return {'status':'PASS_GEN272_LEDGER_BINDINGS_AND_REPLAY_NOT_SEMANTIC_OR_DEPLOY_AUTHORIZATION',
        'source':{'generation':272,'generation_sha256':SOURCE.generation_sha256,'db_sha256':before,'db_bytes':db.stat().st_size,
            'events':2053,'source1696_prefix_preserved_except_new_run_header':True,'abort_seq1697_preserved':True,
            'full_inventory_hash_verification':'Main independent inventory audit; this script binds metadata/export receipt and DB'},
        'usage':usage,'remaining_controller':remaining,'last_request':last,'new_controller':current,'helpers':helpers,'replay':parity,
        'trace_counter_correction':{'AG_trace_actions':508,'authoritative_DB_actions':509,
            'new_requests':89,'new_completed_actions':89,'explanation':'Trace captured usage before last open_candidate_passages action; DB result2053 proves completed89th action; no missing action'},
        'old_unknown':{'request_id':OLD_REQUEST,'status':'unknown','provider_usage':None,'reserve_input_tokens':2325,'reserve_output_tokens':1024,
            'verified_pre_provider_abort':True,'resend_authorized':False},
        'campaign_known_cost_floor':{k:spec['campaign']['known_'+k]+current['totals'][k]for k in ('input_tokens','output_tokens')},
        'billing_complete':False,'safe_local_action_boundary':True,'new_abort_event_needed':False,
        'next_gate':'prepare separate gen272 continuation contract; keep pre-effect/gen88 historical abort unchanged; CPU delta Volume gate before solver',
        'source_modified':False,'new_remote_calls':0,'new_inference_calls':0,'dispatch_performed':False,
        'resend_authorized':False,'semantic_gold_evaluation':False,'elapsed_seconds':perf_counter()-started}


if __name__=='__main__':
    with patch.object(socket.socket,'connect',side_effect=AssertionError('Audit forbids networking')):
        value=audit()
    write_once(DIRECTORY/'audit.json',value)
    print(json.dumps({k:value[k]for k in ('status','source','usage','remaining_controller','last_request','trace_counter_correction','campaign_known_cost_floor','elapsed_seconds')},ensure_ascii=False,indent=2))
