"""Sealed same-call recovery after the attested CM4 CPU preemption.

No source artifact is modified and no provider is called. The only semantic
change is an append-only reconciliation receipt in a separately owned child.
"""
from copy import deepcopy
from hashlib import sha256
import json
import shutil
from pathlib import Path
from types import SimpleNamespace

from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import fingerprint, encode
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained, digest, read_json, write_once
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.experiments.cm4_modal_runtime.compute.cache import HiddenCache
from pipeline_v2.experiments.cm4_modal_runtime.compute.integration import reconcile
from pipeline_v2.experiments.cm4_modal_runtime.compute.journal import RPCJournal
from pipeline_v2.experiments.context_manager_v2 import citation_contract, query_review, passage_review
from pipeline_v2.experiments.context_manager_v2.model_view import restore_action

VERSION = 'cm4-cloud-recovery-v1'
SOURCE_VERSION = 'cm4-preemption-recovery-source-v1'
known = SimpleNamespace(
    RUN_ID='cpu-full-20261130-02',
    CPU_CALL='fc-01M8M648MMYK2SQ1VFP47NGWF1',
    GPU_CALL='fc-01M8MB3VT4B96TA1X6JNY0T9SQ',
    REQUEST_ID='ca87bd951d5ca6d700ac778c0ce2d67f9a3f70085615f1890ff21fa475b3c4e1',
    GENERATION_SHA='ce6b295feebe7e02994ac22ae7a132a12d76943f0c9c439675ff59331c7517c0',
    MANIFEST_SHA='da6553107619334162a0581726832f0da63c2da24cd272ec004e70dd0e9f41bc')


def _require(condition, message):
    if not condition:
        raise ValueError('Recovery source proof failed: '+message)


