"""Named sequential train-query runs over sealed local CM4 case plans."""
from contextlib import redirect_stderr, redirect_stdout, ExitStack
from copy import deepcopy
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.configuration import profile_closure
from pipeline_v2.m0 import case_id
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.experiments.cm4_modal_runtime.source_closure import source_closure
from . import plan as plans, runner, windows_io
from .case_artifacts import resolve_case
from .__main__ import credentials
from .campaign import summarize_case
from .provider_wait import write_status


VERSION = 'cm4-local-train-run-v1'
M0 = 'pipeline_v2/artifacts/m0_20261105_v2'
RUNS = 'cache/cm4-runs'
NAME = re.compile(r'[a-zA-Z0-9][a-zA-Z0-9_-]{0,63}')
RESERVED = {'CON', 'PRN', 'AUX', 'NUL', *(f'COM{i}' for i in range(1, 10)),
            *(f'LPT{i}' for i in range(1, 10))}


def run_path(root, run):
    root = Path(root).resolve()
    base = root / RUNS
    value = Path(run)
    directory = (value if value.is_absolute() else
                 root / value if len(value.parts) > 1 else base / value).resolve()
    if (directory.parent != base or not NAME.fullmatch(directory.name)
            or directory.name.upper() in RESERVED or directory.is_symlink()):
        raise ValueError('Run must have a valid dedicated name below ' + RUNS)
    return directory


def _read_population(root):
    directory = root / M0
    seal_path = directory / 'seal.json'
    seal = json.loads(seal_path.read_bytes())
    records = {}
    pins = {M0 + '/seal.json': storage.digest(seal_path)}
    for name in ('cohort.json', 'inventory.json'):
        path = directory / name
        raw = path.read_bytes()
        record = seal['files'][name]
        if len(raw) != record['byte_length'] or sha256(raw).hexdigest() != record['sha256']:
            raise ValueError('M0 population artifact differs from seal ' + name)
        records[name] = json.loads(raw)
        pins[M0 + '/' + name] = record['sha256']
    cohort, inventory = records['cohort.json'], records['inventory.json']
    eligible = [case_id(value) for value in cohort['eligible_query_ids']]
    excluded = [case_id(row['case_id']) for row in cohort['excluded_queries']]
    population = eligible + excluded
    if len(population) != len(set(population)):
        raise ValueError('M0 query population has duplicate or overlapping IDs')
    sources = {row['case_id']: row for row in inventory['sources']}
    if len(sources) != len(inventory['sources']) or not set(population) <= set(sources):
        raise ValueError('M0 query population is inconsistent with corpus inventory')
    return sorted(population), sources, pins


def select_queries(root, *, query=None, queries=None, query_file=None, all_queries=False):
    root = Path(root).resolve()
    modes = sum((query is not None, queries is not None, query_file is not None, bool(all_queries)))
    if modes != 1:
        raise ValueError('Choose one query selection option')
    population, sources, pins = _read_population(root)
    if all_queries:
        selected = population
    else:
        if query_file is not None:
            path = Path(query_file)
            if not path.is_absolute():
                path = root / path
            text = path.read_text(encoding='utf-8-sig')
            values = json.loads(text) if text.lstrip().startswith('[') else text.split()
            if not isinstance(values, list):
                raise ValueError('Query file must contain a JSON list or query IDs')
        else:
            values = [query] if query is not None else queries
            if isinstance(values, str):
                values = [values]
        if any(not isinstance(value, str) for value in values):
            raise ValueError('Query IDs must be strings')
        selected = list(dict.fromkeys(case_id(part) for value in values for part in value.split(',') if part))
        if not selected:
            raise ValueError('Query selection must be nonempty')
        if not set(selected) <= set(population):
            raise ValueError('Selected query case is outside the M0 train query population')
    cases = []
    for index, query_id in enumerate(selected, 1):
        record = sources[query_id]
        relative = 'data/task1_train_files_2026/cases/' + query_id
        path = root / relative
        if (record['path'] != relative or path.is_symlink()
                or storage.digest(path) != record['sha256']
                or path.stat().st_size != record['byte_length']):
            raise ValueError('Query case source differs from M0 inventory ' + query_id)
        cases.append({'query_id': query_id, 'source_sha256': record['sha256'],
                      'bytes': record['byte_length'],
                      'run_relative': f'cases/{index:04d}-{Path(query_id).stem}'})
    return {'query_ids': selected, 'population_count': len(population),
            'population_sha256': fingerprint(population), 'input_pins': pins, 'cases': cases}


