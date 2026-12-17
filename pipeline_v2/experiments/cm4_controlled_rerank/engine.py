"""Durable per-arm journal; ambiguous effects are never automatically resent."""
from contextlib import contextmanager
from contextvars import ContextVar
from functools import wraps
from hashlib import sha256
import json, os, sqlite3, subprocess, time, uuid
from pathlib import Path
from pipeline_v2.agent_harness.contracts import fingerprint
from .contracts import VERSION, COUNTERS, validate, logical_id, costs, scores_valid, read
from .transport import durable, MockTransport, RealTransport, SafeFailure
_connections = ContextVar('controlled_rerank_connections', default=None)

def managed(function):

    @wraps(function)
    def wrapper(*args, **kwargs):
        opened = []
        token = _connections.set(opened)
        try:
            return function(*args, **kwargs)
        finally:
            for db in opened:
                db.close()
            _connections.reset(token)
    return wrapper

@contextmanager
def locked(root):
    root.mkdir(parents=True, exist_ok=True)
    stream = (root / 'process.lock').open('a+b')
    stream.seek(0, 2)
    if stream.tell() == 0:
        stream.write(b'0')
        stream.flush()
    stream.seek(0)
    try:
        if os.name == 'nt':
            import msvcrt
            msvcrt.locking(stream.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl
            fcntl.flock(stream.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield
    finally:
        stream.close()

# Explicit direct local dependencies used to construct, validate and rank inputs.
# Hash files without importing optional transport/provider dependencies.
REUSED_SOURCE_PATHS = (
    'pipeline_v2/agent_harness/contracts.py',
    'pipeline_v2/experiments/context_manager_v2/reranker_protocol.py',
    'pipeline_v2/experiments/context_manager_v2/reranker_modal.py',
    'pipeline_v2/experiments/context_manager_v2/shortlist_policy.py',
    'pipeline_v2/experiments/context_manager_v2/reranker_input_builder.py',
    'pipeline_v2/experiments/context_manager_v2/source_gate.py',
    'pipeline_v2/reviews/cm4_quality_r2_7b/build_inputs.py',
    'pipeline_v2/reviews/cm4_quality_r2_7b/token_limits.py',
    'pipeline_v2/reviews/cm4_quality_r2_7b/inventory.py',
    'pipeline_v2/reviews/cm4_quality_r2_5/audit_data.py',
)


def reused_source_hashes(repo):
    return {
        relative: sha256((repo / relative).read_bytes()).hexdigest()
        for relative in REUSED_SOURCE_PATHS
    }


def identity(bundle):
    package = Path(__file__).parent
    repo = package.parents[2]
    return {
        'bundle': fingerprint(bundle),
        'version': VERSION,
        'branch': subprocess.check_output(
            ['git', 'branch', '--show-current'], cwd=repo, text=True).strip(),
        'commit': subprocess.check_output(
            ['git', 'rev-parse', 'HEAD'], cwd=repo, text=True).strip(),
        'code': {
            p.name: sha256(p.read_bytes()).hexdigest()
            for p in package.glob('*.py')
        },
        'reused_sources': reused_source_hashes(repo),
    }


def connect(root, bundle, create=False):
    path = root / 'journal.sqlite3'
    existed = path.exists()
    if not existed and (not create):
        raise ValueError('Measurement not initialized')
    if not existed and any((p.name != 'process.lock' for p in root.iterdir())):
        raise ValueError('Existing artifacts without journal; reconciliation required')
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    if _connections.get() is not None:
        _connections.get().append(db)
    try:
        return check_database(db, root, bundle, existed, create)
    except BaseException:
        db.close()
        raise

def check_database(db, root, bundle, existed, create):
    if existed:
        tables = {r[0] for r in db.execute("SELECT name FROM sqlite_master WHERE type='table'")}
        if not {'manifest', 'attempts', 'aliases'} <= tables:
            db.close()
            raise ValueError('Existing journal schema corrupted')
    db.execute('PRAGMA journal_mode=WAL')
    db.execute('PRAGMA synchronous=FULL')
    db.execute('CREATE TABLE IF NOT EXISTS manifest (value TEXT NOT NULL)')
    db.execute('CREATE TABLE IF NOT EXISTS attempts (id TEXT PRIMARY KEY, logical TEXT NOT NULL, state TEXT NOT NULL,reservation TEXT NOT NULL,receipt_sha TEXT,error TEXT,elapsed REAL)')
    db.execute('CREATE TABLE IF NOT EXISTS aliases (logical TEXT PRIMARY KEY, source_attempt TEXT NOT NULL, signature TEXT NOT NULL)')
    current = identity(bundle)
    saved = db.execute('SELECT value FROM manifest').fetchall()
    if not saved:
        if existed or not create:
            raise ValueError('Missing manifest')
        db.execute('INSERT INTO manifest VALUES (?)', (json.dumps(current, sort_keys=True),))
        db.commit()
    elif len(saved) != 1 or json.loads(saved[0]['value']) != current:
        db.close()
        raise ValueError('Immutable measurement/config/code/branch drift')
    arms = {logical_id(a, bundle['scorer']): a for a in bundle['arms']}
    counts = {}
    journal = db.execute('SELECT * FROM attempts ORDER BY rowid').fetchall()
    if {p.name for p in (root / 'attempts').glob('*') if p.is_dir()} != {r['id'] for r in journal}:
        raise ValueError('Orphan attempt/intention: reconciliation required')
    for row in journal:
        if row['logical'] not in arms or len(row['id']) != 32 or any((c not in '0123456789abcdef' for c in row['id'])):
            raise ValueError('Journal identity corruption')
        expected = costs(arms[row['logical']])
        expected['retries'] = int(counts.get(row['logical'], 0) > 0)
        counts[row['logical']] = counts.get(row['logical'], 0) + 1
        if json.loads(row['reservation']) != expected or row['state'] not in ('INTENT', 'UNKNOWN', 'SUCCESS', 'FAILED_SAFE'):
            raise ValueError('Journal reservation/state corruption')
        directory = root / 'attempts' / row['id']
        if not (directory / 'intent.json').exists() or read(directory / 'intent.json') != {'logical_id': row['logical'], 'attempt_id': row['id'], 'reservation': expected}:
            raise ValueError('Intent/journal divergence')
        if row['state'] == 'SUCCESS' and (not (directory / 'raw_receipt.json').exists() or sha256((directory / 'raw_receipt.json').read_bytes()).hexdigest() != row['receipt_sha']):
            raise ValueError('Successful receipt missing/changed')
        if row['state'] == 'FAILED_SAFE' and (not (directory / 'safe_failure.json').exists() or (directory / 'submission.json').exists() or list((directory / 'client').glob('*/admission.json'))):
            raise ValueError('Unsent proof missing or contradicted')
        if row['state'] == 'FAILED_SAFE' and read(directory / 'safe_failure.json') != {'attempt_id': row['id'], 'logical_id': row['logical'], 'confirmed_unsent': True}:
            raise ValueError('Unsent proof identity mismatch')
        if row['state'] == 'SUCCESS':
            receipt_valid(read(directory / 'raw_receipt.json'), arms[row['logical']], row['logical'], row['id'], bundle, directory)
    for alias in db.execute('SELECT * FROM aliases'):
        source = next((r for r in journal if r['id'] == alias['source_attempt'] and r['state'] == 'SUCCESS'), None)
        if source is None or alias['logical'] not in arms or signature(arms[alias['logical']], bundle) != alias['signature'] or (signature(arms[source['logical']], bundle) != alias['signature']):
            raise ValueError('Invalid cache alias proof')
    return db

def signature(arm, bundle):
    return fingerprint([{k: arm[k] for k in ('run_id', 'query_case_id', 'search_query_id', 'need_id', 'query_sha256', 'documents_sha256', 'passages', 'pair_tokens')}, {k: arm.get(k) for k in ('preparation_binding', 'original_preparation_binding', 'admission_sha256', 'new_mapping_status')}, bundle['scorer'], bundle['mode']])


def physical_forecast(bundle, journal=(), finished=()):
    """Read-only admission forecast using exactly the execution cache signature."""
    by_id = {logical_id(a, bundle['scorer']): a for a in bundle['arms']}
    reusable = {signature(by_id[r['logical']], bundle) for r in journal if r['state'] == 'SUCCESS'}
    totals = {key: 0 for key in COUNTERS if key != 'inflight'}
    aliases = 0
    for arm in bundle['arms']:
        ident = logical_id(arm, bundle['scorer'])
        if ident in finished:
            continue
        prior = any(r['logical'] == ident for r in journal)
        sig = signature(arm, bundle)
        if bundle.get('reuse_identical', False) and not prior and sig in reusable:
            aliases += 1
            continue
        reusable.add(sig)
        reservation = costs(arm)
        reservation['retries'] = int(prior)
        for field in totals:
            totals[field] += reservation[field]
    return {'logical_arms': len(bundle['arms']), 'expected_aliases': aliases,
            'physical_requests': totals['requests'], 'reservations': totals}

def receipt_valid(result, arm, logical, attempt, bundle, directory=None):
    if result.get('logical_id') != logical or result.get('attempt_id') != attempt or result.get('mode') != bundle['mode']:
        raise ValueError('Foreign receipt/attempt/mode')
    scorer = bundle['scorer']
    if result.get('model') != scorer['model'] or result.get('revision') != scorer['revision']:
        raise ValueError('Receipt scorer drift')
    scores_valid(result.get('scores'), len(arm['documents']))
    if type(result.get('pair_tokens')) is not list or any((type(n) is not int or not 0 < n <= scorer['max_tokens'] for n in result['pair_tokens'])) or result['pair_tokens'] != arm['pair_tokens']:
        raise ValueError('Receipt tokenizer drift')
    if type(result.get('input_tokens')) is not int or type(result.get('output_tokens')) is not int or result['input_tokens'] != sum(arm['pair_tokens']) or (result['output_tokens'] != 0):
        raise ValueError('Receipt token usage mismatch')
    if directory is not None:
        submission_path = directory / 'submission.json'
        if not submission_path.exists():
            paths = list((directory / 'client').glob('*/submission.json'))
            if len(paths) != 1:
                raise ValueError('Submission proof unavailable')
            submission_path = paths[0]
        submission = read(submission_path)
        if not result.get('call_id') or result['call_id'] != submission.get('call_id'):
            raise ValueError('Receipt call ID mismatch')
    padded = costs(arm)['tokens']
    if 'padded_input_tokens' in result and (type(result['padded_input_tokens']) is not int or result['padded_input_tokens'] != padded):
        raise ValueError('Padding/batch token mismatch')
    if bundle['mode'] == 'real':
        from pipeline_v2.experiments.context_manager_v2.reranker_modal import ModalReranker
        request = fingerprint([scorer[k] for k in ('app_name', 'model', 'revision', 'instruction', 'max_tokens', 'batch_size', 'function_id')] + [arm['query'], arm['documents']])
        ModalReranker._validate(result, request, len(arm['documents']))

def accept(db, root, row, arm, bundle, result):
    path = root / 'attempts' / row['id'] / 'raw_receipt.json'
    persisted = read(path)
    if persisted != result:
        raise ValueError('Returned receipt differs from durable raw receipt')
    receipt_valid(persisted, arm, row['logical'], row['id'], bundle, path.parent)
    digest = sha256(path.read_bytes()).hexdigest()
    if row['state'] == 'SUCCESS' and row['receipt_sha'] != digest:
        raise ValueError('Receipt changed')
    db.execute("UPDATE attempts SET state='SUCCESS',receipt_sha=?,error=NULL WHERE id=?", (digest, row['id']))
    db.commit()

def observations(root, rows):
    """Forensic metadata is reported separately from validated SUCCESS usage."""
    output = []
    for row in rows:
        directory = root / 'attempts' / row['id']
        artifacts = []
        paths = list(directory.glob('*.json')) + list((directory / 'client').glob('*/*.json'))
        for path in sorted(paths):
            if path.name not in ('submission.json', 'server_receipt.json', 'raw_receipt.json', 'result.json', 'failure.json') and (not path.name.startswith('collection-')):
                continue
            artifact = {'path': str(path.relative_to(root)), 'sha256': sha256(path.read_bytes()).hexdigest()}
            try:
                value = read(path)
                artifact['observed_usage'] = {key: value.get(key, 'UNKNOWN') for key in ('input_tokens', 'output_tokens', 'padded_input_tokens', 'inference_seconds', 'startup_seconds', 'cost_usd')}
                artifact['call_id'] = value.get('call_id')
            except (ValueError, TypeError):
                artifact['observed_usage'] = 'UNKNOWN_INVALID_JSON'
            artifacts.append(artifact)
        output.append({'attempt_id': row['id'], 'state': row['state'], 'validated_success': row['state'] == 'SUCCESS', 'elapsed_seconds': row['elapsed'], 'artifacts': artifacts})
    return output

@managed
def status(bundle, root):
    validate(bundle)
    if not (root / 'journal.sqlite3').exists():
        return {'status': 'NOT_INITIALIZED', 'attempts': [], 'new_calls': 0}
    with locked(root):
        db = connect(root, bundle)
        rows = [dict(r) for r in db.execute('SELECT * FROM attempts ORDER BY rowid')]
        for row in rows:
            if row['state'] == 'SUCCESS':
                path = root / 'attempts' / row['id'] / 'raw_receipt.json'
                if not path.exists() or sha256(path.read_bytes()).hexdigest() != row['receipt_sha']:
                    raise ValueError('Successful receipt missing/changed')
        reserved = {k: sum((json.loads(r['reservation'])[k] for r in rows if r['state'] != 'FAILED_SAFE' or k in ('attempts', 'retries'))) for k in COUNTERS if k != 'inflight'}
        inflight = sum((r['state'] in ('INTENT', 'UNKNOWN') for r in rows))
        db.close()
        cache_db = sqlite3.connect(root / 'journal.sqlite3')
        aliases = cache_db.execute('SELECT count(*) FROM aliases').fetchone()[0]
        cache_db.close()
        return {'status': 'WAITING_RECONCILIATION' if inflight else 'BOUNDARY', 'attempts': rows, 'reserved': reserved, 'inflight': inflight, 'logical_comparisons': len(bundle['arms']), 'cache_hits': aliases, 'completed_reservations': {k: sum((json.loads(r['reservation'])[k] for r in rows if r['state'] == 'SUCCESS')) for k in COUNTERS}, 'outstanding_reservations': {k: sum((json.loads(r['reservation'])[k] for r in rows if r['state'] in ('INTENT', 'UNKNOWN'))) for k in COUNTERS}, 'submitted': sum(((root / 'attempts' / r['id'] / 'submission.json').exists() or bool(list((root / 'attempts' / r['id'] / 'client').glob('*/submission.json'))) for r in rows)), 'attempt_observations': observations(root, rows), 'known_input_tokens': sum((read(root / 'attempts' / r['id'] / 'raw_receipt.json')['input_tokens'] for r in rows if r['state'] == 'SUCCESS')), 'unknown_usage_attempts': sum((r['state'] in ('INTENT', 'UNKNOWN') for r in rows)), 'cost_usd': 'UNKNOWN'}

@managed
def execute(bundle, root, *, allow_real=False, retry_safe=False, transport=None):
    validate(bundle, real=bundle['mode'] == 'real')
    if transport is not None and (not isinstance(transport, MockTransport if bundle['mode'] == 'mock' else RealTransport)):
        raise ValueError('Transport mode mismatch')
    if bundle['mode'] == 'real' and (not allow_real):
        raise ValueError('Explicit --allow-real required')
    with locked(root):
        db = connect(root, bundle, True)
        db.execute("UPDATE attempts SET state='UNKNOWN',error='Stale intent requires reconciliation' WHERE state='INTENT'")
        db.commit()
        if db.execute("SELECT 1 FROM attempts WHERE state='UNKNOWN'").fetchone():
            db.close()
            raise ValueError('UNKNOWN global barrier')
        journal = db.execute('SELECT * FROM attempts').fetchall()
        arms_by_id = {logical_id(a, bundle['scorer']): a for a in bundle['arms']}
        finished = {r['logical'] for r in journal if r['state'] == 'SUCCESS'} | {r['logical'] for r in db.execute('SELECT * FROM aliases')}
        forecast = physical_forecast(bundle, journal, finished)['reservations']
        for field, needed in forecast.items():
            consumed = sum((json.loads(r['reservation'])[field] for r in journal if r['state'] != 'FAILED_SAFE' or field in ('attempts', 'retries')))
            if consumed + needed > bundle['budget'][field]:
                db.close()
                raise ValueError('Remaining paired work exceeds budget: ' + field)
        for arm in bundle['arms']:
            logical = logical_id(arm, bundle['scorer'])
            prior = db.execute('SELECT * FROM attempts WHERE logical=? ORDER BY rowid', (logical,)).fetchall()
            if db.execute('SELECT 1 FROM aliases WHERE logical=?', (logical,)).fetchone():
                continue
            if prior and prior[-1]['state'] == 'SUCCESS':
                continue
            if bundle.get('reuse_identical', False) and (not prior):
                source_arms = {logical_id(a, bundle['scorer']): a for a in bundle['arms']}
                candidate = next((r for r in db.execute("SELECT * FROM attempts WHERE state='SUCCESS'") if signature(source_arms[r['logical']], bundle) == signature(arm, bundle)), None)
                if candidate:
                    db.execute('INSERT INTO aliases VALUES (?,?,?)', (logical, candidate['id'], signature(arm, bundle)))
                    db.commit()
                    continue
            if prior and (not retry_safe):
                raise ValueError('Explicit safe retry required')
            reservation = costs(arm)
            reservation['retries'] = int(bool(prior))
            all_rows = db.execute('SELECT * FROM attempts').fetchall()
            for field in COUNTERS:
                consumed = sum((json.loads(r['reservation'])[field] for r in all_rows if r['state'] != 'FAILED_SAFE' or field in ('attempts', 'retries'))) if field != 'inflight' else 0
                if consumed + reservation[field] > bundle['budget'][field]:
                    raise ValueError('Budget exceeded before send: ' + field)
            attempt = uuid.uuid4().hex
            directory = root / 'attempts' / attempt
            directory.mkdir(parents=True)
            durable(directory / 'intent.json', {'logical_id': logical, 'attempt_id': attempt, 'reservation': reservation})
            db.execute('INSERT INTO attempts VALUES (?,?,?,?,NULL,NULL,NULL)', (attempt, logical, 'INTENT', json.dumps(reservation)))
            db.commit()
            plan = bundle.get('mock_plan', {}).get(logical, bundle.get('mock_plan', {}).get(arm['variant'], {}))
            if bundle['mode'] == 'mock' and plan.get('fault') == 'crash_before_send':
                os._exit(91)
            started = time.perf_counter()
            try:
                client = transport or (MockTransport(bundle.get('mock_plan', {})) if bundle['mode'] == 'mock' else RealTransport())
                result = client.submit(arm, logical, attempt, directory, bundle['scorer'])
                if not (directory / 'raw_receipt.json').exists():
                    durable(directory / 'raw_receipt.json', result)
                row = db.execute('SELECT * FROM attempts WHERE id=?', (attempt,)).fetchone()
                accept(db, root, row, arm, bundle, result)
            except Exception as error:
                safe = isinstance(error, SafeFailure) and (not (directory / 'submission.json').exists()) and (not list((directory / 'client').glob('*/admission.json')))
                state = 'FAILED_SAFE' if safe else 'UNKNOWN'
                if safe:
                    durable(directory / 'safe_failure.json', {'attempt_id': attempt, 'logical_id': logical, 'confirmed_unsent': True})
                db.execute('UPDATE attempts SET state=?,error=? WHERE id=?', (state, type(error).__name__, attempt))
                db.commit()
                raise
            finally:
                db.execute('UPDATE attempts SET elapsed=? WHERE id=?', (time.perf_counter() - started, attempt))
                db.commit()
        db.close()
    return status(bundle, root)

@managed
def collect(bundle, root, *, allow_real=False, transport=None):
    validate(bundle)
    if transport is not None and (not isinstance(transport, MockTransport if bundle['mode'] == 'mock' else RealTransport)):
        raise ValueError('Transport mode mismatch')
    with locked(root):
        db = connect(root, bundle)
        arms = {logical_id(a, bundle['scorer']): a for a in bundle['arms']}
        for row in db.execute("SELECT * FROM attempts WHERE state IN ('INTENT','UNKNOWN','SUCCESS')").fetchall():
            path = root / 'attempts' / row['id'] / 'raw_receipt.json'
            arm = arms[row['logical']]
            if row['state'] == 'SUCCESS':
                continue
            collection = uuid.uuid4().hex
            started = time.perf_counter()
            durable(path.parent / ('collection-' + collection + '-start.json'), {'attempt_id': row['id'], 'logical_id': row['logical']})
            try:
                if path.exists():
                    result = read(path)
                else:
                    if bundle['mode'] != 'real' or not allow_real:
                        raise ValueError('Only saved receipt available without explicit real collect')
                    result = (transport or RealTransport()).collect(arm, row['logical'], row['id'], path.parent, bundle['scorer'])
                accept(db, root, row, arm, bundle, result)
                durable(path.parent / ('collection-' + collection + '-end.json'), {'status': 'SUCCESS', 'elapsed_seconds': time.perf_counter() - started, 'new_submission': False})
            except Exception as error:
                durable(path.parent / ('collection-' + collection + '-end.json'), {'status': 'UNKNOWN', 'error_type': type(error).__name__, 'elapsed_seconds': time.perf_counter() - started, 'usage': 'UNKNOWN', 'new_submission': False})
                db.execute("UPDATE attempts SET state='UNKNOWN',error=? WHERE id=?", (type(error).__name__, row['id']))
                db.commit()
                raise
        db.close()
    return status(bundle, root)
