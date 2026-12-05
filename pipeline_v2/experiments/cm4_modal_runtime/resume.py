"""Fail-closed migration of a proved clean smoke checkpoint into a new child.

Archived bytes remain evidence. Only the new child's run_created and migration
markers differ; semantic events, receipt usage and unknown quarantine are copied.
"""
from copy import deepcopy
from hashlib import sha256
import json
from math import isclose, isfinite
from pathlib import Path
import re

from .bundle import contained, digest, read_json, write_once
from . import continuation

VERSION = 'cm4-cloud-resume-v1'
SOURCE_VERSION = 'cm4-cloud-resume-source-v1'


def _encoded(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'),
                      allow_nan=False).encode('utf-8')


def _hash(value):
    return sha256(_encoded(value)).hexdigest()


def _sha(value):
    return isinstance(value, str) and re.fullmatch('[0-9a-f]{64}', value) is not None


def source_checkpoint_contract(smoke, *, generation=20, checkpoint_sha256=None):
    """Freeze saved smoke output; the actual generation hash is supplied by AG."""
    envelope = smoke.get('result', smoke)
    if 'bundle_id' not in envelope and 'bundle_id' in smoke:
        envelope = smoke
    result = envelope['result']
    if (result['status'] != 'partial' or result['error'] is not None
            or result['fresh_case_restart'] or not result['inherited_parent_state']
            or result['whole_case_complete'] or result['safe_to_resume']):
        raise ValueError('Source is not a clean bounded smoke pause')
    if generation != 20 or checkpoint_sha256 is not None and not _sha(checkpoint_sha256):
        raise ValueError('Source checkpoint identity differs from the bounded smoke')
    if (result['new_controller']['requests'], result['new_controller']['actions']) != (4, 4):
        raise ValueError('Source smoke did not complete exactly four actions')
    usage = result['components']['controller']
    if (usage['requests'], usage['actions']) != (224, 219):
        raise ValueError('Source smoke counters differ')
    if any(usage.get(k) for k in ('unknown_receipts', 'unknown_input_token_requests',
                                 'unknown_output_token_requests', 'unknown_provider_latency_requests')):
        raise ValueError('Source controller receipt usage is unknown')
    for kind in ('input_tokens', 'output_tokens'):
        if result['campaign_known_cost_floor'][kind] != (
                result['campaign_prior']['known_'+kind]+result['new_controller']['reported_'+kind]):
            raise ValueError('Source campaign known floor double-counts or drops smoke usage')
    for helper in result['cache']['components'].values():
        if any(helper.get(k) for k in ('physical_requests', 'unknown_calls', 'known_input_tokens', 'known_output_tokens')):
            raise ValueError('This migration contract requires no new source helper calls')
    receipt = smoke.get('receipt', {})
    call_id = receipt.get('call_id')
    if not isinstance(call_id, str) or not call_id.startswith('fc-'):
        raise ValueError('Saved smoke CPU call identity is missing')
    return {'version': SOURCE_VERSION, 'source_bundle_id': envelope['bundle_id'],
        'source_manifest_sha256': envelope['snapshot_reuse'].get('current_manifest_sha256')
            or result['controller_enforcement'].get('manifest_sha256')
            or '188d41bd41447fa4647d689a62ecbc3aedc8df75a5eb6e2049a05322d0a7103a',
        'source_run_id': envelope['run_id'], 'source_call_id': call_id,
        'source_generation': generation, 'source_checkpoint_sha256': checkpoint_sha256,
        'source_event_count': 887, 'source_usage': deepcopy(usage),
        'source_controller_baseline': deepcopy(result['controller_baseline']),
        'source_new_controller': deepcopy(result['new_controller']),
        'source_controller_budget': deepcopy(result['controller_enforcement']['caps']),
        'source_campaign_prior': deepcopy(result['campaign_prior']),
        'source_campaign_known_cost_floor': deepcopy(result['campaign_known_cost_floor']),
        'source_prediction': deepcopy(result['prediction']), 'source_cache': deepcopy(result['cache']),
        'source_result_sha256': _hash(result)}


