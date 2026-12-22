"""Continue a retained, clean offline fixture checkpoint after host interruption."""
import argparse, json, hashlib, sqlite3, subprocess, sys, time, tempfile
from pathlib import Path
from .core import Registry, approved_sessions, session_key, accounting, report_path
from .__main__ import write
from pipeline_v2.experiments.cm4_r36_replay.engine_probe import prepare_scope_fixture
from pipeline_v2.agent_harness.contracts import fingerprint

def require(ok, reason):
    if not ok:
        raise ValueError(reason)

def verify_worker(path, expected):
    require(hashlib.sha256(path.read_bytes()).hexdigest() == expected, 'Frozen worker digest differs')

def validate_unrecorded(directory):
    require(not (directory / 'native').exists(), 'Unrecorded native fixture state requires investigation; never replay')

def validate_attempt_mapping(results, state):
    expected = {}
    for row in results:
        for step in row['result']['rows']:
            require(step['attempt_id'] not in expected, 'Duplicate completed attempt proof')
            expected[step['attempt_id']] = (row['session_id'], step)
    require({a['id'] for a in state['attempts']} == set(expected), 'Registry attempt set differs from completed proof')
    for attempt in state['attempts']:
        sid, step = expected[attempt['id']]
        receipt = json.loads(attempt['receipt'])
        reservation = json.loads(attempt['reservation'])
        require(attempt['state'] == 'COMMITTED' and attempt['session_id'] == sid and (attempt['native_id'] == step['native_request_id']), 'Registry attempt scope differs')
        require(receipt.get('_registry_validated') is True and receipt['attempt_id'] == attempt['id'] and (receipt['session_id'] == sid) and (receipt['native_request_id'] == attempt['native_id']) and (receipt['payload_binding'] == attempt['payload_binding']), 'Registry receipt proof differs')
        require(receipt['input_tokens'] == step['input_tokens'] <= reservation['input_tokens'] and receipt['output_tokens'] == step['output_tokens'] <= reservation['output_tokens'], 'Registry reservation/usage differs')
        require(attempt['native_head'] == step['native_head'], 'Registry committed head differs')
    return True

