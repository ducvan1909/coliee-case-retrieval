"""Read-only host telemetry from existing admissions, manifests and attempt proofs."""
from collections import Counter
from pathlib import Path
import json
import math
import re
import os
from hashlib import sha256
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.modal_qwen import PAYLOAD_HEADER
from pipeline_v2.agent_harness.contracts import HarnessError

VERSION = 'cm4-compact-profile-telemetry-v1'


def _native_ledger(engine):
    from pipeline_v2.agent_harness.ledger import Ledger
    ledger = getattr(getattr(engine, '_runtime', None), 'ledger', None)
    if ledger is None:ledger = getattr(getattr(engine,'harness',None),'ledger',None)
    return ledger if isinstance(ledger, Ledger) else None


def collect_full(engine, transport=None, *, _metrics=None):
    """Uncached oracle, reading authoritative native events even after rollback."""
    from pipeline_v2.agent_harness.ledger import RunState
    ledger = _native_ledger(engine)
    if ledger is not None:
        events = ledger.read()
        state = RunState(events)
        if _metrics is not None:_metrics['event_rows_read'] += len(events)
    else:
        state = engine.state()
    if _metrics is not None:_metrics['request_rows_recomputed'] += len(state.requests)
    return _collect_state(engine, transport, state)


def _stat(path):
    try:
        value = path.stat()
        return (value.st_dev, value.st_ino, value.st_size, value.st_mtime_ns, value.st_ctime_ns)
    except (FileNotFoundError,NotADirectoryError):
        return None


class _Cache:
    def __init__(self, path, binding):
        self.connection = None
        self.binding = binding
        self.row_prefix = fingerprint(binding).encode('ascii')
        self.identity = _stat(path)[:2]
        self.cursor = 0
        self.anchor = None
        self.version = None
        self.schema = None
        self.rows = {}
        self.row_seals = {}
        self.signatures = {}
        self.state = None
        self.request_guards = {}
        self.receipt_guards = {}

    def __del__(self):
        try:self.connection.close()
        except Exception:pass


def _request_guard(admission):
    context = admission.get('cm_context') or {}
    return (admission.get('seq'),admission.get('cm_manifest_path'),
            admission.get('cm_manifest_sha256'),bool(admission.get('cm_prompt_spec')),
            admission.get('retry_of'),
            tuple(context.get(k) for k in ('mode','need_id','candidate_id','revision')))


def _receipt_guard(value):
    return (value.get('seq'),value.get('status'),value.get('received_response'))


def _corrupt_projection(cache):
    state = cache.state
    if len(state.requests)!=len(cache.request_guards) or len(state.receipts)!=len(cache.receipt_guards):return True
    return (any(cache.request_guards.get(k)!=_request_guard(v) for k,v in state.requests.items())
            or any(cache.receipt_guards.get(k)!=_receipt_guard(v) for k,v in state.receipts.items()))


def _signatures(engine, transport, state, metrics):
    """Metadata polling is O(files); contents are read only for dirty requests.

    Assumes ordinary filesystem writes update inode/size/mtime/ctime. This is
    not protection against an adversary restoring all filesystem metadata.
    """
    found = {}
    folders = {}
    if transport is not None:
        directory = Path(transport.directory)
        if directory.exists():
            for folder in directory.iterdir():
                name = folder.name
                if len(name)>64 and os.path.normcase(name[64:]).startswith('-retry'):
                    folders.setdefault(os.path.normcase(name[:64]),[]).append(folder)
    for key, admission in state.requests.items():
        paths = []
        relative = admission.get('cm_manifest_path')
        if isinstance(relative,str):paths.append(Path(engine.directory)/relative)
        if transport is not None:
            directory = Path(transport.directory)
            for folder in [directory/key]+sorted(folders.get(key,[])):
                paths.extend((folder, folder/'attempt.json', folder/'response.json'))
        found[key] = tuple((str(path),_stat(path)) for path in paths)
        metrics['metadata_stats'] += len(paths)
    return found, folders