def _sealed(path):
    if path.is_symlink() or not path.is_file():
        raise ValueError('Missing/linked sealed source diagnostic: '+str(path))
    seal = path.with_name(path.name+'.sha256.json')
    if seal.is_symlink() or read_json(seal) != {'sha256': digest(path)}:
        raise ValueError('Source diagnostic seal differs: '+str(path))
    return read_json(path)


def _child_context(events):
    return next(event['cm_context'] for event in reversed(events) if 'cm_context' in event)


def _effect_proof(source_work, events, contract, source_spec):
    """Bind every new native receipt to captured payload, raw, call ID and effect."""
    job = contained(source_work, 'native')
    tail = events[871:]
    kinds = [event['kind'] for event in tail]
    if kinds != ['request_admitted', 'request_result', 'action_started', 'action_result']*4:
        raise ValueError('Smoke suffix is not exactly four completed native turns')
    seen_calls, diagnostics, input_total, output_total = set(), {}, 0, 0
    folders = list((source_work/'effects').glob('*'))
    if len(folders) != 4 or any(not path.is_dir() or path.is_symlink() for path in folders):
        raise ValueError('Source effects are missing, foreign or linked')
    effects = {}
    for folder in folders:
        values = {name: read_json(contained(folder, name+'.json'))
                  for name in ('attempt', 'submission', 'raw', 'returned')}
        attempt, submission, raw, returned = [values[name] for name in ('attempt', 'submission', 'raw', 'returned')]
        if (attempt['component'] != 'controller' or attempt['method'] != 'spawn'
                or attempt['payload_sha256'] != _hash(attempt['payload'])
                or returned['raw_sha256'] != digest(folder/'raw.json')):
            raise ValueError('Source effect payload/raw binding differs')
        call_id = submission['call_id']
        if call_id in effects:
            raise ValueError('Duplicate source effect call ID')
        effects[call_id] = values
        diagnostics.update({str(p.relative_to(source_work)): digest(p) for p in folder.iterdir() if p.is_file()})
    raw_root = job/'raw_requests'
    actual_request_ids = {p.name for p in raw_root.iterdir() if p.is_dir()}
    expected_request_ids = {tail[index]['request_id'] for index in range(0, 16, 4)}
    if actual_request_ids != expected_request_ids:
        raise ValueError('Source has missing or additional native raw attempts')
    for index in range(0, 16, 4):
        admitted, receipt, started, outcome = tail[index:index+4]
        request_id = admitted['request_id']
        if (receipt['request_id'] != request_id or started['request_id'] != request_id
                or outcome['action_id'] != started['action_id'] or outcome['final'] is not None
                or outcome['status'] not in ('success', 'duplicate')
                or receipt['status'] != 'success' or not receipt['received_response']
                or receipt['schema_validation'] != 'passed' or receipt.get('error')):
            raise ValueError('Source turn is not clean and accepted')
        metadata = receipt['transport_metadata']
        call_id = metadata['call_id']
        if call_id in seen_calls or call_id not in effects:
            raise ValueError('Source receipt has duplicate/unknown effect call ID')
        seen_calls.add(call_id)
        folder = contained(raw_root, request_id)
        attempt, submission, raw, capture = [_sealed(folder/(name+'.json'))
            for name in ('attempt', 'submission', 'provider_result', 'capture')]
        text_path = contained(folder, 'text.txt')
        # Engine.prepare persists cm_manifest_path relative to engine.directory
        # (native/session), whereas raw capture lives relative to the job.
        manifest_path = contained(job/'session', admitted['cm_manifest_path'])
        model_manifest = read_json(manifest_path)
        if (any(type(raw.get(name)) is not int or raw[name] < 1 for name in ('input_tokens', 'output_tokens'))
                or type(raw.get('latency_seconds')) not in (int, float)
                or not isfinite(raw['latency_seconds']) or raw['latency_seconds'] < 0):
            raise ValueError('Source provider usage is not finite and known')
        if (attempt['request_id'] != request_id or submission['request_id'] != request_id
                or submission['call_id'] != call_id
                or attempt['payload_sha256'] != sha256(admitted['payload'].encode('utf-8')).hexdigest()
                or attempt['schema_sha256'] != _hash(model_manifest['schema'])
                or admitted['cm_manifest_sha256'] != _hash(model_manifest)
                or capture['provider_result_sha256'] != digest(folder/'provider_result.json')
                or capture['text_sha256'] != digest(text_path)
                or capture['text_utf8_bytes'] != text_path.stat().st_size
                or text_path.read_text(encoding='utf-8') != raw['text']
                or receipt.get('raw_model_reply') != raw['text']
                or effects[call_id]['raw'] != raw
                or raw['finish_reason'] != 'stop'
                or raw.get('structured_outputs_policy') != source_spec['expected_structured_outputs_policy']
                or raw['input_tokens'] != admitted['admitted_input_tokens']
                or raw['input_tokens'] != receipt['input_tokens']
                or raw['output_tokens'] != receipt['output_tokens']
                or raw['output_tokens'] > admitted['output_token_cap']
                or not isclose(raw['latency_seconds']*1000, receipt['provider_latency_ms'], abs_tol=1e-6)):
            raise ValueError('Source native captured request/response binding differs')
        capture_metadata = metadata.get('raw_capture', {})
        if (capture_metadata.get('directory') != 'raw_requests/'+request_id
                or capture_metadata.get('provider_result_sha256') != digest(folder/'provider_result.json')
                or capture_metadata.get('capture_sha256') != digest(folder/'capture.json')
                or capture_metadata.get('text_sha256') != digest(text_path)
                or attempt.get('output_cap') != admitted['output_token_cap']
                or attempt.get('expected_structured_outputs_policy') != source_spec['expected_structured_outputs_policy']):
            raise ValueError('Source receipt raw capture proof differs')
        effect_payload = effects[call_id]['attempt']['payload']
        arguments = effect_payload.get('args', [])
        if (effect_payload.get('kwargs') != {} or len(arguments) != 3
                or arguments[1] != model_manifest['schema'] or arguments[2] != admitted['output_token_cap']
                or sha256(arguments[0].encode('utf-8')).hexdigest() != metadata['rendered_prompt_sha256']
                or any(raw.get(key) != value for key, value in source_spec['model_pin'].items())
                or metadata.get('finish_reason') != 'stop' or metadata.get('compact_json_policy_verified') is not True):
            raise ValueError('Source effect prompt/model/output binding differs')
        for name, raw_key in (('model', 'model'), ('revision', 'revision'), ('vllm_version', 'vllm_version')):
            if name in metadata and metadata[name] != raw[raw_key]:
                raise ValueError('Source provider pin differs')
        input_total += raw['input_tokens']
        output_total += raw['output_tokens']
        diagnostics.update({str(p.relative_to(source_work)): digest(p) for p in folder.iterdir() if p.is_file()})
        diagnostics[str(manifest_path.relative_to(source_work))] = digest(manifest_path)
    if (input_total != contract['source_new_controller']['reported_input_tokens']
            or output_total != contract['source_new_controller']['reported_output_tokens']):
        raise ValueError('Source raw diagnostic totals differ from smoke usage')
    return diagnostics


