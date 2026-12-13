"""Offline named-run continuation with data-derived checkpoints and exact reviews.

No provider or helper submission is permitted here. A review authorizes runtime
digest transitions, never a particular query case, ledger length or run ID.
"""
from contextlib import ExitStack, closing, contextmanager
from copy import deepcopy
from hashlib import sha256
import json
from inspect import signature
from importlib.metadata import version as package_version
from pathlib import Path
import sqlite3

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from . import runner, train_run, plan as plans, windows_io
from .schema_prepare_transaction import PreparationJournal, journaled_writes
from .case_artifacts import resolve_case, artifact_path, make_reference, dependencies, required_runs, validate_terminal_state, RunArtifacts, _tree_root

VERSION = 'cm4-generic-continuation-v1'
POLICY_VERSION = 'cm4-continuation-compatibility-v1'
POLICY = 'pipeline_v2/configs/runtime/continuation-compatibility.json'
FENCE = 'SCHEMA_CONTINUATION_TARGET.json'
LOCK_FILES = {'local-writer.sqlite3', 'writer.sqlite3'}
ASSESSMENT_HEADER_VERSION = 'cm4-assessment-validator-header-v1'
ASSESSMENT_HEADER_FILES = ('assessment.py', 'evidence.py', 'contracts.py', 'schema.py', 'harness.py', 'ledger.py')


def _lock_artifact(name):
    return name in LOCK_FILES or any(name.startswith(base + '-') for base in LOCK_FILES | {'events.sqlite3'})


@contextmanager
def _ledger_writer_lock(case):
    """Take the harness writer lock without opening or checkpointing its DB."""
    session = case / 'work/native/session'
    db = sqlite3.connect(session / 'writer.sqlite3', timeout=0)
    try:
        try:
            db.execute('BEGIN EXCLUSIVE')
        except sqlite3.OperationalError as exc:
            raise HarnessError('Another writer owns this run') from exc
        yield
    finally:
        db.close()


def events(case):
    records = Ledger(Path(case) / 'work/native/session').read()
    if records and (records[0].get('kind') != 'run_created'
                    or sum(row.get('kind') == 'run_created' for row in records) != 1
                    or any(row.get('seq') != index for index, row in enumerate(records, 1))):
        raise ValueError('Continuation ledger must have one header and a contiguous event sequence: ' + str(case))
    return records


def _contained(directory, relative):
    path = (Path(directory) / relative).resolve()
    if not path.is_relative_to(Path(directory).resolve()) or path.is_symlink():
        raise ValueError('Continuation artifact escapes managed run: ' + relative)
    return path


def read_policy(root, path=None):
    path = Path(path or POLICY)
    if not path.is_absolute():
        path = Path(root) / path
    value = json.loads(path.read_bytes()) if path.exists() else {'version': POLICY_VERSION, 'changes': {}}
    if value.get('version') != POLICY_VERSION or not isinstance(value.get('changes'), dict):
        raise ValueError('Unsupported continuation compatibility review')
    for name, changes in value['changes'].items():
        if (not name.startswith('pipeline_v2/') or not name.endswith('.py')
                or '..' in Path(name).parts or not isinstance(changes, list)):
            raise ValueError('Compatibility reviews may only change runtime Python files: ' + name)
        for change in changes:
            if set(change) != {'from', 'to'} or any(pin is not None and
                    (not isinstance(pin, str) or len(pin) != 64 or any(c not in '0123456789abcdef' for c in pin))
                    for pin in change.values()):
                raise ValueError('Invalid runtime digest transition: ' + name)
    rules = value.get('header_contract_transitions', [])
    if not isinstance(rules, list):
        raise ValueError('Header contract transition reviews must be a list')
    for rule in rules:
        if (not isinstance(rule, dict) or set(rule) != {'version', 'validator_version', 'jsonschema_version', 'files'}
                or rule['version'] != ASSESSMENT_HEADER_VERSION or rule['validator_version'] != 'm4-assessment-validator-v2'
                or not isinstance(rule['jsonschema_version'], str) or not rule['jsonschema_version']
                or not isinstance(rule['files'], dict) or set(rule['files']) != set(ASSESSMENT_HEADER_FILES)):
            raise ValueError('Invalid reviewed assessment header transition contract')
        for record in rule['files'].values():
            if (not isinstance(record, dict) or set(record) != {'from', 'to', 'from_normalized', 'to_normalized'}
                    or any(not isinstance(pin, str) or len(pin) != 64 or any(c not in '0123456789abcdef' for c in pin)
                           for pin in record.values())):
                raise ValueError('Invalid raw/normalized assessment header review binding')
    return value


def compatible_code(old, new, policy):
    for name in sorted(set(old) | set(new)):
        if old.get(name) != new.get(name) and {'from': old.get(name), 'to': new.get(name)} not in policy['changes'].get(name, []):
            raise ValueError('Unreviewed runtime digest transition: ' + name)


def compatible_plan(old, new, policy):
    old, new = deepcopy(old), deepcopy(new)
    for value in (old, new):
        value.pop('history_source', None)
        value.update(fresh=True, inherited_state=False)
    compatible_code(old['manifest']['code'], new['manifest']['code'], policy)
    for field in ('code', 'files'):
        old_map, new_map = old['manifest'].pop(field), new['manifest'].pop(field)
        if field == 'files':
            # Python records also carry byte lengths; exact SHA pairs authorize
            # these records. Corpus/config/tokenizer records remain identical.
            for name in set(old_map) | set(new_map):
                if old_map.get(name) != new_map.get(name):
                    compatible_code({name: old_map[name]['sha256']} if name in old_map else {},
                                    {name: new_map[name]['sha256']} if name in new_map else {}, policy)
    if old != new:
        raise ValueError('Continuation changes query case, model, options, corpus or helper configuration')