def _runtime_inputs(root, config, bindings):
    entry = plans._entry(root, config)
    if entry.get('acceptance_scope') != 'full_case_v1':
        raise ValueError('Train runs require a full-case runtime entry')
    if bindings is None:
        bindings = json.loads((root / 'cache/HELPER_BINDINGS.json').read_bytes())
    from pipeline_v2.configuration import load_configuration
    snapshot = load_configuration(root, config=entry['configuration']).snapshot()
    if 'compact_survey' in entry:
        from pipeline_v2.experiments.context_manager_v2.compact_survey.runtime import validate_effective
        validate_effective(snapshot)
    _, bound = plans.helper_bindings(snapshot, bindings, root)
    if not bound:
        raise ValueError('Train runs require explicit helper bindings')
    pins = profile_closure(root, entry['configuration'])
    pins[config] = storage.digest(root / config)
    code = source_closure(root, entries=('pipeline_v2.run',
                                         'pipeline_v2.experiments.cm4_local_runtime.train_run'))
    return entry, bindings, pins, {name: storage.digest(root / name) for name in sorted(code)}


def _runtime_checkout_matches(root):
    executing_root = Path(__file__).resolve().parents[3]
    entries = ('pipeline_v2.run', 'pipeline_v2.experiments.cm4_local_runtime.train_run')
    current = source_closure(executing_root, entries=entries)
    target = source_closure(root, entries=entries)
    return bool(current) and current == target and all(
        storage.digest(executing_root / name) == storage.digest(root / name) for name in current)


def _require_runtime_checkout(root):
    if not _runtime_checkout_matches(root):
        raise ValueError('Execution root must contain the exact running CLI and runtime checkout')


def create_run(root, name, selection, *, config=plans.RECOVERY_ENTRY, bindings=None, dry_run=False, schema_recovery=None, source_context_recovery=None):
    root = Path(root).resolve()
    if not isinstance(name, str) or not NAME.fullmatch(name) or name.upper() in RESERVED:
        raise ValueError('Invalid run name')
    entry, bindings, config_pins, code = _runtime_inputs(root, config, bindings)
    compact = 'compact_survey' in entry
    if name == 'auto':
        prefix = 'compact-survey-' if compact else 'train-'
        name = prefix + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid4().hex[:8]
    directory = run_path(root, name)
    if compact:
        if schema_recovery is not None or source_context_recovery is not None:
            raise ValueError('Compact survey cannot inherit a legacy campaign')
        from pipeline_v2.experiments.context_manager_v2.compact_survey.runtime import enforce_isolation
        enforce_isolation(root, directory, run_name=name)
    value = {'version': VERSION, 'root': str(root), 'directory': str(directory), 'name': name,
             'selection': selection, 'cases': selection['cases'], 'config_path': config,
             'entry': entry, 'helper_bindings': bindings, 'source_pins': code,
             'input_pins': {**selection['input_pins'], **config_pins},
             'scope': 'full_case_v1', 'schedule': 'sequential', 'max_parallel_cases': 1}
    if schema_recovery is not None:
        value['schema_recovery'] = deepcopy(schema_recovery)
    if source_context_recovery is not None:
        value['source_context_recovery'] = deepcopy(source_context_recovery)
    if directory.exists():
        raise ValueError('Run name already exists, use resume for the saved run')
    if dry_run:
        return {**value, 'status': 'DRY_RUN', 'provider_calls': 0, 'modal_calls': 0,
                'runtime_checkout_compatible': _runtime_checkout_matches(root)}
    _require_runtime_checkout(root)
    with runner.writer_lock(directory), windows_io.extended_path_io():
        if any(path.name != 'local-writer.sqlite3' for path in directory.iterdir()):
            raise ValueError('Run name was concurrently claimed')
        storage.write(directory / 'RUN.json', value)
        write_status(directory, 'PREPARING', case_count=len(value['cases']))
    return value


