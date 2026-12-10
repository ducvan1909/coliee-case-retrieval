"""Offline, once-bound import of the settled three-request survey-span failure.

This is an artifact migration, not an inference wrapper. The original campaign
and ledger remain immutable; only a sealed continuation-target fence is added.
"""
import argparse
from contextlib import ExitStack
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from . import campaign, runner, windows_io


VERSION = 'cm4-local-survey-span-recovery-v1'
SOURCE_CAMPAIGN_SHA256 = '0e6afbbc509f6ed42a6d412b2dd918a7358a8eadcac5c070a1712ea4089a6845'
SOURCE_READY_SHA256 = 'f7013df29f0a10c258b0dff4a0da3f4e37c6757e03ed37e121faa4fb16cabe96'
SOURCE_EVENTS_SHA256 = '772ffb1109458d6f80def403f2238e057164dadffcb628bfde36ec6e1c41b104'
APPROVED_CHANGED_FILES = frozenset({
    'pipeline_v2/experiments/context_manager_v2/survey_progress.py',
    'pipeline_v2/experiments/cm4_local_runtime/campaign.py',
    'pipeline_v2/experiments/cm4_local_runtime/plan.py',
    'pipeline_v2/experiments/cm4_local_runtime/runner.py',
})
RECOVERY_MODULE = 'pipeline_v2/experiments/cm4_local_runtime/span_recovery.py'
ADDED_CLOSURE_FILES = frozenset({
    RECOVERY_MODULE,
    # The old per-case plan did not import campaign; the parent campaign pinned
    # it independently. runner -> span_recovery -> campaign now closes that edge.
    'pipeline_v2/experiments/cm4_local_runtime/campaign.py',
})
FIRST_CASE = 'cases/01-024310'
EXPECTED_REQUESTS = (
    'f330d25b9452ac757aa45dacadf29f044ed3878dfacccd68f1fde94096f4026f',
    '160721490346deffe05d1ead5520fa9c44ebfb320a496bfcd24dccf2956556ee',
    '7b7ebe57cb9fdc6832d06245525291d5c5dc43fdef8caadb83ad15d503e6a75d',
)


def _contained(directory, relative):
    directory = Path(directory).resolve()
    path = (directory / relative).resolve()
    if not path.is_relative_to(directory) or path == directory:
        raise ValueError('Recovery path escapes its bound directory')
    return path


def _events(directory):
    return Ledger(Path(directory) / 'work/native/session').read()


def _settled(events, *, started):
    if not events or events[0]['kind'] != 'run_created':
        raise ValueError('Recovery requires an existing canonical run header')
    state = RunState(events)
    usage = state.usage()
    expected = {'requests': 3 if started else 0, 'actions': 3 if started else 0,
                'retries': 0, 'tool_calls': 0, 'unknown_receipts': 0,
                'reported_input_tokens': 16442 if started else 0,
                'reported_output_tokens': 829 if started else 0}
    if any(usage.get(key) != value for key, value in expected.items()):
        raise ValueError('Source is not the exact settled survey-span failure')
    if (state.in_flight or state.pending_action or state.active_action or state.final
            or state.pending_assessments or state.assessments):
        raise ValueError('Recovery refuses pending, terminal or assessment state')
    expected_kinds = ['run_created'] + (['request_admitted', 'request_result',
                                       'action_started', 'action_result'] * 3 if started else [])
    if [event['kind'] for event in events] != expected_kinds:
        raise ValueError('Unexpected source effects or event order')
    if [event['seq'] for event in events] != list(range(1, len(events) + 1)):
        raise ValueError('Source event sequence is not contiguous')
    if started:
        if tuple(state.requests) != EXPECTED_REQUESTS:
            raise ValueError('Recovery request identities differ')
        for event in events:
            if event['kind'] == 'request_result' and (
                    event.get('status') != 'success' or not event.get('received_response')):
                raise ValueError('Source receipt is not a confirmed received response')
            if event['kind'] == 'action_started' and (
                    event.get('executes_tool') or event['action']['action'] != 'assess_source_needs'):
                raise ValueError('Source contains an unapproved action')
            if event['kind'] == 'action_result' and event.get('status') != 'success':
                raise ValueError('Source action did not settle successfully')
        context = events[-1].get('cm_context') or {}
        if (context.get('survey', {}).get('revision') != 3
                or context.get('survey', {}).get('phase') != 'survey'):
            raise ValueError('Source is not the stopped survey revision')
    return state


