"""Durable M6 admission around the accepted M3 arbitrary-query hybrid runtime."""
from dataclasses import asdict, dataclass
from contextlib import closing, contextmanager
from hashlib import sha256
import json
import math
from pathlib import Path
import sqlite3
import sys
from threading import Event, Thread
from time import perf_counter
from urllib.parse import urlsplit

from requests import HTTPError

from .agent_harness import ToolResult
from .agent_harness.contracts import HarnessError, encode, fingerprint, source_hash
from .full_corpus.storage import FullQdrant
from .full_search.hybrid import RUNTIME_DIR, POLICY, CHANNEL_BUDGET, DENSE_CAP, RRF_K, OUTPUT_CAP, _best_cases
from .m4 import _lead
from .sparse_bm25.index import SparseHybridSession
from .retrieval_diagnostics import capture as capture_diagnostic
from .runtime_timing import measure, timed

VERSION = 'm6-live-hybrid-v3'
CHANNELS = ('case_bm25', 'passage_bm25', 'dense_passage')
MAX_OUTPUT_CAP = 50
# Qdrant exact search requires a server-side duration. Keep a long safety
# limit on the server and no read deadline on the HTTP client.
M6_DENSE_SERVER_TIMEOUT_SECONDS = 86400
M6_DENSE_CONNECT_TIMEOUT_SECONDS = 10
M6_WAIT_PROGRESS_SECONDS = 60


@contextmanager
def _report_pending(label):
    """Report a pending operation without inferring its remote state."""
    done = Event()
    started = perf_counter()

    def report_wait():
        while not done.wait(M6_WAIT_PROGRESS_SECONDS):
            print(f'M6 {label}: awaiting result after {perf_counter() - started:.0f}s '
                  '(operation progress unavailable)', file=sys.stderr, flush=True)

    heartbeat = Thread(target=report_wait, daemon=True)
    heartbeat.start()
    try:
        yield
    finally:
        done.set()
        heartbeat.join()


class M6Qdrant(FullQdrant):
    """Apply the M6 timeout to the inherited exact query only."""

    def _request(self, method, path, body=None, allow404=False):
        if method != 'POST' or not path.startswith(self.path + '/points/query?timeout='):
            return super()._request(method, path, body, allow404)
        previous_timeout = self.timeout
        self.timeout = (M6_DENSE_CONNECT_TIMEOUT_SECONDS, None)
        try:
            path = f'{self.path}/points/query?timeout={M6_DENSE_SERVER_TIMEOUT_SECONDS}'
            with _report_pending('Qdrant exact'):
                return super()._request(method, path, body, allow404)
        finally:
            self.timeout = previous_timeout


def _http_failure(exc):
    """Keep safe REST diagnostics without copying response bodies or request headers."""
    if not isinstance(exc, HTTPError) or exc.response is None:
        return {}
    response = exc.response
    request = response.request
    path = urlsplit(request.url).path if request is not None and request.url else ''
    if path.endswith('/points/query'):
        endpoint = 'points/query'
    elif path.endswith('/points/count'):
        endpoint = 'points/count'
    elif path.startswith('/collections/'):
        endpoint = 'collection'
    else:
        endpoint = 'unknown'
    return {'http_status': response.status_code, 'http_endpoint': endpoint,
            'http_timeout_reported': 'timeout' in response.text.casefold() or
                                     'timed out' in response.text.casefold()}


class EmbeddingBudgetExceeded(HarnessError):
    pass


@dataclass(frozen=True)
class EmbeddingBudget:
    max_requests: int
    max_input_tokens: int

    def __post_init__(self):
        if any(type(value) is not int or value < 0 for value in asdict(self).values()):
            raise HarnessError('Embedding caps must be explicit nonnegative integers')


def implementation_binding():
    root = Path(__file__).resolve().parents[1]
    names = ('pipeline_v2/m6_hybrid.py', 'pipeline_v2/retrieval_diagnostics.py', 'pipeline_v2/full_search/hybrid.py',
             'pipeline_v2/sparse_bm25/index.py', 'pipeline_v2/optimization_v2/runtime.py',
             'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json')
    return {'version': VERSION, 'files': {name: sha256((root / name).read_bytes()).hexdigest() for name in names},
            'policy': POLICY, 'channel_budget': CHANNEL_BUDGET, 'dense_cap': DENSE_CAP,
            'dense_server_timeout_seconds': M6_DENSE_SERVER_TIMEOUT_SECONDS,
            'dense_http_connect_timeout_seconds': M6_DENSE_CONNECT_TIMEOUT_SECONDS,
            'dense_http_read_timeout_seconds': None,
            'rrf_k': RRF_K, 'output_cap': MAX_OUTPUT_CAP, 'default_output_cap': OUTPUT_CAP}


