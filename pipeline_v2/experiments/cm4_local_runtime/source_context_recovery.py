"""Offline exact-incident continuation preserving two completed query cases."""
from copy import deepcopy
from pathlib import Path
import sqlite3
from uuid import uuid4
from contextlib import ExitStack

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from . import runner, train_run, plan as plans, schema_recovery, windows_io

VERSION = 'cm4-source-context-recovery-v1'
SOURCE_RUN = '638d4d3520530a0abd67eb2910b5268bd5940b4c2b10bd9952235a38bd1db17e'
SOURCE_EVENTS = '55b421dc901e8a46befa97b0092e1944cbd3a0e123eee36b536e6835ce7f8f48'
ACTIVE = 'cases/0003-016438'
REQUEST = '9249ed699e2f7fab1254f4c73648a997ae611fea816bc8e585941aad91cd5295'
FENCE = 'SCHEMA_CONTINUATION_TARGET.json'
CHANGED = schema_recovery.ALLOWED_CHANGED | {
    'pipeline_v2/experiments/context_manager_v2/source_unavailable.py',
    'pipeline_v2/experiments/context_manager_v2/survey_completion.py',
    'pipeline_v2/experiments/context_manager_v2/survey_policy.py',
    'pipeline_v2/experiments/context_manager_v2/generation_recovery.py',
    'pipeline_v2/experiments/cm4_local_runtime/source_context_recovery.py',
    'pipeline_v2/experiments/cm4_local_runtime/schema_prepare_transaction.py',
}


def compatible_plan(old, new):
    old, new = deepcopy(old), deepcopy(new)
    for plan in (old, new):
        plan.pop('history_source', None)
        plan.update(fresh=True, inherited_state=False)
        for field in ('code', 'files'):
            plan['manifest'][field] = {key: value for key, value in plan['manifest'][field].items()
                                       if key not in CHANGED}
    if old != new:
        raise ValueError('Context continuation changes configuration, corpus or helper semantics')


def compatible_header(old, new):
    old, new = deepcopy(old), deepcopy(new)
    compatible_plan(old['config']['cm23']['run_binding']['local_plan'],
                    new['config']['cm23']['run_binding']['local_plan'])
    for header in (old, new):
        header.pop('at_utc', None)
        header['config']['identity'].pop('profile_fingerprint', None)
        header['config']['cm23']['run_binding'].pop('local_plan')
        header['config']['cm23']['code'] = {key: value for key, value in header['config']['cm23']['code'].items()
                                            if key not in CHANGED}
    if old != new:
        raise ValueError('Context continuation changes native header semantics')



def continuation_allowed(state, descriptor):
    receipt = state.last_receipt or {}
    marker = receipt.get('cm_generation_recovery') or {}
    return bool(descriptor.get('version') == VERSION and descriptor.get('source_events_sha256') == SOURCE_EVENTS
                and len(state.requests) == 7 and state.actions == 4
                and not any((state.in_flight, state.active_action, state.pending_action, state.final))
                and receipt.get('request_id') == REQUEST and receipt.get('seq') == 23
                and receipt.get('error') == 'repeated_source_context'
                and receipt.get('status') == 'malformed' and receipt.get('schema_validation') == 'passed'
                and receipt.get('received_response') is True and not receipt.get('telemetry_error')
                and marker.get('exhausted') and marker.get('failures') == 3)


def events(case):
    return Ledger(case / 'work/native/session').read()