def inspect_restored(root, source_work, manifest, contract):
    """Validate restored immutable source work; never mutate source or call a model."""
    from pipeline_v2.agent_harness.ledger import Ledger, RunState
    from pipeline_v2.experiments.context_manager_v2 import citation_contract
    root, source_work = Path(root).resolve(), Path(source_work).resolve()
    if contract.get('version') != SOURCE_VERSION or contract['source_generation'] != 20:
        raise ValueError('Unsupported checkpoint migration contract')
    if (contract.get('source_event_count') != 887
            or contract.get('source_usage', {}).get('requests') != 224
            or contract.get('source_usage', {}).get('actions') != 219):
        raise ValueError('Migration source is not the complete bounded887-event smoke checkpoint')
    source_spec_path = contained(source_work, 'cloud-spec.json')
    source_spec = read_json(source_spec_path)
    if (source_spec.get('version') != continuation.VERSION
            or source_spec['manifest_sha256'] != contract['source_manifest_sha256']
            or contract['source_bundle_id'] != contract['source_manifest_sha256'][:24]
            or source_spec['fresh_case_restart'] is not False
            or source_spec['inherited_parent_state'] is not True
            or source_spec['allow_provider_execution'] is not True):
        raise ValueError('Source native spec is not the proved continuation')
    descriptor = continuation.describe(root, manifest)
    if (source_spec['continuation'] != descriptor
            or contract['source_controller_baseline'] != descriptor['controller_baseline']
            or contract['source_controller_budget'] != descriptor['cumulative_controller_budget']
            or contract['source_campaign_prior'] != manifest['campaign']):
        raise ValueError('Source continuation lineage or budget differs')
    for key in ('query_id', 'options', 'model_pin', 'expected_snapshot', 'expected_sources',
                'expected_structured_outputs_policy'):
        parent = read_json(contained(root, manifest['parent_spec']))
        if source_spec[key] != parent[key]:
            raise ValueError('Source pinned behavior differs: '+key)
    settings = deepcopy(parent['settings'])
    settings['embedding_budget'] = manifest['remaining_budgets']['embedding']
    if (source_spec['settings'] != settings or source_spec['blocked_queries'] != manifest['blocked_queries']
            or source_spec['campaign'] != manifest['campaign']
            or source_spec.get('old_cache_live_consumer_enabled') is not True):
        raise ValueError('Source settings, unknown block or campaign differs')
    if source_spec['controller_budget'] != descriptor['cumulative_controller_budget']:
        raise ValueError('Source cumulative controller budget differs')
    result_path = contained(source_work, 'native-result.json')
    source_result = read_json(result_path)
    if _hash(source_result) != contract['source_result_sha256']:
        raise ValueError('Source native result differs from the saved CPU smoke result')
    for result_key, contract_key in (
            ('controller_baseline', 'source_controller_baseline'),
            ('new_controller', 'source_new_controller'), ('campaign_prior', 'source_campaign_prior'),
            ('campaign_known_cost_floor', 'source_campaign_known_cost_floor'),
            ('prediction', 'source_prediction'), ('cache', 'source_cache')):
        if source_result[result_key] != contract[contract_key]:
            raise ValueError('Source result/contract field differs: '+result_key)
    if (source_result['components']['controller'] != contract['source_usage']
            or source_result['controller_enforcement']['caps'] != contract['source_controller_budget']):
        raise ValueError('Source result usage/caps differ from contract')
    events_path = contained(source_work, 'native/session/events.sqlite3')
    events = Ledger(events_path.parent).read()
    parent = Ledger(contained(root, descriptor['parent_events_path']).parent).read()
    if (len(events) != contract['source_event_count'] or len(events) != 887
            or events[1:870] != parent[1:870]
            or events[0]['initial_result'] != parent[0]['initial_result']
            or events[0]['full_query'] != parent[0]['full_query']):
        raise ValueError('Source checkpoint prefix/history differs')
    quarantine = events[870]
    if (quarantine['kind'] != 'action_result' or quarantine['status'] != 'unknown'
            or quarantine['result'] is not None or quarantine['final'] is not None
            or quarantine['action_id'] != descriptor['block']['action_id']
            or quarantine.get('continuation_descriptor_sha256') != _hash(descriptor)
            or quarantine['cm_context'].get('external_execution_blocks') != [descriptor['block']]):
        raise ValueError('Source unknown quarantine differs')
    state = RunState(events)
    if state.final or state.active_action or state.pending_action or state.in_flight:
        raise ValueError('Source native checkpoint is not quiescent')
    if state.usage() != contract['source_usage']:
        raise ValueError('Source replay usage differs')
    if (state.last_receipt or {}).get('status') != 'success':
        raise ValueError('Source native last receipt is not accepted')
    context = _child_context(events)
    if context.get('external_execution_blocks') != [descriptor['block']]:
        raise ValueError('Source lost the blocked unknown work')
    summary = citation_contract.reduce(context)
    if (summary['prediction'] != contract['source_prediction']
            or summary['citation_decisions'] != 70 or summary['unresolved_citation_decisions'] != 62):
        raise ValueError('Source semantic checkpoint summary differs')
    diagnostics = _effect_proof(source_work, events, contract, source_spec)
    allowance_path = contained(source_work, 'helper-allowance.json')
    helper_allowance = read_json(allowance_path)
    for component, budget in (('embedding', source_spec['embedding_budget']), ('reranker', source_spec['reranker_budget'])):
        if any(helper_allowance[component].get(key) != value for key, value in budget.items()):
            raise ValueError('Source helper allowance differs')
        if source_spec[component+'_budget'] != manifest['remaining_budgets'][component]:
            raise ValueError('Helper allowance would be reset during migration')
    if list((source_work/'helper-rpc').glob('calls/*/admission.json')) or list((source_work/'waves').glob('*/plan.json')):
        raise ValueError('Source helper work is not empty; requires a journal-preserving migration')
    caps, usage = contract['source_controller_budget'], contract['source_usage']
    remaining = {**deepcopy(caps), 'max_requests': caps['max_requests']-usage['requests'],
        'max_actions': caps['max_actions']-usage['actions'],
        'max_retries': caps['max_retries']-usage['retries'],
        'max_input_tokens': caps['max_input_tokens']-usage['charged_input_tokens'],
        'max_total_tokens': caps['max_total_tokens']-usage['charged_input_tokens']-usage['charged_output_tokens']}
    if any(type(v) is not int or v < 0 for v in remaining.values()):
        raise ValueError('Source has exhausted or invalid cumulative budget')
    campaign = deepcopy(contract['source_campaign_prior'])
    campaign['known_input_tokens'] = contract['source_campaign_known_cost_floor']['input_tokens']
    campaign['known_output_tokens'] = contract['source_campaign_known_cost_floor']['output_tokens']
    campaign['charged_controller_slots'] += contract['source_new_controller']['requests']
    campaign['remaining_child_allowance']['controller'] = remaining['max_requests']
    return {'version': VERSION, 'source_contract_sha256': _hash(contract),
        'source_event_count': len(events), 'source_events_sha256': digest(events_path),
        'source_prefix_sha256': _hash(events), 'source_state_usage': state.usage(),
        'controller_baseline': state.usage(), 'controller_budget': deepcopy(caps),
        'remaining_controller': remaining, 'campaign': campaign, 'block': descriptor['block'],
        'helper_allowance': helper_allowance, 'semantic_summary': summary,
        'diagnostic_hashes': diagnostics, 'source_spec_sha256': digest(source_spec_path),
        'source_result_sha256': _hash(source_result), 'source_result_file_sha256': digest(result_path),
        'helper_allowance_sha256': digest(allowance_path),
        'provider_calls': 0, 'status': 'PROVED_CLEAN_SMOKE_CHECKPOINT'}


