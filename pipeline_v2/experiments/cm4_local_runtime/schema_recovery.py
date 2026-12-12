"""Offline once-bound continuation of the reviewed inline-release schema incident."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from . import plan as plans, runner, train_run, windows_io


VERSION = 'cm4-inline-release-schema-recovery-v1'
SOURCE_RUN_SHA256 = 'a30993e501daaa259843f5979a847cdd65cee52382ca293adfdb147df748fa9b'
SOURCE_EVENTS_SHA256 = 'fba4700b8edaecd77f0bcdaedd2a54c97259f39be3210e6af6504bd36408c768'
REJECTED_REQUEST = '0c8f04824ebf886dc004a2f853554609b9ac41ec68179d2319c45d8489609029'
EVENT_COUNT = 171
FIRST_CASE = 'cases/0001-024310'
FENCE = 'SCHEMA_CONTINUATION_TARGET.json'
ALLOWED_CHANGED = frozenset({
    'pipeline_v2/experiments/context_manager_v2/action_contract.py',
    'pipeline_v2/experiments/context_manager_v2/engine.py',
    'pipeline_v2/experiments/cm4_local_runtime/runner.py',
    'pipeline_v2/experiments/cm4_local_runtime/train_run.py',
    'pipeline_v2/experiments/cm4_local_runtime/schema_recovery.py',
    'pipeline_v2/experiments/cm4_local_runtime/retrieval_preflight.py',
    'pipeline_v2/experiments/cm4_modal_runtime/cache_bridge.py',
    'pipeline_v2/agent_harness/openrouter_qwen.py',
    'pipeline_v2/experiments/cm4_local_runtime/campaign.py',
    'pipeline_v2/experiments/context_manager_v2/model_view.py',
    'pipeline_v2/experiments/context_manager_v2/grammar_compat.py',
    'pipeline_v2/experiments/evaluate_local_campaign.py',
    'pipeline_v2/experiments/cm4_modal_runtime/configured.py',
    'pipeline_v2/experiments/context_manager_v2/generation_recovery.py',
})

ADDED_DEPENDENCIES = {'pipeline_v2/m0.py': '4a4cee6aee84f7d961b5dd46492e850abf95f9dd27da89acb487aec5806a6ef4'}


RELEASE_INCIDENT = {
    'source_run_sha256': '561c1c80829310bd36e4a99c512e2129ea873224b7bbd60f4e59cea66fc79bf5',
    'source_events_sha256': '7d3aa8d887bdaabc801f43c1fed4a28f976fdb54105e10d36d2850dd466a8d7a',
    'rejected_request': '5332b56970e1214d95f5de229b37f5ceaccb126eb4d770f87522b437a6c845dc',
    'event_count': 293, 'requests': 74, 'actions': 72,
}


def incident(descriptor=None):
    descriptor = descriptor or {}
    if descriptor.get('source_run_sha256') == RELEASE_INCIDENT['source_run_sha256']:
        return RELEASE_INCIDENT
    return {'source_run_sha256': SOURCE_RUN_SHA256, 'source_events_sha256': SOURCE_EVENTS_SHA256,
            'rejected_request': REJECTED_REQUEST, 'event_count': EVENT_COUNT, 'requests': 43, 'actions': 42}


def _contained(directory, name):
    directory = Path(directory).resolve()
    path = (directory / name).resolve()
    if path == directory or not path.is_relative_to(directory) or path.is_symlink():
        raise ValueError('Recovery artifact path escapes its bound directory')
    return path


def _events(case):
    return Ledger(Path(case) / 'work/native/session').read()


def _settled(events, reviewed=None):
    reviewed = incident(reviewed)
    if (len(events) != reviewed['event_count'] or fingerprint(events) != reviewed['source_events_sha256']
            or [event['seq'] for event in events] != list(range(1, reviewed['event_count'] + 1))):
        raise ValueError('Source is not the exact reviewed schema incident ledger')
    state = RunState(events)
    if (state.in_flight or state.pending_action or state.active_action or state.final
            or state.usage()['requests'] != reviewed['requests'] or state.actions != reviewed['actions']
            or not continuation_allowed(state, {'version': VERSION, **reviewed})):
        raise ValueError('Schema recovery requires the reviewed settled malformed receipt')
    return state


def continuation_allowed(state, descriptor):
    reviewed = incident(descriptor)
    receipt = state.last_receipt or {}
    return bool(descriptor.get('version') == VERSION
                and descriptor.get('rejected_request') == reviewed['rejected_request']
                and descriptor.get('source_events_sha256') == reviewed['source_events_sha256']
                and len(state.requests) == reviewed['requests'] and state.actions == reviewed['actions']
                and not state.in_flight and not state.pending_action and not state.active_action
                and not state.final and receipt.get('seq') == reviewed['event_count']
                and receipt.get('request_id') == reviewed['rejected_request']
                and receipt.get('status') == 'malformed'
                and receipt.get('schema_validation') == 'rejected'
                and receipt.get('error') == 'response_rejected:ValidationError'
                and receipt.get('received_response') is True and not receipt.get('telemetry_error'))


def _compatible_code(old, new, reference=None):
    changed = {name for name in set(old) | set(new) if old.get(name) != new.get(name)}
    known = {**ADDED_DEPENDENCIES, **(reference or {})}
    added = {name for name, pin in known.items() if name not in old and new.get(name) == pin}
    if not changed <= ALLOWED_CHANGED | added:
        raise ValueError('Unapproved recovery code drift ' + ', '.join(sorted(changed - ALLOWED_CHANGED - added)))


def _compatible_plan(old, new):
    old, new = deepcopy(old), deepcopy(new)
    for value in (old, new):
        value.pop('history_source', None)
        value['fresh'], value['inherited_state'] = True, False
    _compatible_code(old['manifest']['code'], new['manifest']['code'])
    for name, pin in ADDED_DEPENDENCIES.items():
        if name not in old['manifest']['code'] and new['manifest']['code'].get(name) == pin:
            new['manifest']['code'].pop(name)
            new['manifest']['files'].pop(name, None)
    for value in (old, new):
        value['manifest']['code'] = {key: pin for key, pin in value['manifest']['code'].items()
                                     if key not in ALLOWED_CHANGED}
        value['manifest']['files'] = {key: pin for key, pin in value['manifest']['files'].items()
                                      if key not in ALLOWED_CHANGED}
    if old != new:
        raise ValueError('Recovery case plan changed model, corpus, policy, helper or input semantics')


def _compatible_header(old, new):
    old, new = deepcopy(old), deepcopy(new)
    _compatible_plan(old['config']['cm23']['run_binding']['local_plan'],
                     new['config']['cm23']['run_binding']['local_plan'])
    reference = old['config']['cm23']['run_binding']['local_plan']['manifest']['code']
    _compatible_code(old['config']['cm23']['code'], new['config']['cm23']['code'], reference)
    known = {**ADDED_DEPENDENCIES, **reference}
    for name, pin in known.items():
        if name not in old['config']['cm23']['code'] and new['config']['cm23']['code'].get(name) == pin:
            new['config']['cm23']['code'].pop(name)
    for value in (old, new):
        value.pop('at_utc', None)
        value['config']['identity'].pop('profile_fingerprint', None)
        value['config']['cm23']['run_binding'].pop('local_plan')
        value['config']['cm23']['code'] = {key: pin for key, pin in value['config']['cm23']['code'].items()
                                           if key not in ALLOWED_CHANGED}
    if old != new:
        raise ValueError('Recovery native header changes solver/source identity or semantics')


def _assert_inventory(directory, inventory):
    for name, expected in inventory.items():
        path = _contained(directory, name)
        if not path.is_file() or storage.digest(path) != expected:
            raise ValueError('Recovery source artifact drift ' + name)


def _schema_proof(case, events, reviewed=None):
    reviewed = incident(reviewed)
    rejected_request = reviewed['rejected_request']
    admission = next(event for event in events if event.get('request_id') == rejected_request
                     and event['kind'] == 'request_admitted')
    manifest_path = _contained(case / 'work/native/session', admission['cm_manifest_path'])
    manifest = json.loads(manifest_path.read_bytes())
    folder = case / 'work/native/openrouter_requests' / rejected_request
    attempt = json.loads((folder / 'attempt.json').read_bytes())
    response = json.loads((folder / 'response.json').read_bytes())
    body = json.loads(response['body'])
    text = body['choices'][0]['message']['content']
    action = json.loads(text)
    schema = manifest['schema']
    if (fingerprint(manifest) != admission['cm_manifest_sha256']
            or manifest['request_id'] != rejected_request
            or manifest['payload_sha256'] != sha256(admission['payload'].encode()).hexdigest()
            or attempt['schema_sha256'] != fingerprint(schema)
            or attempt['body']['response_format']['json_schema']['schema'] != schema
            or response['status_code'] != 200 or text != events[-1]['raw_model_reply']
            ):
        raise ValueError('Rejected raw/admission/schema binding differs')
    if reviewed == RELEASE_INCIDENT:
        reason = action.get('args', {}).get('reason')
        branch = next(item for item in schema['anyOf']
                      if item['properties']['action']['const'] == 'release_requested_evidence')
        if (action.get('action') != 'release_requested_evidence'
                or not Draft202012Validator(schema).is_valid(action)
                or not isinstance(reason, str) or len(reason) != 160
                or reason == reason.strip() or not 4 <= len(reason.strip()) <= 160
                or action['args'].get('request_key') not in
                   branch['properties']['args']['properties']['request_key']['enum']):
            raise ValueError('Source is not the reviewed whitespace rejection')
    else:
        if action.get('action') != 'read_case_passages' or action['args'].get('release_requests') != []:
            raise ValueError('Source is not the reviewed inline release rejection')
        fixed = deepcopy(action)
        fixed['args'].pop('release_requests')
        branch = next(item for item in schema['anyOf']
                      if item['properties']['action']['const'] == 'read_case_passages')
        leaves = branch['properties']['args']['anyOf']
        if (Draft202012Validator(schema).is_valid(action)
                or not Draft202012Validator(schema).is_valid(fixed)
                or not any(Draft202012Validator(leaf).is_valid(action['args']) for leaf in leaves)):
            raise ValueError('Source rejection is not the reviewed same-object stale release schema defect')
    return {'request_id': rejected_request, 'manifest_sha256': fingerprint(manifest),
            'raw_reply_sha256': sha256(text.encode()).hexdigest(),
            'schema_sha256': fingerprint(schema)}


def inspect_source(root, directory):
    root = Path(root).resolve()
    directory = train_run.run_path(root, directory)
    reviewed = incident({'source_run_sha256': storage.digest(directory / 'RUN.json')})
    if storage.digest(directory / 'RUN.json') != reviewed['source_run_sha256']:
        raise ValueError('Recovery is restricted to the reviewed original named run')
    manifest = train_run.read_run(directory)
    if manifest['root'] != str(root) or manifest['cases'][0]['run_relative'] != FIRST_CASE:
        raise ValueError('Source named run location or first query case differs')
    case = directory / FIRST_CASE
    events = _events(case)
    state = _settled(events, reviewed)
    case_plan = storage.read(case / 'PLAN.json')
    if manifest.get('schema_recovery'):
        validate_import(root, directory, manifest, check_current_code=False)
    _schema_proof(case, events, reviewed)
    for row in manifest['cases'][1:]:
        path = directory / row['run_relative']
        if path.exists() and any(path.iterdir()):
            raise ValueError('Recovery expects the other query cases to remain unstarted')
    for name, expected in {**manifest['input_pins'], **manifest['source_pins'],
                           **{key: record['sha256'] for key, record in case_plan['manifest']['files'].items()}}.items():
        if name not in ALLOWED_CHANGED and storage.digest(_contained(root, name)) != expected:
            raise ValueError('Unapproved original input/code drift ' + name)
    calls = list((case / 'work/helper-rpc/calls').iterdir())
    components = {}
    for folder in calls:
        admission = storage.read(folder / 'admission.json')
        submission = storage.read(folder / 'submission.json')
        receipt = storage.read(folder / 'receipt.json')
        if (receipt['status'] != 'success' or receipt['call_id'] != submission['call_id']
                or receipt['raw_sha256'] != storage.digest(folder / 'raw.json')
                or submission['request_id'] != admission['request_id']):
            raise ValueError('Source helper effects are unknown or not accepted')
        component = admission['component']
        components[component] = components.get(component, 0) + 1
    if components != {'embedding': 8, 'reranker': 4}:
        raise ValueError('Source helper physical request inventory differs')
    bindings = []
    for path in sorted((case / 'work/waves').glob('*/plan.json')):
        binding = storage.read(path)['bindings']
        if binding not in bindings:
            bindings.append(binding)
    if len(bindings) != 1:
        raise ValueError('Recovery requires the original single helper wave binding')
    copied = {}
    for path in sorted((case / 'work').rglob('*')):
        if not path.is_file() or path.name in ('writer.sqlite3', 'events.sqlite3'):
            continue
        copied[path.relative_to(case).as_posix()] = storage.digest(path)
    source_files = {FIRST_CASE + '/' + name: pin for name, pin in copied.items()}
    for name in ('RUN.json', 'RUN.json.sha256', FIRST_CASE + '/PLAN.json', FIRST_CASE + '/PLAN.json.sha256',
                 FIRST_CASE + '/PREFLIGHT.json', FIRST_CASE + '/PREFLIGHT.json.sha256',
                 FIRST_CASE + '/work/native/session/events.sqlite3'):
        source_files[name] = storage.digest(directory / name)
    proof = {'source_directory': str(directory), 'source_run_sha256': reviewed['source_run_sha256'],
             'source_events_sha256': reviewed['source_events_sha256'], 'event_count': reviewed['event_count'],
             'rejected_request': reviewed['rejected_request'], 'usage': state.usage(),
             'source_files': source_files, 'copied_files': copied,
             'append_sizes': {name: (case / name).stat().st_size for name in copied
                              if name in ('work/checkpoints.jsonl', 'work/native/trace.jsonl')},
             'helper_bindings': bindings, 'original_case_code': case_plan['manifest']['code'],
             'schema_proof': _schema_proof(case, events, reviewed),
             'reviewed_code': {name: storage.digest(root / name) for name in sorted(ALLOWED_CHANGED)
                               if (root / name).is_file()}}
    return manifest, events, proof


def validate_import(root, directory, manifest=None, *, require_fence=True, check_current_code=True):
    root = Path(root).resolve()
    directory = train_run.run_path(root, directory)
    manifest = manifest or train_run.read_run(directory)
    descriptor = manifest.get('schema_recovery')
    reviewed = incident(descriptor)
    event_count = reviewed['event_count']
    if (not isinstance(descriptor, dict) or descriptor.get('version') != VERSION
            or descriptor.get('target_directory') != str(directory)
            or descriptor.get('source_run_sha256') != reviewed['source_run_sha256']
            or descriptor.get('source_events_sha256') != reviewed['source_events_sha256']):
        raise ValueError('Named schema recovery descriptor differs')
    source = train_run.run_path(root, descriptor['source_directory'])
    if check_current_code:
        _assert_inventory(root, descriptor['reviewed_code'])
    _assert_inventory(source, descriptor['source_files'])
    source_manifest = train_run.read_run(source)
    if source_manifest.get('schema_recovery'):
        validate_import(root, source, source_manifest, check_current_code=False)
    if require_fence:
        fence = storage.read(source / FENCE)
        if fence != {'version': VERSION, 'target_directory': str(directory),
                     'descriptor_sha256': fingerprint(descriptor)}:
            raise ValueError('Source is not once-bound to this recovery child')
    parent_events = _events(source / FIRST_CASE)
    _settled(parent_events, reviewed)
    child_case = directory / FIRST_CASE
    events = _events(child_case)
    marker = storage.read(directory / 'SCHEMA_IMPORTED.json')
    if (len(events) < event_count or events[1:event_count] != parent_events[1:]
            or marker != {'version': VERSION, 'descriptor_sha256': fingerprint(descriptor),
                          'header_sha256': fingerprint(events[0]),
                          'prefix_sha256': fingerprint(events[:event_count])}):
        raise ValueError('Recovery inherited native ledger prefix differs')
    _compatible_header(parent_events[0], events[0])
    if RunState(events[:event_count]).usage() != descriptor['usage']:
        raise ValueError('Inherited native usage differs')
    for name, expected in descriptor['copied_files'].items():
        path = _contained(child_case, name)
        if name in descriptor.get('append_sizes', {}):
            with path.open('rb') as stream:
                raw = stream.read(descriptor['append_sizes'][name])
            if sha256(raw).hexdigest() != expected:
                raise ValueError('Inherited append-only artifact prefix differs ' + name)
        elif not path.is_file() or storage.digest(path) != expected:
            raise ValueError('Inherited immutable work artifact differs ' + name)
    return descriptor


def validate_cache_bindings(current, historical, reference=None):
    """Allow reviewed runtime hashes while retaining physical helper identities."""
    old, new = deepcopy(historical), deepcopy(current)
    _compatible_code(old.pop('code'), new.pop('code'), reference)
    _compatible_code(old.pop('cloud_runtime', {}), new.pop('cloud_runtime', {}))
    if old != new:
        raise ValueError('Recovery cache changes snapshot, embedding, reranker or physical helper contract')


def reviewed_bindings(root, case_directory, plan, *, require_fence=True):
    descriptor = plan.get('history_source') or {}
    if descriptor.get('version') != VERSION:
        return ()
    directory = Path(case_directory).parent.parent
    if not (directory / 'SCHEMA_IMPORTED.json').exists():
        return ()
    verified = validate_import(root, directory, require_fence=require_fence)
    if verified != descriptor:
        raise ValueError('Case history descriptor differs from the reviewed named run')
    return verified['helper_bindings']


def prepare(root, parent_run, name):
    root = Path(root).resolve()
    train_run._require_runtime_checkout(root)
    source = train_run.run_path(root, parent_run)
    target = train_run.run_path(root, name)
    if source == target:
        raise ValueError('Recovery requires a new named run')
    with runner.writer_lock(source), runner.writer_lock(source / FIRST_CASE), windows_io.extended_path_io():
        parent, events, proof = inspect_source(root, source)
        reviewed = incident(proof)
        event_count = reviewed['event_count']
        descriptor = {'version': VERSION, 'target_directory': str(target), **proof}
        if not target.exists():
            child = train_run.create_run(root, name, parent['selection'], config=parent['config_path'],
                                         bindings=parent['helper_bindings'], schema_recovery=descriptor)
        else:
            child = train_run.read_run(target)
            if child.get('schema_recovery') != descriptor:
                raise ValueError('Existing recovery target differs from this exact source proof')
        case = target / FIRST_CASE
        with runner.writer_lock(target):
            if not (case / 'PLAN.json').exists():
                plans.prepare(root, case, parent['cases'][0]['query_id'], config=parent['config_path'],
                              bindings=parent['helper_bindings'], history_source=descriptor)
            case_plan = plans.inspect(root, case)
            _compatible_plan(storage.read(source / FIRST_CASE / 'PLAN.json'), case_plan)
            if not (case / 'PREFLIGHT.json').exists():
                runner.execute(root, case, mode='preflight', check_qdrant=False)
            with runner.writer_lock(case):
                _assert_inventory(source, descriptor['source_files'])
                for name, pin in descriptor['copied_files'].items():
                    destination = _contained(case, name)
                    raw = _contained(source / FIRST_CASE, name).read_bytes()
                    if sha256(raw).hexdigest() != pin:
                        raise ValueError('Source changed while copying recovery work artifact')
                    if destination.exists():
                        if storage.digest(destination) != pin:
                            raise ValueError('Existing child work artifact differs ' + name)
                    else:
                        destination.parent.mkdir(parents=True, exist_ok=True)
                        with destination.open('xb') as stream:
                            stream.write(raw)
                            stream.flush()
                            import os
                            os.fsync(stream.fileno())
                ledger = Ledger(case / 'work/native/session')
                with ledger.writer() as db:
                    current = ledger.read(db)
                    if not current:
                        raise ValueError('Recovery child native header is missing')
                    _compatible_header(events[0], current[0])
                    if len(current) > event_count or current[1:] != events[1:len(current)]:
                        raise ValueError('Recovery child has effects beyond the approved imported prefix')
                    source_db = source / FIRST_CASE / 'work/native/session/events.sqlite3'
                    with sqlite3.connect(source_db.resolve().as_uri() + '?mode=ro', uri=True) as reader:
                        records = reader.execute('SELECT seq,record FROM events WHERE seq > ? ORDER BY seq',
                                                 (len(current),)).fetchall()
                    with db:
                        db.executemany('INSERT INTO events(seq,record) VALUES (?,?)', records)
                    imported = ledger.read(db)
                storage.write(target / 'SCHEMA_IMPORTED.json', {
                    'version': VERSION, 'descriptor_sha256': fingerprint(descriptor),
                    'header_sha256': fingerprint(imported[0]), 'prefix_sha256': fingerprint(imported)})
                validate_import(root, target, child, require_fence=False)
                with runner.runtime(root, case, case_plan, recovery_rehearsal=True) as (engine, transport, cache, checkpoint):
                    before = engine.state().usage()
                    preview = engine.prepare(admit=False)
                    expected_request = fingerprint([engine.harness.identity.run_id, 'request', reviewed['requests'] + 1])
                    if (preview.get('status') != 'ready' or engine.state().usage() != before
                            or preview.get('manifest', {}).get('request_id') != expected_request):
                        raise ValueError('Recovered native next request is not a clean non-admitting preview')
                    storage.write(target / 'SCHEMA_REHEARSAL.json', {
                        'version': VERSION, 'descriptor_sha256': fingerprint(descriptor),
                        'status': 'PASS_OFFLINE_READY', 'request_id': preview['manifest']['request_id'],
                        'input_tokens': preview['input_tokens'], 'native_usage': before,
                        'provider_calls': 0, 'modal_calls': 0,
                        'controller_api_cost': transport.cost_summary(), 'helpers': cache.usage()})
                storage.write(source / FENCE, {'version': VERSION, 'target_directory': str(target),
                                             'descriptor_sha256': fingerprint(descriptor)})
                validate_import(root, target, child)
    return {'status': 'PREPARED_SCHEMA_CONTINUATION', 'run': str(target),
            'inherited_requests': reviewed['requests'], 'inherited_actions': reviewed['actions'], 'provider_calls': 0, 'modal_calls': 0}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare',))
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--source-run', required=True)
    parser.add_argument('--name', required=True)
    args = parser.parse_args(argv)
    print(json.dumps(prepare(args.root, args.source_run, args.name), ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