def fuse_m6_channels(channels, limit):
    """Widen accepted case-rank RRF output without changing channel retrieval."""
    if type(limit) is not int or not 1 <= limit <= MAX_OUTPUT_CAP:
        raise HarnessError(f'M6 hybrid limit must be between 1 and {MAX_OUTPUT_CAP}')
    leads = {}
    for channel, hits in channels.items():
        for hit in _best_cases(hits):
            leads.setdefault(hit['case_id'], {})[channel] = hit
    rows = [{'case_id': case, 'channels': matches,
             'score': math.fsum(1 / (RRF_K + hit['rank']) for hit in matches.values())}
            for case, matches in leads.items()]
    return sorted(rows, key=lambda row: (-row['score'], row['case_id']))[:limit]


@dataclass(frozen=True)
class UnlimitedEmbeddingBudget(EmbeddingBudget):
    """Explicit local-run opt-in; each embedding request still validates its fit."""
    def __post_init__(self):
        if any(value is not None and (type(value) is not int or value < 0)
               for value in asdict(self).values()):
            raise HarnessError('Invalid optional local embedding budget')


class EmbeddingJournal:
    """Append-only reservations and M3 ledger links; never infer known usage from missing receipts."""
    def __init__(self, run_dir, root, budget):
        if not isinstance(budget, EmbeddingBudget):
            raise HarnessError('Explicit EmbeddingBudget required')
        self.root, self.directory, self.budget = Path(root).resolve(), Path(run_dir), budget
        self.path = self.directory / 'embedding_events.sqlite3'
        self.context = None

    def _db(self):
        self.directory.mkdir(parents=True, exist_ok=True)
        db = sqlite3.connect(self.path)
        db.execute('PRAGMA synchronous=FULL')
        db.executescript("""CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, body BLOB NOT NULL);
            CREATE TRIGGER IF NOT EXISTS no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT,'append only'); END;
            CREATE TRIGGER IF NOT EXISTS no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT,'append only'); END;""")
        return db

    def events(self):
        if not self.path.exists(): return []
        with closing(sqlite3.connect(self.path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
            return [json.loads(row[0]) for row in db.execute('SELECT body FROM events ORDER BY id')]

    def append(self, kind, **fields):
        row = {'kind': kind, **fields}
        with closing(self._db()) as db, db:
            db.execute('INSERT INTO events(body) VALUES(?)', (encode(row),))
        return row

    def start_operation(self, action_id, query, case, limit):
        if not source_hash(action_id):
            raise HarnessError('Hybrid search requires a durable M6 action ID')
        operation = fingerprint([action_id, query, case, limit])
        with closing(self._db()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            events = [json.loads(row[0]) for row in db.execute('SELECT body FROM events ORDER BY id')]
            if any(row.get('action_id') == action_id for row in events):
                raise HarnessError('Hybrid operation already admitted; never resend an uncertain/completed action')
            row = {'kind': 'search_admitted', 'operation': operation, 'action_id': action_id,
                   'query_sha256': sha256(query.encode('utf-8')).hexdigest(), 'query_case': case, 'limit': limit}
            db.execute('INSERT INTO events(body) VALUES(?)', (encode(row),))
        self.context = operation
        return operation

    def reserve(self, request_id, input_tokens):
        if type(input_tokens) is not int or input_tokens < 1:
            raise HarnessError('Invalid pinned embedding token count')
        ledger = (RUNTIME_DIR / request_id / 'ledger.sqlite3').as_posix()
        with closing(self._db()) as db, db:
            db.execute('BEGIN IMMEDIATE')
            events = [json.loads(row[0]) for row in db.execute('SELECT body FROM events ORDER BY id')]
            reservations = [row for row in events if row['kind'] == 'embedding_admitted']
            if self.context is None or any(row['operation'] == self.context for row in reservations):
                raise HarnessError('Expected one embedding reservation per admitted search')
            if self.budget.max_requests is not None and len(reservations) >= self.budget.max_requests:
                raise EmbeddingBudgetExceeded('embedding_budget:request_cap')
            if (self.budget.max_input_tokens is not None and
                    sum(row['reserved_input_tokens'] for row in reservations) + input_tokens > self.budget.max_input_tokens):
                raise EmbeddingBudgetExceeded('embedding_budget:input_token_cap')
            row = {'kind': 'embedding_admitted', 'operation': self.context, 'm3_request_id': request_id,
                   'm3_ledger': ledger, 'reserved_input_tokens': input_tokens}
            db.execute('INSERT INTO events(body) VALUES(?)', (encode(row),))

    def remaining(self):
        reservations = [row for row in self.events() if row['kind'] == 'embedding_admitted']
        return {'requests': None if self.budget.max_requests is None else self.budget.max_requests - len(reservations),
                'input_tokens': None if self.budget.max_input_tokens is None else self.budget.max_input_tokens - sum(row['reserved_input_tokens'] for row in reservations)}

    def usage(self):
        events = self.events()
        admissions = [row for row in events if row['kind'] == 'embedding_admitted']
        attempts, links, unknown_reservations = [], [], 0
        for row in admissions:
            path = self.root / row['m3_ledger']
            rows = None
            if path.is_file():
                with closing(sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)) as db:
                    exists = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='attempts'").fetchone()
                    if exists:
                        db.row_factory = sqlite3.Row
                        rows = [dict(item) for item in db.execute('SELECT * FROM attempts ORDER BY id')]
            receipt = next((event for event in reversed(events) if event['kind'] == 'embedding_returned'
                            and event.get('m3_request_id') == row['m3_request_id']), None)
            # A returned exception and no M3 attempt means constructor/pre-admission failure, zero inference.
            zero = rows == [] and receipt is not None
            if rows is None or (not rows and not zero):
                unknown_reservations += 1
            for attempt in rows or []:
                if attempt.get('receipt'):
                    attempt['receipt'] = json.loads(attempt['receipt'])
                attempts.append({**attempt, 'm3_request_id': row['m3_request_id'],
                                 'operation': row['operation'], 'm3_ledger': row['m3_ledger']})
            links.append({**row, 'receipt_status': 'known_zero_inference' if zero else
                          'attempts_recorded' if rows else 'unknown', 'attempt_count': len(rows) if rows is not None else None})
        unknown_tokens = sum(row.get('tokens') is None for row in attempts) + unknown_reservations
        known_tokens = sum(row.get('tokens') or 0 for row in attempts)
        known_requests = sum(bool(row.get('receipt')) for row in attempts)
        unknown_attempts = sum(not row.get('receipt') for row in attempts) + unknown_reservations
        latencies = [row.get('elapsed') for row in attempts]
        search_receipts = [row for row in events if row['kind'] == 'search_returned']
        return {'embedding_reservations': len(admissions),
                'reserved_input_tokens': sum(row['reserved_input_tokens'] for row in admissions),
                'known_model_requests': known_requests, 'model_requests': None if unknown_attempts else known_requests,
                'recorded_provider_attempts': len(attempts),
                'known_input_tokens': known_tokens, 'input_tokens': None if unknown_tokens else known_tokens,
                'unknown_token_attempts': unknown_tokens, 'unknown_receipt_attempts': unknown_attempts,
                'provider_attempts': attempts, 'ledger_links': links,
                'reported_client_rpc_seconds': None if unknown_reservations or any(value is None for value in latencies) else sum(latencies),
                'search_operations': sum(row['kind'] == 'search_admitted' for row in events),
                'search_failures': sum(row['status'] == 'error' for row in search_receipts),
                'search_budget_stops': sum(row['status'] == 'budget' for row in search_receipts),
                'search_receipts': search_receipts,
                'unknown_search_operations': sum(row['kind'] == 'search_admitted' for row in events) - len(search_receipts),
                'observed_search_seconds': sum(row['elapsed_seconds'] for row in search_receipts)}


class AccountedSparseHybridSession(SparseHybridSession):
    def __init__(self, root, journal):
        self.m6_journal = journal
        super().__init__(root)
        previous = self.db
        try:
            self.db = M6Qdrant(self.profile['qdrant']['url'], self.manifest['collection'],
                               self.fingerprint, self.dimensions, timeout=previous.timeout)
        except BaseException:
            self.close()
            raise
        previous.session.close()

    def _search(self, query, query_case, limit, passage_id):
        if type(limit) is not int or not 1 <= limit <= MAX_OUTPUT_CAP:
            raise HarnessError(f'M6 hybrid limit must be between 1 and {MAX_OUTPUT_CAP}')
        result = super()._search(query, query_case, min(limit, OUTPUT_CAP), passage_id)
        if limit > OUTPUT_CAP:
            started = perf_counter()
            with measure('retrieval_fusion'):
                result['hits'] = fuse_m6_channels(result['channels'], limit)
            result['timings']['total_seconds'] += perf_counter() - started
        return result

    @timed('embedding_query')
    def _query_embedding(self, query, query_case, request_id):
        from .passages import PinnedTokenizer
        from .retrieval.runtime import render_query
        tokenizer = PinnedTokenizer(self.root, 'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json')
        tokens = tokenizer.backend.encode(render_query(query, self.profile), add_special_tokens=True).ids
        if not tokens or tokens[-1] != 151643 or len(tokens) > self.profile['embedding']['max_tokens']:
            raise HarnessError('Embedding query token/EOS cap rejected before inference')
        self.m6_journal.reserve(request_id, len(tokens))
        started = perf_counter()
        try:
            with _report_pending('query embedding'):
                result = super()._query_embedding(query, query_case, request_id)
        except Exception as exc:
            self.m6_journal.append('embedding_returned', operation=self.m6_journal.context,
                                   m3_request_id=request_id, status='error', error_type=type(exc).__name__,
                                   observed_elapsed_seconds=perf_counter() - started)
            raise
        self.m6_journal.append('embedding_returned', operation=self.m6_journal.context,
                               m3_request_id=request_id, status='success', provenance=result[1],
                               observed_elapsed_seconds=perf_counter() - started)
        return result

    @timed('lexical_retrieval')
    def _lexical(self, query, query_case):
        return super()._lexical(query, query_case)

    @timed('dense_retrieval')
    def _dense(self, vector, query_case):
        return super()._dense(vector, query_case)


class HybridSearch:
    """Lazy reusable accepted M3 session. Constructing/preparing this object is inference-free."""
    def __init__(self, root, run_dir, budget, *, session_factory=None, execution_mode='real_query',
                 expected_snapshot=None):
        if execution_mode not in ('real_query', 'cached_vector_diagnostic') or (
                execution_mode == 'cached_vector_diagnostic' and session_factory is None):
            raise HarnessError('Cached hybrid diagnostics require an explicit diagnostic session')
        self.root = Path(root).resolve()
        self.journal = EmbeddingJournal(run_dir, self.root, budget)
        self.factory = session_factory or AccountedSparseHybridSession
        self.session = None
        self.execution_mode = execution_mode
        self.expected_snapshot = expected_snapshot
        self.fingerprint = fingerprint([implementation_binding(), asdict(budget), execution_mode, expected_snapshot])

    def search(self, query, query_case, limit, action_id):
        operation = self.journal.start_operation(action_id, query, query_case, limit)
        started = perf_counter()
        try:
            if self.session is None:
                with measure('hybrid_session_open'):
                    self.session = self.factory(self.root, self.journal)
                if self.expected_snapshot:
                    actual = {
                        'full_manifest_sha256': self.session.lexical.binding['manifest.json'],
                        'sparse_manifest_sha256': self.session.lexical.index_binding['manifest.json'],
                        'embedding_fingerprint': self.session.fingerprint,
                        'collection': self.session.manifest['collection'],
                    }
                    if actual != self.expected_snapshot:
                        self.close()
                        raise HarnessError('Hybrid session snapshot differs from source tools')
            self.session.last_request_id = None
            result = self.session.search(query, query_case, limit)
            if result.get('query_case') != query_case or result.get('query_sha256') != sha256(query.encode('utf-8')).hexdigest():
                raise HarnessError('Hybrid response is not bound to the adaptive issue/query')
            if (result.get('status') != 'ok' or result.get('execution_mode') != self.execution_mode
                    or result.get('policy') != POLICY or set(result.get('channels', {})) != set(CHANNELS)
                    or result.get('model_requests') != int(self.execution_mode == 'real_query')):
                raise HarnessError('Unexpected M3 hybrid result policy or execution mode')
            if self.expected_snapshot and any(result.get(key) != value for key, value in self.expected_snapshot.items()):
                raise HarnessError('Hybrid response snapshot differs from source tools')
            if not isinstance(result.get('hits'), list) or len(result['hits']) > limit:
                raise HarnessError('Hybrid response exceeded the host result cap')
            cases = [hit['case_id'] for hit in result['hits']]
            if query_case in cases or len(cases) != len(set(cases)):
                raise HarnessError('Hybrid response contains query case or duplicate cases')
            diagnostic_started = perf_counter()
            try:
                with measure('save_retrieval_diagnostic'):
                    diagnostic = capture_diagnostic(
                        self.journal.directory, operation=operation, action_id=action_id,
                        query=query, query_case=query_case, limit=limit, result=result)
            except Exception as exc:
                # A valid result and its provider usage survive local diagnostic failure.
                # Do not retry retrieval or reuse an existing/partial capture.
                diagnostic = {'diagnostic_status': 'missing', 'diagnostic_error_type': type(exc).__name__,
                              'diagnostic_save_seconds': perf_counter() - diagnostic_started}
            receipt = dict(operation=operation, status='success', action_id=action_id,
                           query_sha256=sha256(query.encode('utf-8')).hexdigest(), query_case=query_case, limit=limit,
                           m3_request_id=result.get('request_id'), elapsed_seconds=perf_counter()-started, **diagnostic)
            try:
                self.journal.append('search_returned', **receipt)
            except Exception as exc:
                # A link failure is not a retrieval failure. If commit succeeded
                # before an exception, recognize the exact receipt rather than
                # appending a duplicate terminal event. Otherwise record missing
                # diagnostic evidence through a fresh success receipt if possible.
                committed = {'kind': 'search_returned', **receipt} in self.journal.events()
                if not committed:
                    missing = {key: value for key, value in receipt.items() if not key.startswith('diagnostic_')}
                    self.journal.append('search_returned', **missing, diagnostic_status='missing',
                                        diagnostic_error_type=type(exc).__name__,
                                        diagnostic_reason='Diagnostic journal link failed; saved artifact, if any, is unverified',
                                        diagnostic_save_seconds=perf_counter() - diagnostic_started)
            return result
        except Exception as exc:
            status = 'budget' if isinstance(exc, EmbeddingBudgetExceeded) else 'error'
            self.journal.append('search_returned', operation=operation, status=status, error_type=type(exc).__name__,
                                action_id=action_id, query_sha256=sha256(query.encode('utf-8')).hexdigest(),
                                query_case=query_case, limit=limit, diagnostic_status='unavailable',
                                diagnostic_reason='No complete validated hybrid response; partial channel results unknown',
                                m3_request_id=getattr(self.session, 'last_request_id', None),
                                elapsed_seconds=perf_counter()-started, **_http_failure(exc))
            raise
        finally:
            self.journal.context = None

    def usage(self): return self.journal.usage()

    def remaining(self):
        if self.execution_mode == 'cached_vector_diagnostic':
            return None
        return self.journal.remaining()

    def close(self):
        if self.session is not None:
            self.session.close()
            self.session = None


def observation(result, need):
    """Keep fused case order and the supporting passage leads for source reading."""
    hits = []
    for rank, hit in enumerate(result['hits'], 1):
        case = hit['case_id']
        channels = {name: _lead(lead) for name, lead in hit['channels'].items()}
        if any(name not in CHANNELS or lead['case_id'] != case for name, lead in channels.items()):
            raise HarnessError('M3 hybrid channel lead belongs to a different candidate')
        representative = next((channels[name] for name in ('passage_bm25', 'dense_passage')
                               if name in channels and 'open_ref' in channels[name]), {})
        hits.append({**representative, 'case_id': case, 'rank': rank, 'score': hit['score'],
                     'discovery_channel': 'hybrid', 'channels': channels,
                     'channel_ranks': {name: lead['rank'] for name, lead in channels.items()}})
    fields = ('request_id', 'policy', 'execution_mode', 'query_case', 'query_sha256', 'query_vector',
              'embedding_fingerprint', 'full_manifest_sha256', 'sparse_manifest_sha256',
              'collection', 'coverage', 'timings', 'model_requests')
    return ToolResult({**{key: result[key] for key in fields if key in result}, 'hits': hits,
                       'm6_source_need': need}, candidates=tuple(hit['case_id'] for hit in hits))