def read_run(directory, *, validate_plans=True):
    directory = Path(directory).resolve()
    value = storage.read(directory / 'RUN.json')
    if (value.get('version') != VERSION or value.get('directory') != str(directory)
            or run_path(value['root'], value['name']) != directory
            or value.get('scope') != 'full_case_v1' or not value.get('cases')):
        raise ValueError('Invalid named run identity')
    entry_profile = plans.profile_option(value.get('entry') or {})
    configured_path = Path(value['root']) / value.get('config_path','')
    if configured_path.is_file():
        try:
            pinned_entry = json.loads(configured_path.read_bytes())
        except (OSError, ValueError):
            if entry_profile is not None:raise ValueError('Compact Case Profile config drift')
            pinned_entry = {}
        if plans.profile_option(pinned_entry) != entry_profile:
            raise ValueError('Compact Case Profile run/config mismatch')
    elif entry_profile is not None:
        raise ValueError('Compact Case Profile config is unavailable')
    if entry_profile is not None and value.get('scope') != 'full_case_v1':
        raise ValueError('Compact Case Profile requires full-case run')
    if 'compact_survey' in (value.get('entry') or {}):
        from pipeline_v2.experiments.context_manager_v2.compact_survey.runtime import enforce_isolation
        enforce_isolation(value['root'], directory, run_name=value['name'])
    query_ids = []
    for index, row in enumerate(value['cases'], 1):
        query_id = case_id(row['query_id'])
        if (query_id != row['query_id']
                or row['run_relative'] != f'cases/{index:04d}-{Path(query_id).stem}'):
            raise ValueError('Invalid named run case path')
        query_ids.append(query_id)
    if (len(query_ids) != len(set(query_ids))
            or query_ids != value['selection']['query_ids']
            or value['cases'] != value['selection']['cases']):
        raise ValueError('Named run selection differs')
    for row in value['cases']:
        resolved = resolve_case(directory, row, value)
        path = resolved.path('PLAN.json', required=False)
        if validate_plans and (path.exists() or path.with_name('PLAN.json.sha256').exists()):
            _check_plan_identity(storage.read(path), value, row)
    return value


def _check_plan_identity(plan, manifest, row):
    recovery = manifest.get('migration') or manifest.get('source_context_recovery')
    if recovery and row['run_relative'] in recovery['completed_plans']:
        if plan != recovery['completed_plans'][row['run_relative']]:
            raise ValueError('Completed inherited case plan differs')
        return
    history = (recovery if recovery and row['run_relative'] == recovery['active_case'] else
               manifest.get('schema_recovery') if row == manifest['cases'][0] else None)
    if (plan.get('query_id') != row['query_id'] or plan.get('source_sha256') != row['source_sha256']
            or plan.get('entry') != manifest['entry'] or plan.get('acceptance_scope') != 'full_case_v1'
            or plan.get('helper_bindings') != manifest['helper_bindings']
            or plan.get('fresh') is not (history is None)
            or plan.get('inherited_state') is not (history is not None)
            or plan.get('history_source') != history):
        raise ValueError('Case plan differs from named run ' + row['query_id'])


def _drift(root, manifest):
    changed = []
    for name, expected in {**manifest['input_pins'], **manifest['source_pins']}.items():
        path = (root / name).resolve()
        if not path.is_relative_to(root) or not path.is_file() or storage.digest(path) != expected:
            changed.append(name)
    for row in manifest['cases']:
        name = 'data/task1_train_files_2026/cases/' + row['query_id']
        path = root / name
        if not path.is_file() or storage.digest(path) != row['source_sha256'] or path.stat().st_size != row['bytes']:
            changed.append(name)
    return changed


def _case_plan(root, directory, manifest, row):
    path = directory / row['run_relative']
    plan = plans.inspect(root, path)
    _check_plan_identity(plan, manifest, row)
    return plan


def _saved_result(directory, row):
    resolved = resolve_case(directory, row)
    case_dir = resolved.directory
    path = resolved.path('RESULT.json', required=False)
    if not path.exists() and not path.with_name('RESULT.json.sha256').exists():
        return None
    result = resolved.read_json('RESULT.json')
    plan = resolved.read_json('PLAN.json')
    recorded = result.get('state', {}).get('config', {}).get('cm23', {}).get('run_binding', {}).get('local_plan')
    if recorded != plan:
        raise ValueError('Saved result differs from its case plan ' + row['query_id'])
    return result


