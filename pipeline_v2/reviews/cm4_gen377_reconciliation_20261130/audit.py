"""Offline gen377/raw-call reconciliation audit. Never dispatch or edit evidence."""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained, digest, read_json, write_once
from pipeline_v2.experiments.cm4_gpu_schedule import storage
from pipeline_v2.experiments.cm4_gpu_schedule.cache import HiddenCache
from pipeline_v2.experiments.cm4_gpu_schedule.integration import reconcile
from pipeline_v2.experiments.cm4_gpu_schedule.journal import RPCJournal
from pipeline_v2.experiments.context_manager_v2 import citation_contract, query_review, passage_review
from pipeline_v2.experiments.context_manager_v2.model_view import restore_action
from pipeline_v2.reviews.cm4_cloud_preemption_20261130 import collect_evidence as known

ROOT = Path(__file__).resolve().parents[3]
REVIEW = Path(__file__).resolve().parent
EVIDENCE = ROOT/'cache/cm4-preemption-evidence-20261130'
EXPORT = EVIDENCE/'checkpoint'
WORK = EXPORT/'restored/work'


def sealed_json(path):
    value = read_json(path)
    if path.with_name(path.name+'.sha256.json').exists():
        assert read_json(path.with_name(path.name+'.sha256.json')) == {'sha256': digest(path)}, str(path)
    elif path.with_name(path.name+'.sha256').exists():
        assert path.with_name(path.name+'.sha256').read_text().strip() == digest(path), str(path)
    return value


def validate_generation():
    meta = read_json(EXPORT/'generation.json')
    assert digest(EXPORT/'generation.json') == (EXPORT/'generation.sha256').read_text().strip() == known.GENERATION_SHA
    assert meta['binding'] == {'bundle_sha256': known.MANIFEST_SHA, 'run_id': known.RUN_ID}
    assert meta['ordinal'] == 377 and len(meta['files']) == 1492
    root, total = EXPORT/'restored', 0
    for name, expected in meta['files'].items():
        path = contained(root, name)
        assert path.is_file() and path.stat().st_size == expected['bytes'] and digest(path) == expected['sha256'], name
        total += expected['bytes']
    actual = {p.relative_to(root).as_posix() for p in root.rglob('*') if p.is_file()}
    assert actual == set(meta['files'])
    # All conventional artifact seals that exist in this immutable generation
    # are checked, including source request captures and helper/cache artifacts.
    seals = []
    for path in root.rglob('*'):
        if not path.is_file():
            continue
        if path.name.endswith('.sha256.json'):
            target = path.with_name(path.name[:-12])
            assert read_json(path) == {'sha256': digest(target)}, str(path)
            seals.append(path.relative_to(root).as_posix())
        elif path.name.endswith('.sha256'):
            target = path.with_name(path.name[:-7])
            assert path.read_text().strip() == digest(target), str(path)
            seals.append(path.relative_to(root).as_posix())
    return {'generation': 377, 'sha256': known.GENERATION_SHA, 'files': len(meta['files']),
            'bytes': total, 'conventional_seals_verified': len(seals), 'missing': [], 'mismatches': [], 'extra': []}


def raw_reader(case):
    assert isinstance(case, str) and Path(case).name == case
    return (ROOT/'data/task1_train_files_2026/cases'/case).read_bytes()


def verify_record(row):
    raw = raw_reader(row['case_id'])
    left, right = row['span_bytes']
    assert sha256(raw).hexdigest() == row['source_hash'] and 0 <= left < right <= len(raw)
    piece = raw[left:right]
    assert piece.decode('utf-8') == row['text'] and sha256(piece).hexdigest() == row['text_sha256']
    return row