def _inventory(directory, names):
    return {name: storage.digest(_contained(directory, name)) for name in sorted(names)}


def _assert_inventory(directory, inventory):
    for name, digest in inventory.items():
        path = _contained(directory, name)
        if not path.is_file() or storage.digest(path) != digest:
            raise ValueError('Recovery artifact drift: ' + name)


def _copied_names(source_case):
    names = []
    for relative in ('work/native/session/manifests', 'work/native/openrouter_requests'):
        base = source_case / relative
        names.extend(path.relative_to(source_case).as_posix()
                     for path in base.rglob('*') if path.is_file())
    return sorted(names)


def _check_work_files(case_dir, expected):
    """Neither helper journals nor extra controller attempts may appear in parent."""
    expected = set(expected)
    # The zero-effect SQLite lock is observational, not ledger history.
    ignored = 'work/native/session/writer.sqlite3'
    actual = {path.relative_to(case_dir).as_posix()
              for path in (case_dir / 'work').rglob('*') if path.is_file()}
    if actual - {ignored} != expected:
        raise ValueError('Source work inventory has new or missing effects')
    allowed_directories = set()
    for name in expected | {ignored}:
        allowed_directories.update(parent.as_posix() for parent in Path(name).parents
                                   if parent.as_posix() != '.')
    actual_directories = {path.relative_to(case_dir).as_posix()
                          for path in (case_dir / 'work').rglob('*') if path.is_dir()}
    if actual_directories - allowed_directories:
        raise ValueError('Source has unexpected helper/effect directories')


def _response_proof(source_case, events):
    requests = {event['request_id']: event for event in events if event['kind'] == 'request_admitted'}
    receipts = {event['request_id']: event for event in events if event['kind'] == 'request_result'}
    expected_files = set()
    total = Decimal(0)
    for request_id in EXPECTED_REQUESTS:
        event = requests[request_id]
        manifest_name = Path(event['cm_manifest_path']).as_posix()
        manifest_path = _contained(source_case / 'work/native/session', manifest_name)
        manifest = json.loads(manifest_path.read_bytes())
        folder = source_case / 'work/native/openrouter_requests' / request_id
        attempt = json.loads((folder / 'attempt.json').read_bytes())
        response = json.loads((folder / 'response.json').read_bytes())
        body = json.loads(response['body'])
        metadata = receipts[request_id]['transport_metadata']
        payload_hash = sha256(event['payload'].encode()).hexdigest()
        if (fingerprint(manifest) != event['cm_manifest_sha256']
                or manifest['request_id'] != request_id
                or manifest['payload_sha256'] != payload_hash
                or attempt['request_id'] != request_id
                or attempt['payload_sha256'] != payload_hash
                or attempt['body_sha256'] != fingerprint(attempt['body'])
                or attempt['schema_sha256'] != fingerprint(manifest['schema'])
                or response['status_code'] != 200
                or body.get('id') != metadata.get('call_id')
                or body.get('usage') != metadata.get('api_usage')
                or metadata.get('retry_count') != 0
                or metadata.get('http_status') != 200):
            raise ValueError('Source admission/manifest/raw receipt binding differs')
        usage = body['usage']
        if (usage['prompt_tokens'] != receipts[request_id]['input_tokens']
                or usage['completion_tokens'] != receipts[request_id]['output_tokens']
                or usage.get('completion_tokens_details', {}).get('reasoning_tokens', 0) != 0):
            raise ValueError('Source receipt token accounting differs')
        total += Decimal(str(usage['cost']))
        expected_files.update({
            'work/native/session/' + manifest_name,
            'work/native/openrouter_requests/' + request_id + '/attempt.json',
            'work/native/openrouter_requests/' + request_id + '/response.json',
        })
    if total != Decimal('0.001595278') or set(_copied_names(source_case)) != expected_files:
        raise ValueError('Source physical attempts/cost inventory differs')
    return {'physical_attempts': 3, 'known_cost_usd': str(total), 'unknown_cost_requests': 0,
            'reported_input_tokens': 16442, 'reported_output_tokens': 829,
            'reasoning_tokens': 0, 'helper_calls': 0}