def collect(engine, transport=None):
    """Incrementally refresh derived rows; restart always rebuilds from source.

    Full summary materialization/persistence and metadata polling remain O(N).
    No cache cursor is persisted or used as checkpoint/resume authority.
    """
    from pipeline_v2.agent_harness.ledger import RunState
    from types import SimpleNamespace
    ledger = _native_ledger(engine)
    metrics = {'event_rows_read':0, 'request_source_rows_read':0, 'anchor_rows_read':0, 'request_rows_recomputed':0, 'metadata_stats':0,
               'path':'full_fallback', 'fallback_reason':None}
    engine.last_compact_profile_telemetry_metrics = metrics
    if ledger is None:
        metrics['fallback_reason'] = 'unsupported_native_ledger'
        return collect_full(engine, transport, _metrics=metrics)
    path = ledger.path/'events.sqlite3'
    if not path.exists():return collect_full(engine, transport, _metrics=metrics)
    binding = (VERSION, str(path.resolve()), fingerprint(getattr(engine,'compact_case_profile',None)),
               str(Path(transport.directory).resolve()) if transport is not None else None,
               fingerprint(getattr(transport,'api',None)))
    try:
        cache = getattr(engine, '_compact_profile_telemetry_cache', None)
        if not isinstance(cache,_Cache) or cache.binding != binding or cache.identity != _stat(path)[:2]:
            cache = _Cache(path,binding)
        import sqlite3
        db = sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
        cache.connection = db
        with db:
            db.execute('BEGIN')
            with path.open('rb') as source:
                header = source.read(100)
            if len(header)!=100 or not header.startswith(b'SQLite format 3\x00') or not _stat(path)[1]:
                raise ValueError('Unsupported native ledger file identity')
            metrics['ledger_header_bytes_read'] = len(header)
            version = (header,_stat(path),_stat(path.with_name(path.name+'-wal')))
            schema = db.execute('PRAGMA schema_version').fetchone()[0]
            head = db.execute('SELECT COALESCE(MAX(seq),0) FROM events').fetchone()[0]
            anchor = db.execute('SELECT record FROM events WHERE seq=?',(cache.cursor,)).fetchone()
            metrics['anchor_rows_read'] = int(anchor is not None)
            rebuild = (cache.state is None or schema != cache.schema or head < cache.cursor
                       or anchor != cache.anchor or (head == cache.cursor and version != cache.version))
            if cache.state is not None and _corrupt_projection(cache):
                rebuild = True
            # Trigger presence is required for the append-only incremental path.
            triggers = db.execute("SELECT name,sql FROM sqlite_master WHERE type='trigger' AND name IN ('events_no_update','events_no_delete') ORDER BY name").fetchall()
            trigger_binding = fingerprint(triggers)
            canonical = {
                'events_no_update': "CREATE TRIGGER events_no_update BEFORE UPDATE ON events BEGIN SELECT RAISE(ABORT, 'M4 events are append-only'); END",
                'events_no_delete': "CREATE TRIGGER events_no_delete BEFORE DELETE ON events BEGIN SELECT RAISE(ABORT, 'M4 events are append-only'); END"}
            normalize = lambda value:' '.join(value.split()).rstrip(';')
            if dict((name,normalize(sql)) for name,sql in triggers) != dict((name,normalize(sql)) for name,sql in canonical.items()):
                raise ValueError('Unverified ledger append-only triggers')
            if getattr(cache,'triggers',trigger_binding)!=trigger_binding:rebuild=True
            records = db.execute('SELECT seq,record FROM events WHERE seq>? AND seq<=? ORDER BY seq',
                                 (0 if rebuild else cache.cursor,head)).fetchall()
            metrics['event_rows_read'] = len(records)
            state = RunState() if rebuild else cache.state
            dirty = set()
            for seq,record in records:
                event = {'seq':seq, **json.loads(record)}
                state.apply(event)
                if event.get('request_id'):dirty.add(event['request_id'])
            signatures,folders = _signatures(engine,transport,state,metrics)
            dirty.update(k for k,v in signatures.items() if cache.signatures.get(k)!=v)
            rows = {} if rebuild else dict(cache.rows)
            row_seals = {} if rebuild else dict(cache.row_seals)
            if rebuild:dirty.update(state.requests)
            for key in dirty:
                if key not in state.requests:continue
                admission = state.requests[key]
                receipt = state.receipts.get(key)
                # Re-read only changed source rows, avoiding trust in cached raw bodies.
                values = []
                for value in (admission,receipt):
                    if value is None:
                        values.append(None)
                        continue
                    record = db.execute('SELECT record FROM events WHERE seq=?',(value['seq'],)).fetchone()
                    if record is None:raise ValueError('Telemetry source row disappeared')
                    values.append({'seq':value['seq'],**json.loads(record[0])})
                    metrics['request_source_rows_read'] += 1
                admission,receipt = values
                subset = SimpleNamespace(requests={key:admission}, receipts={key:receipt})
                result = _collect_state(engine,transport,subset,folders)
                encoded = json.dumps(result['requests'][0],ensure_ascii=False) if result['requests'] else None
                # Seal the derived row to this request's source generation only.
                row_seals[key] = fingerprint((_request_guard(admission),
                    _receipt_guard(receipt) if receipt is not None else None,signatures[key])).encode('ascii')
                rows[key] = (encoded,sha256(cache.row_prefix+row_seals[key]+key.encode('ascii')+encoded.encode('utf-8')).digest()) if encoded is not None else None
                metrics['request_rows_recomputed'] += 1
            materialized = []
            for key in state.requests:
                if rows[key] is None:
                    if isinstance(key,str) and re.fullmatch('[a-f0-9]{64}',key):
                        raise ValueError('Missing valid derived request row')
                    continue
                encoded,checksum = rows[key]
                if sha256(cache.row_prefix+row_seals[key]+key.encode('ascii')+encoded.encode('utf-8')).digest()!=checksum:
                    raise ValueError('Derived telemetry row checksum mismatch')
                decoded = json.loads(encoded)
                if decoded.get('request_id')!=key:
                    raise ValueError('Derived telemetry request binding mismatch')
                materialized.append(decoded)
            metrics['derived_rows_verified'] = len(materialized)
            result = _summary(materialized,len(state.requests),sum(rows[k] is None for k in state.requests))
            # Publish cursor and data together only after successful validation.
            cache.state,cache.rows,cache.signatures = state,rows,signatures
            cache.row_seals = row_seals
            if rebuild:
                cache.request_guards,cache.receipt_guards = {},{}
            for key in dirty:
                if key in state.requests:cache.request_guards[key] = _request_guard(state.requests[key])
                if key in state.receipts:cache.receipt_guards[key] = _receipt_guard(state.receipts[key])
            cache.cursor,cache.version,cache.schema = head,version,schema
            cache.anchor = db.execute('SELECT record FROM events WHERE seq=?',(head,)).fetchone()
            metrics['anchor_rows_read'] += int(cache.anchor is not None)
            cache.triggers = trigger_binding
            engine._compact_profile_telemetry_cache = cache
            metrics['path'] = 'cold_rebuild' if rebuild else 'incremental'
            return result
    except Exception as exc:
        engine._compact_profile_telemetry_cache = None
        metrics['fallback_reason'] = type(exc).__name__
        return collect_full(engine,transport, _metrics=metrics)
    except BaseException:
        engine._compact_profile_telemetry_cache = None
        raise
    finally:
        if 'db' in locals():
            db.close()
            cache.connection = None