def compatible_header(old, new, policy, *, check_current_code=True):
    old, new = deepcopy(old), deepcopy(new)
    compatible_plan(old['config']['cm23']['run_binding']['local_plan'],
                    new['config']['cm23']['run_binding']['local_plan'], policy)
    compatible_code(old['config']['cm23']['code'], new['config']['cm23']['code'], policy)
    old_fp = old['config'].get('assessment_validator_fingerprint')
    new_fp = new['config'].get('assessment_validator_fingerprint')
    if old_fp != new_fp:
        validate_assessment_header_transition(old, new, policy, check_current_code=check_current_code)
        new['config']['assessment_validator_fingerprint'] = old_fp
    for value in (old, new):
        value.pop('at_utc', None)
        value['config']['identity'].pop('profile_fingerprint', None)
        value['config']['cm23']['run_binding'].pop('local_plan')
        value['config']['cm23'].pop('code')
    if old != new:
        raise ValueError('Continuation native header changes identity or semantics')


def validate_assessment_header_transition(old, new, policy, *, check_current_code=True):
    """Verify one reviewed derived fingerprint caused solely by ledger code.

    Raw source pins and LF-normalized implementation digests are independent
    review facts. Neither one can be inferred from the other when CRLF differs.
    """
    old_config, new_config = old['config'], new['config']
    old_code = old_config['cm23']['run_binding']['local_plan']['manifest']['code']
    new_code = new_config['cm23']['run_binding']['local_plan']['manifest']['code']
    installed = package_version('jsonschema')
    executing_root = Path(__file__).resolve().parents[3]
    valid = []
    for rule in policy.get('header_contract_transitions', []):
        if (not isinstance(rule, dict) or set(rule) != {'version', 'validator_version', 'jsonschema_version', 'files'}
                or rule['version'] != ASSESSMENT_HEADER_VERSION
                or rule['validator_version'] != 'm4-assessment-validator-v2'
                or rule['jsonschema_version'] != installed
                or old_config.get('assessment_validator_version') != rule['validator_version']
                or new_config.get('assessment_validator_version') != rule['validator_version']
                or not isinstance(rule['files'], dict) or set(rule['files']) != set(ASSESSMENT_HEADER_FILES)):
            continue
        before, after = {}, {}
        accepted = True
        for name in ASSESSMENT_HEADER_FILES:
            record = rule['files'][name]
            path = 'pipeline_v2/agent_harness/' + name
            if (not isinstance(record, dict) or set(record) != {'from', 'to', 'from_normalized', 'to_normalized'}
                    or any(not isinstance(pin, str) or len(pin) != 64 or any(c not in '0123456789abcdef' for c in pin)
                           for pin in record.values())
                    or old_code.get(path) != record['from'] or new_code.get(path) != record['to']):
                accepted = False
                break
            for header in (old_config, new_config):
                pin = header['cm23']['code'].get(path)
                expected = record['from'] if header is old_config else record['to']
                if pin is not None and pin != expected:
                    accepted = False
            if name != 'ledger.py' and (record['from'] != record['to'] or record['from_normalized'] != record['to_normalized']):
                accepted = False
            if name == 'ledger.py' and (record['from'] == record['to'] or
                    {'from': record['from'], 'to': record['to']} not in policy['changes'].get(path, [])):
                accepted = False
            if check_current_code:
                raw = (executing_root / path).read_bytes()
                if sha256(raw).hexdigest() != record['to'] or sha256(raw.replace(b'\r\n', b'\n')).hexdigest() != record['to_normalized']:
                    accepted = False
            before[name], after[name] = record['from_normalized'], record['to_normalized']
        if (accepted and fingerprint([rule['validator_version'], installed, before]) == old_config['assessment_validator_fingerprint']
                and fingerprint([rule['validator_version'], installed, after]) == new_config['assessment_validator_fingerprint']):
            valid.append(rule)
    if len(valid) != 1:
        raise ValueError('Assessment validator derived header transition lacks one exact reviewed ledger-only recipe')
    return valid[0]


def validate_cache_bindings(current, historical, descriptor):
    old, new = deepcopy(historical), deepcopy(current)
    for key in ('code', 'cloud_runtime'):
        compatible_code(old.pop(key, {}), new.pop(key, {}), descriptor['compatibility'])
    if old != new:
        raise ValueError('Continuation changes physical helper or retrieval cache semantics')


def _settled_helpers(case):
    for folder in sorted((case / 'work/helper-rpc/calls').glob('*')):
        if not folder.is_dir():
            continue
        admission = storage.read(folder / 'admission.json')
        submission = {}
        try:
            submission = storage.read(folder / 'submission.json')
            receipt = storage.read(folder / 'receipt.json')
        except (OSError, ValueError, HarnessError) as exc:
            raise ValueError('Helper outcome requires reconciliation: request_id=' + str(admission.get('request_id'))
                             + ' call_id=' + str(submission.get('call_id')) + ' artifact=' + str(folder)) from exc
        if (receipt.get('status') != 'success' or not submission.get('call_id')
                or receipt.get('call_id') != submission['call_id']
                or receipt.get('request_id') != admission['request_id']
                or submission.get('request_id') != admission['request_id']
                or receipt.get('raw_sha256') != storage.digest(folder / 'raw.json')):
            raise ValueError('Helper outcome requires reconciliation: ' + str(folder))