def inspect_source(root, source):
    """Verify the authorized original without accepting an edited source seal."""
    root, source = campaign.campaign_path(root, source)
    if storage.digest(source / 'CAMPAIGN.json') != SOURCE_CAMPAIGN_SHA256:
        raise ValueError('Not the authorized stopped parent campaign')
    if storage.digest(source / 'READY.json') != SOURCE_READY_SHA256:
        raise ValueError('Parent original plan hash inventory changed')
    manifest = storage.read(source / 'CAMPAIGN.json')
    if manifest['root'] != str(root) or manifest['directory'] != str(source):
        raise ValueError('Parent campaign location changed')
    if manifest.get('historical_state_imported') or [row['query_id'] for row in manifest['cases']] != list(campaign.LOCKED_TEN):
        raise ValueError('Parent selection/lineage differs')
    root_inventory = {}
    source_names = {'CAMPAIGN.json', 'CAMPAIGN.json.sha256', 'READY.json', 'READY.json.sha256'}
    plans = []
    for row in manifest['cases']:
        case_dir = source / row['run_relative']
        case_plan = storage.read(case_dir / 'PLAN.json')
        campaign._check_case(manifest, row, case_plan)
        preflight = storage.read(case_dir / 'PREFLIGHT.json')
        if (preflight.get('plan_sha256') != fingerprint(case_plan)
                or preflight.get('status') != 'PASS_LOCAL_OPENROUTER_PREPARE'):
            raise ValueError('Parent preflight binding differs')
        for name, info in case_plan['manifest']['files'].items():
            digest = info['sha256']
            if name in root_inventory and root_inventory[name] != digest:
                raise ValueError('Parent plans disagree about original input hashes')
            root_inventory[name] = digest
        for name in ('PLAN.json', 'PLAN.json.sha256', 'PREFLIGHT.json', 'PREFLIGHT.json.sha256'):
            source_names.add(row['run_relative'] + '/' + name)
        events = _events(case_dir)
        state = _settled(events, started=row['query_id'] == campaign.LOCKED_TEN[0])
        if state.config['cm23']['run_binding']['local_plan'] != case_plan:
            raise ValueError('Source run header differs from its original plan')
        source_names.add(row['run_relative'] + '/work/native/session/events.sqlite3')
        if (case_dir / 'RESULT.json').exists() or (case_dir / 'work/helper-rpc').exists():
            raise ValueError('Parent has terminal or helper effects')
        if row['query_id'] != campaign.LOCKED_TEN[0] and _copied_names(case_dir):
            raise ValueError('Unstarted parent case has physical request artifacts')
        work_names = {path.relative_to(case_dir).as_posix()
                      for path in (case_dir / 'work').rglob('*') if path.is_file()
                      and path.name != 'writer.sqlite3'}
        allowed_work = {'work/native/session/events.sqlite3', 'work/native/trace.jsonl',
                        'work/checkpoints.jsonl', 'work/helper-allowance.json',
                        'work/helper-allowance.json.sha256'} | set(_copied_names(case_dir))
        if work_names - allowed_work:
            raise ValueError('Parent has unapproved helper or runtime effects')
        _check_work_files(case_dir, work_names)
        source_names.update(row['run_relative'] + '/' + name for name in work_names)
        plans.append(case_plan)
    ready = storage.read(source / 'READY.json')
    expected_ready = {
        'version': campaign.VERSION, 'campaign_sha256': fingerprint(manifest),
        'case_plans': {row['query_id']: storage.digest(source / row['run_relative'] / 'PLAN.json')
                       for row in manifest['cases']},
        'provider_calls': 0, 'modal_calls': 0, 'case_count': 10, 'scope': 'full_case_v1',
    }
    if ready != expected_ready:
        raise ValueError('Parent READY binding differs')
    for name, digest in {**root_inventory, **manifest['source_pins']}.items():
        if name not in APPROVED_CHANGED_FILES and storage.digest(_contained(root, name)) != digest:
            raise ValueError('Unapproved parent input/code drift: ' + name)
    first = source / FIRST_CASE
    events = _events(first)
    if fingerprint(events) != SOURCE_EVENTS_SHA256:
        raise ValueError('Source ledger differs from the authorized stopped prefix')
    cost = _response_proof(first, events)
    copied = _inventory(first, _copied_names(first))
    source_names.update(FIRST_CASE + '/' + name for name in copied)
    return manifest, events, {
        'source_campaign_directory': str(source),
        'source_campaign_sha256': storage.digest(source / 'CAMPAIGN.json'),
        'source_files': _inventory(source, source_names),
        'events_sha256': fingerprint(events), 'event_count': len(events),
        'usage': RunState(events).usage(),
        'context_sha256': fingerprint(events[-1]['cm_context']),
        'copied_files': copied, 'baseline_cost': cost,
    }