def last_raw_binding(events, state, spec):
    admission = next(e for e in reversed(events) if e['kind'] == 'request_admitted')
    unknown = next(e for e in reversed(events) if e['kind'] == 'request_result')
    assert admission['request_id'] == unknown['request_id'] == known.REQUEST_ID
    assert admission['seq'] == 1188 and unknown['seq'] == 1189
    assert unknown['status'] == 'unknown' and unknown['action'] is None and not unknown['received_response']
    assert unknown['transport_metadata']['call_id'] == known.GPU_CALL
    manifest_path = contained(WORK/'native/session', admission['cm_manifest_path'])
    manifest = read_json(manifest_path)
    assert fingerprint(manifest) == admission['cm_manifest_sha256']
    assert manifest['payload_sha256'] == sha256(admission['payload'].encode()).hexdigest()
    assert manifest['schema_sha256'] == fingerprint(manifest['schema'])
    assert manifest['excerpts_sha256'] == fingerprint(admission['excerpts'])
    assert manifest['excerpts'] == admission['excerpts']
    packet = admission['cm_prompt_spec']
    assert packet == manifest['cm_prompt_spec']
    folder = WORK/'native/raw_requests'/known.REQUEST_ID
    attempt, submission = sealed_json(folder/'attempt.json'), sealed_json(folder/'submission.json')
    assert attempt['payload_sha256'] == manifest['payload_sha256'] and attempt['schema_sha256'] == manifest['schema_sha256']
    assert attempt['request_id'] == submission['request_id'] == known.REQUEST_ID
    assert submission['call_id'] == known.GPU_CALL
    assert attempt['expected_structured_outputs_policy'] == spec['expected_structured_outputs_policy']
    effect = next(path.parent for path in (WORK/'effects').glob('*/submission.json')
                  if read_json(path)['call_id'] == known.GPU_CALL)
    effect_attempt = read_json(effect/'attempt.json')
    assert effect_attempt['component'] == 'controller' and effect_attempt['method'] == 'spawn'
    assert fingerprint(effect_attempt['payload']) == effect_attempt['payload_sha256']
    transport = ModalQwenTransport(ROOT/spec['settings']['tokenizer_dir'],
        instructions=packet['instructions'], remote_factory=lambda: (_ for _ in ()).throw(AssertionError('No provider')),
        wait_seconds=None)
    rendered, count = transport.verify_frozen_request(admission['payload'].encode(), manifest['schema'], packet)
    assert count == admission['admitted_input_tokens'] == 6401
    assert sha256(rendered.encode()).hexdigest() == unknown['transport_metadata']['rendered_prompt_sha256']
    assert effect_attempt['payload'] == {'args': [rendered, manifest['schema'], admission['output_token_cap']], 'kwargs': {}}
    assert not (effect/'returned.json').exists() and not (effect/'raw.json').exists()
    raw_path = EVIDENCE/'gpu/provider-result.json'
    capture = read_json(EVIDENCE/'gpu/result.json')
    raw = read_json(raw_path)
    assert digest(raw_path) == capture['raw_sha256'] == 'a8245ee2f5c27ca2dec2c5eecb6e1f06c48bf7c01d15e402fba224caa76a78e8'
    assert capture['receipt']['call_id'] == known.GPU_CALL
    assert raw['structured_outputs_policy'] == spec['expected_structured_outputs_policy']
    telemetry = {}
    reply = transport._model_reply(raw, admission['admitted_input_tokens'], admission['output_token_cap'], telemetry)
    action = json.loads(reply.action)
    Draft202012Validator(manifest['schema']).validate(action)
    canonical = restore_action(action, manifest['wire_aliases'])
    args = canonical['args']
    assert canonical['action'] == 'conclude_candidate' and args['citation_relation'] == 'unresolved'
    for field in ('a_refs', 'identity_refs', 'b_refs'):
        assert len(args[field]) == len(set(args[field]))
        assert set(args[field]) <= set(admission['current_payload_source_refs'])
    refs = sorted(set(args['a_refs']+args['identity_refs']+args['b_refs']))
    rows = {row['ref']: row for row in admission['excerpts']}
    verified = {ref: verify_record(rows[ref]) for ref in refs}
    # The unknown receipt did not deliver this admission. Validate the returned
    # action against an IN-MEMORY successful-receipt projection only; no append,
    # Engine.reply, tool execution or evidence store writes are performed.
    projected = RunState(events[:1188])
    hypothetical = {**deepcopy(unknown), 'status': 'success', 'received_response': True,
        'action': canonical, 'input_tokens': raw['input_tokens'], 'output_tokens': raw['output_tokens'],
        'provider_latency_ms': raw['latency_seconds']*1000, 'error': None}
    projected.apply(hypothetical)
    context = deepcopy(manifest['context'])
    durable_context = next(e['cm_context'] for e in reversed(events[:1188]) if 'cm_context' in e)
    context_difference_fields = sorted(key for key in set(context)|set(durable_context)
                                      if context.get(key) != durable_context.get(key))
    # prepare() may project read/offset progress without mutating semantic state.
    # The admitted manifest is authoritative for returned-action validation.
    assert context_difference_fields == ['pair_progress']
    pair_key = fingerprint([context['need_id'], context['candidate_id']])
    default_progress = {'active_roots': {}, 'completed_roots': [], 'next_offsets': {}, 'window_offsets': {}}
    assert pair_key not in durable_context['pair_progress']
    assert context['pair_progress'][pair_key] == default_progress
    normalized = deepcopy(context)
    normalized['pair_progress'].pop(pair_key)
    assert normalized == durable_context
    query = query_review.active([*events[:1188], hypothetical], context)
    case = context['passage_session']['candidate_id']
    assert case == context['candidate_id'] == '023642.txt'
    assert case in query['candidate_ids'] and not passage_review.case_done(context, query, case)
    assert context['passage_session'].get('identity_packet') is None
    engine = SimpleNamespace(identity_check_enabled=True, decision_contract=citation_contract.VERSION,
        survey_first=True, harness=SimpleNamespace(identity=SimpleNamespace(query_id=spec['query_id'],
            query_source_hash=manifest['context']['passage_session']['review_evidence']['binding']['query_source_hash'])),
        raw_reader=raw_reader, _events=lambda: [*events[:1188], hypothetical],
        store=SimpleNamespace(verify=verify_record))
    # Use the exact live direct-conclusion validators without executing the action.
    from pipeline_v2.experiments.context_manager_v2 import evidence_packet
    value = evidence_packet.draft(engine, context['passage_session'], query, case)
    evidence_packet.refresh(value, lambda c, h: passage_review.delivered(engine, c, h))
    evidence_packet.require_ready(value, ready=args.get('ready', True), missing_reason=args.get('missing_reason', ''))
    permitted = passage_review._review_role_refs(projected.current_records.values(), query, spec['query_id'], case,
        passage_review._self_identity_spans(raw_reader(case)), value, True)
    roles = {'a_refs': args['a_refs'], 'b_identity_refs': args['identity_refs'], 'b_rule_refs': args['b_refs']}
    assert all(set(refs) <= set(permitted[role]) for role, refs in roles.items())
    assert case in query['raw_exposed']
    direct_packet = {'query_id': query['query_id'], 'case_id': case, 'contract_version': citation_contract.VERSION,
        'binding': value['binding'], **roles, 'source_hypothesis': citation_contract.hypothesis(query,
            engine.harness.identity.query_source_hash, [projected.current_records[ref] for ref in args['a_refs']], 'unbound'),
        'direct_received_evidence': True, 'missing_reason': ''}
    direct_packet['packet_id'] = fingerprint(direct_packet)
    validated = citation_contract.validate(args, direct_packet, query, case,
        projected.current_records, projected.delivered, spec['query_id'])
    assert not any(e['kind'] == 'action_started' and e.get('request_id') == known.REQUEST_ID for e in events)
    return {'status': 'PASS_BOUND_RAW_AND_OFFLINE_ACTION_VALIDATION_NOT_DISPATCHED',
        'request_id': known.REQUEST_ID, 'call_id': known.GPU_CALL,
        'manifest_sha256': digest(manifest_path), 'manifest_fingerprint': fingerprint(manifest),
        'payload_sha256': manifest['payload_sha256'], 'schema_sha256': manifest['schema_sha256'],
        'rendered_prompt_sha256': sha256(rendered.encode()).hexdigest(), 'input_tokens': raw['input_tokens'],
        'output_tokens': raw['output_tokens'], 'provider_generate_wall_seconds': raw['latency_seconds'],
        'wire_action': action, 'canonical_action': canonical, 'candidate_id': case, 'need_id': query['need_id'],
        'query_id': query['query_id'], 'hypothetical_validated_decision': validated,
        'reason_characters': len(args['reason']), 'reason_text_changed': False, 'token_truncation_proven': False,
        'refs': {ref: {key: row[key] for key in ('case_id', 'source_hash', 'span_bytes', 'text_sha256')}
                 for ref, row in verified.items()},
        'action_executed_in_ledger': False, 'unknown_receipt_and_terminal_failure_preserved': True,
        'manifest_vs_durable_context_differences': context_difference_fields,
        'manifest_context_sha256': fingerprint(context),
        'durable_context_sha256': fingerprint(durable_context),
        'only_context_projection_addition': {'pair_progress_key': pair_key, 'default': default_progress},
        'source_final_is_not_cleared': True, 'hypothetical_received_projection_only': True,
        'raw_sha256': digest(raw_path), 'effect_attempt_sha256': digest(effect/'attempt.json')}


