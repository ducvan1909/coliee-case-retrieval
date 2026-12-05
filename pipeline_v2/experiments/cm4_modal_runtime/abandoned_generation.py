"""One explicitly approved abandonment of a stateless, unknown generation.

This is not proof of no provider effect and never refunds the admission. Only
the generation's result is abandoned; no model action is fabricated or replayed.
"""
from copy import deepcopy

from pipeline_v2.agent_harness.contracts import HarnessError,fingerprint

VERSION='cm4-abandoned-controller-generation-v1'
REQUEST='492f5352039d30f38df0fe6e3d5de3f156eedba481d32da32592518675d0782b'
EFFECT='000082-36df2f1ed7924a18'
PAYLOAD='36df2f1ed7924a183d0a411b2f17fe7d06827f2324cd2ab29fb95db3ece3707c'
TIP={'ordinal':412,'sha256':'5582bbdfb85905e751feb5e3ca9d812a5f2ad40603035196ee542e9ce78c44a7'}
AUTHORIZATION={'version':'cm4-user-authorized-generation-abandon-v1','date':'2026-12-02',
    'user_request':'Cho luot moi','scope':'abandon-controller-generation-95-retain-unknown-reservation'}


def require(ok,message):
    if not ok:raise HarnessError('Generation abandonment: '+message)


def expected_resolution():
    return {'kind':'user_authorized_abandon','effect':EFFECT,'request_id':REQUEST,
        'payload_sha256':PAYLOAD,'authorization':deepcopy(AUTHORIZATION)}


def contract_of(spec):
    require(isinstance(spec,dict),'continuation spec required')
    require(spec.get('version')=='cm4-live-checkpoint-continuation-v1','continuation spec version')
    contract=spec.get('live_checkpoint',{}).get('contract',{})
    require(contract.get('resolution')==expected_resolution() and contract.get('source_tip')==TIP
        and contract.get('source_event_count')==379
        and contract.get('source_usage',{}).get('requests')==95
        and contract.get('source_usage',{}).get('actions')==94,'exact approved source/resolution')
    return contract


def resolution_id(spec):
    contract=contract_of(spec)
    return fingerprint([VERSION,contract['source_tip']['sha256'],REQUEST,PAYLOAD,fingerprint(AUTHORIZATION)])


def _identity(state,spec):
    contract=contract_of(spec)
    require(state.config['identity']['profile_fingerprint']==fingerprint(spec),'child spec identity')
    admission=state.requests.get(REQUEST)
    require(admission and fingerprint(admission)==contract.get('source_admission_sha256')
        and admission.get('admitted_input_tokens')==1904 and admission.get('output_token_cap')==1024,
        'exact admitted request and reservation')
    return contract


def validate_event(state,event):
    require(isinstance(event,dict),'event object required')
    body=event.get('abandonment',{})
    require(isinstance(body,dict),'abandonment object required')
    spec=body.get('witness_spec',{})
    _identity(state,spec)
    prior=state.receipts.get(REQUEST);stop=state.final_event
    require(set(event)=={'seq','kind','at_utc','request_id','abandonment'}
        and set(body)=={'version','resolution_id','witness_spec'}
        and body['version']==VERSION and body['resolution_id']==resolution_id(spec)
        and event['request_id']==REQUEST and event['seq']==382 and state.last_event_seq==381
        and REQUEST not in state.abandoned_controller_generations
        and len(state.requests)==95 and state.actions==94
        and prior and prior is state.last_receipt and prior.get('seq')==380
        and prior.get('status')=='unknown' and prior.get('received_response')is False
        and prior.get('action')is None and prior.get('raw_model_reply')is None
        and prior.get('input_tokens')is None and prior.get('output_tokens')is None
        and prior.get('provider_latency_ms')is None
        and prior.get('error')=='generation_result_abandoned_by_user'
        and (prior.get('transport_metadata')or{}).get('call_id')is None
        and (prior.get('transport_metadata')or{}).get('authorization_sha256')==fingerprint(AUTHORIZATION)
        and stop and stop.get('seq')==381 and isinstance(state.final,dict) and state.final==stop.get('final')
        and state.final.get('stop_reason')=='failure' and state.final.get('stop_detail')=='transport_unknown'
        and REQUEST not in state.action_request_ids
        and not(state.in_flight or state.pending_action or state.active_action),
        'invalid, duplicate or unrelated abandonment event')