def _descriptor(root, source, target):
    manifest, events, proof = inspect_source(root, source)
    return manifest, events, {'version': VERSION, 'query_id': campaign.LOCKED_TEN[0],
                             'target_directory': str(target), **proof}


def _copy_exact(source_case, target_case, inventory):
    for relative, digest in inventory.items():
        destination = _contained(target_case, relative)
        if destination.exists():
            if storage.digest(destination) != digest:
                raise ValueError('Existing child import artifact differs: ' + relative)
            continue
        raw = _contained(source_case, relative).read_bytes()
        if sha256(raw).hexdigest() != digest:
            raise ValueError('Parent artifact changed while importing: ' + relative)
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open('xb') as stream:
            stream.write(raw)
            stream.flush()
            import os
            os.fsync(stream.fileno())


def _compatible_mapping(old, new):
    """Allow reviewed code changes, but no missing or unrelated added inputs."""
    if set(old) - set(new) or set(new) - set(old) - ADDED_CLOSURE_FILES:
        raise ValueError('Child code/input inventory membership changed')
    if any(new[name] != value for name, value in old.items()
           if name not in APPROVED_CHANGED_FILES):
        raise ValueError('Child code/input inventory has unapproved drift')


def _compatible_plans(old, new):
    old, new = deepcopy(old), deepcopy(new)
    if old.get('fresh') is not True or old.get('inherited_state') is not False:
        raise ValueError('Parent plan is not the original fresh plan')
    if new.get('fresh') is not False or new.get('inherited_state') is not True or not new.get('history_source'):
        raise ValueError('Child plan must explicitly inherit historical state')
    new.pop('history_source')
    new['fresh'], new['inherited_state'] = True, False
    for key in ('code', 'files'):
        _compatible_mapping(old['manifest'][key], new['manifest'][key])
        new['manifest'][key] = old['manifest'][key]
    if old != new:
        raise ValueError('Child plan changed policy, model, source, target or limits')


def _compatible_headers(old, new):
    old, new = deepcopy(old), deepcopy(new)
    if old['full_query'] != new['full_query'] or old['initial_result'] != new['initial_result']:
        raise ValueError('Child source initialization differs from parent')
    old_config, new_config = old['config'], new['config']
    _compatible_plans(old_config['cm23']['run_binding']['local_plan'],
                      new_config['cm23']['run_binding']['local_plan'])
    _compatible_mapping(old_config['cm23']['code'], new_config['cm23']['code'])
    for config in (old_config, new_config):
        for key in ('profile_fingerprint', 'run_id'):
            config['identity'].pop(key, None)
        config['cm23'].pop('code')
        config['cm23']['run_binding'].pop('local_plan')
    if old_config != new_config:
        raise ValueError('Child run configuration changed beyond reviewed code/lineage')