def _runtime_status(path):
    if not path.exists():
        return {}
    try:
        value = json.loads(path.read_bytes())
        if not isinstance(value, dict):
            raise ValueError('Runtime status must be an object')
        return value
    except (OSError, ValueError) as exc:
        return {'status': 'INVALID_STATUS', 'artifact_error': str(exc)}


def _durable_usage(directory):
    from pipeline_v2.agent_harness.openrouter_qwen import OpenRouterQwenTransport
    from pipeline_v2.experiments.cm4_modal_runtime.compute.journal import RPCJournal
    transport = object.__new__(OpenRouterQwenTransport)
    transport.directory = directory / 'work/native/openrouter_requests'
    transport.api = {'max_cost_usd': None}
    journal = RPCJournal(directory / 'work/helper-rpc', {
        'embedding': {'max_requests': None}, 'reranker': {'max_requests': None}}, allow_unlimited=True)
    return {'active_case_cost': transport.cost_summary(),
            'active_case_helpers': {'components': journal.usage()}}


def status_run(root, run):
    root = Path(root).resolve()
    directory = run_path(root, run)
    manifest = read_run(directory, validate_plans=False)
    cases, errors = [], []
    if manifest.get('migration') is not None:
        try:
            from .migration import validate_import, require_ready
            validate_import(root, directory, manifest)
            require_ready(directory, manifest)
        except (OSError, ValueError, KeyError, HarnessError, sqlite3.Error) as exc:
            errors.append({'query_id': None, 'error': 'Continuation validation: ' + str(exc)})
    for row in manifest['cases']:
        try:
            resolved = resolve_case(directory, row, manifest)
            plan_path = resolved.path('PLAN.json', required=False)
            if plan_path.exists() or plan_path.with_name('PLAN.json.sha256').exists():
                _check_plan_identity(storage.read(plan_path), manifest, row)
            summary = summarize_case(row, _saved_result(directory, row))
            if summary['status'] == 'NOT_TERMINAL':
                case_dir = resolved.directory
                events = Ledger(case_dir / 'work/native/session').read()
                if events:
                    state = RunState(events)
                    summary.update(native_usage=state.usage(), terminal_ledger=bool(state.final),
                                   request_in_flight=bool(state.in_flight), action_in_flight=bool(state.active_action))
            case_status_path = resolved.directory / 'STATUS.json'
            if case_status_path.is_file():
                case_status = _runtime_status(case_status_path)
                summary['runtime_status'] = {key: case_status[key] for key in
                    ('status', 'detail', 'updated_at_utc', 'request_id', 'stage') if key in case_status}
            cases.append(summary)
        except (OSError, ValueError, KeyError, HarnessError, sqlite3.Error) as exc:
            cases.append({'query_id': row['query_id'], 'status': 'INVALID_ARTIFACT'})
            errors.append({'query_id': row['query_id'], 'error': str(exc)})
    runtime_status = _runtime_status(directory / 'STATUS.json')
    changed = _drift(root, manifest)
    continuation = None
    if (directory / 'SCHEMA_CONTINUATION_TARGET.json').exists():
        continuation = storage.read(directory / 'SCHEMA_CONTINUATION_TARGET.json')
    return {'status': runtime_status.get('status', 'PREPARING'), 'name': manifest['name'],
            'run': str(directory), 'compact_case_profile':plans.profile_status(manifest.get('entry') or {}), 'case_count': len(cases), 'cases': cases,
            'runtime_status': runtime_status, 'drift': changed, 'runtime_compatible': not changed,
            'artifact_errors': errors, 'continuation_target': continuation,
            'reference_dependencies': sorted({reference['source_run'] for reference in (manifest.get('migration') or {}).get('completed_references', {}).values()}),
            'inherited_history': any(manifest.get(key) is not None for key in ('schema_recovery', 'source_context_recovery', 'migration'))}


