"""Isolated historical Engine probes; source files remain byte-for-byte frozen."""
import sys
import json
from pathlib import Path


def main():
    request = json.load(sys.stdin)
    root = Path(request['root']).resolve()
    sys.path.insert(0, str(root))
    def offline(event, args):
        if event in ('socket.connect', 'socket.connect_ex', 'socket.getaddrinfo', 'socket.bind', 'subprocess.Popen', 'os.system'):
            raise RuntimeError('Offline only: ' + event)
    sys.addaudithook(offline)
    import importlib.util
    module_spec = importlib.util.spec_from_file_location('external_delivery_guard', request['guard'])
    module = importlib.util.module_from_spec(module_spec)
    module_spec.loader.exec_module(module)
    Guard, encode = module.DeliveryGuard, module.encode
    from copy import deepcopy
    from tempfile import TemporaryDirectory
    from types import SimpleNamespace
    from unittest.mock import patch
    from pipeline_v2.experiments.context_manager_v2.tests.test_passage_review import PassageReviewTests
    from pipeline_v2.experiments.context_manager_v2 import source_gate
    from pipeline_v2.experiments.context_manager_v2.cli import choose
    from pipeline_v2.agent_harness.contracts import ModelReply
    results = []
    counter = SimpleNamespace(backend=SimpleNamespace(encode=lambda *a, **k: SimpleNamespace(ids=[1,151643])))
    modes = ('original_fitter', 'original_input_policy_frozen', 'original_structured', 'success_restore', 'frozen_structured_mismatch', 'drop_all', 'drop_one', 'wrong_source', 'wrong_alias', 'span_truncation',
             'payload_mutation', 'stale_receipt', 'provider_error', 'timeout', 'crash_resume', 'direct_reply', 'recovery_reply', 'direct_transport', 'direct_fallback', 'schema_mutation', 'receipt_action_mutation', 'receipt_usage_mutation')
    for mode in modes:
        with TemporaryDirectory(prefix='cm4-r32b4-native-') as directory, patch.object(source_gate, '_embedding_tokenizer', return_value=counter):
            helper = PassageReviewTests()
            engine, _ = helper.make_engine(directory)
            helper.start(engine)
            helper.survey_then_open(engine, 'B_A')
            before = deepcopy(engine.state().delivered)
            if mode in ('drop_all', 'drop_one'):
                def fit(payload, schema, max_payload_tokens):
                    payload = deepcopy(payload)
                    payload['excerpts'] = [] if mode == 'drop_all' else payload['excerpts'][:-1]
                    return payload, 10, {'input_tokens': 10}
                engine.input_policy = SimpleNamespace(prepare=fit, fingerprint='r32b4-injected-loss', transport=None,
                                                     catalog_profile=None, instruction_profile=None, _registry_bytes=b'')
            native_transport = None
            if mode in ('original_input_policy_frozen', 'original_structured', 'direct_transport', 'direct_fallback', 'frozen_structured_mismatch'):
                from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
                from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
                native_transport = object.__new__(ModalQwenTransport)
                native_transport._instructions = 'Offline fixture controller.'
                native_transport._output_tokens = 4096
                native_transport.tokenizer_fingerprint = 'fixture-token-count'
                native_transport.prompt_fingerprint = 'fixture-instructions'
                native_transport._count_prompt = lambda prompt: 10
                native_transport.receipts = []
                native_transport._context_tokens = 32768
                native_transport._wait_seconds = 1
                if mode in ('original_input_policy_frozen', 'frozen_structured_mismatch'):
                    engine.input_policy = InputPolicy(native_transport, catalog_profile='full', instruction_profile='full')
            prepared = engine.prepare()
            manifest = prepared['manifest']
            from pipeline_v2.experiments.context_manager_v2 import passage_review
            coverage_before = {case: passage_review.delivered(engine, case, digest)
                for case,digest in {(r['case_id'],r['source_hash']) for r in manifest['excerpts']}}
            context_before = module.sha256(encode(engine.context())).hexdigest()
            payload = deepcopy(prepared['payload'])
            admission = deepcopy(engine.state().in_flight)
            payload_bytes = admission['payload'].encode('utf-8')
            if mode == 'wrong_source':
                payload['excerpts'][0]['case_id'] = 'B_B'
            if mode == 'wrong_alias':
                payload['excerpts'][0]['ref'] = 'unissued-ref'
            if mode == 'span_truncation':
                payload['excerpts'][0]['span_bytes'][1] -= 1
            if mode in ('wrong_source','wrong_alias','span_truncation'):
                payload_bytes = encode(payload)
            if mode == 'payload_mutation':
                payload['fixture_post_admission_mutation'] = True
            if mode == 'schema_mutation':
                manifest['schema']['fixture_post_admission_mutation'] = True
            guard = Guard(Path(directory)/'delivery-intent')
            guard.install_native_fence(engine)
            if native_transport is not None:
                guard.install_transport_fence(native_transport)
            action = choose(prepared, 'return_to_candidates', reason='Offline boundary fixture.')
            calls = []
            def transport(body, binding):
                if native_transport is None:
                    calls.append(dict(payload_sha256=module.sha256(body).hexdigest(), binding=binding))
                else:
                    from pipeline_v2.agent_harness import modal_qwen
                    def spawn(prompt, schema, max_tokens):
                        expected_prompt = (manifest.get('cm_prompt_spec') or {}).get('instructions', native_transport._instructions) + modal_qwen.PAYLOAD_HEADER + body.decode('utf-8')
                        if prompt != expected_prompt or encode(schema) != encode(manifest['schema']):
                            raise module.GuardBlocked('UNKNOWN: final rendered request changed')
                        calls.append(dict(payload_sha256=module.sha256(body).hexdigest(), binding=binding,
                                          rendered_prompt_sha256=module.sha256(prompt.encode()).hexdigest()))
                        result = dict(text=json.dumps(action), input_tokens=10, output_tokens=2, latency_seconds=.001,
                            model=modal_qwen.MODEL, revision=modal_qwen.MODEL_REVISION,
                            vllm_version=modal_qwen.VLLM_VERSION, gpu='L40S', finish_reason='stop')
                        return SimpleNamespace(object_id='offline-call', get=lambda **kwargs: result)
                    native_transport._remote = SimpleNamespace(generate=SimpleNamespace(spawn=spawn))
                    if mode == 'original_input_policy_frozen':
                        actual_reply = native_transport.send_frozen(body, prepared['request_id'], manifest['schema'], spec=manifest['cm_prompt_spec'])
                    else:
                        actual_reply = native_transport.send_structured(body, prepared['request_id'], manifest['schema'])
                    native_receipt = native_transport.receipts[-1]
                    return dict(status='success', binding=binding, action=json.loads(actual_reply.action),
                        input_tokens=actual_reply.input_tokens, output_tokens=actual_reply.output_tokens,
                        provider_latency_ms=actual_reply.latency_ms, native_receipt=deepcopy(native_receipt))
                if mode == 'provider_error':
                    raise RuntimeError('fixture provider error')
                if mode in ('timeout', 'crash_resume'):
                    raise TimeoutError('fixture outcome unknown')
                if mode == 'stale_receipt':
                    binding = dict(binding, request_id='stale')
                return dict(status='success', binding=binding, action=action, input_tokens=10, output_tokens=2, provider_latency_ms=1)
            def check(binding):
                live = engine.state().in_flight
                if encode(live) != encode(admission) or encode(engine._manifest(live)) != encode(manifest):
                    raise module.GuardBlocked('UNKNOWN: native request changed')
                if mode == 'payload_mutation' and encode(payload) != payload_bytes:
                    raise module.GuardBlocked('UNKNOWN: payload changed after admission')
            error = None
            retry_error = None
            receipt = None
            try:
                if mode == 'direct_reply':
                    engine.reply(prepared['request_id'], action, telemetry=ModelReply(action,10,2,1))
                elif mode in ('direct_transport','direct_fallback'):
                    if mode == 'direct_transport':
                        native_transport.send_structured(payload_bytes, prepared['request_id'], manifest['schema'])
                    else:
                        native_transport._send(payload_bytes, prepared['request_id'], manifest['schema'], {})
                elif mode == 'recovery_reply':
                    with engine.harness.ledger.writer() as db:
                        engine.harness._write(db, engine._state(db), 'request_reconciled',
                            request_id=prepared['request_id'], received_response=True, status='success', action=action)
                else:
                    def guarded_send():
                        return guard.send(payload_bytes=payload_bytes, request_id=prepared['request_id'],
                        schema=manifest['schema'], spec=manifest.get('cm_prompt_spec'),
                        admission=dict(admission, payload_sha256=manifest['payload_sha256']),
                        source_revision=manifest['source_revision'], canonical=manifest['excerpts'],
                        aliases=manifest['wire_aliases'], sources=engine.store.raw_reader,
                        transport=transport, recheck=check)
                    receipt = guarded_send()
                    if mode == 'success_restore':
                        restored_guard = Guard(guard.journal)
                        restored_guard.restore_success(receipt['binding'])
                        # Replace the wrapper on this owned instance with a fresh restored proof.
                        guard._proof = restored_guard._proof
                    guard.authorize_native(receipt, engine, prepared['request_id'])
                    if mode == 'receipt_action_mutation':
                        action = dict(action, args={})
                    telemetry = ModelReply(action,10,3 if mode=='receipt_usage_mutation' else 2,1)
                    engine.reply(prepared['request_id'], action, telemetry=telemetry,
                                 transport_metadata={'request_id':prepared['request_id'],'submission_attempted':True})
                    engine.execute_pending()
            except Exception as exc:
                error = type(exc).__name__ + ': ' + str(exc)
            if mode == 'crash_resume':
                try:
                    Guard(guard.journal).send(payload_bytes=payload_bytes, request_id=prepared['request_id'],
                        schema=manifest['schema'], spec=manifest.get('cm_prompt_spec'),
                        admission=dict(admission,payload_sha256=manifest['payload_sha256']),
                        source_revision=manifest['source_revision'],canonical=manifest['excerpts'],
                        aliases=manifest['wire_aliases'],sources=engine.store.raw_reader,transport=transport)
                except Exception as exc:
                    retry_error = type(exc).__name__ + ': ' + str(exc)
            after = engine.state()
            # Native state()/context() reload their immutable ledger view, exercising restore.
            restored_engine, _ = helper.make_engine(directory)
            restored = restored_engine.state()
            from pipeline_v2.experiments.context_manager_v2 import passage_review
            cite_coverage = {case: passage_review.delivered(restored_engine, case, digest)
                for case, digest in {(r['case_id'],r['source_hash']) for r in manifest['excerpts']}}
            context_after = module.sha256(encode(engine.context())).hexdigest()
            context_restored = module.sha256(encode(restored_engine.context())).hexdigest()
            added = sorted(after.delivered-before)
            ok = (len(added)==4 and len(calls)==1 and error is None) if mode in ('original_fitter','original_input_policy_frozen','original_structured','success_restore') else (not added and error is not None and len(calls)==(1 if mode in ('stale_receipt','provider_error','timeout','crash_resume','receipt_action_mutation','receipt_usage_mutation') else 0))
            positive = mode in ('original_fitter','original_input_policy_frozen','original_structured','success_restore')
            coverage_ok = all(any(left <= r['span_bytes'][0] and right >= r['span_bytes'][1]
                for left,right in cite_coverage[r['case_id']]) for r in manifest['excerpts']) if positive else cite_coverage == coverage_before
            progress_ok = context_after == context_restored and ((context_before != context_after) if positive else (context_before == context_after))
            ok = ok and coverage_ok and progress_ok and restored.delivered == after.delivered
            results.append(dict(mode=mode, canonical_count=len(manifest['excerpts']),
                literal_record_count=len(payload.get('excerpts', [])), new_delivered_refs=added,
                restored_delivered_refs=sorted(restored.delivered-before),
                cite_visible_delivered_refs=sorted(restored.delivered), cite_coverage_before=coverage_before, cite_coverage_after_restore=cite_coverage, context_before_sha256=context_before, context_after_sha256=context_after, context_restored_sha256=context_restored, coverage_verified=coverage_ok, progress_verified=progress_ok,
                receipt_status=(after.last_receipt or {}).get('status'),
                mock_network_calls=len(calls), fixture_usage=(dict(input_tokens=10,output_tokens=2,latency_ms=1) if receipt else None), provider_usage_status=('KNOWN_FIXTURE' if receipt else 'UNKNOWN_AFTER_SUBMISSION' if calls else 'NOT_SUBMITTED'), error=error, retry_error=retry_error, status='PASS' if ok else 'FAIL'))
    import unittest
    import io
    native_regressions = []
    from pipeline_v2.experiments.context_manager_v2.tests.test_source_gate import SourceGateTests
    for name in ('test_search_cannot_change_anchor_or_use_an_unissued_permit',
                 'test_positive_requires_identity_and_wrong_side_refs_rejected',
                 'test_passage_aliases_bind_wire_schema_and_restore_canonical_evidence'):
        stream = io.StringIO()
        try:
            with patch.object(source_gate, '_embedding_tokenizer', return_value=counter):
                case_class = SourceGateTests if name == 'test_search_cannot_change_anchor_or_use_an_unissued_permit' else PassageReviewTests
                result = unittest.TextTestRunner(stream=stream).run(case_class(name))
            native_regressions.append(dict(name=name, status='PASS' if result.wasSuccessful() and result.testsRun == 1 and not result.skipped else 'FAIL',
                                           tests_run=result.testsRun, skipped=len(result.skipped), failures=len(result.failures), errors=len(result.errors), diagnostic=stream.getvalue() if not result.wasSuccessful() or result.skipped else None))
        except Exception as exc:
            native_regressions.append(dict(name=name,status='UNSUPPORTED',error=type(exc).__name__+': '+str(exc)))
    print(json.dumps(dict(native_guard_regressions=native_regressions,status='PROTOTYPE_GUARD_VERIFIED' if all(r['status']=='PASS' for r in results + native_regressions) else 'BLOCKED_PROBE',
        probes=results, limitation='Synthetic native Engine original fitter with input_policy=None and original InputPolicy full profile; tokenizer/counter and remote.generate.spawn leaves mocked. Asset-backed tokenizer and campaign prefix certification UNVERIFIED. Normal fitting shown on one positive fixture/profile, not workload prevalence. No operational certification.')))


if __name__ == '__main__':
    main()