def _controller_provenance(case, state):
    """Every admitted POST keeps its original attempt and received raw reply."""
    if state.verified_pre_provider_aborts or state.abandoned_controller_generations:
        raise ValueError('Checkpoint needs a reviewed error adapter for reconciled or abandoned controller generations')
    observed, manifests = {}, {}
    for request_id, admission in state.requests.items():
        manifest_path = _contained(case / 'work/native/session', admission['cm_manifest_path'])
        manifest = json.loads(manifest_path.read_bytes())
        if (fingerprint(manifest) != admission['cm_manifest_sha256']
                or manifest.get('request_id') != request_id
                or manifest['payload_sha256'] != sha256(admission['payload'].encode()).hexdigest()
                or manifest['schema_sha256'] != fingerprint(manifest['schema'])
                or manifest['excerpts_sha256'] != fingerprint(admission['excerpts'])):
            raise ValueError('Controller native manifest binding differs: ' + request_id)
        manifests[request_id] = manifest
    for folder in sorted((case / 'work/native/openrouter_requests').glob('*')):
        if not folder.is_dir():
            continue
        attempt = json.loads((folder / 'attempt.json').read_bytes())
        request_id = attempt.get('request_id')
        if request_id not in state.requests or fingerprint(attempt.get('body')) != attempt.get('body_sha256'):
            raise ValueError('Controller attempt binding differs: ' + str(folder))
        manifest = manifests[request_id]
        if (attempt.get('payload_sha256') != manifest['payload_sha256']
                or attempt.get('schema_sha256') != manifest['schema_sha256']
                or attempt['body'].get('response_format', {}).get('json_schema', {}).get('schema') != manifest['schema']):
            raise ValueError('Controller attempt differs from native manifest: ' + request_id)
        index = attempt.get('retry_index', 0)
        expected_name = request_id + ('-retry' + str(index) if index else '')
        if type(index) is not int or index < 0 or folder.name != expected_name:
            raise ValueError('Controller retry identity differs: ' + str(folder))
        response = json.loads((folder / 'response.json').read_bytes())
        if type(response.get('status_code')) is not int or not isinstance(response.get('body'), str):
            raise ValueError('Controller outcome is unreadable: ' + str(folder))
        observed.setdefault(request_id, []).append(index)
    excluded = set(state.verified_pre_provider_aborts) | set(state.abandoned_controller_generations)
    for request_id in state.requests:
        indices = sorted(observed.get(request_id, []))
        if request_id not in excluded and (not indices or indices != list(range(len(indices)))):
            raise ValueError('Controller attempt/response provenance missing: ' + request_id)


def classify(root, directory, manifest=None):
    """Classify the sealed sequence; cost unknown is retained, not resubmitted."""
    directory = Path(directory)
    manifest = manifest or train_run.read_run(directory)
    if train_run._runtime_status(directory / 'STATUS.json').get('artifact_error'):
        raise ValueError('Unreadable run runtime status: ' + str(directory / 'STATUS.json'))
    completed, active, unseen, baseline, recovery = {}, None, False, [], None
    for row in manifest['cases']:
        relative = row['run_relative']
        case = resolve_case(directory, row, manifest).directory
        if train_run._runtime_status(case / 'STATUS.json').get('artifact_error'):
            raise ValueError('Unreadable query case runtime status: ' + row['query_id'])
        result = train_run._saved_result(directory, row)
        native = events(case)
        state = RunState(native)
        _settled_helpers(case)
        if state.in_flight or state.active_action or state.pending_action:
            raise ValueError('Unsettled query case ' + row['query_id'] + ': ' + json.dumps({
                'request': state.in_flight, 'action': state.active_action, 'pending': state.pending_action}, default=str))
        usage = state.usage()
        if usage.get('unresolved_unknown_receipts', usage['unknown_receipts']):
            raise ValueError('Unknown controller outcome: ' + row['query_id'])
        _controller_provenance(case, state)
        usage = {'query_id': row['query_id'], 'native': state.usage(), 'event_count': len(native), **_compact_usage(case)}
        baseline.append(usage)
        receipt = state.last_receipt or {}
        from . import response_schema_recovery
        if ((manifest.get('migration') or {}).get('response_schema_recovery')
                or (manifest.get('migration') or {}).get('inherited_recovery_authorities')):
            if response_schema_recovery.continuation_allowed(state, manifest['migration']):
                if active or unseen or result is not None:
                    raise ValueError('Authorized recovery is outside its sequential active query case')
                active = relative
                continue
        if response_schema_recovery.rejected(receipt):
            if active or unseen:
                raise ValueError('Response recovery is outside the sequential query case prefix: ' + row['query_id'])
            try:
                recovery = response_schema_recovery.inspect(case, native, result)
            except (OSError, ValueError, KeyError, TypeError, HarnessError) as exc:
                raise ValueError('Response recovery BLOCKED query_case=' + row['query_id'] +
                    ' request_id=' + str(receipt.get('request_id')) +
                    ' call_id=' + str((receipt.get('transport_metadata') or {}).get('call_id')) +
                    ' checkpoint=' + str(case / 'work/native/session/events.sqlite3') + ': ' + str(exc)) from exc
            active = relative
            continue
        if result is not None:
            summary = train_run.summarize_case(row, result)
            if summary['status'] not in ('COMPLETE', 'ACCEPTED_PARTIAL') or active or unseen:
                raise ValueError('Terminal query case is incomplete or outside sequential prefix: ' + row['query_id'])
            validate_terminal_state(row, result, state)
            completed[relative] = storage.read(case / 'PLAN.json')
        elif len(native) > 1:
            if active or unseen or state.final:
                raise ValueError('Multiple active or terminal unreconciled query cases: ' + row['query_id'])
            receipt = state.last_receipt or {}
            if (receipt.get('status') != 'success' or receipt.get('received_response') is not True
                    or receipt.get('schema_validation') != 'passed' or receipt.get('telemetry_error')):
                raise ValueError('Checkpoint needs a reviewed error adapter: ' + row['query_id'])
            active = relative
        else:
            unseen = True
    return {'completed_plans': completed, 'active_case': active, 'baseline': baseline,
            **({'response_schema_recovery': recovery} if recovery else {}),
            'terminal': len(completed) == len(manifest['cases'])}