def _prepare_cases(root, directory, manifest, rows=None):
    for row in manifest['cases'] if rows is None else rows:
        if (directory / 'PAUSE').is_file():
            return False
        case_dir = directory / row['run_relative']
        plan_path = case_dir / 'PLAN.json'
        if not plan_path.exists() and not plan_path.with_name('PLAN.json.sha256').exists():
            plans.prepare(root, case_dir, row['query_id'], config=manifest['config_path'],
                          bindings=manifest['helper_bindings'])
        case_plan = _case_plan(root, directory, manifest, row)
        preflight_path = case_dir / 'PREFLIGHT.json'
        if not preflight_path.exists() and not preflight_path.with_name('PREFLIGHT.json.sha256').exists():
            write_status(directory, 'PREPARING', query_id=row['query_id'], run_relative=row['run_relative'])
            runner.execute(root, case_dir, mode='preflight', check_qdrant=True)
        preflight = storage.read(preflight_path)
        if (preflight.get('status') != 'PASS_LOCAL_OPENROUTER_PREPARE'
                or preflight.get('plan_sha256') != fingerprint(case_plan)
                or preflight.get('helpers_bound') is not True
                or preflight.get('acceptance_scope') != 'full_case_v1'):
            raise ValueError('Case preflight differs from named run ' + row['query_id'])
    return True


def execute_run(root, run, *, resume=False):
    root = Path(root).resolve()
    directory = run_path(root, run)
    if (directory / 'RUN.json').is_file():
        preview = storage.read(directory / 'RUN.json')
        if 'compact_survey' in (preview.get('entry') or {}):
            from pipeline_v2.experiments.context_manager_v2.compact_survey.runtime import enforce_isolation
            enforce_isolation(root, directory, run_name=preview.get('name'))
    _require_runtime_checkout(root)
    with runner.writer_lock(directory) as lease, windows_io.extended_path_io(), ExitStack() as validation_scope:
        if (directory / 'SCHEMA_CONTINUATION_TARGET.json').exists() or (directory / 'SCHEMA_CONTINUATION_TARGET.json.sha256').exists():
            raise ValueError('Named run has a schema continuation target, preserve parent state')
        manifest = read_run(directory)
        verified = None
        if manifest.get('migration') is not None:
            from .migration import verification_session, require_ready
            verified = validation_scope.enter_context(verification_session(root, directory, manifest, lease))
            require_ready(directory, manifest)
            if not resume:
                raise ValueError('Inherited generic continuation requires resume')
        if manifest.get('source_context_recovery') is not None:
            from .source_context_recovery import validate_import
            validate_import(root, directory, manifest)
            if not resume:
                raise ValueError('Source context continuation requires resume')
        if manifest.get('schema_recovery') is not None:
            from .schema_recovery import validate_import
            validate_import(root, directory, manifest)
            if not resume:
                raise ValueError('Inherited schema recovery requires resume')
        changed = _drift(root, manifest)
        if changed:
            raise ValueError('Run input/runtime drift requires a reviewed migration, preserve original pins ' + ', '.join(changed))
        if resume:
            for path in [directory / 'PAUSE', *(directory / row['run_relative'] / 'PAUSE' for row in manifest['cases'])]:
                if path.exists():
                    path.unlink()
        try:
            summaries = []
            for row in manifest['cases']:
                if row['run_relative'] in (manifest.get('migration') or manifest.get('source_context_recovery') or {}).get('completed_plans', {}):
                    result = _saved_result(directory, row)
                    summary = summarize_case(row, result)
                    if summary['status'] not in ('COMPLETE', 'ACCEPTED_PARTIAL'):
                        raise ValueError('Inherited completed result is no longer terminal')
                    summaries.append(summary)
                    continue
                if not _prepare_cases(root, directory, manifest, rows=[row]):
                    return write_status(directory, 'PAUSED', detail='run_pause_during_preparation', cases=summaries)
                result = _saved_result(directory, row)
                if result is None:
                    if (directory / 'PAUSE').is_file():
                        return write_status(directory, 'PAUSED', query_id=row['query_id'], cases=summaries)
                    case_dir = directory / row['run_relative']
                    _case_plan(root, directory, manifest, row)
                    write_status(directory, 'RUNNING', query_id=row['query_id'], run_relative=row['run_relative'], cases=summaries)
                    log_dir = directory / 'logs' / Path(row['query_id']).stem
                    log_dir.mkdir(parents=True, exist_ok=True)
                    log = log_dir / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%SZ') + '-' + uuid4().hex[:8] + '.log')
                    write_status(directory, 'RUNNING', query_id=row['query_id'], run_relative=row['run_relative'],
                                 log=str(log.relative_to(directory)), cases=summaries)
                    exit_record = {'version': VERSION, 'query_id': row['query_id'],
                                   'mode': 'resume' if resume else 'run', 'log': str(log.relative_to(directory))}
                    try:
                        with log.open('x', encoding='utf-8') as stream, redirect_stdout(stream), redirect_stderr(stream):
                            with credentials(root, manifest['entry']['configuration']):
                                value = runner.execute(root, case_dir, mode=exit_record['mode'],
                                    **({'verification': verified} if verified is not None and
                                       row['run_relative'] == manifest['migration']['active_case'] else {}))
                    except BaseException as exc:
                        exit_record.update(status='INTERRUPTED', exception_type=type(exc).__name__)
                        storage.write(log.with_suffix('.exit.json'), exit_record)
                        raise
                    exit_record.update(status=value.get('status', 'RETURNED'), detail=value.get('detail'))
                    storage.write(log.with_suffix('.exit.json'), exit_record)
                    result = _saved_result(directory, row)
                    if result is None:
                        return write_status(directory, 'PAUSED', query_id=row['query_id'], run_relative=row['run_relative'],
                                            case_status=value.get('status'), detail=value.get('detail'), cases=summaries,
                                            active_case_cost=value.get('controller_api_cost'), active_case_helpers=value.get('helpers'))
                summary = summarize_case(row, result)
                summaries.append(summary)
                if summary['status'] not in ('COMPLETE', 'ACCEPTED_PARTIAL'):
                    return write_status(directory, 'BLOCKED', query_id=row['query_id'], detail='terminal_case_incomplete', cases=summaries)
            status = 'COMPLETE_WITH_PARTIAL' if any(row['status'] == 'ACCEPTED_PARTIAL' for row in summaries) else 'COMPLETE'
            result = {'version': VERSION, 'run_sha256': fingerprint(manifest), 'status': status,
                      'case_count': len(summaries), 'cases': summaries}
            storage.write(directory / 'RUN_RESULT.json', result)
            write_status(directory, status, cases=summaries)
            return result
        except BaseException as exc:
            current = _runtime_status(directory / 'STATUS.json')
            retained = {key: value for key, value in current.items()
                        if key not in ('version', 'status', 'updated_at_utc', 'detail', 'exception_type')}
            active = next((row for row in manifest['cases'] if row['run_relative'] == retained.get('run_relative')), None)
            if active is not None:
                try:
                    retained.update(_durable_usage(directory / active['run_relative']))
                except (OSError, ValueError, KeyError, HarnessError) as usage_error:
                    retained['usage_artifact_error'] = str(usage_error)
            write_status(directory, 'BLOCKED', **retained,
                         detail='run_interrupted', exception_type=type(exc).__name__)
            raise