def validate_import(root, directory, manifest=None, require_fence=True):
    root, directory = Path(root).resolve(), Path(directory).resolve()
    manifest = manifest or train_run.read_run(directory)
    proof = manifest['source_context_recovery']
    if proof.get('version') != VERSION or proof['source_run_sha256'] != SOURCE_RUN:
        raise ValueError('Unknown context continuation')
    source = train_run.run_path(root, proof['source_directory'])
    if proof.get('target_directory') != str(directory) or proof.get('active_case') != ACTIVE:
        raise ValueError('Context recovery target identity differs')
    if storage.digest(source / 'RUN.json') != SOURCE_RUN:
        raise ValueError('Context recovery source manifest differs')
    schema_recovery.validate_import(root, source, check_current_code=False)
    for name, pin in proof['source_files'].items():
        if storage.digest(source / name) != pin:
            raise ValueError('Context recovery source drift ' + name)
    for name, pin in proof['reviewed_code'].items():
        if storage.digest(root / name) != pin:
            raise ValueError('Context recovery code drift ' + name)
    parent_events = events(source / ACTIVE)
    child_events = events(directory / ACTIVE)
    if (fingerprint(parent_events) != SOURCE_EVENTS or child_events[1:23] != parent_events[1:]
            or len(child_events) < 23):
        raise ValueError('Context recovery native prefix differs')
    compatible_header(parent_events[0], child_events[0])
    marker = storage.read(directory / 'CONTEXT_IMPORTED.json')
    if marker != {'descriptor_sha256': fingerprint(proof), 'prefix_sha256': fingerprint(child_events[:23])}:
        raise ValueError('Context recovery marker differs')
    for relative, pin in proof['source_files'].items():
        completed = any(relative.startswith(case + '/') for case in proof['completed_plans'])
        work = relative.startswith(ACTIVE + '/work/') and not relative.endswith('events.sqlite3')
        if completed or work:
            path = directory / relative
            if relative.endswith(('work/checkpoints.jsonl', 'work/native/trace.jsonl')):
                raw = (source / relative).read_bytes()
                with path.open('rb') as stream:
                    if stream.read(len(raw)) != raw:
                        raise ValueError('Inherited append-only context prefix differs')
            elif storage.digest(path) != pin:
                raise ValueError('Inherited context artifact differs ' + relative)
    if require_fence and storage.read(source / FENCE) != {
            'version': VERSION, 'target_directory': str(directory), 'descriptor_sha256': fingerprint(proof)}:
        raise ValueError('Context recovery source fence differs')
    return proof


def prepare(root, source_name, name):
    with windows_io.extended_path_io():
        return _prepare(root, source_name, name)


def _prepare(root, source_name, name):
    root = Path(root).resolve()
    source, target = train_run.run_path(root, source_name), train_run.run_path(root, name)
    with runner.writer_lock(source), runner.writer_lock(source / ACTIVE):
        if source == target:
            raise ValueError('Context recovery requires a new target')
        fence = source / FENCE
        if fence.exists() and storage.read(fence).get('target_directory') != str(target):
            raise ValueError('Source is fenced to another continuation')
        parent = train_run.read_run(source)
        schema_recovery.validate_import(root, source, parent, check_current_code=False)
        for relative, pin in {**parent['input_pins'], **parent['source_pins']}.items():
            if relative not in CHANGED and storage.digest(root / relative) != pin:
                raise ValueError('Unreviewed source input/code drift ' + relative)
        if storage.digest(source / 'RUN.json') != SOURCE_RUN:
            raise ValueError('Unexpected source run')
        old_plan = storage.read(source / ACTIVE / 'PLAN.json')
        for relative, record in old_plan['manifest']['files'].items():
            if relative not in CHANGED and storage.digest(root / relative) != record['sha256']:
                raise ValueError('Unreviewed context source artifact drift ' + relative)
        parent_events = events(source / ACTIVE)
        state = RunState(parent_events)
        if fingerprint(parent_events) != SOURCE_EVENTS or not continuation_allowed(
                state, {'version': VERSION, 'source_events_sha256': SOURCE_EVENTS}):
            raise ValueError('Context recovery requires exact settled source')
        completed = {}
        for row in parent['cases'][:2]:
            result = train_run._saved_result(source, row)
            if train_run.summarize_case(row, result)['status'] != 'COMPLETE':
                raise ValueError('Expected two complete query cases')
            completed[row['run_relative']] = storage.read(source / row['run_relative'] / 'PLAN.json')
        inventory = {}
        for row in parent['cases'][:3]:
            for path in sorted((source / row['run_relative']).rglob('*')):
                if path.is_file() and path.name not in ('local-writer.sqlite3', 'writer.sqlite3'):
                    inventory[path.relative_to(source).as_posix()] = storage.digest(path)
        inventory['RUN.json'] = storage.digest(source / 'RUN.json')
        inventory['RUN.json.sha256'] = storage.digest(source / 'RUN.json.sha256')
        from pipeline_v2.experiments.cm4_modal_runtime.source_closure import source_closure
        code = source_closure(root, entries=('pipeline_v2.run',))
        proof = {'version': VERSION, 'source_run_sha256': SOURCE_RUN,
                 'source_events_sha256': SOURCE_EVENTS, 'active_case': ACTIVE,
                 'source_directory': str(source), 'target_directory': str(target),
                 'completed_plans': completed, 'source_files': inventory,
                 'reviewed_code': {name: storage.digest(root / name) for name in code}}
        from .schema_prepare_transaction import PreparationJournal, journaled_writes
        transaction = root / 'cache/cm4-prepare-transactions' / target.name
        with runner.writer_lock(transaction):
            journal = PreparationJournal(transaction, source, target, proof)
            try:
                if target.exists() and len(events(target / ACTIVE)) > 23:
                    raise ValueError('Context recovery target already has new native effects')
                journal.recover()
                if target.exists() and not (target / 'RUN.json').exists():
                    if any(path.name != 'local-writer.sqlite3' for path in target.iterdir()):
                        raise ValueError('Unknown incomplete context recovery target')
                    target.rename(transaction / ('empty-target-' + uuid4().hex))
                with journaled_writes(journal):
                    return materialize(root, source, target, parent, parent_events, proof, journal)
            finally:
                journal.close()