def _compact_usage(case):
    value = train_run._durable_usage(case)
    cost = value['active_case_cost']
    cost.pop('rows', None)
    cost['receipt_directory'] = str(case / 'work/native/openrouter_requests')
    value['helper_receipt_directory'] = str(case / 'work/helper-rpc')
    return value


def _validate_ancestor(root, source, manifest):
    if manifest.get('migration'):
        validate_import(root, source, manifest, check_current_code=False)
    elif manifest.get('source_context_recovery'):
        from .source_context_recovery import validate_import as validate
        validate(root, source, manifest, check_current_code=False)
    elif manifest.get('schema_recovery'):
        from .schema_recovery import validate_import as validate
        validate(root, source, manifest, check_current_code=False)


def _fence(proof):
    return {'version': VERSION, 'target_directory': proof['target_directory'], 'descriptor_sha256': fingerprint(proof)}


def validate_import(root, directory, manifest=None, require_fence=True, check_current_code=True, verification=None):
    with windows_io.extended_path_io():
        return _validate_import(root, directory, manifest, require_fence, check_current_code, verification)


def _validate_import(root, directory, manifest=None, require_fence=True, check_current_code=True, verification=None):
    if verification is not None:
        return verification.guard(root, directory, manifest=manifest, require_fence=require_fence)
    root, directory = Path(root).resolve(), Path(directory).resolve()
    manifest = manifest or train_run.read_run(directory)
    proof = manifest['migration']
    if proof.get('version') != VERSION or proof['target_directory'] != str(directory):
        raise ValueError('Invalid generic continuation descriptor')
    source = train_run.run_path(root, proof['source_directory'])
    parent = train_run.read_run(source)
    source_reader, target_reader = RunArtifacts(source, parent), RunArtifacts(directory, manifest)
    verified_files = {}
    def verify_file(path, expected):
        path = Path(path).resolve()
        info = path.stat()
        identity = (info.st_size, info.st_mtime_ns, info.st_ctime_ns, info.st_ino)
        cached = verified_files.get(path)
        actual = cached[1] if cached and cached[0] == identity else storage.digest(path)
        if actual != expected:
            raise ValueError('Continuation immutable artifact differs: ' + str(path))
        verified_files[path] = (identity, actual)
    mode = proof.get('storage_mode', 'copy')
    if mode not in ('copy', 'reference') or (mode == 'copy' and proof.get('completed_references')):
        raise ValueError('Invalid continuation artifact storage mode')
    if parent['selection'] != manifest['selection'] or storage.digest(source / 'RUN.json') != proof['source_run_sha256']:
        raise ValueError('Continuation source identity or query case sequence differs')
    _validate_ancestor(root, source, parent)
    for name, pin in proof['source_files'].items():
        verify_file(source_reader.path(name, verify=False), pin)
    if check_current_code and train_run._drift(root, manifest):
        raise ValueError('Continuation target runtime/input drift')
    if require_fence and storage.read(source / FENCE) != _fence(proof):
        raise ValueError('Continuation source fence differs')
    for relative in proof['completed_plans']:
        row = next(row for row in manifest['cases'] if row['run_relative'] == relative)
        resolved = target_reader.case(row)
        if relative in proof.get('completed_references', {}):
            resolved.validate(verifier=verify_file)
        for name, pin in proof['source_files'].items():
            if name.startswith(relative + '/'):
                verify_file(target_reader.path(name, verify=False), pin)
    active = proof['active_case']
    if active:
        old, new = events(source / active), events(directory / active)
        from .response_schema_recovery import inherited_authorities
        if proof.get('inherited_recovery_authorities', {}) != inherited_authorities(parent, old):
            raise ValueError('Continuation inherited recovery authority chain differs')
        count = proof['event_count']
        if fingerprint(old) != proof['source_events_sha256'] or len(new) < count or new[1:count] != old[1:]:
            raise ValueError('Continuation inherited ledger prefix differs')
        compatible_header(old[0], new[0], proof['compatibility'], check_current_code=check_current_code)
        marker = storage.read(directory / 'MIGRATION_IMPORTED.json')
        expected_marker = import_marker(proof, new)
        if marker != expected_marker:
            raise ValueError('Continuation import marker differs')
        if RunState(new[:count]).usage() != proof['usage']:
            raise ValueError('Continuation inherited usage differs')
        if proof.get('response_schema_recovery'):
            from . import response_schema_recovery
            original_result = train_run._saved_result(source, next(row for row in parent['cases'] if row['run_relative'] == active))
            if response_schema_recovery.inspect(source / active, old, original_result) != proof['response_schema_recovery']:
                raise ValueError('Continuation parser recovery source evidence differs')
            response_schema_recovery.validate_descriptor(proof)
            RunState(new[:count + 1])
        for name, pin in proof['source_files'].items():
            if not name.startswith(active + '/work/') or name.endswith('events.sqlite3'):
                continue
            child = _contained(directory, name)
            if name in proof['append_sizes']:
                with child.open('rb') as stream:
                    actual = sha256(stream.read(proof['append_sizes'][name])).hexdigest()
            else:
                actual = storage.digest(child)
            if actual != pin:
                raise ValueError('Continuation inherited work differs: ' + name)
    return proof