class _SourceValidator:
    def __init__(self, root, source_work, *, raw_path=None):
        self.root = Path(root).resolve()
        self.work = Path(source_work).resolve()
        self.export = self.work.parents[1]
        self.evidence = self.export
        self.raw_path = Path(raw_path).resolve() if raw_path else self.export/'gpu/provider-result.json'
        self.capture_path = self.raw_path.parent/'result.json'


    def sealed_json(self, path):
        value = read_json(path)
        if path.with_name(path.name + '.sha256.json').exists():
            _require(read_json(path.with_name(path.name + '.sha256.json')) == {'sha256': digest(path)}, "read_json(path.with_name(path.name + '.sha256.json')) == {'sha256': digest(path)}")
        elif path.with_name(path.name + '.sha256').exists():
            _require(path.with_name(path.name + '.sha256').read_text().strip() == digest(path), "path.with_name(path.name + '.sha256').read_text().strip() == digest(path)")
        return value

    def validate_generation(self):
        meta = read_json(self.export / 'generation.json')
        _require(digest(self.export / 'generation.json') == (self.export / 'generation.sha256').read_text().strip() == known.GENERATION_SHA, "digest(self.export / 'generation.json') == (self.export / 'generation.sha256').read_text().strip() == known.GENERATION_SHA")
        _require(meta['binding'] == {'bundle_sha256': known.MANIFEST_SHA, 'run_id': known.RUN_ID}, "meta['binding'] == {'bundle_sha256': known.MANIFEST_SHA, 'run_id': known.RUN_ID}")
        _require(meta['ordinal'] == 377 and len(meta['files']) == 1492, "meta['ordinal'] == 377 and len(meta['files']) == 1492")
        root, total = (self.export / 'restored', 0)
        for name, expected in meta['files'].items():
            path = contained(root, name)
            _require(path.is_file() and path.stat().st_size == expected['bytes'] and (digest(path) == expected['sha256']), "path.is_file() and path.stat().st_size == expected['bytes'] and (digest(path) == expected['sha256'])")
            total += expected['bytes']
        actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
        _require(actual == set(meta['files']), "actual == set(meta['files'])")
        seals = []
        for path in root.rglob('*'):
            if not path.is_file():
                continue
            if path.name.endswith('.sha256.json'):
                target = path.with_name(path.name[:-12])
                _require(read_json(path) == {'sha256': digest(target)}, "read_json(path) == {'sha256': digest(target)}")
                seals.append(path.relative_to(root).as_posix())
            elif path.name.endswith('.sha256'):
                target = path.with_name(path.name[:-7])
                _require(path.read_text().strip() == digest(target), 'path.read_text().strip() == digest(target)')
                seals.append(path.relative_to(root).as_posix())
        return {'generation': 377, 'sha256': known.GENERATION_SHA, 'files': len(meta['files']), 'bytes': total, 'conventional_seals_verified': len(seals), 'missing': [], 'mismatches': [], 'extra': []}

    def raw_reader(self, case):
        _require(isinstance(case, str) and Path(case).name == case, 'isinstance(case, str) and Path(case).name == case')
        return (self.root / 'data/task1_train_files_2026/cases' / case).read_bytes()

    def verify_record(self, row):
        raw = self.raw_reader(row['case_id'])
        left, right = row['span_bytes']
        _require(sha256(raw).hexdigest() == row['source_hash'] and 0 <= left < right <= len(raw), "sha256(raw).hexdigest() == row['source_hash'] and 0 <= left < right <= len(raw)")
        piece = raw[left:right]
        _require(piece.decode('utf-8') == row['text'] and sha256(piece).hexdigest() == row['text_sha256'], "piece.decode('utf-8') == row['text'] and sha256(piece).hexdigest() == row['text_sha256']")
        return row

    def last_raw_binding(self, events, state, spec):
        admission = next((e for e in reversed(events) if e['kind'] == 'request_admitted'))
        unknown = next((e for e in reversed(events) if e['kind'] == 'request_result'))
        _require(admission['request_id'] == unknown['request_id'] == known.REQUEST_ID, "admission['request_id'] == unknown['request_id'] == known.REQUEST_ID")
        _require(admission['seq'] == 1188 and unknown['seq'] == 1189, "admission['seq'] == 1188 and unknown['seq'] == 1189")
        _require(unknown['status'] == 'unknown' and unknown['action'] is None and (not unknown['received_response']), "unknown['status'] == 'unknown' and unknown['action'] is None and (not unknown['received_response'])")
        _require(unknown['transport_metadata']['call_id'] == known.GPU_CALL, "unknown['transport_metadata']['call_id'] == known.GPU_CALL")
        manifest_path = contained(self.work / 'native/session', admission['cm_manifest_path'])
        manifest = read_json(manifest_path)
        _require(fingerprint(manifest) == admission['cm_manifest_sha256'], "fingerprint(manifest) == admission['cm_manifest_sha256']")
        _require(manifest['payload_sha256'] == sha256(admission['payload'].encode()).hexdigest(), "manifest['payload_sha256'] == sha256(admission['payload'].encode()).hexdigest()")
        _require(manifest['schema_sha256'] == fingerprint(manifest['schema']), "manifest['schema_sha256'] == fingerprint(manifest['schema'])")
        _require(manifest['excerpts_sha256'] == fingerprint(admission['excerpts']), "manifest['excerpts_sha256'] == fingerprint(admission['excerpts'])")
        _require(manifest['excerpts'] == admission['excerpts'], "manifest['excerpts'] == admission['excerpts']")
        packet = admission['cm_prompt_spec']
        _require(packet == manifest['cm_prompt_spec'], "packet == manifest['cm_prompt_spec']")
        folder = self.work / 'native/raw_requests' / known.REQUEST_ID
        attempt, submission = (self.sealed_json(folder / 'attempt.json'), self.sealed_json(folder / 'submission.json'))
        _require(attempt['payload_sha256'] == manifest['payload_sha256'] and attempt['schema_sha256'] == manifest['schema_sha256'], "attempt['payload_sha256'] == manifest['payload_sha256'] and attempt['schema_sha256'] == manifest['schema_sha256']")
        _require(attempt['request_id'] == submission['request_id'] == known.REQUEST_ID, "attempt['request_id'] == submission['request_id'] == known.REQUEST_ID")
        _require(submission['call_id'] == known.GPU_CALL, "submission['call_id'] == known.GPU_CALL")
        _require(attempt['expected_structured_outputs_policy'] == spec['expected_structured_outputs_policy'], "attempt['expected_structured_outputs_policy'] == spec['expected_structured_outputs_policy']")
        effect = next((path.parent for path in (self.work / 'effects').glob('*/submission.json') if read_json(path)['call_id'] == known.GPU_CALL))
        effect_attempt = read_json(effect / 'attempt.json')
        _require(effect_attempt['component'] == 'controller' and effect_attempt['method'] == 'spawn', "effect_attempt['component'] == 'controller' and effect_attempt['method'] == 'spawn'")
        _require(fingerprint(effect_attempt['payload']) == effect_attempt['payload_sha256'], "fingerprint(effect_attempt['payload']) == effect_attempt['payload_sha256']")
        transport = ModalQwenTransport(self.root / spec['settings']['tokenizer_dir'], instructions=packet['instructions'], remote_factory=lambda: (_ for _ in ()).throw(AssertionError('No provider')), wait_seconds=None)
        rendered, count = transport.verify_frozen_request(admission['payload'].encode(), manifest['schema'], packet)
        _require(count == admission['admitted_input_tokens'] == 6401, "count == admission['admitted_input_tokens'] == 6401")
        _require(sha256(rendered.encode()).hexdigest() == unknown['transport_metadata']['rendered_prompt_sha256'], "sha256(rendered.encode()).hexdigest() == unknown['transport_metadata']['rendered_prompt_sha256']")
        _require(effect_attempt['payload'] == {'args': [rendered, manifest['schema'], admission['output_token_cap']], 'kwargs': {}}, "effect_attempt['payload'] == {'args': [rendered, manifest['schema'], admission['output_token_cap']], 'kwargs': {}}")
        _require(not (effect / 'returned.json').exists() and (not (effect / 'raw.json').exists()), "not (effect / 'returned.json').exists() and (not (effect / 'raw.json').exists())")
        raw_path = self.raw_path
        capture = read_json(self.capture_path)
        raw = read_json(raw_path)
        _require(digest(raw_path) == capture['raw_sha256'] == 'a8245ee2f5c27ca2dec2c5eecb6e1f06c48bf7c01d15e402fba224caa76a78e8', "digest(raw_path) == capture['raw_sha256'] == 'a8245ee2f5c27ca2dec2c5eecb6e1f06c48bf7c01d15e402fba224caa76a78e8'")
        _require(capture['receipt']['call_id'] == known.GPU_CALL, "capture['receipt']['call_id'] == known.GPU_CALL")
        _require(raw['structured_outputs_policy'] == spec['expected_structured_outputs_policy'], "raw['structured_outputs_policy'] == spec['expected_structured_outputs_policy']")
        telemetry = {}
        reply = transport._model_reply(raw, admission['admitted_input_tokens'], admission['output_token_cap'], telemetry)
        action = json.loads(reply.action)
        Draft202012Validator(manifest['schema']).validate(action)
        canonical = restore_action(action, manifest['wire_aliases'])
        args = canonical['args']
        _require(canonical['action'] == 'conclude_candidate' and args['citation_relation'] == 'unresolved', "canonical['action'] == 'conclude_candidate' and args['citation_relation'] == 'unresolved'")
        for field in ('a_refs', 'identity_refs', 'b_refs'):
            _require(len(args[field]) == len(set(args[field])), 'len(args[field]) == len(set(args[field]))')
            _require(set(args[field]) <= set(admission['current_payload_source_refs']), "set(args[field]) <= set(admission['current_payload_source_refs'])")
        refs = sorted(set(args['a_refs'] + args['identity_refs'] + args['b_refs']))
        rows = {row['ref']: row for row in admission['excerpts']}
        verified = {ref: self.verify_record(rows[ref]) for ref in refs}
        projected = RunState(events[:1188])
        hypothetical = {**deepcopy(unknown), 'status': 'success', 'received_response': True, 'action': canonical, 'input_tokens': raw['input_tokens'], 'output_tokens': raw['output_tokens'], 'provider_latency_ms': raw['latency_seconds'] * 1000, 'error': None}
        projected.apply(hypothetical)
        context = deepcopy(manifest['context'])
        durable_context = next((e['cm_context'] for e in reversed(events[:1188]) if 'cm_context' in e))
        context_difference_fields = sorted((key for key in set(context) | set(durable_context) if context.get(key) != durable_context.get(key)))
        _require(context_difference_fields == ['pair_progress'], "context_difference_fields == ['pair_progress']")
        pair_key = fingerprint([context['need_id'], context['candidate_id']])
        default_progress = {'active_roots': {}, 'completed_roots': [], 'next_offsets': {}, 'window_offsets': {}}
        _require(pair_key not in durable_context['pair_progress'], "pair_key not in durable_context['pair_progress']")
        _require(context['pair_progress'][pair_key] == default_progress, "context['pair_progress'][pair_key] == default_progress")
        normalized = deepcopy(context)
        normalized['pair_progress'].pop(pair_key)
        _require(normalized == durable_context, 'normalized == durable_context')
        query = query_review.active([*events[:1188], hypothetical], context)
        case = context['passage_session']['candidate_id']
        _require(case == context['candidate_id'] == '023642.txt', "case == context['candidate_id'] == '023642.txt'")
        _require(case in query['candidate_ids'] and (not passage_review.case_done(context, query, case)), "case in query['candidate_ids'] and (not passage_review.case_done(context, query, case))")
        _require(context['passage_session'].get('identity_packet') is None, "context['passage_session'].get('identity_packet') is None")
        engine = SimpleNamespace(identity_check_enabled=True, decision_contract=citation_contract.VERSION, survey_first=True, harness=SimpleNamespace(identity=SimpleNamespace(query_id=spec['query_id'], query_source_hash=manifest['context']['passage_session']['review_evidence']['binding']['query_source_hash'])), raw_reader=self.raw_reader, _events=lambda: [*events[:1188], hypothetical], store=SimpleNamespace(verify=self.verify_record))
        from pipeline_v2.experiments.context_manager_v2 import evidence_packet
        value = evidence_packet.draft(engine, context['passage_session'], query, case)
        evidence_packet.refresh(value, lambda c, h: passage_review.delivered(engine, c, h))
        evidence_packet.require_ready(value, ready=args.get('ready', True), missing_reason=args.get('missing_reason', ''))
        permitted = passage_review._review_role_refs(projected.current_records.values(), query, spec['query_id'], case, passage_review._self_identity_spans(self.raw_reader(case)), value, True)
        roles = {'a_refs': args['a_refs'], 'b_identity_refs': args['identity_refs'], 'b_rule_refs': args['b_refs']}
        _require(all((set(refs) <= set(permitted[role]) for role, refs in roles.items())), 'all((set(refs) <= set(permitted[role]) for role, refs in roles.items()))')
        _require(case in query['raw_exposed'], "case in query['raw_exposed']")
        direct_packet = {'query_id': query['query_id'], 'case_id': case, 'contract_version': citation_contract.VERSION, 'binding': value['binding'], **roles, 'source_hypothesis': citation_contract.hypothesis(query, engine.harness.identity.query_source_hash, [projected.current_records[ref] for ref in args['a_refs']], 'unbound'), 'direct_received_evidence': True, 'missing_reason': ''}
        direct_packet['packet_id'] = fingerprint(direct_packet)
        validated = citation_contract.validate(args, direct_packet, query, case, projected.current_records, projected.delivered, spec['query_id'])
        _require(not any((e['kind'] == 'action_started' and e.get('request_id') == known.REQUEST_ID for e in events)), "not any((e['kind'] == 'action_started' and e.get('request_id') == known.REQUEST_ID for e in events))")
        return {'status': 'PASS_BOUND_RAW_AND_OFFLINE_ACTION_VALIDATION_NOT_DISPATCHED', 'request_id': known.REQUEST_ID, 'call_id': known.GPU_CALL, 'manifest_sha256': digest(manifest_path), 'manifest_fingerprint': fingerprint(manifest), 'payload_sha256': manifest['payload_sha256'], 'schema_sha256': manifest['schema_sha256'], 'rendered_prompt_sha256': sha256(rendered.encode()).hexdigest(), 'input_tokens': raw['input_tokens'], 'output_tokens': raw['output_tokens'], 'provider_generate_wall_seconds': raw['latency_seconds'], 'wire_action': action, 'canonical_action': canonical, 'candidate_id': case, 'need_id': query['need_id'], 'query_id': query['query_id'], 'hypothetical_validated_decision': validated, 'reason_characters': len(args['reason']), 'reason_text_changed': False, 'token_truncation_proven': False, 'refs': {ref: {key: row[key] for key in ('case_id', 'source_hash', 'span_bytes', 'text_sha256')} for ref, row in verified.items()}, 'action_executed_in_ledger': False, 'unknown_receipt_and_terminal_failure_preserved': True, 'manifest_vs_durable_context_differences': context_difference_fields, 'manifest_context_sha256': fingerprint(context), 'durable_context_sha256': fingerprint(durable_context), 'only_context_projection_addition': {'pair_progress_key': pair_key, 'default': default_progress}, 'source_final_is_not_cleared': True, 'hypothetical_received_projection_only': True, 'raw_sha256': digest(raw_path), 'effect_attempt_sha256': digest(effect / 'attempt.json')}

    def helpers_and_cache(self, events, spec):
        limits = storage.read(self.work / 'helper-allowance.json')
        journal = RPCJournal(self.work / 'helper-rpc', limits)
        admissions = journal.admissions()
        _require(len(admissions) == 32, 'len(admissions) == 32')
        seen = set()
        from pipeline_v2.experiments.cm4_modal_runtime.compute.providers import ModalEmbedding, ModalRanking
        from pipeline_v2.passages import PinnedTokenizer
        tokenizer = PinnedTokenizer(self.root, 'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json')
        for admission in admissions:
            key = admission['request_id']
            _require(key not in seen, 'key not in seen')
            seen.add(key)
            folder = journal.folder(key)
            _require(fingerprint(admission['payload']) == admission['payload_sha256'], "fingerprint(admission['payload']) == admission['payload_sha256']")
            submission, raw, receipt = [storage.read(folder / (name + '.json')) for name in ('submission', 'raw', 'receipt')]
            _require(submission['request_id'] == receipt['request_id'] == key, "submission['request_id'] == receipt['request_id'] == key")
            _require(submission['call_id'] == receipt['call_id'], "submission['call_id'] == receipt['call_id']")
            _require(receipt['status'] == 'success' and receipt['raw_sha256'] == digest(folder / 'raw.json'), "receipt['status'] == 'success' and receipt['raw_sha256'] == digest(folder / 'raw.json')")
            payload = admission['payload']
            if admission['component'] == 'embedding':
                binding = payload['binding']
                provider = ModalEmbedding(binding['profile'], tokenizer, binding['implementation'], binding['function_id'])
            else:
                provider = ModalRanking(spec['options']['reranker_function_id'])
            provider.validate(raw, payload)
        usage = journal.usage()
        _require(usage['embedding']['physical_requests'] == usage['reranker']['physical_requests'] == 16, "usage['embedding']['physical_requests'] == usage['reranker']['physical_requests'] == 16")
        _require(usage['embedding']['known_input_tokens'] == 1497, "usage['embedding']['known_input_tokens'] == 1497")
        _require(usage['reranker']['known_input_tokens'] == 321803, "usage['reranker']['known_input_tokens'] == 321803")
        _require(all((row['unknown_calls'] == row['invalid_calls'] == 0 for row in usage.values())), "all((row['unknown_calls'] == row['invalid_calls'] == 0 for row in usage.values()))")
        waves = []
        for path in (self.work / 'waves').glob('*/plan.json'):
            plan = storage.read(path)
            cache = HiddenCache(path.parent, plan)
            _require(len(plan['items']) == 16, "len(plan['items']) == 16")
            for item in plan['items']:
                result = storage.read(cache.path(item['item_id']))
                _require(result['item_id'] == item['item_id'] and result['plan_sha256'] == fingerprint(plan), "result['item_id'] == item['item_id'] and result['plan_sha256'] == fingerprint(plan)")
                _require(result['binding'] == item['binding'], "result['binding'] == item['binding']")
                _require(not result.get('excerpts') and (not result.get('source_requests')), "not result.get('excerpts') and (not result.get('source_requests'))")
                for passage in result['observation']['dual_retrieval']['scored_passages']:
                    raw = self.raw_reader(passage['case_id'])
                    left, right = passage['span_bytes']
                    _require(sha256(raw).hexdigest() == passage['source_hash'] and 0 <= left < right <= len(raw), "sha256(raw).hexdigest() == passage['source_hash'] and 0 <= left < right <= len(raw)")
            wave_usage = storage.read(path.parent / 'runs/0001.json')
            _require(wave_usage['usage'] == usage and wave_usage['status'] == 'success', "wave_usage['usage'] == usage and wave_usage['status'] == 'success'")
            waves.append({'plan_sha256': fingerprint(plan), 'items': len(plan['items']), 'materialized_result_hashes': {item['item_id']: digest(cache.path(item['item_id'])) for item in plan['items']}, 'reconciliation': reconcile(cache, events), 'timing': wave_usage['timing'], 'elapsed_seconds': wave_usage['elapsed_seconds']})
        _require(len(waves) == 1 and waves[0]['reconciliation']['consumed_from_matching_native_receipts'] == 3, "len(waves) == 1 and waves[0]['reconciliation']['consumed_from_matching_native_receipts'] == 3")
        legacy_plan = storage.read(self.root / 'cache/gw3/plan.json')
        legacy = reconcile(HiddenCache(self.root / 'cache/gw3', legacy_plan), events)
        _require(legacy['materialized'] == 4 and legacy['consumed_from_matching_native_receipts'] == 1, "legacy['materialized'] == 4 and legacy['consumed_from_matching_native_receipts'] == 1")
        return {'journal_admissions': 32, 'components': usage, 'limits': limits, 'remaining': {'embedding_requests': limits['embedding']['max_requests'] - usage['embedding']['physical_requests'], 'embedding_input_tokens': limits['embedding']['max_input_tokens'] - usage['embedding']['reserved_input_tokens'], 'reranker_requests': limits['reranker']['max_requests'] - usage['reranker']['physical_requests'], 'reranker_reserved_tokens': limits['reranker']['max_reserved_tokens'] - usage['reranker']['reserved_pair_tokens']}, 'waves': waves, 'legacy_gw3_reconciliation': legacy, 'correction_to_ag_narrative': 'Genuine377 receipt matching: newwave3 consumed/13 pending; legacygw3 1 consumed/3 pending, not legacy4/new0.'}