def train(root, *, name='auto', query=None, queries=None, query_file=None, all_queries=False,
          config=plans.RECOVERY_ENTRY, bindings=None, dry_run=False):
    selection = select_queries(root, query=query, queries=queries, query_file=query_file, all_queries=all_queries)
    manifest = create_run(root, name, selection, config=config, bindings=bindings, dry_run=dry_run)
    if dry_run:
        return manifest
    return execute_run(root, manifest['name'])


def resume_run(root, run):
    return execute_run(root, run, resume=True)


def pause_run(root, run):
    root = Path(root).resolve()
    directory = run_path(root, run)
    manifest = read_run(directory, validate_plans=False)
    # Root marker prevents the next case while the active marker stops at its
    # next request/action boundary. Existing in-flight work remains preserved.
    (directory / 'PAUSE').touch(exist_ok=True)
    current = _runtime_status(directory / 'STATUS.json')
    active = next((row for row in manifest['cases'] if row['run_relative'] == current.get('run_relative')), None)
    # Mark every initialized case to cover a status transition racing this read.
    # The root marker prevents any uninitialized next case from starting.
    marked = []
    for row in manifest['cases']:
        case_dir = directory / row['run_relative']
        if (case_dir / 'PLAN.json').is_file() or row == active:
            (case_dir / 'PAUSE').touch(exist_ok=True)
            marked.append(row['query_id'])
    return {'status': 'PAUSE_REQUESTED', 'name': manifest['name'],
            'active_query_id': active['query_id'] if active else None,
            'marked_query_ids': marked}