def run(output):
    validation_start = time.perf_counter()
    validation_cpu = time.process_time()
    output = report_path(output)
    report = json.loads((output / 'RUNNER_MATRIX.json').read_text(encoding='utf8'))
    root = Path(report['fixture_root']).resolve()
    require(root.is_relative_to(Path(tempfile.gettempdir()).resolve()) and root.name.startswith('r36b-native-'), 'Fixture checkpoint proof differs')
    worker = Path(__file__).with_name('native_worker.py').resolve()
    expected = report['frozen_worker_sha256']
    verify_worker(worker, expected)
    registry = Registry(root / 'registry')
    state = registry.status()
    require(not state['stop'] and all((a['state'] == 'COMMITTED' for a in state['attempts'])), 'Fixture checkpoint proof differs')
    descriptors = list(reversed(approved_sessions()))
    results = report['sessions']
    require(0 < len(results) < 6, 'Fixture checkpoint proof differs')
    validate_attempt_mapping(results, state)
    for i, row in enumerate(results):
        desc = descriptors[i]
        require(row['session_id'] == session_key(desc) and row['result']['status'] == 'PASS' and (row['result']['executed_worker_sha256'] == expected), 'Fixture checkpoint proof differs')
        require(len(row['result']['rows']) == report['bounded_mock_steps'] and all((r['native_action_status'] in ('success', 'duplicate') for r in row['result']['rows'])), 'Fixture checkpoint proof differs')
        request = json.loads((root / str(i) / 'request.json').read_text(encoding='utf8'))
        require(request['runner_descriptor'] == desc, 'Fixture checkpoint proof differs')
        h = hashlib.sha256((root / str(i) / 'prefix.jsonl').read_bytes()).hexdigest()
        require(h == desc['prefix_sha256'], 'Fixture checkpoint proof differs')
        db = sqlite3.connect((root / str(i) / 'native/events.sqlite3').as_uri() + '?mode=ro', uri=True)
        try:
            events = [dict(seq=n, **json.loads(raw)) for n, raw in db.execute('SELECT seq,record FROM events ORDER BY seq')]
        finally:
            db.close()
        stored = next((s for s in state['sessions'] if s['id'] == row['session_id']))
        require(fingerprint(events) == stored['head'] == row['result']['final_head'], 'Fixture checkpoint proof differs')
        del events
    accepted = json.loads(Path('pipeline_v2/reviews/cm4_r36a_replay/MATRIX.json').read_text(encoding='utf8'))
    start = time.perf_counter()
    prior_wall = report['wall_seconds']
    write(output / 'CONTINUATION_CHECK.json', dict(profile='OFFLINE_CLEAN_FIXTURE_CHECKPOINT_ONLY', prior_complete_sessions=len(results), no_unresolved_attempts=True, validation_wall_seconds=time.perf_counter() - validation_start, validation_cpu_seconds=time.process_time() - validation_cpu, frozen_worker_sha256=expected, fixture_root=str(root)))
    for i in range(len(results), 6):
        desc = descriptors[i]
        directory = root / str(i)
        validate_unrecorded(directory)
        if directory.exists():
            request = json.loads((directory / 'request.json').read_text(encoding='utf8'))
            require(request['runner_descriptor'] == desc and request['directory'] == str(directory), 'Fixture checkpoint proof differs')
        else:
            prior = next((s for s in accepted['scopes'] if all((s['scope'].get(k) == v for k, v in desc['scope'].items()))))
            scope = dict(desc['scope'], sq_order=prior['sq_order'], request_id=prior['scope']['request_id'])
            request, _ = prepare_scope_fixture(scope, desc['variant'], directory, Path('E:/Git/coliee-case-retrieval'))
            request['runner_descriptor'] = desc
            write(directory / 'request.json', request)
        verify_worker(worker, expected)
        write(output / 'FIXTURE_LOCATION.json', dict(profile='OFFLINE_FIXTURE_LOCATION_NOT_OPERATIONAL_MANIFEST', fixture_root=str(root), registry_root=str(root / 'registry'), registry_identity=registry.identity, status='WORKER_STARTING', current_index=i, session_id=session_key(desc), request=str(directory / 'request.json'), frozen_worker_sha256=expected, operational_ready=False))
        destination = directory / 'RUNNER_RESULT.json'
        command = [sys.executable, '-I', '-B', str(worker), '--request', str(directory / 'request.json'), '--registry', str(root / 'registry'), '--session-id', session_key(desc), '--output', str(destination), '--steps', str(report['bounded_mock_steps'])]
        try:
            child = subprocess.run(command, capture_output=True, text=True, timeout=600)
            result = json.loads(destination.read_text(encoding='utf8')) if destination.exists() else dict(status='UNKNOWN', error=child.stderr[-3000:])
            require(result.get('executed_worker_sha256') == expected, 'Fixture checkpoint proof differs')
        except subprocess.TimeoutExpired:
            registry.recover()
            result = dict(status='UNKNOWN', error='Fixture child deadline; no resend')
        results.append(dict(session_id=session_key(desc), scope=desc['scope'], variant=desc['variant'], result=result))
        report.update(sessions=results, registry=registry.status(), accounting=accounting(registry), wall_seconds=prior_wall + time.perf_counter() - start, continuation='Prior three completed sessions retained after host interruption; absent native sessions only executed')
        write(output / 'RUNNER_MATRIX.json', report)
        print(json.dumps(dict(index=i, status=result['status'])), flush=True)
        if result['status'] != 'PASS':
            raise RuntimeError('Fixture continuation blocked')
    report['six_fixture_workers_pass'] = True
    report['retained_for_independent_audit'] = True
    write(output / 'RUNNER_MATRIX.json', report)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    run(args.output)
if __name__ == '__main__':
    main()
