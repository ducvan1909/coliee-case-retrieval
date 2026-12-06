"""Read-only full associated logs/checkpoint trace; explicit exact-call cancellation."""
import base64
from contextlib import closing
from datetime import datetime, timezone
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3
from uuid import uuid4

from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once, safe_relative
from . import package


def _bytes(volume, remote, local, expected=None):
    """Cache immutable remote bytes, checking hash and declared size when present."""
    local = Path(local)
    if local.exists():
        raw = local.read_bytes()
    else:
        chunks, size = [], 0
        for chunk in volume.read_file(remote):
            size += len(chunk)
            if size > (expected['bytes'] if expected else 64 * 1024**2):
                raise RuntimeError('Monitoring artifact exceeds its declared/read-safe size')
            chunks.append(chunk)
        raw = b''.join(chunks)
        local.parent.mkdir(parents=True, exist_ok=True)
        with local.open('xb') as stream:
            stream.write(raw)
    if expected and (len(raw) != expected['bytes'] or sha256(raw).hexdigest() != expected['sha256']):
        raise RuntimeError('Monitoring checkpoint artifact differs from its descriptor')
    return raw


def _graph(nodes):
    return [{'input_id': node.input_id, 'call_id': node.function_call_id, 'task_id': node.task_id,
             'status': getattr(node.status, 'name', str(node.status)), 'function_name': node.function_name,
             'module_name': node.module_name, 'children': _graph(node.children)} for node in nodes]


def _descendants(graph, root_call):
    roots = []
    def locate(nodes):
        for node in nodes:
            if node['call_id'] == root_call:
                roots.append(node)
            else:
                locate(node['children'])
    locate(graph)
    if not roots:
        raise RuntimeError('Call graph has no saved CPU root; child membership is unknown')
    found = {}
    def visit(node):
        call_id = node['call_id']
        if not re.fullmatch(r'fc-[A-Za-z0-9_-]+', call_id):
            raise RuntimeError('Unexpected child call identity')
        found.setdefault(call_id, set()).add(node['status'])
        for child in node['children']:
            visit(child)
    for root in roots:
        visit(root)
    return found


def _decode(payload):
    if set(payload) == {'bytes'}:
        return json.loads(base64.b64decode(payload['bytes'], validate=True))
    if set(payload) == {'text'}:
        return json.loads(payload['text'])
    raise RuntimeError('Unexpected checkpoint event encoding')