def helpers_and_cache(events, spec):
    limits = storage.read(WORK/'helper-allowance.json')
    journal = RPCJournal(WORK/'helper-rpc', limits)
    admissions = journal.admissions()
    assert len(admissions) == 32
    seen = set()
    from pipeline_v2.experiments.cm4_gpu_schedule.providers import ModalEmbedding, ModalRanking
    from pipeline_v2.passages import PinnedTokenizer
    tokenizer = PinnedTokenizer(ROOT, 'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json')
    for admission in admissions:
        key = admission['request_id']
        assert key not in seen
        seen.add(key)
        folder = journal.folder(key)
        assert fingerprint(admission['payload']) == admission['payload_sha256']
        submission, raw, receipt = [storage.read(folder/(name+'.json')) for name in ('submission', 'raw', 'receipt')]
        assert submission['request_id'] == receipt['request_id'] == key
        assert submission['call_id'] == receipt['call_id']
        assert receipt['status'] == 'success' and receipt['raw_sha256'] == digest(folder/'raw.json')
        payload = admission['payload']
        if admission['component'] == 'embedding':
            binding = payload['binding']
            provider = ModalEmbedding(binding['profile'], tokenizer, binding['implementation'], binding['function_id'])
        else:
            provider = ModalRanking(spec['options']['reranker_function_id'])
        provider.validate(raw, payload)
    usage = journal.usage()
    assert usage['embedding']['physical_requests'] == usage['reranker']['physical_requests'] == 16
    assert usage['embedding']['known_input_tokens'] == 1497
    assert usage['reranker']['known_input_tokens'] == 321803
    assert all(row['unknown_calls'] == row['invalid_calls'] == 0 for row in usage.values())
    waves = []
    for path in (WORK/'waves').glob('*/plan.json'):
        plan = storage.read(path)
        cache = HiddenCache(path.parent, plan)
        assert len(plan['items']) == 16
        for item in plan['items']:
            result = storage.read(cache.path(item['item_id']))
            assert result['item_id'] == item['item_id'] and result['plan_sha256'] == fingerprint(plan)
            assert result['binding'] == item['binding']
            assert not result.get('excerpts') and not result.get('source_requests')
            for passage in result['observation']['dual_retrieval']['scored_passages']:
                raw = raw_reader(passage['case_id'])
                left, right = passage['span_bytes']
                assert sha256(raw).hexdigest() == passage['source_hash'] and 0 <= left < right <= len(raw)
        wave_usage = storage.read(path.parent/'runs/0001.json')
        assert wave_usage['usage'] == usage and wave_usage['status'] == 'success'
        waves.append({'plan_sha256': fingerprint(plan), 'items': len(plan['items']),
            'materialized_result_hashes': {item['item_id']: digest(cache.path(item['item_id'])) for item in plan['items']},
            'reconciliation': reconcile(cache, events), 'timing': wave_usage['timing'],
            'elapsed_seconds': wave_usage['elapsed_seconds']})
    assert len(waves) == 1 and waves[0]['reconciliation']['consumed_from_matching_native_receipts'] == 3
    legacy_plan = storage.read(ROOT/'cache/gw3/plan.json')
    legacy = reconcile(HiddenCache(ROOT/'cache/gw3', legacy_plan), events)
    assert legacy['materialized'] == 4 and legacy['consumed_from_matching_native_receipts'] == 1
    return {'journal_admissions': 32, 'components': usage, 'limits': limits,
        'remaining': {'embedding_requests': limits['embedding']['max_requests']-usage['embedding']['physical_requests'],
            'embedding_input_tokens': limits['embedding']['max_input_tokens']-usage['embedding']['reserved_input_tokens'],
            'reranker_requests': limits['reranker']['max_requests']-usage['reranker']['physical_requests'],
            'reranker_reserved_tokens': limits['reranker']['max_reserved_tokens']-usage['reranker']['reserved_pair_tokens']},
        'waves': waves, 'legacy_gw3_reconciliation': legacy,
        'correction_to_ag_narrative': 'Genuine377 receipt matching: newwave3 consumed/13 pending; legacygw3 1 consumed/3 pending, not legacy4/new0.'}