def _response(target, manifest):
    current = []
    for row in manifest['cases']:
        resolved = resolve_case(target, row, manifest)
        if row['run_relative'] in manifest['migration']['completed_plans']:
            result = train_run._saved_result(target, row)
            audit = next((entry for entry in manifest['migration'].get('baseline', []) if entry['query_id'] == row['query_id']), {})
            current.append({'query_id': row['query_id'], 'status': train_run.summarize_case(row, result)['status'],
                            'native_usage': result['state'].get('usage'), 'next_request_ordinal': None,
                            'request_in_flight': False, 'action_in_flight': False,
                            'controller_api_cost': {key: value for key, value in audit.get('active_case_cost', {}).items() if key != 'rows'},
                            'helpers': audit.get('active_case_helpers'),
                            'recorded_controller_api_cost': {key: value for key, value in result.get('controller_api_cost', {}).items() if key != 'rows'},
                            'receipt_directory': str(resolved.directory / 'work/native/openrouter_requests')})
            continue
        state = RunState(events(resolved.directory))
        current.append({'query_id': row['query_id'], 'native_usage': state.usage(),
                        'event_count': state.last_event_seq,
                        'last_request_id': (state.last_receipt or {}).get('request_id'),
                        'next_request_ordinal': len(state.requests) + 1 if not state.final else None,
                        'request_in_flight': bool(state.in_flight), 'action_in_flight': bool(state.active_action),
                        **_compact_usage(resolved.directory)})
    proof = manifest['migration']
    active_path = target / proof['active_case'] if proof['active_case'] else None
    active_plan = storage.read(active_path / 'PLAN.json') if active_path else {}
    from pipeline_v2.experiments.context_manager_v2.live import run_loop
    loop_parameters = signature(run_loop).parameters
    return {'status': 'PREPARED_CONTINUATION', 'name': target.name, 'run': str(target),
            'resume_command': './.venv/Scripts/python.exe -B -m pipeline_v2.run resume --run ' + target.name,
            'pause_command': './.venv/Scripts/python.exe -B -m pipeline_v2.run pause --run ' + target.name,
            'evaluate_command': './.venv/Scripts/python.exe -B -m pipeline_v2.run evaluate --run ' + target.name,
            'rehearsal': require_ready(target, manifest), 'current_position': current,
            'storage_mode': proof.get('storage_mode', 'copy'), 'reference_dependencies': dependencies(manifest),
            'accounting_scope': proof.get('accounting_scope', 'selected_named_run_durable_receipts'),
            'required_runs': required_runs(target, manifest),
            'log_root': str(target / 'logs'),
            'active_artifacts': {name: str(active_path / relative) if active_path else None for name, relative in {
                'checkpoint': 'work/checkpoints.jsonl', 'trace': 'work/native/trace.jsonl',
                'ledger': 'work/native/session/events.sqlite3', 'controller_receipts': 'work/native/openrouter_requests',
                'helper_receipts': 'work/helper-rpc'}.items()},
            'guard': {'mode': active_plan.get('options', {}).get('loop_guard_mode'),
                      'cycle_limit': loop_parameters['cycle_limit'].default,
                      'no_progress_limit': loop_parameters['no_progress_limit'].default},
            'controller_caps': active_plan.get('settings', {}).get('budget', {}),
            'controller_cost_cap_usd': active_plan.get('effective_controller', {}).get('transport', {}).get('max_cost_usd'),
            'helper_caps': runner.helper_limits(),
            'operational_limits': active_plan.get('operational_limits'),
            'preparation_progress': str(target.parent.parent / 'cm4-prepare-transactions' / target.name / 'progress.json'),
            'provider_calls': 0, 'modal_calls': 0}


def require_ready(directory, manifest):
    value = storage.read(Path(directory) / 'MIGRATION_READY.json')
    if value.get('status') != 'PASS_OFFLINE_READY' or value.get('descriptor_sha256') != fingerprint(manifest['migration']):
        raise ValueError('Continuation readiness identity differs')
    if manifest['migration'].get('response_schema_recovery'):
        marker = storage.read(Path(directory) / 'MIGRATION_IMPORTED.json')
        if (value.get('source_prefix_count') != manifest['migration']['event_count']
                or value.get('recovered_head_count') != marker.get('recovered_head_count')
                or value.get('recovered_head_sha256') != marker.get('recovered_head_sha256')):
            raise ValueError('Continuation readiness recovered head differs')
    return value