def _import_events(source_case, target_case, events):
    ledger = Ledger(target_case / 'work/native/session')
    with ledger.writer() as db:
        child = ledger.read(db)
        if not child or child[0]['kind'] != 'run_created':
            raise ValueError('Child fresh header is missing')
        header = child[0]
        _compatible_headers(events[0], header)
        if len(child) > len(events) or child[1:] != events[1:len(child)]:
            raise ValueError('Child contains effects beyond the proved import prefix')
        source_db = source_case / 'work/native/session/events.sqlite3'
        with sqlite3.connect(source_db.resolve().as_uri() + '?mode=ro', uri=True) as reader:
            records = reader.execute('SELECT seq,record FROM events WHERE seq > ? ORDER BY seq',
                                     (len(child),)).fetchall()
        with db:
            db.executemany('INSERT INTO events(seq,record) VALUES (?,?)', records)
        imported = ledger.read(db)
        if imported[1:] != events[1:] or RunState(imported).usage() != RunState(events).usage():
            raise ValueError('Imported ledger prefix/accounting differs')
    return header


def validate_import(root, directory, manifest):
    """Fail closed before run if parent proof or inherited child prefix changed."""
    root, directory = campaign.campaign_path(root, directory)
    descriptor = storage.read(directory / 'HISTORY_SOURCE.json')
    if (descriptor.get('version') != VERSION or descriptor.get('target_directory') != str(directory)
            or descriptor.get('query_id') != campaign.LOCKED_TEN[0]
            or descriptor.get('source_campaign_sha256') != SOURCE_CAMPAIGN_SHA256
            or manifest.get('history_source_sha256') != fingerprint(descriptor)):
        raise ValueError('Continuation descriptor binding differs')
    source = Path(descriptor['source_campaign_directory'])
    campaign.campaign_path(root, source)
    if storage.digest(source / 'CAMPAIGN.json') != SOURCE_CAMPAIGN_SHA256:
        raise ValueError('Continuation no longer references the authorized parent')
    if storage.digest(source / 'READY.json') != SOURCE_READY_SHA256:
        raise ValueError('Continuation parent original plan hashes changed')
    _assert_inventory(source, descriptor['source_files'])
    parent_manifest = storage.read(source / 'CAMPAIGN.json')
    for row in parent_manifest['cases']:
        prefix = row['run_relative'] + '/'
        expected_work = {name[len(prefix):] for name in descriptor['source_files']
                         if name.startswith(prefix + 'work/')}
        _check_work_files(source / row['run_relative'], expected_work)
        if (source / row['run_relative'] / 'RESULT.json').exists():
            raise ValueError('Parent acquired a terminal result after migration')
    fence = storage.read(source / 'CONTINUATION_TARGET.json')
    if fence != {'version': VERSION, 'target_directory': str(directory),
                 'history_source_sha256': fingerprint(descriptor)}:
        raise ValueError('Continuation target is not the once-bound child')
    marker = storage.read(directory / 'HISTORY_IMPORTED.json')
    source_events = _events(source / FIRST_CASE)
    if fingerprint(source_events) != SOURCE_EVENTS_SHA256 or descriptor['events_sha256'] != SOURCE_EVENTS_SHA256:
        raise ValueError('Parent ledger prefix drift')
    _settled(source_events, started=True)
    child_case = directory / FIRST_CASE
    child_events = _events(child_case)
    if not child_events:
        raise ValueError('Child inherited ledger is missing')
    _compatible_headers(source_events[0], child_events[0])
    count = descriptor['event_count']
    if (len(child_events) < count or child_events[1:count] != source_events[1:]
            or marker != {'version': VERSION,
                          'history_source_sha256': fingerprint(descriptor),
                          'child_header_sha256': fingerprint(child_events[0]),
                          'inherited_prefix_sha256': fingerprint(child_events[:count]),
                          'event_count': count,
                          'baseline_cost': descriptor['baseline_cost']}):
        raise ValueError('Inherited ledger prefix/import marker differs')
    if RunState(child_events[:count]).usage() != descriptor['usage']:
        raise ValueError('Inherited usage differs')
    _assert_inventory(child_case, descriptor['copied_files'])
    if fingerprint(child_events[count - 1].get('cm_context')) != descriptor['context_sha256']:
        raise ValueError('Inherited survey context differs')
    if child_events[0]['config']['cm23']['run_binding']['local_plan'].get('history_source') != descriptor:
        raise ValueError('Child run header is not lineage bound')
    return marker