def _checkpoint(volume, plan, out, modal):
    """Fetch every sealed generation and relevant raw event/effect descriptors.

    Full SQL tails and manifests remain in the cache; the trace is a convenience
    projection, not a replacement for the immutable received evidence.
    """
    prefix = 'runs/' + plan['run_id']
    cache = Path(out) / 'execution/monitor/checkpoint-cache'
    entries = package._entries(volume, prefix + '/generations', modal)
    names = {Path(str(entry.path)).name for entry in entries}
    json_names = sorted(name for name in names if re.fullmatch(r'\d{20}\.json', name))
    seal_names = {name[:-7] + '.json' for name in names if re.fullmatch(r'\d{20}\.sha256', name)}
    if seal_names - set(json_names):
        raise RuntimeError('Checkpoint monitor found a seal without its generation JSON')
    sealed = [name for name in json_names if name[:-5] + '.sha256' in names]
    pending = sorted(set(json_names) - set(sealed))
    previous, values, events, effects, effect_provenance = None, [], {}, {}, {}
    for number, name in enumerate(sealed, 1):
        if int(name[:-5]) != number:
            raise RuntimeError('Checkpoint monitor found a gap in the sealed sequence')
        raw = _bytes(volume, prefix + '/generations/' + name, cache / 'generations' / name)
        seal_name = name[:-5] + '.sha256'
        seal = _bytes(volume, prefix + '/generations/' + seal_name, cache / 'generations' / seal_name).decode().strip()
        value = json.loads(raw)
        if (sha256(raw).hexdigest() != seal or value['ordinal'] != number
                or value['parent_sha256'] != previous
                or value['binding'] != {'bundle_sha256': plan['manifest']['sha256'], 'run_id': plan['run_id']}):
            raise RuntimeError('Checkpoint monitor chain/source binding differs')
        values.append({'ordinal': number, 'sha256': seal, 'reason': value['reason']})
        previous = seal
        for path, record in value['files'].items():
            safe_relative(path)
            if path == 'work/native/session/events.sqlite3':
                blob = cache / 'blobs' / record['sha256']
                _bytes(volume, prefix + '/blobs/' + record['sha256'], blob, record)
                with closing(sqlite3.connect(blob.resolve().as_uri() + '?mode=ro', uri=True)) as db:
                    for seq, payload in db.execute('SELECT seq, record FROM events ORDER BY seq'):
                        events[seq] = json.loads(payload)
            elif (path.endswith(('/submission.json', '/receipt.json'))
                  or path.startswith('work/native/session/manifests/')):
                raw_file = _bytes(volume, prefix + '/blobs/' + record['sha256'],
                                  cache / 'blobs' / record['sha256'], record)
                if path.endswith('/submission.json'):
                    effects[path] = json.loads(raw_file)
                    effect_provenance[path] = {**record, 'generation': number}
        tail = value['tails'].get('work/native/session/events.sqlite3')
        if tail:
            record = tail['blob']
            raw_tail = _bytes(volume, prefix + '/blobs/' + record['sha256'],
                              cache / 'blobs' / record['sha256'], record)
            rows = json.loads(raw_tail)
            if [row[0] for row in rows] != list(range(tail['from'] + 1, tail['cursor']['last'] + 1)):
                raise RuntimeError('Checkpoint monitor event tail has a sequence gap')
            for seq, payload in rows:
                event = _decode(payload)
                if seq in events and events[seq] != event:
                    raise RuntimeError('Checkpoint monitor event bytes changed')
                events[seq] = event
    trace, context = [], {}
    for seq, event in sorted(events.items()):
        context = event.get('cm_context', context)
        session = context.get('passage_session', {})
        target = session.get('extra_target') or {}
        payload = event.get('payload')
        try:
            payload = json.loads(payload) if isinstance(payload, str) else payload
        except json.JSONDecodeError:
            payload = None
        feedback = (payload or {}).get('last_action_feedback', {}) if isinstance(payload, dict) else {}
        query_id = event.get('cm_search_query_id') or target.get('query_id')
        hypotheses = [value for value in context.get('source_hypotheses', {}).values()
                      if value.get('query_id') == query_id]
        trace.append({'seq': seq, 'kind': event['kind'], 'at_utc': event.get('at_utc'),
            'request_id': event.get('request_id'), 'action_id': event.get('action_id'),
            'action': event.get('action'), 'status': event.get('status'), 'reason': event.get('reason'),
            'canonical_need_id': context.get('need_id'), 'candidate_case': context.get('candidate_id'),
            'search_query_id': query_id, 'context_revision': context.get('revision'),
            'source_hypothesis_revision': hypotheses[0]['revision'] if len(hypotheses) == 1 else None,
            'source_hypotheses': [{k: h.get(k) for k in ('hypothesis_id', 'revision', 'origin_need_id')}
                                  for h in hypotheses], 'mode': context.get('mode'),
            'phase': context.get('survey', {}).get('phase'),
            'extra_target': target, 'extra_cursor': session.get('extra_cursor'),
            'progress_warning': feedback.get('progress_warning'),
            'source_refs': event.get('current_payload_source_refs'),
            'source_spans': [{k: row.get(k) for k in ('case_id', 'source_hash', 'span_bytes', 'ref')}
                             for row in event.get('excerpts', [])],
            'received_response': event.get('received_response'), 'error': event.get('error'),
            'input_tokens': event.get('input_tokens'), 'output_tokens': event.get('output_tokens'),
            'provider_latency_ms': event.get('provider_latency_ms'),
            'transport_elapsed_ms': event.get('transport_elapsed_ms')})
    return {'sealed_generations': values, 'publication_in_progress': pending,
            'events': len(events), 'action_evidence_trace': trace, 'effect_submissions': effects,
            'effect_submission_provenance': effect_provenance,
            'checkpoint_cache': str(cache), 'scope': 'sealed correctness generations plus raw event tails/manifests; telemetry logs separate'}