def build_descriptor(root, source, parent, classified, policy, code, *, storage_mode='copy', inventory=None):
    """Build checkpoint facts under caller-held source/case writer locks.

    The caller supplies a target_directory afterwards. An optional inventory
    from a historical sealed checkpoint is verified through the same logical
    artifact resolver. No fence, target or inference is created here.
    """
    root, source = Path(root).resolve(), Path(source).resolve()
    if storage_mode not in ('copy', 'reference'):
        raise ValueError('Invalid continuation storage mode')
    active = classified['active_case']
    source_reader = RunArtifacts(source, parent)
    native = events(source / active) if active else []
    if inventory is None:
        inventory = {'RUN.json': storage.digest(source / 'RUN.json'), 'RUN.json.sha256': storage.digest(source / 'RUN.json.sha256')}
        for relative in [*classified['completed_plans'], *([active] if active else [])]:
            row = next(row for row in parent['cases'] if row['run_relative'] == relative)
            physical = source_reader.case(row).directory
            tree = _tree_root(physical)
            for path in sorted(tree.rglob('*')):
                if path.is_symlink() or (hasattr(path, 'is_junction') and path.is_junction()):
                    raise ValueError('Continuation cannot inherit a filesystem link: ' + str(path))
                if path.is_file() and not _lock_artifact(path.name):
                    inventory[relative + '/' + path.relative_to(tree).as_posix()] = storage.digest(path)
    else:
        inventory = dict(inventory)
        for name, pin in inventory.items():
            if storage.digest(source_reader.path(name, verify=False)) != pin:
                raise ValueError('Continuation source inventory differs: ' + name)
        if not {'RUN.json', 'RUN.json.sha256'} <= set(inventory):
            raise ValueError('Continuation source inventory lacks its run identity')
    historical_bindings = []
    if active:
        for path in sorted((source / active / 'work/waves').glob('*/plan.json')):
            binding = storage.read(path)['bindings']
            if binding not in historical_bindings:
                historical_bindings.append(binding)
    descriptor = {'version': VERSION, 'source_directory': str(source),
            'source_run_sha256': inventory['RUN.json'], 'source_files': inventory,
            'completed_plans': classified['completed_plans'], 'active_case': active,
            'event_count': len(native), 'source_events_sha256': fingerprint(native),
            'usage': RunState(native).usage(), 'baseline': classified['baseline'],
            'accounting_scope': 'selected_named_run_durable_receipts',
            'helper_bindings': historical_bindings,
            'original_case_code': storage.read(source / active / 'PLAN.json')['manifest']['code'] if active else {},
            'compatibility': policy, 'reviewed_code': code, 'storage_mode': storage_mode,
            'completed_references': {relative: make_reference(root, source,
                next(row for row in parent['cases'] if row['run_relative'] == relative), parent)
                for relative in classified['completed_plans']} if storage_mode == 'reference' else {},
            'append_sizes': {name: source_reader.path(name, verify=False).stat().st_size for name in inventory
                             if name.endswith(('work/checkpoints.jsonl', 'work/native/trace.jsonl'))}}
    if classified.get('response_schema_recovery'):
        descriptor['response_schema_recovery'] = deepcopy(classified['response_schema_recovery'])
        from .response_schema_recovery import validate_descriptor
        validate_descriptor(descriptor)
    from .response_schema_recovery import inherited_authorities
    authorities = inherited_authorities(parent, native)
    if authorities:
        descriptor['inherited_recovery_authorities'] = authorities
    return descriptor


def recovered_head_count(proof):
    return proof['event_count'] + (1 if proof.get('response_schema_recovery') else 0)


def import_marker(proof, native):
    count = proof['event_count']
    marker = {'descriptor_sha256': fingerprint(proof), 'prefix_sha256': fingerprint(native[:count])}
    if proof.get('response_schema_recovery'):
        if len(native) < count + 1:
            raise ValueError('Continuation recovery event is missing')
        marker.update(recovered_head_count=count + 1, recovered_head_sha256=fingerprint(native[:count + 1]),
                      recovery_event_sha256=fingerprint(native[count]))
    return marker


def verification_session(root, directory, manifest, lease, *, require_fence=True):
    from .verification import VerificationSession
    files, visited = set(), set()
    def collect(current, value, *, target=False):
        current = Path(current).resolve()
        if current in visited:
            return
        visited.add(current)
        files.update({current / 'RUN.json', current / 'RUN.json.sha256'})
        for marker in ('SCHEMA_CONTINUATION_TARGET.json', 'CONTEXT_IMPORTED.json', 'SCHEMA_IMPORTED.json'):
            path = current / marker
            if path.exists():
                files.update({path, path.with_name(path.name + '.sha256')})
        history = value.get('migration') or value.get('source_context_recovery') or value.get('schema_recovery')
        if history:
            source = train_run.run_path(root, history['source_directory'])
            parent = train_run.read_run(source, validate_plans=False)
            reader = RunArtifacts(source, parent)
            for name in history['source_files']:
                files.add(reader.path(name, verify=False))
            collect(source, parent)
            if target:
                own = RunArtifacts(current, value)
                active = history.get('active_case')
                for name in history['source_files']:
                    completed = any(name.startswith(relative + '/') for relative in history.get('completed_plans', {}))
                    immutable_work = bool(active and name.startswith(active + '/work/') and
                        not name.endswith(('events.sqlite3', 'checkpoints.jsonl', 'trace.jsonl')))
                    if completed or immutable_work:
                        files.add(own.path(name, verify=False))
        for reference in (value.get('migration') or {}).get('completed_references', {}).values():
            owner = Path(root) / reference['source_run']
            files.update({owner / 'RUN.json', owner / 'RUN.json.sha256'})
    collect(directory, manifest, target=True)
    return VerificationSession(root, directory, manifest, lease,
        lambda: validate_import(root, directory, manifest, require_fence=require_fence),
        identity_files=files, require_fence=require_fence)