def migrated_spec(root, manifest_path, workdir, source_work, contract, *, authorized=False):
    root, workdir, source_work = [Path(path).resolve() for path in (root, workdir, source_work)]
    manifest = read_json(manifest_path)
    proof = inspect_restored(root, source_work, manifest, contract)
    if authorized and not _sha(contract.get('source_checkpoint_sha256')):
        raise ValueError('Provider execution requires a genuine sealed checkpoint generation hash')
    old = read_json(source_work/'cloud-spec.json')
    spec = deepcopy(old)
    spec.update(version=VERSION, data_root=str(root), workdir=str(workdir),
        job_dir=str(workdir/('native' if authorized else 'native-preview')),
        manifest_sha256=digest(manifest_path), migration={'contract': deepcopy(contract), 'source_work': str(source_work)},
        controller_budget=proof['controller_budget'], campaign=proof['campaign'], code=manifest['code'],
        allow_provider_execution=bool(authorized), continuation=continuation.describe(root, manifest))
    return spec


def validate_migrated_spec(spec, manifest, root, workdir, *, allow_execution=False):
    migration = spec.get('migration', {})
    contract, source_work = migration.get('contract'), migration.get('source_work')
    if spec.get('version') != VERSION or not isinstance(contract, dict) or not isinstance(source_work, str):
        raise ValueError('Invalid migrated native spec')
    authorized = spec.get('allow_provider_execution')
    if type(authorized) is not bool or allow_execution and not authorized:
        raise ValueError('Migrated provider execution is disabled')
    if authorized and not _sha(contract.get('source_checkpoint_sha256')):
        raise ValueError('Migrated execution has no sealed checkpoint hash')
    root, workdir = Path(root).resolve(), Path(workdir).resolve()
    proof = inspect_restored(root, source_work, manifest, contract)
    old = read_json(Path(source_work)/'cloud-spec.json')
    expected = deepcopy(old)
    expected.update(version=VERSION, data_root=str(root), workdir=str(workdir),
        job_dir=str(workdir/('native' if authorized else 'native-preview')),
        manifest_sha256=spec['manifest_sha256'], migration=deepcopy(migration),
        controller_budget=proof['controller_budget'], campaign=proof['campaign'], code=manifest['code'],
        allow_provider_execution=authorized, continuation=continuation.describe(root, manifest))
    if spec != expected:
        raise ValueError('Migrated spec changed inherited behavior or cumulative budget')
    for name, expected_hash in manifest['code'].items():
        if digest(contained(root, name)) != expected_hash:
            raise ValueError('Migrated runtime code differs: '+name)
    return spec