def trace_only(out=package.OUT, root=package.ROOT):
    """Fast correctness trace poll; full call/app logs must be watched separately."""
    plan, submission, modal = package.saved(out, root)
    now = datetime.now(timezone.utc)
    folder = Path(out) / 'execution/monitor' / (now.strftime('%Y%m%dT%H%M%S') + '-trace-' + uuid4().hex[:8])
    folder.mkdir(parents=True, exist_ok=False)
    volume = modal.Volume.from_name(plan['configuration']['target']['storage']['state'],
                                    environment_name=plan['environment']).hydrate()
    error = None
    try:
        checkpoint = _checkpoint(volume, plan, out, modal)
    except Exception as exc:
        error = type(exc).__name__ + ': ' + str(exc)
        checkpoint = {'sealed_generations': [], 'action_evidence_trace': [], 'error': error,
                      'status': 'INCOMPLETE_CHECKPOINT_TRACE'}
    path = folder / 'checkpoint-trace.json'
    write_once(path, checkpoint)
    result = {'status': 'TRACE_ONLY_LOGS_NOT_FETCHED', 'run_id': plan['run_id'],
        'saved_call_id': submission['call_id'], 'checkpoint_trace_path': str(path),
        'checkpoint_trace_error': error,
        'latest_checkpoint': checkpoint['sealed_generations'][-1] if checkpoint['sealed_generations'] else None,
        'provider_calls': 0, 'full_logs_fetched': False, 'call_graph_fetched': False,
        'automatic_stop_or_candidate_transition': False, 'monitor_policy': plan['monitor_policy'],
        'next': 'Inspect canonical action/evidence trace and full app log streams; --monitor-once backfills full associated logs separately'}
    write_once(folder / 'snapshot.json', result)
    return result


def once(out=package.OUT, root=package.ROOT):
    plan, submission, modal = package.saved(out, root)
    now = datetime.now(timezone.utc)
    folder = Path(out) / 'execution/monitor' / (now.strftime('%Y%m%dT%H%M%S') + '-' + uuid4().hex[:8])
    folder.mkdir(parents=True, exist_ok=False)
    scope = read_json(Path(out) / 'execution/operator-scope.json')
    if scope['run_id'] != plan['run_id'] or scope['manifest_sha256'] != plan['manifest']['sha256']:
        raise RuntimeError('Monitor scope differs from saved submission')
    since = datetime.fromisoformat(scope['started_at_utc'])
    call = modal.FunctionCall.from_id(submission['call_id'])
    graph_error = None
    try:
        graph = _graph(call.get_call_graph())
        members = _descendants(graph, submission['call_id'])
    except Exception as exc:
        graph, members = [], {}
        graph_error = type(exc).__name__ + ': ' + str(exc)
    write_once(folder / 'call-graph.json', graph)
    volume = modal.Volume.from_name(plan['configuration']['target']['storage']['state'],
                                    environment_name=plan['environment']).hydrate()
    checkpoint_error = None
    try:
        checkpoint = _checkpoint(volume, plan, out, modal)
    except Exception as exc:
        checkpoint_error = type(exc).__name__ + ': ' + str(exc)
        checkpoint = {'sealed_generations': [], 'action_evidence_trace': [], 'effect_submissions': {},
                      'effect_submission_provenance': {}, 'error': checkpoint_error,
                      'status': 'INCOMPLETE_CHECKPOINT_TRACE'}
    write_once(folder / 'checkpoint-trace.json', checkpoint)
    print(json.dumps({'status': 'CHECKPOINT_TRACE_SAVED_LOG_FETCH_PENDING',
                      'checkpoint_trace_path': str(folder / 'checkpoint-trace.json'),
                      'checkpoint_trace_error': checkpoint_error}), flush=True)
    sources = {call_id: [{'kind': 'saved_root' if call_id == submission['call_id'] else 'graph_subtree'}]
               for call_id in members}
    sources.setdefault(submission['call_id'], [{'kind': 'authenticated_saved_cpu'}])
    for path, effect in checkpoint['effect_submissions'].items():
        call_id = effect.get('call_id') if isinstance(effect, dict) else None
        if isinstance(call_id, str) and re.fullmatch(r'fc-[A-Za-z0-9_-]+', call_id):
            sources.setdefault(call_id, []).append({'kind': 'hash_verified_run_checkpoint_submission',
                'path': path, **checkpoint['effect_submission_provenance'][path]})
    until = datetime.now(timezone.utc)
    log_records = []
    for call_id, provenance in sources.items():
        path = folder / (call_id + '.logs.jsonl')
        count = 0
        try:
            with path.open('x', encoding='utf-8') as stream:
                for entry in modal.FunctionCall.from_id(call_id).logs.fetch(since=since, until=until):
                    stream.write(json.dumps({'message': entry.message, 'timestamp': entry.timestamp.isoformat(),
                        'source': entry.source, 'object_id': entry.object_id, 'context_ids': entry.context_ids},
                        ensure_ascii=False) + '\n')
                    count += 1
            log_records.append({'call_id': call_id, 'path': str(path), 'entries': count,
                                'provenance': provenance, 'status': 'FETCHED_ALL_ASSOCIATED_LOGS'})
        except Exception as exc:
            log_records.append({'call_id': call_id, 'path': str(path), 'entries': count,
                                'provenance': provenance, 'status': 'INCOMPLETE',
                                'error': type(exc).__name__ + ': ' + str(exc)})
    value = {'status': 'MONITOR_SNAPSHOT', 'run_id': plan['run_id'], 'saved_call_id': submission['call_id'],
        'bound_plan_sha256': digest(Path(out) / 'BOUND_PLAN.json'), 'since_utc': since.isoformat(),
        'until_utc': until.isoformat(), 'call_graph_path': str(folder / 'call-graph.json'),
        'call_graph_error': graph_error, 'graph_is_best_effort_not_complete_child_inventory': True,
        'checkpoint_trace_error': checkpoint_error,
        'all_associated_logs_fetched': all(row['status'] == 'FETCHED_ALL_ASSOCIATED_LOGS' for row in log_records),
        'logs': log_records, 'checkpoint_trace_path': str(folder / 'checkpoint-trace.json'),
        'latest_checkpoint': checkpoint['sealed_generations'][-1] if checkpoint['sealed_generations'] else None,
        'monitor_policy': plan['monitor_policy'], 'provider_calls': 0,
        'automatic_stop_or_candidate_transition': False,
        'container_log_command': ['.\\.venv\\Scripts\\python.exe', '-B', '-m', 'modal', 'app', 'logs',
                                  plan['configuration']['target']['apps']['cpu']['app']],
        'coverage_limit': 'All available logs associated with saved/graph/checkpoint-proven call IDs and sealed correctness trace; container-only logs require app logs; AG must inspect and repeat monitoring.'}
    write_once(folder / 'snapshot.json', value)
    return value