def migrate(root, run, *, compatibility=None, storage_mode='copy'):
    root = Path(root).resolve()
    source = train_run.run_path(root, run)
    if storage_mode not in ('copy', 'reference'):
        raise ValueError('Continuation storage mode must be copy or reference')
    train_run._require_runtime_checkout(root)
    with windows_io.extended_path_io(), runner.writer_lock(source), ExitStack() as locks:
        parent = train_run.read_run(source)
        for row in parent['cases']:
            if row['run_relative'] in (parent.get('migration') or {}).get('completed_references', {}):
                resolve_case(source, row, parent, validate=True)
                continue
            case = source / row['run_relative']
            if not (case / 'PLAN.json').exists():
                # The named-run lock serializes preparation of future query
                # cases. Creating a case writer lock here would leave a file
                # behind and make plans.prepare reject its nonempty directory.
                if (case / 'work').exists():
                    raise ValueError('Uninitialized query case has work requiring reconciliation: ' + row['query_id'])
                continue
            locks.enter_context(runner.writer_lock(case))
            if (case / 'work/native/session/events.sqlite3').exists():
                locks.enter_context(_ledger_writer_lock(case))
            if (case / 'work/helper-rpc').exists():
                from pipeline_v2.experiments.cm4_modal_runtime.compute.journal import RPCJournal
                locks.enter_context(RPCJournal(case / 'work/helper-rpc', {
                    'embedding': {'max_requests': None}, 'reranker': {'max_requests': None}}, allow_unlimited=True).lock())
            for suffix in ('-wal', '-journal'):
                sidecar = case / ('work/native/session/events.sqlite3' + suffix)
                if sidecar.exists() and sidecar.stat().st_size:
                    raise ValueError('Continuation requires a settled SQLite base file; nonempty ledger sidecar: ' + str(sidecar))
        # An existing fence is authoritative even if this checkout has changed.
        # Ready children may already have new requests; never replay their journal.
        saved_fence, torn_fence = None, False
        fence_path = source / FENCE
        if fence_path.exists() or fence_path.with_name(FENCE + '.sha256').exists():
            try:
                saved_fence = storage.read(fence_path)
            except (OSError, ValueError, HarnessError):
                torn_fence = True
            else:
                target = train_run.run_path(root, saved_fence['target_directory'])
                with runner.writer_lock(target):
                    if (target / 'RUN.json').exists():
                        manifest = train_run.read_run(target)
                        if not manifest.get('migration'):
                            raise ValueError('Source already fenced to a legacy continuation: ' + target.name)
                        if (target / 'MIGRATION_READY.json').exists():
                            try:
                                ready = storage.read(target / 'MIGRATION_READY.json')
                            except (OSError, ValueError, HarnessError):
                                pass  # A recorded journal intent must repair it below.
                            else:
                                if (ready.get('status') != 'PASS_OFFLINE_READY'
                                        or ready.get('descriptor_sha256') != fingerprint(manifest['migration'])):
                                    raise ValueError('Continuation readiness identity differs')
                                validate_import(root, target, manifest)
                                return _response(target, manifest)
        _validate_ancestor(root, source, parent)
        classified = classify(root, source, parent)
        if classified['terminal']:
            if (source / 'RUN_RESULT.json').exists():
                return {**storage.read(source / 'RUN_RESULT.json'), 'provider_calls': 0, 'modal_calls': 0}
            summaries = [train_run.summarize_case(row, train_run._saved_result(source, row)) for row in parent['cases']]
            return {'status': 'COMPLETE_WITH_PARTIAL' if any(row['status'] == 'ACCEPTED_PARTIAL' for row in summaries) else 'COMPLETE',
                    'run': str(source), 'cases': summaries, 'baseline': classified['baseline'], 'provider_calls': 0, 'modal_calls': 0}
        if not train_run._drift(root, parent) and not (saved_fence or torn_fence) and not classified.get('response_schema_recovery'):
            return {'status': 'RESUME_COMPATIBLE', 'name': source.name,
                    'resume_command': './.venv/Scripts/python.exe -B -m pipeline_v2.run resume --run ' + source.name,
                    'provider_calls': 0, 'modal_calls': 0}
        policy = read_policy(root, compatibility)
        entry, bindings, inputs, code = train_run._runtime_inputs(root, parent['config_path'], parent['helper_bindings'])
        if entry != parent['entry'] or bindings != parent['helper_bindings']:
            raise ValueError('Continuation changes runtime entry or helpers')
        for name, pin in parent['input_pins'].items():
            if storage.digest(_contained(root, name)) != pin:
                raise ValueError('Continuation input/configuration drift: ' + name)
        for row in parent['cases']:
            path = _contained(root, 'data/task1_train_files_2026/cases/' + row['query_id'])
            if storage.digest(path) != row['source_sha256'] or path.stat().st_size != row['bytes']:
                raise ValueError('Continuation query case source drift: ' + row['query_id'])
        if {**parent['selection']['input_pins'], **inputs} != parent['input_pins']:
            raise ValueError('Continuation changes sealed configuration or population inputs')
        compatible_code(parent['source_pins'], code, policy)
        proof = build_descriptor(root, source, parent, classified, policy, code, storage_mode=storage_mode)
        active, native = proof['active_case'], events(source / proof['active_case']) if proof['active_case'] else []
        identity = fingerprint(proof)
        target = train_run.run_path(root, 'continue-' + identity[:24])
        proof['target_directory'] = str(target)
        if saved_fence is not None and saved_fence != _fence(proof):
            raise ValueError('Source already fenced to a different continuation')
        transaction = root / 'cache/cm4-prepare-transactions' / target.name
        with runner.writer_lock(transaction), runner.writer_lock(target) as lease:
            copy_roots = [resolve_case(source, row, parent).directory for row in parent['cases']
                          if row['run_relative'] in classified['completed_plans']]
            journal = PreparationJournal(transaction, source, target, proof, allowed_copy_roots=copy_roots)
            try:
                if torn_fence:
                    intent = journal.db.execute('SELECT raw FROM writes WHERE path=? AND kind=?',
                                                (str(fence_path), 'sealed')).fetchone()
                    if not intent or json.loads(intent[0]) != _fence(proof):
                        raise ValueError('Torn source fence has no matching durable transaction intent')
                # Must check for new effects before replaying any old intent.
                if (target / 'RUN.json').exists() and active and len(events(target / active)) > recovered_head_count(proof):
                    raise ValueError('Unready continuation has new effects; reconcile target ' + target.name)
                journal.recover()
                with journaled_writes(journal):
                    return _materialize(root, source, target, parent, proof, journal, entry, bindings, inputs, code, lease=lease)
            finally:
                journal.close()