def _collect_state(engine, transport, state, _attempt_folders=None):
    requests = []
    invalid_requests = 0
    for request_id, admission in state.requests.items():
        if not isinstance(request_id,str) or not re.fullmatch('[a-f0-9]{64}',request_id):
            invalid_requests += 1
            continue
        manifest = {}
        try:
            manifest = engine._manifest(admission)
            observation = manifest.get('compact_case_profile_observation')
        except (OSError, ValueError, KeyError, RuntimeError, HarnessError):
            observation = None
        admitted_context = admission.get('cm_context') or {}
        admitted_revision = admitted_context.get('revision') if isinstance(admitted_context,dict) else None
        if observation is not None:
            allowed_reasons = {'off','not_applicable','binding','no_signal','empty','preservation','included','budget','projection_unavailable'}
            if (not isinstance(observation,dict) or observation.get('version') != 'cm4-compact-profile-observation-v1'
                    or (type(observation.get('revision')) is int and type(admitted_revision) is int and observation['revision'] != admitted_revision)
                    or observation.get('request_id') != request_id
                    or observation.get('mode') not in ('CORE','CORE_WITH_JUDGES')
                    or not isinstance(observation.get('reason'),str) or observation.get('reason') not in allowed_reasons
                    or type(observation.get('eligible')) is not bool or type(observation.get('included')) is not bool
                    or not isinstance(observation.get('fields'),list)
                    or any(f not in ('neutral_citation','decision_date','judges') for f in observation['fields'])
                    or any(type(observation.get(k)) not in (int,float) or not math.isfinite(observation[k]) or observation[k] < 0 for k in ('cpu_ms','wall_ms'))
                    or type(observation.get('additional_input_tokens')) is not int or observation['additional_input_tokens'] < 0):
                observation = None
        if observation is not None and not isinstance(observation.get('omissions'),dict):
            observation = dict(observation, omissions={})
        failure_category = observation.get('failure_category') if observation else None
        if failure_category not in (None,'source_unavailable','verification_or_projection_error','projection_unavailable'):
            failure_category = 'UNKNOWN'
        context = admission.get('cm_context') or {}
        if not isinstance(context,dict):context = {}
        eligible = bool(context.get('mode') in ('assessment','identity_check') and context.get('need_id') and context.get('candidate_id'))
        if 'mode' not in context or not admission.get('cm_prompt_spec'):eligible = None
        row = {'request_id':request_id, 'revision':context.get('revision') if type(context.get('revision')) is int else None,
               'eligible':observation['eligible'] if observation else eligible,
               'eligibility_basis':'validated_host_observation' if observation else 'admission_phase_and_frozen_spec' if eligible is not None else 'UNKNOWN',
               'observation_available':observation is not None,
               'mode':observation['mode'] if observation else 'OFF' if getattr(engine,'compact_case_profile',None) is None else 'UNKNOWN',
               'included':observation['included'] if observation else None,
               'fields':observation['fields'] if observation else [],
               'reason':observation['reason'] if observation else 'NOT_OBSERVED',
               'failure_category':failure_category,
               'additional_input_tokens':observation['additional_input_tokens'] if observation else None,
               'cpu_ms':observation['cpu_ms'] if observation else None,
               'wall_ms':observation['wall_ms'] if observation else None,
               'omissions':{k:v for k,v in observation.get('omissions',{}).items() if k in ('duplicate','ineligible') and type(v) is int and v >= 0} if observation else None,
               'index_reuse':None, 'retry_of':admission.get('retry_of') if isinstance(admission.get('retry_of'),str) and re.fullmatch('[a-f0-9]{64}',admission['retry_of']) else None, 'attempts':[]}
        receipt = state.receipts.get(request_id) or {}
        if not isinstance(receipt,dict):receipt = {}
        row['receipt_status'] = receipt.get('status') if receipt.get('status') in ('success','error','unknown') else 'UNKNOWN'
        row['received_response'] = receipt.get('received_response') is True
        row['outcome'] = ('received' if receipt.get('received_response') else
                          'unknown' if receipt.get('status') == 'unknown' else
                          receipt.get('status') if receipt.get('status') in ('error','success','unknown') else 'admitted_not_observed_sent')
        row['invalid_attempt_paths'] = 0
        if transport is not None:
            directory = Path(transport.directory)
            candidates = [directory/request_id] + (sorted(directory.glob(request_id+'-retry*')) if _attempt_folders is None else sorted(_attempt_folders.get(request_id,[])))
            for folder in candidates:
                if not re.fullmatch(re.escape(request_id)+r'(?:-retry[1-9][0-9]*)?',folder.name):
                    row['invalid_attempt_paths'] += 1
                    continue
                if not (folder/'attempt.json').is_file():continue
                # attempt.json is persisted BEFORE POST, so alone is not proof of submission.
                response = False
                try:
                    attempt = json.loads((folder/'attempt.json').read_text(encoding='utf-8'))
                    index = 0 if folder.name == request_id else int(folder.name.split('-retry')[-1])
                    spec = manifest['cm_prompt_spec']
                    expected_prompt = spec['instructions'] + PAYLOAD_HEADER + admission['payload']
                    valid = (attempt.get('version')=='openrouter-attempt-v1' and attempt.get('request_id')==request_id
                        and attempt.get('retry_index',0)==index
                        and attempt.get('payload_sha256')==sha256(admission['payload'].encode('utf-8')).hexdigest()
                        and attempt.get('schema_sha256')==manifest['schema_sha256']
                        and attempt.get('body_sha256')==fingerprint(attempt.get('body'))
                        and attempt.get('transport_fingerprint')==fingerprint(transport.api)
                        and attempt.get('body')==transport._request_body(expected_prompt,manifest['schema'],spec['output_token_cap']))
                    if not valid:raise ValueError('Invalid attempt binding')
                    if (folder/'response.json').is_file():
                        proof = json.loads((folder/'response.json').read_text(encoding='utf-8'))
                        response = type(proof.get('status_code')) is int and 100 <= proof['status_code'] <= 599 and isinstance(proof.get('body'),str)
                except (OSError,ValueError,KeyError,TypeError,AttributeError):
                    row['attempts'].append({'attempt_id':folder.name,'retry':folder.name!=request_id,'submission':'UNKNOWN','usage':'UNKNOWN','binding':'INVALID_OR_UNAVAILABLE'})
                    continue
                usage = {}
                elapsed = None
                if response:
                    try:
                        saved = json.loads((folder/'response.json').read_text(encoding='utf-8'))
                        usage = json.loads(saved.get('body','{}')).get('usage') or {}
                        elapsed = saved.get('http_elapsed_ms')
                    except (OSError, ValueError, TypeError, AttributeError):pass
                if not isinstance(usage,dict):usage = {}
                numeric = lambda value: value if type(value) is int and value >= 0 else None
                row['attempts'].append({'attempt_id':folder.name,
                    'estimated_profile_tokens_if_submitted':row['additional_input_tokens'],
                    'provider_input_tokens':numeric(usage.get('prompt_tokens')),
                    'provider_output_tokens':numeric(usage.get('completion_tokens')),
                    'http_elapsed_ms':elapsed if type(elapsed) in (int,float) and math.isfinite(elapsed) and elapsed >= 0 else None,
                    'retry':folder.name != request_id, 'retry_index':index,
                    'http_status':proof['status_code'] if response else None,
                    'submission':'response_observed' if response else 'UNKNOWN',
                    'usage':'KNOWN' if numeric(usage.get('prompt_tokens')) is not None and numeric(usage.get('completion_tokens')) is not None else 'UNKNOWN'})
        reconciled = row['receipt_status'] in ('success','error','unknown') or row['received_response']
        has_response = any(a['submission']=='response_observed' for a in row['attempts'])
        row['physical_submission_evidence'] = 'response_observed' if has_response else 'UNKNOWN' if row['attempts'] else 'not_observed'
        row['logical_outcome'] = row['receipt_status'] if reconciled else 'UNKNOWN'
        row['stage'] = ('ledger_receipt_observed' if reconciled else
                        'response_observed_not_reconciled' if has_response else
                        'attempt_recorded_submission_unknown' if row['attempts'] else 'admitted_not_observed_sent')
        if not reconciled and row['attempts']:row['outcome'] = 'unknown'
        requests.append(row)
    return _summary(requests, len(state.requests), invalid_requests)