def stop(out=package.OUT, root=package.ROOT, *, reason):
    if not isinstance(reason, str) or len(reason.strip()) < 8:
        raise ValueError('State the observed loop/mismatch and evidence in --reason')
    plan, submission, modal = package.saved(out, root)
    directory = Path(out) / 'execution'
    scope = {'run_id': plan['run_id'], 'call_id': submission['call_id'],
        'bound_plan_sha256': digest(Path(out) / 'BOUND_PLAN.json'), 'reason': reason.strip(),
        'terminate_containers': False, 'owner_release_authorized': False}
    package._same(directory / 'stop-request.json', scope)
    attempt = directory / 'stop-attempts' / (datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S') + '-' + uuid4().hex[:8])
    attempt.mkdir(parents=True, exist_ok=False)
    call = modal.FunctionCall.from_id(submission['call_id'])
    graph_errors = []
    def read_graph(label):
        try:
            graph = _graph(call.get_call_graph())
            members = _descendants(graph, submission['call_id'])
        except Exception as exc:
            graph, members = [], {}
            graph_errors.append({'phase': label, 'error': type(exc).__name__ + ': ' + str(exc)})
        write_once(attempt / (label + '-graph.json'), graph)
        return graph, members
    before, before_members = read_graph('before')
    cancelled, unknown = [], []
    # package.saved authenticated the exact CPU admission/fence. Graph errors
    # must never prevent stopping that saved CPU call; only child stops need it.
    call.cancel(terminate_containers=False)
    cancelled.append(submission['call_id'])
    after, after_members = read_graph('after-cpu')
    for call_id, statuses in after_members.items():
        if call_id == submission['call_id'] or 'PENDING' not in statuses:
            continue
        # Every child here is connected to this saved CPU root in the live graph.
        modal.FunctionCall.from_id(call_id).cancel(terminate_containers=False)
        cancelled.append(call_id)
    final, final_members = read_graph('final')
    for call_id, statuses in final_members.items():
        if 'PENDING' in statuses:
            unknown.append({'call_id': call_id, 'status': 'PENDING_AFTER_CANCEL_REQUEST'})
    for call_id in set(before_members) | set(after_members):
        if call_id not in final_members:
            unknown.append({'call_id': call_id, 'status': 'ABSENT_FROM_BEST_EFFORT_GRAPH_NOT_PROVEN_TERMINAL'})
    result = {**scope, 'status': 'CANCEL_REQUESTED_RECONCILE_REQUIRED',
              'cancelled_call_ids': cancelled, 'unsettled_calls': unknown,
              'child_membership_proof': 'saved CPU root ancestry in live Modal call graph',
              'provider_calls': 0, 'usage_and_billing_settled': False, 'owners_grants_preserved': True,
              'unknown_children_possible': True, 'attempt_directory': str(attempt),
              'graph_errors': graph_errors,
              'next': 'Collect returned/same child calls and export receipts/checkpoint; no resend or owner release'}
    write_once(attempt / 'result.json', result)
    if not (directory / 'stop-result.json').exists():
        write_once(directory / 'stop-result.json', result)
    return result