def prepare(root, source, target):
    root, source = campaign.campaign_path(root, source)
    _, target = campaign.campaign_path(root, target)
    if source == target or target.is_relative_to(source) or source.is_relative_to(target):
        raise ValueError('Continuation requires a separate sibling campaign directory')
    with runner.writer_lock(source), windows_io.extended_path_io(), ExitStack() as locks:
        parent = storage.read(source / 'CAMPAIGN.json')
        for row in parent['cases']:
            locks.enter_context(runner.writer_lock(_contained(source, row['run_relative'])))
        source_manifest, events, descriptor = _descriptor(root, source, target)
        target.mkdir(parents=True, exist_ok=True)
        history = target / 'HISTORY_SOURCE.json'
        if not history.exists() and any(target.iterdir()):
            raise ValueError('Continuation target is not empty')
        storage.write(history, descriptor)
        storage.write(source / 'CONTINUATION_TARGET.json', {
            'version': VERSION, 'target_directory': str(target),
            'history_source_sha256': fingerprint(descriptor),
        })
        if (target / 'HISTORY_IMPORTED.json').exists():
            with runner.writer_lock(target):
                manifest = campaign.inspect_campaign(root, target)
                validate_import(root, target, manifest)
            return {'status': 'PREPARED_CONTINUATION', 'campaign_dir': str(target),
                    'inherited_requests': 3, 'provider_calls': 0, 'modal_calls': 0,
                    'baseline_cost': descriptor['baseline_cost']}
        campaign.prepare_campaign(root, target, selection=source_manifest['selection_path'],
                                  config=source_manifest['config_path'],
                                  bindings=source_manifest['helper_bindings'], check_qdrant=False)
        with runner.writer_lock(target), runner.writer_lock(target / FIRST_CASE):
            _assert_inventory(source, descriptor['source_files'])
            child_case = target / FIRST_CASE
            _copy_exact(source / FIRST_CASE, child_case, descriptor['copied_files'])
            header = _import_events(source / FIRST_CASE, child_case, events)
            child_events = _events(child_case)
            storage.write(target / 'HISTORY_IMPORTED.json', {
                'version': VERSION, 'history_source_sha256': fingerprint(descriptor),
                'child_header_sha256': fingerprint(header),
                'inherited_prefix_sha256': fingerprint(child_events),
                'event_count': len(events), 'baseline_cost': descriptor['baseline_cost'],
            })
            manifest = storage.read(target / 'CAMPAIGN.json')
            validate_import(root, target, manifest)
        return {'status': 'PREPARED_CONTINUATION', 'campaign_dir': str(target),
                'inherited_requests': 3, 'provider_calls': 0, 'modal_calls': 0,
                'baseline_cost': descriptor['baseline_cost']}


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare',))
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--source-campaign', type=Path, required=True)
    parser.add_argument('--campaign-dir', type=Path, required=True)
    args = parser.parse_args(argv)
    value = prepare(args.root, args.source_campaign, args.campaign_dir)
    print(json.dumps(value, ensure_ascii=False))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
