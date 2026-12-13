"""Read-only acceptance of the prepared recovery and its audited source."""
from pathlib import Path
from contextlib import closing
import json
import sqlite3

from pipeline_v2.agent_harness.ledger import RunState
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_local_runtime import migration, train_run, runner, response_schema_recovery
from pipeline_v2.experiments.cm4_local_runtime.case_artifacts import resolve_case
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage


def verify():
    root = Path.cwd()
    audit_root = root / 'cache/cm4-response-schema-audit-20261213'
    baseline = storage.read(audit_root / 'BASELINE.json')
    prepared = storage.read(audit_root / 'PREPARED.json')
    target = train_run.run_path(root, prepared['name'])
    manifest = train_run.read_run(target)
    # Preparation already ran full ancestry/import validation under its lease.
    # This acceptance process independently checks audited source bytes, exact
    # child prefix, cold replay, code drift and READY without repeating every
    # ancestor inventory scan. Operational resume still runs full validation.
    proof = manifest['migration']
    ready = migration.require_ready(target, manifest)
    assert not train_run._drift(root, manifest)
    assert proof['source_run_sha256'] == baseline['source_run_sha256']
    source = Path(baseline['source'])
    assert storage.digest(source / 'RUN.json') == baseline['source_run_sha256']
    parent = storage.read(source / 'RUN.json')
    assert proof['source_directory'] == str(source) and proof['target_directory'] == str(target)
    assert manifest['selection'] == parent['selection'] and manifest['cases'] == parent['cases']
    assert storage.read(source / migration.FENCE) == migration._fence(proof)
    for row in baseline['cases']:
        for name, expected in row['hashes'].items():
            assert storage.digest(source / row['run_relative'] / name) == expected, (row['query_id'], name)
    complete = []
    for row in manifest['cases']:
        if row['run_relative'] not in proof['completed_plans']:
            continue
        resolved = resolve_case(target, row, manifest)
        result = train_run._saved_result(target, row)
        assert train_run.summarize_case(row, result)['status'] == 'COMPLETE'
        source_row = next(value for value in baseline['cases'] if value['query_id'] == row['query_id'])
        for name, expected in source_row['hashes'].items():
            assert storage.digest(resolved.path(name)) == expected
        complete.append(row['query_id'])
    assert complete == [row['query_id'] for row in baseline['cases'] if row['workflow_complete']]
    for row in manifest['cases'][len(baseline['cases']):]:
        case = target / row['run_relative']
        assert not any((case / name).exists() for name in ('PLAN.json', 'RESULT.json', 'work/native/session/events.sqlite3'))
    active = target / proof['active_case']
    native = migration.events(active)
    state = RunState(native)
    source_row = next(row for row in baseline['cases'] if row['run_relative'] == proof['active_case'])
    assert state.usage() == source_row['usage']
    assert state.final is None and not (state.in_flight or state.pending_action or state.active_action)
    assert len(native) == source_row['events'] + 1
    assert ready['source_prefix_count'] == source_row['events']
    assert ready['recovered_head_count'] == len(native)
    assert storage.read(target / 'MIGRATION_IMPORTED.json') == migration.import_marker(proof, native)
    assert ready['native_usage'] == proof['usage'] == state.usage()
    assert fingerprint(native[:source_row['events'] + 1]) == ready['recovered_head_sha256']
    original = source / proof['active_case'] / 'work/native/session/events.sqlite3'
    child = active / 'work/native/session/events.sqlite3'
    with closing(sqlite3.connect(original.resolve().as_uri() + '?mode=ro', uri=True)) as parent_db, \
         closing(sqlite3.connect(child.resolve().as_uri() + '?mode=ro', uri=True)) as child_db:
        parent_rows = parent_db.execute('SELECT seq,record FROM events WHERE seq>1 ORDER BY seq')
        child_rows = child_db.execute('SELECT seq,record FROM events WHERE seq>1 AND seq<=? ORDER BY seq', (source_row['events'],))
        assert all(left == right for left, right in zip(parent_rows, child_rows, strict=True))
        header = {'seq': 1, **json.loads(parent_db.execute('SELECT record FROM events WHERE seq=1').fetchone()[0])}
        migration.compatible_header(header, native[0], proof['compatibility'])
    assert sum(row['kind'] == 'host_terminal_reopened' for row in native) == 1
    assert not (active / 'RESULT.json').exists()
    assert not (active / 'RESULT.json.sha256').exists()
    assert ready['request_id'] != state.last_receipt['request_id']
    assert ready['request_id'] == fingerprint([active.name, 'request', len(state.requests) + 1])
    assert ready['preview_request_ids'] == [ready['request_id']] * 2
    assert response_schema_recovery.continuation_allowed(state, proof)
    durable = train_run._durable_usage(active)
    cost = durable['active_case_cost']
    for key in ('requests', 'known_cost_usd', 'unknown_cost_requests', 'reserved_unknown_cost_usd'):
        assert cost[key] == source_row['controller_api_cost'][key], key
    recovery = storage.read(target / 'RESPONSE_SCHEMA_RECOVERY_AUDIT.json')
    assert recovery['context_before_sha256'] == recovery['context_after_sha256']
    context = {}
    for event in native:
        if event.get('cm_context'):
            context = event['cm_context']
        for key in ('cm_auto_query_view', 'cm_auto_candidate_view'):
            if event.get(key):
                context = {**context, **event[key]}
    assert fingerprint(context) == recovery['context_after_sha256']
    source_result = storage.read(source / proof['active_case'] / 'RESULT.json')
    assert durable['active_case_helpers']['components'] == source_result['helpers']['components']
    value = {'status': 'PASS_LOCAL_RECOVERY_ACCEPTANCE', 'target': str(target),
             'completed_query_cases': complete, 'source_hashes_unchanged': True,
             'source_events': source_row['events'], 'child_events': len(native),
             'native_usage': state.usage(), 'controller_cost': {key: value for key, value in cost.items() if key != 'rows'},
             'helpers': durable['active_case_helpers'],
             'next_request_id': ready['request_id'], 'recovery_audit': recovery,
             'provider_calls': 0, 'modal_calls': 0}
    storage.write(audit_root / 'ACCEPTANCE.json', value)
    print(json.dumps({key: value[key] for key in ('status', 'target', 'completed_query_cases',
          'source_events', 'child_events', 'next_request_id', 'provider_calls', 'modal_calls')}, indent=2))


def main():
    prepared = storage.read(Path.cwd() / 'cache/cm4-response-schema-audit-20261213/PREPARED.json')
    with runner.writer_lock(train_run.run_path(Path.cwd(), prepared['name'])):
        verify()


if __name__ == '__main__':
    main()