def source_contract(checkpoint_dir, gpu_dir, source_manifest_path):
    checkpoint_dir, gpu_dir = Path(checkpoint_dir), Path(gpu_dir)
    _require(digest(checkpoint_dir/'generation.json') == known.GENERATION_SHA, 'generation pin')
    _require(digest(source_manifest_path) == known.MANIFEST_SHA, 'source manifest pin')
    raw = gpu_dir/'provider-result.json'
    capture = read_json(gpu_dir/'result.json')
    _require(digest(raw) == capture['raw_sha256'] == 'a8245ee2f5c27ca2dec2c5eecb6e1f06c48bf7c01d15e402fba224caa76a78e8', 'raw pin')
    return {'version': SOURCE_VERSION, 'source_run_id': known.RUN_ID,
        'source_cpu_call_id': known.CPU_CALL, 'source_bundle_id': known.MANIFEST_SHA[:24],
        'source_manifest_sha256': known.MANIFEST_SHA, 'source_generation': 377,
        'source_checkpoint_sha256': known.GENERATION_SHA, 'source_event_count': 1190,
        'request_id': known.REQUEST_ID, 'call_id': known.GPU_CALL,
        'raw_sha256': digest(raw), 'capture_sha256': digest(gpu_dir/'result.json')}


def inspect_source(root, source_work, source_manifest, contract, *, raw_path=None):
    validator = _SourceValidator(root, source_work, raw_path=raw_path)
    old_manifest_path = Path(source_manifest) if not isinstance(source_manifest, dict) else validator.export/'source-manifest.json'
    _require(digest(old_manifest_path) == known.MANIFEST_SHA, 'original Input manifest hash')
    expected = source_contract(validator.export, validator.raw_path.parent, old_manifest_path)
    _require(contract == expected, 'exact recovery contract')
    generation = validator.validate_generation()
    spec = read_json(validator.work/'cloud-spec.json')
    historical = read_json(old_manifest_path)
    _require(spec['code'] == historical['code'] and spec['manifest_sha256'] == known.MANIFEST_SHA, 'source code lineage')
    events = Ledger(validator.work/'native/session').read()
    _require(len(events) == 1190 and events[-1]['seq'] == 1190, 'source events')
    state = RunState(events)
    _require(state.final and state.final['stop_reason'] == 'failure' and state.final['stop_detail'] == 'transport_unknown', 'source terminal')
    _require(not state.pending_action and not state.active_action and not state.in_flight, 'source boundary')
    binding = validator.last_raw_binding(events, state, spec)
    helpers = validator.helpers_and_cache(events, spec)
    # Historical wave pins must derive exactly from the attested original Input manifest.
    legacy_bindings = storage.read(Path(root)/'cache/gw3/plan.json')['bindings']
    historical_code = {n:h for n,h in historical['code'].items()
        if n.startswith(('pipeline_v2/experiments/cm4_modal_runtime/', 'pipeline_v2/deployments/modal_cm4_runtime/'))
        or n == 'pipeline_v2/full_search/local_fast.py'}
    historical_bindings = {**deepcopy(legacy_bindings), 'cloud_runtime': historical_code}
    for plan in (validator.work/'waves').glob('*/plan.json'):
        _require(storage.read(plan)['bindings'] == historical_bindings, 'historical wave bindings')
    prior = state.last_receipt
    recovery = {'version': 'cm4-request-reconciliation-v1',
        'source_checkpoint_sha256': known.GENERATION_SHA, 'source_prefix_sha256': fingerprint(events),
        'call_id': known.GPU_CALL, 'raw_sha256': contract['raw_sha256'],
        'manifest_sha256': binding['manifest_sha256'], 'rendered_prompt_sha256': binding['rendered_prompt_sha256'],
        'supersedes_receipt_seq': 1189, 'reopens_stop_seq': 1190}
    recovery['recovery_id'] = fingerprint([known.GENERATION_SHA, known.REQUEST_ID, known.GPU_CALL, contract['raw_sha256']])
    raw = read_json(validator.raw_path)
    receipt = {k:deepcopy(v) for k,v in prior.items() if k not in ('kind','seq','at_utc')}
    receipt.update(request_id=known.REQUEST_ID, status='success', received_response=True,
        error=None, action=binding['canonical_action'], input_tokens=raw['input_tokens'], output_tokens=raw['output_tokens'],
        provider_latency_ms=raw['latency_seconds']*1000, telemetry_error=None, schema_validation='passed', recovery=recovery)
    receipt['transport_metadata'] = {**receipt.get('transport_metadata', {}),
        'finish_reason': 'stop', 'recovered_same_call': True, 'raw_sha256': contract['raw_sha256']}
    admission = state.requests[known.REQUEST_ID]
    # last_raw_binding verifies this differs from durable context ONLY by the
    # deterministic empty progress entry. Preserve the exact admitted view for
    # the normal execute_pending context-equality gate.
    receipt['cm_context'] = read_json(contained(validator.work/'native/session', admission['cm_manifest_path']))['context']
    # Preserve the interrupted observed transport time; retrieval time is recorded separately.
    projected = RunState(events)
    projected.apply({'kind': 'request_reconciled', 'seq': 1191, **receipt})
    _require(projected.usage()['requests'] == 300 and projected.usage()['actions'] == 294, 'reconciled request/action count')
    _require(projected.usage()['charged_output_tokens'] == 33748, 'reconciled charge')
    baseline = spec['migration']['contract']['source_usage']
    campaign = deepcopy(spec['campaign'])
    campaign['known_input_tokens'] += state.usage()['reported_input_tokens']-baseline['reported_input_tokens']+sum(x['known_input_tokens'] for x in helpers['components'].values())+raw['input_tokens']
    campaign['known_output_tokens'] += state.usage()['reported_output_tokens']-baseline['reported_output_tokens']+sum(x['known_output_tokens'] for x in helpers['components'].values())+raw['output_tokens']
    for component, count in [('controller', state.usage()['requests']-baseline['requests']), ('embedding',16), ('reranker',16)]:
        campaign['charged_'+component+'_slots'] += count
    _require(campaign['known_input_tokens'] == 2301944 and campaign['known_output_tokens'] == 47953, 'campaign cost once')
    campaign['inherited_prior_allowance'] = deepcopy(campaign['remaining_child_allowance'])
    campaign['remaining_child_allowance'] = {
        'controller':spec['controller_budget']['max_requests']-projected.usage()['requests'],
        'embedding':helpers['remaining']['embedding_requests'],
        'reranker':helpers['remaining']['reranker_requests']}
    _require(campaign['remaining_child_allowance']=={'controller':1029,'embedding':7,'reranker':8}, 'remaining campaign allowance')
    return {'status': 'PASS_RECOVERY_SOURCE_NOT_DISPATCHED', 'generation': generation,
        'source_prefix_sha256': fingerprint(events), 'source_events_sha256': digest(validator.work/'native/session/events.sqlite3'),
        'raw_binding': binding, 'helpers': helpers, 'historical_bindings': historical_bindings,
        'reconciliation_fields': receipt, 'controller_baseline': projected.usage(),
        'controller_before_reconciliation': state.usage(), 'controller_budget': spec['controller_budget'],
        'campaign': campaign, 'provider_calls': 0}