def materialize(root, source, target, parent, parent_events, proof, journal):
    name = target.name
    if not target.exists():
        manifest = train_run.create_run(root, name, parent['selection'],
            config=parent['config_path'], bindings=parent['helper_bindings'],
            source_context_recovery=proof)
    else:
        manifest = train_run.read_run(target)
        if manifest.get('source_context_recovery') != proof:
            raise ValueError('Existing context recovery target differs')
    with runner.writer_lock(target):
        for relative in proof['completed_plans']:
            destination = target / relative
            for path in sorted((source / relative).rglob('*')):
                if path.is_file() and path.name not in ('local-writer.sqlite3', 'writer.sqlite3'):
                    dest = destination / path.relative_to(source / relative)
                    journal.remember(dest, path.read_bytes(), 'copy')
                    journal._publish(dest, path.read_bytes())
        case = target / ACTIVE
        if not (case / 'PLAN.json').exists():
            plans.prepare(root, case, '016438.txt', config=parent['config_path'],
                          bindings=parent['helper_bindings'], history_source=proof)
        compatible_plan(storage.read(source / ACTIVE / 'PLAN.json'), storage.read(case / 'PLAN.json'))
        if not (case / 'PREFLIGHT.json').exists():
            runner.execute(root, case, mode='preflight', check_qdrant=False)
        with runner.writer_lock(case):
            for path in sorted((source / ACTIVE / 'work').rglob('*')):
                if not path.is_file() or path.name in ('events.sqlite3', 'writer.sqlite3'):
                    continue
                destination = case / path.relative_to(source / ACTIVE)
                if destination.exists():
                    if storage.digest(destination) != storage.digest(path):
                        raise ValueError('Existing context work artifact differs')
                else:
                    destination.parent.mkdir(parents=True, exist_ok=True)
                    journal.remember(destination, path.read_bytes(), 'copy')
                    journal._publish(destination, path.read_bytes())
            ledger = Ledger(case / 'work/native/session')
            with ledger.writer() as db:
                current = ledger.read(db)
                compatible_header(parent_events[0], current[0])
                if current[1:] != parent_events[1:len(current)] or len(current) > 23:
                    raise ValueError('Context recovery already has new effects')
                with sqlite3.connect((source / ACTIVE / 'work/native/session/events.sqlite3').resolve().as_uri() + '?mode=ro', uri=True) as reader:
                    records = reader.execute('SELECT seq,record FROM events WHERE seq > ? ORDER BY seq', (len(current),)).fetchall()
                with db:
                    db.executemany('INSERT INTO events(seq,record) VALUES (?,?)', records)
                imported = ledger.read(db)
            storage.write(target / 'CONTEXT_IMPORTED.json', {
                'descriptor_sha256': fingerprint(proof), 'prefix_sha256': fingerprint(imported)})
            plan = storage.read(case / 'PLAN.json')
            with runner.runtime(root, case, plan, recovery_rehearsal=True) as (engine, transport, cache, checkpoint):
                before = engine.state().usage()
                preview = engine.prepare(admit=False)
                if (preview.get('status') != 'ready' or engine.state().usage() != before
                        or preview.get('manifest', {}).get('request_id') != fingerprint([engine.harness.identity.run_id, 'request', 8])
                        or not preview['manifest']['context']['survey']['context_requests'][-1].get('neighbor_expansion_attempted')):
                    raise ValueError('Context recovery preview is not ready')
                storage.write(target / 'CONTEXT_REHEARSAL.json', {
                    'status': 'PASS_OFFLINE_READY', 'request_id': preview['manifest']['request_id'],
                    'native_usage': before, 'provider_calls': 0, 'modal_calls': 0})
        storage.write(source / FENCE, {'version': VERSION, 'target_directory': str(target),
                                      'descriptor_sha256': fingerprint(proof)})
        validate_import(root, target, manifest)
        return {'status': 'PREPARED_CONTEXT_CONTINUATION', 'run': str(target),
                'inherited_requests': 7, 'provider_calls': 0, 'modal_calls': 0}



if __name__ == '__main__':
    import argparse
    import json
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--source-run', required=True)
    parser.add_argument('--name', required=True)
    options = parser.parse_args()
    print(json.dumps(prepare(options.root, options.source_run, options.name), ensure_ascii=False))