def _summary(requests, admitted_count, invalid_requests):
    return {'version':VERSION, 'denominator':'unique request_admitted request_id; prepare-only excluded',
            'preview_cpu_wall_total':'NOT_ACCUMULATED',
            'requests':requests, 'admitted_requests':admitted_count, 'invalid_request_records':invalid_requests,
            'eligible_requests':sum(r['eligible'] is True for r in requests),
            'eligibility_unknown_requests':sum(r['eligible'] is None for r in requests),
            'included_requests':sum(r['included'] is True for r in requests),
            'unobserved_requests':sum(not r['observation_available'] for r in requests),
            'field_requests':dict(Counter(f for r in requests for f in r['fields'])),
            'failure_categories':dict(Counter(r['failure_category'] for r in requests if r['failure_category'] is not None)),
            'omission_reasons':dict(Counter(r['reason'] for r in requests if r['included'] is not True)),
            'invalid_attempt_paths':sum(r['invalid_attempt_paths'] for r in requests),
            'physical_attempt_records':sum(len(r['attempts']) for r in requests),
            'response_observed_attempts':sum(a['submission']=='response_observed' for r in requests for a in r['attempts']),
            'retry_attempt_records':sum(a['retry'] for r in requests for a in r['attempts']),
            'attempt_submission_unknown':sum(a['submission']=='UNKNOWN' for r in requests for a in r['attempts']),
            'additional_input_tokens_observed':sum(r['additional_input_tokens'] or 0 for r in requests),
            'index_reuse':'UNKNOWN'}