def recovered_spec(root, manifest_path, workdir, source_work, contract, *, authorized=False,
                   raw_path=None, source_manifest_path=None):
    from .continuation import describe
    root, workdir, source_work = [Path(p).resolve() for p in (root, workdir, source_work)]
    source_manifest_path = Path(source_manifest_path or source_work.parents[1]/'source-manifest.json').resolve()
    raw_path = Path(raw_path or source_work.parents[1]/'gpu/provider-result.json').resolve()
    proof = inspect_source(root, source_work, source_manifest_path, contract, raw_path=raw_path)
    old = read_json(source_work/'cloud-spec.json')
    value = deepcopy(old)
    value.pop('migration', None)
    value.update(version=VERSION, data_root=str(root), workdir=str(workdir), job_dir=str(workdir/'native'),
        manifest_sha256=digest(manifest_path), code=read_json(manifest_path)['code'],
        recovery={'contract': contract, 'source_work': str(source_work), 'raw_path': str(raw_path),
                  'source_manifest_path': str(source_manifest_path)},
        campaign=proof['campaign'], allow_provider_execution=bool(authorized), continuation=describe(root, read_json(manifest_path)))
    return value


def validate_recovered_spec(spec, manifest, root, workdir, *, allow_execution=False):
    _require(spec.get('version') == VERSION and type(spec.get('allow_provider_execution')) is bool, 'spec version')
    _require(not allow_execution or spec['allow_provider_execution'], 'provider authorization')
    info = spec['recovery']
    # Construct expected values without rewriting the source or hashing a synthetic manifest.
    proof = inspect_source(root, info['source_work'], info['source_manifest_path'], info['contract'], raw_path=info['raw_path'])
    from .continuation import describe
    old = read_json(Path(info['source_work'])/'cloud-spec.json')
    expected = deepcopy(old)
    expected.pop('migration', None)
    expected.update(version=VERSION, data_root=str(Path(root).resolve()), workdir=str(Path(workdir).resolve()),
        job_dir=str(Path(workdir).resolve()/'native'), manifest_sha256=spec['manifest_sha256'], code=manifest['code'],
        recovery=deepcopy(info), campaign=proof['campaign'], allow_provider_execution=spec['allow_provider_execution'],
        continuation=describe(root, manifest))
    _require(expected == spec, 'spec behavior/allowance unchanged')
    for name, value in manifest['code'].items():
        _require(digest(contained(root, name)) == value, 'current code pin: '+name)
    return spec