def audit():
    generation = validate_generation()
    before_hash = digest(WORK/'native/session/events.sqlite3')
    events = Ledger(WORK/'native/session').read()
    state = RunState(events)
    spec = read_json(WORK/'cloud-spec.json')
    assert len(events) == 1190 and state.final['stop_reason'] == 'failure' and state.final['stop_detail'] == 'transport_unknown'
    assert not state.in_flight and not state.pending_action and not state.active_action
    raw_binding = last_raw_binding(events, state, spec)
    helper = helpers_and_cache(events, spec)
    usage = state.usage()
    baseline = spec['migration']['contract']['source_usage']
    new_known = {'input_tokens': usage['reported_input_tokens']-baseline['reported_input_tokens'],
                 'output_tokens': usage['reported_output_tokens']-baseline['reported_output_tokens']}
    assert new_known == {'input_tokens': 334817, 'output_tokens': 6197}
    campaign_floor = {'input_tokens': spec['campaign']['known_input_tokens']+new_known['input_tokens']+
                         sum(row['known_input_tokens'] for row in helper['components'].values()),
                      'output_tokens': spec['campaign']['known_output_tokens']+new_known['output_tokens']+
                         sum(row['known_output_tokens'] for row in helper['components'].values())}
    assert campaign_floor == {'input_tokens': 2295543, 'output_tokens': 47802}
    context = next(e['cm_context'] for e in reversed(events) if 'cm_context' in e)
    summary = citation_contract.reduce(context)
    assert summary['citation_decisions'] == 100 and summary['unresolved_citation_decisions'] == 89
    final_usage_projection = deepcopy(usage)
    # Pure arithmetic, no ledger mutation. Resolving known token usage releases
    # 1024-151 reserved output while input charge remains6401 (admission parity).
    raw = read_json(EVIDENCE/'gpu/provider-result.json')
    caps = spec['controller_budget']
    remaining_now = {'requests': caps['max_requests']-usage['requests'],
        'actions': caps['max_actions']-usage['actions'], 'input_tokens': caps['max_input_tokens']-usage['charged_input_tokens'],
        'total_tokens': caps['max_total_tokens']-usage['charged_input_tokens']-usage['charged_output_tokens']}
    projection = {'reported_input_tokens': usage['reported_input_tokens']+raw['input_tokens'],
        'reported_output_tokens': usage['reported_output_tokens']+raw['output_tokens'],
        'charged_input_tokens': usage['charged_input_tokens'],
        'charged_output_tokens': usage['charged_output_tokens']-1024+raw['output_tokens'],
        'unknown_controller_receipts': 0,
        'campaign_known_floor': {'input_tokens': campaign_floor['input_tokens']+raw['input_tokens'],
                                'output_tokens': campaign_floor['output_tokens']+raw['output_tokens']},
        'remaining_total_tokens_before_action': remaining_now['total_tokens']+1024-raw['output_tokens'],
        'actions_before_any_dispatch': usage['actions'], 'committed': False}
    assert digest(WORK/'native/session/events.sqlite3') == before_hash
    return {'status': 'PASS_GEN377_INTEGRITY_AND_RAW_RECONCILIATION_AUDIT_NOT_DISPATCHED',
        'generation': generation, 'events': {'count': len(events), 'max_seq': events[-1]['seq'],
            'sha256': before_hash, 'canonical_prefix_sha256': fingerprint(events), 'usage': usage,
            'terminal': state.final, 'citation_summary': summary, 'current_context_sha256': fingerprint(context)},
        'last_raw_binding': raw_binding, 'helpers': helper,
        'costs': {'new_known_controller': new_known, 'campaign_known_floor_before_reconciliation': campaign_floor,
                 'remaining_controller_before_reconciliation': remaining_now,
                 'charged_controller_slots_campaign': spec['campaign']['charged_controller_slots']+(usage['requests']-baseline['requests']),
                 'projection_only_after_reconciled_raw_before_dispatch': projection},
        'blockers_for_resume': ['Original ledger is terminal failure at1190; never delete/filter unknown1189 or stop1190.',
            'Raw call300 is now bound and validates offline, but must be reconciled by an explicit append-only event in a new audited child before dispatch.',
            'The16newcache results and32helper journal receipts must migrate byte-exact with historical runtime bindings and global budgets; never recompute.',
            'Owner/native/successor grants require an explicit preemption recovery lineage, not the old before-provider release helper.'],
        'semantics_quality_assessed': False, 'dispatch_performed': False, 'model_inference_calls': 0,
        'remote_calls': 0, 'production_changed': False,
        'all_evidence_unchanged': True, 'checkpoint_generation_reverified': True}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--verify-only', action='store_true')
    parser.add_argument('--output', type=Path, help='Fresh audit JSON path; existing evidence is never overwritten')
    args = parser.parse_args()
    value = audit()
    if not args.verify_only:
        output = args.output or (REVIEW/'audit-final.json' if (REVIEW/'audit.json').exists() else REVIEW/'audit.json')
        write_once(output, value)
    print(json.dumps({key: value[key] for key in ('status', 'generation', 'costs', 'dispatch_performed')}, ensure_ascii=False))