def reject_unsupported(options):
    """Legacy Modal factories may not silently drop an explicitly enabled policy."""
    if 'compact_case_profile' not in options:return
    from pipeline_v2.experiments.context_manager_v2.case_profile_projection import validate_option
    if not isinstance(options['compact_case_profile'],dict):
        raise ValueError('Compact Case Profile policy must be a versioned object')
    if validate_option(options['compact_case_profile']) is not None:
        raise ValueError('Compact Case Profile is supported only by the local named-run factory')


def write_snapshot(path, summary):
    """Replace only this mutable host snapshot atomically, with embedded checksum.

    A single-file checksum envelope avoids publishing a torn JSON/sidecar pair.
    Sealed artifacts remain immutable; this writer refuses an existing seal.
    """
    from pipeline_v2.retrieval.common import write_json
    path = Path(path)
    if path.with_name(path.name+'.sha256').exists():
        raise ValueError('Refusing to replace a sealed telemetry artifact')
    record = dict(summary)
    record['snapshot_version'] = 'cm4-compact-profile-snapshot-v1'
    record['snapshot_sha256'] = fingerprint(summary)
    write_json(path, record, replace=True)
    return record


def read_snapshot(path):
    record = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(record,dict):raise ValueError('Invalid telemetry snapshot')
    summary = dict(record)
    version = summary.pop('snapshot_version',None)
    digest = summary.pop('snapshot_sha256',None)
    if version != 'cm4-compact-profile-snapshot-v1' or digest != fingerprint(summary):
        raise ValueError('Telemetry snapshot checksum mismatch')
    return summary