def seed_engine(engine, root, manifest, contract, source_work, *, raw_path=None, source_manifest_path=None):
    source_work = Path(source_work)
    proof = inspect_source(root, source_work, source_manifest_path or source_work.parents[1]/'source-manifest.json', contract, raw_path=raw_path)
    source = Ledger(source_work/'native/session').read()
    ledger = engine.harness.ledger
    for path in (source_work/'native/session/manifests').rglob('*'):
        if path.is_file():
            target = ledger.path/'manifests'/path.relative_to(source_work/'native/session/manifests')
            if target.exists():
                _require(digest(target)==digest(path), 'imported frozen manifest')
            else:
                target.parent.mkdir(parents=True, exist_ok=True)
                with target.open('xb') as output:
                    output.write(path.read_bytes())
    rows = ledger.read()
    _require(rows and rows[0]['kind'] == 'run_created', 'child constructor')
    binding = {'version': VERSION, 'source_contract_sha256': fingerprint(contract),
        'source_prefix_sha256': proof['source_prefix_sha256'], 'new_run_created_sha256': fingerprint(rows[0])}
    marker = ledger.path/'recovery-started.json'
    if marker.exists():
        _require(read_json(marker) == binding, 'child recovery identity')
    else:
        _require(len(rows)==1 and rows[0]['initial_result']==source[0]['initial_result'] and rows[0]['full_query']==source[0]['full_query'], 'fresh matching child')
        write_once(marker, binding)
    if len(rows)==1:
        with ledger.writer() as db:
            with db:
                db.execute('BEGIN IMMEDIATE')
                db.executemany('INSERT INTO events(seq,record) VALUES (?,?)', [(i,encode({k:v for k,v in e.items() if k!='seq'})) for i,e in enumerate(source[1:],2)])
        engine._runtime.invalidate()
        rows = ledger.read()
    _require(rows[1:1190] == source[1:], 'exact imported semantic prefix including unknown/stop')
    receipt = proof['reconciliation_fields']
    if len(rows)==1190:
        with ledger.writer() as db:
            current = ledger.read(db)
            _require(current == rows, 'concurrent recovery writer')
            check = RunState(current)
            check.apply({'kind':'request_reconciled','seq':1191,**receipt})
            Ledger.append(db, 'request_reconciled', **receipt)
        engine._runtime.invalidate()
    rows = ledger.read()
    _require(len(rows)>=1191 and all(rows[1190].get(k)==v for k,v in receipt.items()), 'same committed reconciliation')
    state = RunState(rows[:1191])
    _require(state.usage()==proof['controller_baseline'] and state.pending_action and not state.final, 'reconciled child replay')
    result = {**binding, 'status':'SEEDED_RECOVERED_PENDING_ACTION', 'imported_event_count':1190,
        'reconciled_event_seq':1191, 'controller_baseline':state.usage(), 'recovery_id':receipt['recovery']['recovery_id'], 'provider_calls':0}
    complete = ledger.path/'recovery-complete.json'
    if complete.exists():
        _require(read_json(complete)==result,'recovery completion identity')
    else:
        write_once(complete,result)
    return result