def _materialize(root, source, target, parent, proof, journal, entry, bindings, inputs, code, *, publish=True, lease=None):
    manifest = {'version': train_run.VERSION, 'root': str(root), 'directory': str(target), 'name': target.name,
                'selection': parent['selection'], 'cases': parent['cases'], 'config_path': parent['config_path'],
                'entry': entry, 'helper_bindings': bindings, 'source_pins': code,
                'input_pins': {**parent['selection']['input_pins'], **inputs},
                'scope': 'full_case_v1', 'schedule': 'sequential', 'max_parallel_cases': 1, 'migration': proof}
    storage.write(target / 'RUN.json', manifest)
    journal.progress(phase='copy_terminal', storage_mode=proof.get('storage_mode', 'copy'))
    source_reader = RunArtifacts(source, parent)
    for relative in proof['completed_plans']:
        if relative in proof.get('completed_references', {}):
            continue
        for name, pin in proof['source_files'].items():
            if name.startswith(relative + '/'):
                journal.copy_from(target / name, source_reader.path(name, verify=False), pin)
    active = proof['active_case']
    previews = []
    recovery_audit = None
    if active:
        case = target / active
        query_id = next(row['query_id'] for row in parent['cases'] if row['run_relative'] == active)
        if not (case / 'PLAN.json').exists():
            journal.progress(phase='prepare_plan', query_id=query_id)
            plans.prepare(root, case, query_id, config=parent['config_path'], bindings=bindings, history_source=proof)
        plan = storage.read(case / 'PLAN.json')
        compatible_plan(storage.read(source / active / 'PLAN.json'), plan, proof['compatibility'])
        if not (case / 'PREFLIGHT.json').exists():
            journal.progress(phase='preflight', query_id=query_id)
            runner.execute(root, case, mode='preflight', check_qdrant=False)
        with runner.writer_lock(case):
            journal.progress(phase='copy_active', query_id=query_id)
            for name, pin in proof['source_files'].items():
                if name.startswith(active + '/work/') and not name.endswith('events.sqlite3'):
                    journal.copy_from(target / name, source / name, pin)
            ledger = Ledger(case / 'work/native/session')
            journal.progress(phase='import', query_id=query_id)
            old = events(source / active)
            with ledger.writer() as db:
                current = ledger.read(db)
                compatible_header(old[0], current[0], proof['compatibility'])
                if len(current) > recovered_head_count(proof) or current[1:min(len(current), len(old))] != old[1:len(current)]:
                    raise ValueError('Continuation target has conflicting or new effects')
                with closing(sqlite3.connect((source / active / 'work/native/session/events.sqlite3').resolve().as_uri() + '?mode=ro', uri=True)) as reader:
                    records = reader.execute('SELECT seq,record FROM events WHERE seq > ? ORDER BY seq', (len(current),)).fetchall()
                with db:
                    db.executemany('INSERT INTO events(seq,record) VALUES (?,?)', records)
                imported = ledger.read(db)
                if proof.get('response_schema_recovery'):
                    from .response_schema_recovery import append_recovery
                    journal.progress(phase='append_recovery', query_id=query_id)
                    imported = append_recovery(ledger, db, proof)
            storage.write(target / 'MIGRATION_IMPORTED.json', import_marker(proof, imported))
            if proof.get('response_schema_recovery'):
                from .response_schema_recovery import audit_recovery
                recovery_audit = audit_recovery(proof, old, imported)
                storage.write(target / 'RESPONSE_SCHEMA_RECOVERY_AUDIT.json', recovery_audit)
            with ExitStack() as validation_scope:
                verified = validation_scope.enter_context(verification_session(root, target, manifest, lease,
                    require_fence=False)) if lease is not None else None
                for index in range(2):
                    journal.progress(phase='preview' if index == 0 else 'reopen', query_id=query_id)
                    with runner.runtime(root, case, plan, recovery_rehearsal=True, verification=verified) as (engine, transport, cache, checkpoint):
                        before = engine.state().usage()
                        preview = engine.prepare(admit=False)
                        if preview.get('status') != 'ready' or engine.state().usage() != before or len(engine.events()) != recovered_head_count(proof):
                            raise ValueError('Continuation next request is not ready without admission')
                        previews.append(preview['manifest']['request_id'])
                if verified is not None:
                    validate_import(root, target, manifest, require_fence=False, verification=verified)
            if previews[0] != previews[1] or before != proof['usage']:
                raise ValueError('Continuation preview changed after reopen')
    if lease is None or not active:
        validate_import(root, target, manifest, require_fence=False)
    if not publish:
        journal.progress(phase='offline_rehearsal_complete')
        return {'status': 'PASS_OFFLINE_REHEARSAL_UNFENCED', 'run': str(target),
                'request_id': previews[0] if previews else None, 'native_usage': proof['usage'],
                **({'recovery_audit': recovery_audit, 'preview_request_ids': previews} if recovery_audit else {}),
                'baseline': proof['baseline'], 'provider_calls': 0, 'modal_calls': 0}
    storage.write(source / FENCE, _fence(proof))
    train_run.write_status(target, 'PREPARED', run_relative=active,
                           query_id=next((row['query_id'] for row in manifest['cases'] if row['run_relative'] == active), None),
                           detail='offline_migration_ready', storage_mode=proof.get('storage_mode', 'copy'))
    storage.write(target / 'MIGRATION_READY.json', {'status': 'PASS_OFFLINE_READY', 'descriptor_sha256': fingerprint(proof),
                  'request_id': previews[0] if previews else None, 'native_usage': proof['usage'],
                  **({'source_prefix_count': proof['event_count'], 'recovered_head_count': recovered_head_count(proof),
                      'recovered_head_sha256': fingerprint(events(target / active)[:recovered_head_count(proof)]),
                      'preview_request_ids': previews, 'recovery_audit': str(target / 'RESPONSE_SCHEMA_RECOVERY_AUDIT.json')}
                     if proof.get('response_schema_recovery') else {}),
                  'baseline': proof['baseline'], 'provider_calls': 0, 'modal_calls': 0})
    if storage.read(source / FENCE) != _fence(proof):
        raise ValueError('Published continuation fence differs')
    require_ready(target, manifest)
    journal.progress(phase='ready')
    return _response(target, manifest)