def seed_engine(engine, root, manifest, contract, source_work):
    from pipeline_v2.agent_harness.ledger import Ledger, RunState
    proof = inspect_restored(root, source_work, manifest, contract)
    source = Ledger(Path(source_work)/'native/session').read()
    ledger = engine.harness.ledger
    rows = ledger.read()
    if not rows or rows[0]['kind'] != 'run_created':
        raise ValueError('Migrated child constructor is missing')
    binding = {'version': VERSION, 'source_contract_sha256': _hash(contract),
        'source_prefix_sha256': proof['source_prefix_sha256'], 'new_run_created_sha256': _hash(rows[0])}
    marker = ledger.path.parent/'migration-started.json'
    complete = ledger.path.parent/'migration-complete.json'
    if marker.exists():
        if read_json(marker) != binding:
            raise ValueError('Migration child binding changed')
    else:
        if (len(rows) != 1 or rows[0]['initial_result'] != source[0]['initial_result']
                or rows[0]['full_query'] != source[0]['full_query']):
            raise ValueError('Migrated constructor/source differs or unmarked work exists')
        write_once(marker, binding)
    if len(rows) == 1:
        with ledger.writer() as db:
            with db:
                db.execute('BEGIN IMMEDIATE')
                db.executemany('INSERT INTO events(seq,record) VALUES (?,?)',
                    [(index, _encoded({k: v for k, v in event.items() if k != 'seq'}))
                     for index, event in enumerate(source[1:], 2)])
        engine._runtime.invalidate()
        rows = ledger.read()
    if rows[1:len(source)] != source[1:]:
        raise ValueError('Migrated child changed the exact imported semantic prefix')
    state = RunState(rows[:len(source)])
    if state.usage() != proof['controller_baseline'] or state.final or state.active_action or state.pending_action or state.in_flight:
        raise ValueError('Migrated child failed inherited usage/quiescence proof')
    final_proof = {**binding, 'imported_event_count': len(source),
        'child_seed_prefix_sha256': _hash(rows[:len(source)]), 'controller_baseline': state.usage(),
        'remaining_controller': proof['remaining_controller'], 'provider_calls': 0}
    if complete.exists():
        if read_json(complete) != final_proof:
            raise ValueError('Migration completion proof changed')
    else:
        write_once(complete, final_proof)
    return final_proof