def journal_marker(state,spec,event):
    """Require a replay-validated ledger event before bypassing an old effect."""
    contract=_identity(state,spec)
    require(state.abandoned_controller_generations.get(REQUEST)==event
        and event['abandonment']['witness_spec']==spec
        and event['abandonment']['resolution_id']==resolution_id(spec),'validated applied event required')
    return {'version':VERSION,'resolution_id':resolution_id(spec),'request_id':REQUEST,
        'effect':EFFECT,'payload_sha256':PAYLOAD,'authorization':deepcopy(AUTHORIZATION),
        'source_tip':deepcopy(contract['source_tip']),'witness_spec_sha256':fingerprint(spec),
        'ledger_event_sha256':fingerprint(event),'provider_result_received':False,
        'historical_unknown_preserved':True,'reservation_refunded':False}


def restore_authorized_abandon(engine,journal,spec):
    state=engine.state();contract_of(spec)
    event=state.abandoned_controller_generations.get(REQUEST)
    require(event is not None,'missing durable abandonment event')
    journal.authorize_abandonment(EFFECT,event,state,spec)
    return journal_marker(state,spec,event)


def apply_authorized_abandon(engine,journal,spec,checkpoint):
    """Idempotent bootstrap; only the approved generation95 may be abandoned."""
    contract_of(spec);state=engine.state();_identity(state,spec)
    journal.validate_abandonment_attempt(EFFECT)
    if REQUEST not in state.abandoned_controller_generations:
        require(not(journal.directory/EFFECT/'abandoned-generation.json').exists(),
            'orphan abandonment marker before ledger authorization')
        if state.in_flight:
            require(state.in_flight['request_id']==REQUEST and state.last_event_seq==379
                and not(state.active_action or state.pending_action or state.final),'source admission boundary')
            engine.reply(REQUEST,status='unknown',error='generation_result_abandoned_by_user',
                transport_metadata={'call_id':None,'submission_attempted':True,
                    'authorization_sha256':fingerprint(AUTHORIZATION),'result_abandoned_by_user':True})
            state=engine.state()
        if state.last_event_seq==380 and state.final is None:
            prior=state.last_receipt or{}
            require(prior.get('request_id')==REQUEST and prior.get('status')=='unknown'
                and prior.get('error')=='generation_result_abandoned_by_user'
                and (prior.get('transport_metadata')or{}).get('authorization_sha256')==fingerprint(AUTHORIZATION),
                'partial unknown receipt identity')
            engine.stop('transport_unknown',status='failure')
        # Re-entering after reply/stop but before the event is safe; other suffixes
        # are rejected by validate_event before append, not after a corrupt write.
        event={'seq':382,'kind':'controller_generation_abandoned','at_utc':'prevalidate',
            'request_id':REQUEST,'abandonment':{'version':VERSION,'resolution_id':resolution_id(spec),
                'witness_spec':deepcopy(spec)}}
        with engine.harness.ledger.writer()as db:
            current=engine._state(db)
            validate_event(current,event)
            engine.harness._write(db,current,'controller_generation_abandoned',
                request_id=REQUEST,abandonment=event['abandonment'])
    marker=restore_authorized_abandon(engine,journal,spec)
    checkpoint('approved_generation95_abandonment_durable_before_provider')
    return marker


def install_prepare_authorization(engine):
    previous=getattr(engine,'_continuation_authorization',None)
    def allowed(state):
        last=state.last_receipt or{}
        return (last.get('request_id')==REQUEST and last.get('status')=='unknown'
            and REQUEST in state.abandoned_controller_generations
            and not(state.in_flight or state.active_action or state.pending_action))
    engine._continuation_authorization=allowed
    def close():engine._continuation_authorization=previous
    return close
