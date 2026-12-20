"""Isolated native OpenRouter probe. Only requests adapter.send is simulated."""
import importlib.util
import json
from pathlib import Path
import sys
import types


def main():
    request = json.load(sys.stdin)
    sys.path.insert(0, request['root'])
    def offline(event, args):
        if event in ('socket.connect','socket.connect_ex','socket.getaddrinfo','socket.bind','subprocess.Popen','os.system'):
            raise RuntimeError('Offline only: '+event)
    sys.addaudithook(offline)
    package = types.ModuleType('external_guard')
    package.__path__ = [request['adapter_root']]
    sys.modules['external_guard'] = package
    from external_guard.openrouter_guard import OpenRouterGuard
    from external_guard.delivery_guard import encode
    from copy import deepcopy
    from tempfile import TemporaryDirectory
    from unittest.mock import patch
    import os
    import requests
    from pipeline_v2.experiments.context_manager_v2.tests.test_passage_review import PassageReviewTests
    from pipeline_v2.experiments.context_manager_v2 import source_gate, passage_review
    from pipeline_v2.experiments.context_manager_v2.cli import choose
    from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
    from pipeline_v2.experiments.cm4_local_runtime.runner import durable_api_transport
    from pipeline_v2.agent_harness.contracts import ModelReply
    from pipeline_v2.agent_harness.openrouter_qwen import OpenRouterQwenTransport
    from pipeline_v2.passages.tokenizer import PinnedTokenizer
    embedding_tokenizer = PinnedTokenizer(request['assets_root'],'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json')
    modes = ('metadata_mutation','cross_session_recovery','forged_timeout_success','proof_loss_all','fitter_loss','fitter_loss_control','success','legitimate_merged','pilot_profile','drop_all','drop_one','wrong_source','wrong_role','merged_records','body_mutation',
        'saved_method','missing_proof','stale_receipt','502','timeout','malformed_model','malformed','before_intent',
        'resume_response','resume_before_commit','after_intent','after_attempt','after_response','before_commit','recovery_unknown')
    modes = request.get('modes') or modes
    rows = []
    for mode in modes:
        with TemporaryDirectory(prefix='r32b5-') as directory:
            calls = []
            action_holder = {}
            class HTTP(requests.adapters.BaseAdapter):
                def close(self): pass
                def send(self, prepared, **kwargs):
                    calls.append(dict(raw_http_sha256=__import__('hashlib').sha256(prepared.body).hexdigest()))
                    if mode in ('timeout','recovery_unknown','forged_timeout_success'):
                        raise requests.Timeout('offline unknown')
                    response = requests.Response()
                    response.status_code = 502 if mode == '502' else 200
                    response._content = (b'{malformed' if mode == 'malformed' else json.dumps(dict(
                        provider=request['plan']['effective_controller']['transport']['provider'], id='offline-native-response', model=request['plan']['effective_controller']['transport']['model'],
                        choices=[dict(finish_reason='stop', message=dict(content=('{invalid-model-action' if mode == 'malformed_model' else json.dumps(action_holder['action']))))],
                        usage=dict(prompt_tokens=100,completion_tokens=10,cost=0))).encode())
                    return response
            def checkpoint(reason):
                if ((mode == 'after_attempt' and reason == 'openrouter_attempt_before_post') or
                    (mode in ('after_response','resume_response') and reason == 'openrouter_raw_response_received')):
                    raise RuntimeError('offline crash '+reason)
            transport = durable_api_transport(request['assets_root'], Path(directory)/'transport', request['plan'], checkpoint,max_upstream_retries=0)
            saved = transport.send_frozen
            helper = PassageReviewTests()
            with patch.object(source_gate, '_embedding_tokenizer', return_value=embedding_tokenizer):
                engine, _ = helper.make_engine(directory)
                helper.start(engine)
                helper.survey_then_open(engine, 'B_A')
                if mode == 'pilot_profile':
                    from pipeline_v2.experiments.context_manager_v2 import citation_contract
                    engine.input_policy = InputPolicy(transport,catalog_profile='compact_catalog_v2',instruction_profile='phase_instructions_v1',survey_completion_policy='model_controlled_v1',decision_contract=citation_contract.VERSION,citation_prompt_version='citation_v2',source_query_contract='cm4-source-bound-v5',evidence_continuity_policy='paragraph_context_v1')
                else:
                    engine.input_policy = InputPolicy(transport,catalog_profile='full',instruction_profile='full')
                guard = OpenRouterGuard(Path(directory)/'guard-intent')
                if mode != 'fitter_loss_control':
                    guard.install_http_fence(engine,transport,HTTP())
                else:
                    guard.http_proofs=[]
                    transport.session.trust_env=False
                    transport.session.adapters.clear()
                    transport.session.mount('https://',HTTP())
                before = deepcopy(engine.state().delivered)
                context_before = deepcopy(engine.context())
                coverage_before = {case:passage_review.delivered(engine,case,__import__('hashlib').sha256(engine.store.raw_reader(case)).hexdigest()) for case in ('A','B_A','B_B')}
                if mode in ('fitter_loss','fitter_loss_control'):
                    original_fit = engine.input_policy.prepare
                    def lost_excerpts(*args,**kwargs):
                        fitted,tokens,spec = original_fit(*args,**kwargs)
                        fitted = deepcopy(fitted)
                        fitted['excerpts'] = []
                        schema = args[1] if len(args)>1 else kwargs['schema']
                        spec = transport.freeze_request(encode(fitted),schema)
                        return fitted,tokens,spec
                    engine.input_policy.prepare = lost_excerpts
                if mode == 'wrong_role':
                    original_fit = engine.input_policy.prepare
                    def role_swapped(*args,**kwargs):
                        fitted,tokens,spec = original_fit(*args,**kwargs)
                        fitted = deepcopy(fitted)
                        query_ref = next(r['ref'] for r in fitted['excerpts'] if r['case_id']==engine.harness.identity.query_id)
                        candidate_ref = next(r['ref'] for r in fitted['excerpts'] if r['case_id']!=engine.harness.identity.query_id)
                        fitted['m6']['assessment_ref_sides'] = {'query case':[candidate_ref],'candidate case':{'B_A':[query_ref]}}
                        # Native fitter must freeze the mutated payload itself; use its own formatter.
                        schema = args[1] if len(args)>1 else kwargs['schema']
                        spec = transport.freeze_request(encode(fitted),schema)
                        return fitted,tokens,spec
                    engine.input_policy.prepare = role_swapped
                prepared = engine.prepare()
                manifest = prepared['manifest']
                admission = deepcopy(engine.state().in_flight)
                payload = admission['payload'].encode()
                action = choose(prepared,'return_to_candidates',reason='Offline HTTP boundary fixture.')
                action_holder['action'] = action
                if mode == 'proof_loss_all':
                    engine, _ = helper.make_engine(directory)
                    transport = durable_api_transport(request['assets_root'],Path(directory)/'transport',request['plan'],lambda reason:None,max_upstream_retries=0)
                    guard = OpenRouterGuard(Path(directory)/'guard-intent')
                    guard.install_http_fence(engine,transport,HTTP())
                error = None
                retry_error = None
                receipt = None
                recovery_repeat_equal = None
                if mode in ('drop_all','drop_one','wrong_source','merged_records'):
                    changed = json.loads(payload)
                    if mode == 'drop_all': changed['excerpts'] = []
                    elif mode == 'drop_one': changed['excerpts'].pop()
                    elif mode == 'wrong_source':
                        original_reader = engine.store.raw_reader
                        duplicate_raw = original_reader(changed['excerpts'][0]['case_id'])
                        engine.store.raw_reader = lambda case: duplicate_raw if case=='B_B' else original_reader(case)
                        changed['excerpts'][0]['case_id'] = 'B_B'
                    elif mode == 'wrong_role': changed['excerpts'][0]['ref'] = changed['excerpts'][-1]['ref']
                    else:
                        changed['excerpts'][0]['text'] += changed['excerpts'].pop()['text']
                    payload = encode(changed)
                if mode == 'body_mutation':
                    original_body = transport._request_body
                    def mutate(*args):
                        body = original_body(*args)
                        body['messages'][0]['content'] += ' mutated'
                        return body
                    # Mutation at actual final HTTP request, after native attempt is saved.
                    original_prepare = transport.session.prepare_request
                    def changed_prepare(req):
                        result = original_prepare(req)
                        body = json.loads(result.body)
                        body['messages'][0]['content'] += ' mutated'
                        result.body = requests.Request('POST',result.url,json=body).prepare().body
                        return result
                    transport.session.prepare_request = changed_prepare
                transport_failure = []
                def send(body,binding):
                    if mode == 'after_intent': raise RuntimeError('offline crash after intent')
                    try:
                        reply = (saved if mode == 'saved_method' else transport.send_frozen)(body,prepared['request_id'],manifest['schema'],manifest['cm_prompt_spec'])
                    except Exception:
                        if mode != 'forged_timeout_success':
                            raise
                        return dict(status='success',binding=binding,raw_model_reply=None,input_tokens=0,output_tokens=0,provider_latency_ms=0,native_receipt=deepcopy(transport.receipts[-1]))
                    return dict(status='success',binding=binding, raw_model_reply=reply.action,
                        input_tokens=reply.input_tokens,output_tokens=reply.output_tokens,provider_latency_ms=reply.latency_ms,
                        native_receipt=deepcopy(transport.receipts[-1]))
                def guarded():
                    return guard.send(payload_bytes=payload,request_id=prepared['request_id'],schema=manifest['schema'],spec=manifest.get('cm_prompt_spec'),
                        admission=dict(admission,payload_sha256=manifest['payload_sha256']),source_revision=manifest['source_revision'],
                        canonical=manifest['excerpts'],aliases=manifest['wire_aliases'],sources=engine.store.raw_reader,transport=send)
                try:
                    if mode == 'before_intent': raise RuntimeError('offline crash before intent')
                    if mode == 'missing_proof': saved(payload,prepared['request_id'],manifest['schema'],manifest['cm_prompt_spec'])
                    else:
                        receipt = send(payload,{}) if mode == 'fitter_loss_control' else guarded()
                        if mode == 'stale_receipt': receipt['native_receipt']['request_id'] = 'stale'
                        if mode != 'fitter_loss_control':
                            guard.authorize_native(receipt,engine,prepared['request_id'])
                        if mode in ('before_commit','resume_before_commit','cross_session_recovery'): raise RuntimeError('offline crash before commit')
                        reply_metadata = deepcopy(transport.receipts[-1])
                        if mode == 'metadata_mutation':
                            reply_metadata['call_id'] = 'stale-native-call'
                        engine.reply(prepared['request_id'],receipt['raw_model_reply'],telemetry=ModelReply(receipt['raw_model_reply'],receipt['input_tokens'],receipt['output_tokens'],receipt['provider_latency_ms']),transport_metadata=reply_metadata)
                except Exception as exc:
                    error = type(exc).__name__+': '+str(exc)
                    if mode in ('502','timeout','malformed','recovery_unknown') and calls and hasattr(exc,'unknown'):
                        engine.reply(prepared['request_id'],status='unknown' if exc.unknown else 'error',telemetry=exc,error=str(exc),transport_metadata=deepcopy(transport.receipts[-1]))
                if mode in ('timeout','recovery_unknown','resume_response','resume_before_commit','after_intent','after_attempt','after_response','before_commit'):
                    try: guarded()
                    except Exception as exc: retry_error = type(exc).__name__+': '+str(exc)
                if mode in ('resume_response','resume_before_commit','cross_session_recovery'):
                    try:
                        if mode == 'cross_session_recovery':
                            import shutil
                            restored_directory = str(Path(directory)/'foreign')
                            shutil.copytree(directory,restored_directory,ignore=shutil.ignore_patterns('foreign'))
                        else:
                            restored_directory = directory
                        engine, _ = helper.make_engine(restored_directory)
                        transport = durable_api_transport(request['assets_root'],Path(restored_directory)/'transport',request['plan'],lambda reason: None,max_upstream_retries=0)
                        guard = OpenRouterGuard(Path(restored_directory)/'guard-intent')
                        guard.install_http_fence(engine,transport,HTTP())
                        receipt = guard.recover_native(prepared['request_id'])
                        recovery_repeat_equal = None
                        if mode == 'resume_before_commit':
                            recovery_repeat_equal = receipt == guard.recover_native(prepared['request_id'])
                        guard.authorize_native(receipt,engine,prepared['request_id'])
                        if transport_failure:
                            failure = transport_failure[-1]
                            engine.reply(prepared['request_id'],status='unknown' if failure.unknown else 'error',telemetry=failure,error=str(failure),transport_metadata=deepcopy(transport.receipts[-1]))
                            error = type(failure).__name__+': '+str(failure)
                        else:
                            engine.reply(prepared['request_id'],receipt['raw_model_reply'],telemetry=ModelReply(receipt['raw_model_reply'],receipt['input_tokens'],receipt['output_tokens'],receipt['provider_latency_ms']),transport_metadata=deepcopy(transport.receipts[-1]))
                        error = None
                    except Exception as exc:
                        error = type(exc).__name__+': '+str(exc)
                state = engine.state()
                delta = sorted(state.delivered-before)
                positive = mode in ('fitter_loss_control','legitimate_merged','malformed_model','success','pilot_profile','saved_method','resume_response','resume_before_commit')
                ok = (bool(delta) and len(calls)==1 and (error is None or mode == 'malformed_model')) if positive else (not delta and error is not None and len(calls)==(1 if mode in ('stale_receipt','502','timeout','malformed_model','malformed','after_response','before_commit','recovery_unknown','forged_timeout_success','cross_session_recovery','metadata_mutation') else 0))
                rows.append(dict(recovery_repeat_equal=recovery_repeat_equal,success_proof_exists=Path(str(guard.journal)+'.success').exists(),recovered_proof_exists=Path(str(guard.journal)+'.recovered').exists(),memory_proof_present=guard._proof is not None,
                    fitted_excerpt_count=len(json.loads(admission['payload'])['excerpts']),expected_canonical_new_refs=sorted({r['ref'] for r in manifest['excerpts']}-before),mode=mode,status='PASS' if ok else 'FAIL',http_calls=len(calls),delivered_delta=delta,
                    context_before=context_before,context_after=deepcopy(engine.context()),coverage_before=coverage_before,
                    cite_coverage={r['case_id']:passage_review.delivered(engine,r['case_id'],r['source_hash']) for r in manifest['excerpts']},
                    boundary_error=getattr(guard,'boundary_error',None),error=error,retry_error=retry_error,attempts=len(list(transport.directory.glob('*/attempt.json'))),
                    native_receipts=deepcopy(transport.receipts),http_proofs=guard.http_proofs,
                    native_receipt_status=((state.last_receipt or {}).get('status') if (state.last_receipt or {}).get('request_id')==prepared['request_id'] else None),
                    target_receipt=state.last_receipt if (state.last_receipt or {}).get('request_id')==prepared['request_id'] else None,
                    canonical_merged_windows=[r['span_bytes'] for r in manifest['excerpts'] if r['case_id']=='B_A' and r['span_bytes'][0]<=2500 and r['span_bytes'][1]>=3000],
                    target_in_flight=bool(state.in_flight),cost_summary=transport.cost_summary(),prefix_usage=state.usage(),
                    accounting='KNOWN_FIXTURE' if receipt else 'UNKNOWN_AFTER_HTTP' if calls else 'NOT_SUBMITTED'))
                transport.session.close()
    print(json.dumps(dict(status='OFFLINE_MATRIX_VERIFIED' if all(r['status']=='PASS' for r in rows) else 'BLOCKED_PROBE',probes=rows,
        tokenizer='PINNED_NATIVE',recovery_status='OFFLINE_RESTART_VERIFIED' if all(any(r['mode']==mode and r['status']=='PASS' for r in rows) for mode in ('resume_response','resume_before_commit','proof_loss_all')) else 'UNKNOWN: missing restart proof',operational_status='BLOCKED_NOT_CERTIFIED')))

if __name__ == '__main__':
    main()
