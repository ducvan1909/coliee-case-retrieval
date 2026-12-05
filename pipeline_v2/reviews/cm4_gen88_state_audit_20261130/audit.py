"""Read-only actual gen88 inventory, ledger, payload, cache and replay audit."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from math import isclose
from pathlib import Path
import sqlite3
from time import perf_counter

from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import fingerprint,encode
from pipeline_v2.agent_harness.ledger import RunState
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained,digest,read_json,write_once
from pipeline_v2.experiments.context_manager_v2 import citation_contract
from pipeline_v2.experiments.context_manager_v2.model_view import restore_action
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot
from pipeline_v2.reviews.cm4_gen300_migration_audit_20261130 import audit as previous
from pipeline_v2.reviews.cm4_account_submission_unknown_20261130.export_checkpoint import SOURCE,REPORTED_LAST_REQUEST

ROOT=Path(__file__).resolve().parents[3]
DIRECTORY=Path(__file__).resolve().parent
EXPORT=ROOT/'cache/cm4-account-unknown-gen88-20261130'
WORK=EXPORT/'restored/work'


def require(condition,message):
    if not condition:raise ValueError(message)


def read_events(path):
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)as db:
        return [{'seq':seq,**json.loads(record)}for seq,record in db.execute('SELECT seq,record FROM events ORDER BY seq')]


def inventory():
    meta=read_json(EXPORT/'generation.json')
    require(digest(EXPORT/'generation.json')==(EXPORT/'generation.sha256').read_text().strip()==SOURCE.generation_sha256,'Generation pin differs')
    require(meta['ordinal']==88 and meta['binding']=={'run_id':SOURCE.run_id,'bundle_sha256':SOURCE.bundle_sha256},'Generation identity differs')
    require(len(meta['files'])==5140,'Inventory count differs')
    total=seals=0
    for name,info in meta['files'].items():
        path=contained(EXPORT/'restored',name)
        require(path.is_file()and path.stat().st_size==info['bytes']and digest(path)==info['sha256'],'File differs: '+name)
        total+=info['bytes']
        if name.endswith('.sha256.json'):
            require(read_json(path)=={'sha256':digest(path.with_name(path.name[:-12]))},'Seal differs: '+name);seals+=1
        elif name.endswith('.sha256'):
            target=path.with_name('generation.json')if path.name=='generation.sha256'else path.with_name(path.name[:-7])
            require(path.read_text().strip()==digest(target),'Seal differs: '+name);seals+=1
    actual={p.relative_to(EXPORT/'restored').as_posix()for p in (EXPORT/'restored').rglob('*')if p.is_file()}
    require(actual==set(meta['files'])and total==SOURCE.bytes,'Inventory bytes/extra differs')
    return meta,{'files':len(actual),'bytes':total,'conventional_seals':seals,'sha256':SOURCE.generation_sha256,'bad':[],'extra':[]}


def classify_last(events,state):
    admission=state.requests[REPORTED_LAST_REQUEST];receipt=state.receipts[REPORTED_LAST_REQUEST]
    require((admission['seq'],receipt['seq'],events[-1]['seq'])==(1694,1695,1696),'Last sequences differ')
    require(receipt['status']=='unknown'and receipt['action']is None and receipt['received_response']is False,'Last receipt differs')
    require(receipt['transport_metadata']['call_id']is None and receipt['input_tokens']is None and receipt['output_tokens']is None,'Unknown cost became known')
    starts=[e for e in events if e['kind']=='action_started'and e['request_id']==REPORTED_LAST_REQUEST]
    require(not starts and not state.pending_action and not state.active_action and not state.in_flight,'Unsafe pending/active action')
    return {'request_id':REPORTED_LAST_REQUEST,'admission_seq':1694,'receipt_seq':1695,'stop_seq':1696,
        'status':'unknown','call_id':None,'action_started':False,'received_response':False,
        'reserve_input_tokens':admission['admitted_input_tokens'],'reserve_output_tokens':admission['output_token_cap'],
        'provider_usage':None,'reconciliation_added':False,'resend_authorized':False}


def controller(events,state,spec):
    rows=[];calls=set();requests=set();actions=Counter()
    prior_work=previous.WORK;previous.WORK=WORK
    transport=None
    try:
        for folder in sorted((WORK/'effects').iterdir()):
            attempt=read_json(folder/'attempt.json');payload=attempt['payload']
            require(fingerprint(payload)==attempt['payload_sha256'],'Effect hash differs')
            if not (folder/'submission.json').exists():
                require(folder.name=='000028-5ab037b4ec22e30e','Unexpected unsubmitted effect')
                require(not(folder/'returned.json').exists()and not(folder/'raw.json').exists(),'Unknown effect has return')
                request=REPORTED_LAST_REQUEST;raw=None
            else:
                call=read_json(folder/'submission.json')['call_id']
                require(call not in calls,'Duplicate provider call');calls.add(call)
                candidates=[v for v in state.receipts.values()if v.get('transport_metadata',{}).get('call_id')==call]
                require(len(candidates)==1,'Effect receipt binding ambiguous')
                request=candidates[0]['request_id'];raw=read_json(folder/'raw.json')
                require(read_json(folder/'returned.json')['raw_sha256']==digest(folder/'raw.json'),'Returned raw differs')
            require(request not in requests,'Duplicate request');requests.add(request)
            admission=state.requests[request];receipt=state.receipts[request]
            manifest_path=contained(WORK/'native/session',admission['cm_manifest_path']);manifest=read_json(manifest_path)
            capture=WORK/'native/raw_requests'/request
            raw_attempt=read_json(capture/'attempt.json')
            require(fingerprint(manifest)==admission['cm_manifest_sha256'],'Manifest fingerprint differs')
            require(sha256(admission['payload'].encode()).hexdigest()==manifest['payload_sha256']==raw_attempt['payload_sha256'],'Payload differs')
            require(fingerprint(manifest['schema'])==manifest['schema_sha256']==raw_attempt['schema_sha256'],'Schema differs')
            require(admission['excerpts']==manifest['excerpts']and fingerprint(manifest['excerpts'])==manifest['excerpts_sha256'],'Excerpts differ')
            require(manifest['cm_prompt_spec']==admission['cm_prompt_spec'],'Prompt spec differs')
            if transport is None:
                transport=ModalQwenTransport(ROOT/spec['settings']['tokenizer_dir'],instructions=admission['cm_prompt_spec']['instructions'],
                    wait_seconds=None,remote_factory=lambda:(_ for _ in ()).throw(AssertionError('No provider')))
            rendered,tokens=transport.verify_frozen_request(admission['payload'].encode(),manifest['schema'],admission['cm_prompt_spec'])
            require(tokens==admission['admitted_input_tokens'],'Exact tokenizer parity differs')
            require(payload=={'args':[rendered,manifest['schema'],admission['output_token_cap']],'kwargs':{}},'Actual model args differ')
            if raw is None:
                require(not(capture/'submission.json').exists()and not(capture/'provider_result.json').exists(),'Unexpected unknown capture')
                continue
            captured=read_json(capture/'provider_result.json')
            require(captured==raw and raw['text']==receipt['raw_model_reply']==(capture/'text.txt').read_text(encoding='utf-8'),'Raw capture/receipt differs')
            require(raw['structured_outputs_policy']==spec['expected_structured_outputs_policy'],'Output policy differs')
            reply=ModalQwenTransport._model_reply(raw,tokens,admission['output_token_cap'],{})
            wire=json.loads(reply.action);Draft202012Validator(manifest['schema']).validate(wire)
            canonical=restore_action(wire,manifest['wire_aliases'])
            expected=previous.translated_search(canonical,admission,manifest,spec)if canonical['action']=='search_cases_by_issue'else canonical
            require(expected==receipt['action']and receipt['status']=='success'and receipt['schema_validation']=='passed','Action/schema differs')
            require(receipt['input_tokens']==raw['input_tokens']and receipt['output_tokens']==raw['output_tokens']and
                isclose(receipt['provider_latency_ms'],raw['latency_seconds']*1000,abs_tol=1e-6),'Usage differs')
            starts=[e for e in events if e['kind']=='action_started'and e['request_id']==request]
            require(len(starts)==1,'Accepted action did not start exactly once')
            outcomes=[e for e in events if e['kind']=='action_result'and e['action_id']==starts[0]['action_id']]
            require(len(outcomes)==1 and outcomes[0]['status']=='success','Accepted action did not complete exactly once')
            actions[canonical['action']]+=1
            rows.append({'request_id':request,'call_id':call,'effect':folder.name,'receipt_seq':receipt['seq'],
                'input_tokens':raw['input_tokens'],'output_tokens':raw['output_tokens'],
                'provider_latency_ms':raw['latency_seconds']*1000,'action':canonical['action'],
                'manifest_sha256':digest(manifest_path),'raw_sha256':digest(folder/'raw.json')})
    finally:previous.WORK=prior_work
    require(len(requests)==28 and len(rows)==27,'Invocation counts differ')
    totals={k:sum(v[k]for v in rows)for k in ('input_tokens','output_tokens','provider_latency_ms')}
    require(totals['input_tokens']==113348 and totals['output_tokens']==2217,'Invocation tokens differ')
    return {'requests':28,'success':27,'unknown':1,'committed_actions':27,'action_counts':dict(actions),'totals':totals,
        'all28_exact_payload_schema_tokenizer_verified':True,'accepted27_schema_aliases_capture_usage_verified':True,'rows':rows}


def audit():
    started=perf_counter();meta,integrity=inventory();db=WORK/'native/session/events.sqlite3';before=digest(db)
    events=read_events(db);state=RunState(events);usage=state.usage();spec=read_json(WORK/'cloud-spec.json')
    require(len(events)==1696 and state.final['stop_detail']=='transport_unknown','Actual ledger head differs')
    require((usage['requests'],usage['actions'],usage['unknown_receipts'])==(426,420,1),'Usage counts differ')
    old_events=read_events(previous.WORK/'native/session/events.sqlite3')
    require(events[1:1583]==old_events[1:],'Inherited source prefix differs')
    require(events[1583]['kind']=='action_started'and events[1584]['kind']=='action_result','Pending source action not dispatched exactly once')
    last=classify_last(events,state);current=controller(events,state,spec)
    prior_work=previous.WORK;previous.WORK=WORK
    try:helpers=previous.helpers_and_cache(events,meta)
    finally:previous.WORK=prior_work
    context=next(e['cm_context']for e in reversed(events)if 'cm_context'in e)
    projection=RuntimeSnapshot(None)
    for event in events:projection._apply(event,already_applied=False)
    require(projection.state.usage()==usage and projection.state.final==state.final,'Incremental/full replay differs')
    require(citation_contract.reduce(projection.context)==citation_contract.reduce(context),'Context prediction differs')
    canonical=sha256(b'[')
    for index,event in enumerate(events):
        if index:canonical.update(b',')
        canonical.update(encode(event))
    canonical.update(b']')
    require(projection.prefix_sha256==canonical.hexdigest(),'Canonical prefix differs')
    caps=spec['controller_budget'];remaining={'requests':caps['max_requests']-usage['requests'],
        'actions':caps['max_actions']-usage['actions'],'input_tokens':caps['max_input_tokens']-usage['charged_input_tokens'],
        'total_tokens':caps['max_total_tokens']-usage['charged_input_tokens']-usage['charged_output_tokens']}
    require(remaining=={'requests':903,'actions':904,'input_tokens':8907924,'total_tokens':10111228},'Allowance differs')
    require(digest(db)==before,'Source DB changed')
    return {'status':'PASS_GEN88_INTEGRITY_LEDGER_BINDINGS_AND_REPLAY_NOT_RESUME_AUTHORIZATION','generation':integrity,
        'events':{'count':len(events),'sha256':before,'canonical_prefix_sha256':projection.prefix_sha256,
            'kinds':dict(Counter(e['kind']for e in events)),'usage':usage,'citation_summary':citation_contract.reduce(context),
            'incremental_full_usage_final_prediction_prefix_parity':True,'source1583_prefix_preserved':True,
            'no_pending_active_inflight':True},'last_request':last,'new_controller':current,'helpers':helpers,
        'remaining_controller':remaining,'campaign_known_cost_floor':{k:spec['campaign']['known_'+k]+current['totals'][k]
            for k in ('input_tokens','output_tokens')},
        'resume_blocker':'unknown receipt cannot pass current controller guard; old same-call recovery incompatible',
        'next_gate':'attest old CPU deployment mounted helpers before any pre-effect successor proposal',
        'source_modified':False,'new_remote_calls':0,'new_inference_calls':0,'dispatch_performed':False,
        'resend_authorized':False,'semantic_gold_evaluation':False,'elapsed_seconds':perf_counter()-started}


if __name__=='__main__':
    value=audit();write_once(DIRECTORY/'audit.json',value)
    print(json.dumps({k:value[k]for k in ('status','generation','events','last_request','remaining_controller','campaign_known_cost_floor','elapsed_seconds')},ensure_ascii=False,indent=2))
