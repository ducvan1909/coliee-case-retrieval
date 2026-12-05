"""Audited child continuation: preserve history and quarantine an unknown search.

This module never resolves a provider receipt and never makes a legal decision.
Only a new child ledger is written. Archived Windows paths are forensic data.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sqlite3

from .bundle import contained, digest, read_json, write_once

VERSION = 'cm4-cloud-continuation-v1'


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'),
                      allow_nan=False).encode('utf-8')


def _hash(value):
    return sha256(_canonical(value)).hexdigest()


def _pinned(root, manifest, relative):
    path = contained(root, relative)
    expected = manifest['files'].get(relative)
    if expected is None or digest(path) != expected['sha256'] or path.stat().st_size != expected['bytes']:
        raise ValueError('Continuation source changed: '+relative)
    return path


def cumulative_controller_budget(baseline, remaining):
    """The replayed ledger already charges the prefix, so add its usage once."""
    value = deepcopy(remaining)
    for key, used in (('max_requests', baseline['requests']), ('max_actions', baseline['actions']),
                      ('max_retries', baseline['retries']),
                      ('max_input_tokens', baseline['charged_input_tokens']),
                      ('max_total_tokens', baseline['charged_input_tokens']+baseline['charged_output_tokens'])):
        if type(value[key]) is not int or value[key] < 0 or type(used) is not int or used < 0:
            raise ValueError('Continuation requires finite non-negative controller caps')
        value[key] += used
    return value


def describe(root, manifest):
    """Bind the archived active action and its unknown helper admission."""
    from pipeline_v2.agent_harness.ledger import Ledger, RunState
    root = Path(root).resolve()
    parent_name = manifest['parent_spec']
    _pinned(root, manifest, parent_name)
    parent_dir = Path(parent_name).parent.as_posix()
    relative = parent_dir+'/native/session/events.sqlite3'
    path = _pinned(root, manifest, relative)
    events = Ledger(path.parent).read()
    state = RunState(events)
    active = state.active_action
    if (not events or events[0]['kind'] != 'run_created' or state.final or state.in_flight
            or state.pending_action or not active or active['action']['action'] != 'search_corpus'):
        raise ValueError('Continuation requires a clean controller receipt and one active search')
    context = next((e['cm_context'] for e in reversed(events) if 'cm_context' in e), None)
    need = active['action']['args']['_m6_need']
    key = need['source_gate_ref']
    row = context['source_gate'][key]
    query_sha = sha256(active['action']['args']['text'].encode('utf-8')).hexdigest()
    if (query_sha != need['source_query_sha256'] or row['status'] != 'approved'
            or key in context['survey']['consumed'] or not any(
                b['query_sha256'] == query_sha for b in manifest['blocked_queries'])):
        raise ValueError('Archived unknown action is not the manifest-blocked unconsumed need')
    embedding_name = parent_dir+'/native/embedding_events.sqlite3'
    embedding_path = _pinned(root, manifest, embedding_name)
    with sqlite3.connect(embedding_path.resolve().as_uri()+'?mode=ro', uri=True) as db:
        helper = [json.loads(body) for (body,) in db.execute('SELECT body FROM events ORDER BY id')]
    if len(helper) < 2 or helper[-1]['kind'] != 'embedding_admitted' or helper[-2]['kind'] != 'search_admitted':
        raise ValueError('Archived helper does not end at an unknown embedding admission')
    admission, search = helper[-1], helper[-2]
    if search['query_sha256'] != query_sha or search['operation'] != admission['operation']:
        raise ValueError('Unknown helper admission does not match the active search')
    ledger_name = admission['m3_ledger']
    # The cloud app relocates historical M3 files before mounting a fresh mutable
    # namespace. Their immutable bundle proof is retained, never executed here.
    ledger_pin = manifest['files'].get(ledger_name)
    if ledger_pin is None:
        raise ValueError('Unknown helper ledger is absent from the immutable bundle')
    block = {'gate_ref': key, 'need_id': need['source_need_id'], 'query_sha256': query_sha,
             'source_hash': row['source_hash'], 'source_case': need['a_paragraph']['case_id'],
             'source_span_bytes': list(need['a_anchor']['span_bytes']),
             'stable_source_id': row.get('stable_source_id'),
             'action_id': active['action_id'], 'm3_request_id': admission['m3_request_id'],
             'm3_ledger': ledger_name, 'm3_ledger_sha256': ledger_pin['sha256'],
             'reserved_input_tokens': admission['reserved_input_tokens'],
             'status': 'unknown', 'resend_authorized': False,
             'reason': 'Prior embedding admission has no persisted receipt; independent work may continue.'}
    baseline = state.usage()
    return {'version': VERSION, 'parent_spec': parent_name, 'parent_spec_sha256': digest(contained(root, parent_name)),
            'parent_events_path': relative, 'parent_events_sha256': digest(path), 'event_count': len(events),
            'parent_prefix_sha256': _hash(events), 'parent_active_action_sha256': _hash(active),
            'embedding_events_sha256': digest(embedding_path), 'block': block,
            'controller_baseline': baseline,
            'cumulative_controller_budget': cumulative_controller_budget(baseline, manifest['remaining_budgets']['controller']),
            'campaign': deepcopy(manifest['campaign'])}


def seed_engine(engine, root, manifest, descriptor):
    """Import the exact semantic prefix; close only its operational active action."""
    from pipeline_v2.agent_harness.ledger import Ledger, RunState
    if describe(root, manifest) != descriptor:
        raise ValueError('Continuation descriptor differs from the archived parent')
    parent = Ledger(contained(root, descriptor['parent_events_path']).parent).read()
    ledger = engine.harness.ledger
    events = ledger.read()
    count = descriptor['event_count']
    job = ledger.path.parent
    started, done = job/'continuation-started.json', job/'continuation-complete.json'
    binding = {'version': VERSION, 'descriptor_sha256': _hash(descriptor),
               'new_run_created_sha256': _hash(events[0]) if events else None}
    expected = [{k: v for k, v in e.items() if k != 'seq'} for e in parent[1:]]

    def valid_prefix(rows):
        return len(rows) >= count and [{k: v for k, v in e.items() if k != 'seq'}
                                       for e in rows[1:count]] == expected

    if not events or events[0]['kind'] != 'run_created':
        raise ValueError('Child constructor ledger is missing')
    if started.exists():
        if read_json(started) != binding:
            raise ValueError('Child continuation start binding changed')
    else:
        if len(events) != 1 or any(events[0][key] != parent[0][key] for key in ('initial_result', 'full_query')):
            raise ValueError('Child constructor source differs or unmarked work already exists')
        write_once(started, binding)
    if len(events) == 1:
        with ledger.writer() as db:
            with db:
                db.execute('BEGIN IMMEDIATE')
                db.executemany('INSERT INTO events(seq,record) VALUES (?,?)',
                               [(index, _canonical(event)) for index, event in enumerate(expected, 2)])
        engine._runtime.invalidate()
        events = ledger.read()
    if not valid_prefix(events):
        raise ValueError('Child continuation prefix is incomplete or modified')
    if len(events) == count:
        # Every semantic context change is already recorded in cm_context. Use
        # that authoritative checkpoint directly instead of rebuilding the full
        # runtime projection just to append this one operational close event.
        context = deepcopy(next(e['cm_context'] for e in reversed(parent) if 'cm_context' in e))
        context.setdefault('external_execution_blocks', []).append(deepcopy(descriptor['block']))
        context['stage'] = 'error'
        context['revision'] = context.get('revision', 0)+1
        with ledger.writer() as db:
            Ledger.append(db, 'action_result', action_id=descriptor['block']['action_id'], status='unknown',
                          result=None, reason='external_unknown_embedding_no_resend', final=None,
                          local_elapsed_ms=None, reload_refs=[], assessments=[], pending_assessments=[],
                          invalidated_assessments=[], cm_context=context, external_import=True,
                          continuation_descriptor_sha256=_hash(descriptor))
        engine._runtime.invalidate()
        events = ledger.read()
    closed = events[count]
    if (closed['kind'] != 'action_result' or closed['action_id'] != descriptor['block']['action_id']
            or closed['status'] != 'unknown' or closed['result'] is not None or closed['final'] is not None
            or closed.get('continuation_descriptor_sha256') != _hash(descriptor)
            or closed.get('cm_context', {}).get('external_execution_blocks') != [descriptor['block']]):
        raise ValueError('Child unknown-action quarantine proof differs')
    proof = {**binding, 'event_count': count, 'seeded_prefix_sha256': _hash(events[:count]),
             'unknown_close_event_sha256': _hash(closed)}
    if done.exists():
        if read_json(done) != proof:
            raise ValueError('Child continuation completion binding changed')
    else:
        write_once(done, proof)
    # Replay must charge the original usage exactly, even on repeat invocation.
    state = RunState(events[:count+1])
    if state.usage() != descriptor['controller_baseline'] or state.active_action or state.pending_action or state.in_flight:
        raise ValueError('Continuation changed inherited usage or retained an active effect')
    return {**proof, 'status': 'SEEDED_WITH_UNKNOWN_QUARANTINED', 'provider_calls': 0,
            'inherited_event_count': count, 'child_quarantine_event_seq': count+1,
            'controller_baseline': descriptor['controller_baseline'], 'block': descriptor['block']}


def row_blocked(context, key, block):
    """Gate revisions/groups cannot implicitly authorize retrying unknown work."""
    from pipeline_v2.experiments.context_manager_v2.source_gate import query_text
    row = context.get('source_gate', {}).get(key)
    if row is None:
        return False
    if (key == block['gate_ref'] or block['gate_ref'] in (row.get('group_members') or [])
            or block.get('stable_source_id') and row.get('stable_source_id') == block['stable_source_id']):
        return True
    # Registry compilation projects unresolved/hidden source rows as well as
    # approved permits. Such rows may have no proposition yet; they still have
    # identity/anchor guards, but do not have a query to compare.
    proposition = row.get('proposition')
    supports = [support for support in (row.get('a_supports') or []) if isinstance(support, dict)]
    if isinstance(proposition, dict) and isinstance(proposition.get('text'), str) and proposition['text']:
        query_supports = [support for support in supports if isinstance(support.get('text'), str)
                          and isinstance(support.get('role'), str)]
        query_row = {**row, 'a_supports': query_supports}
        if sha256(query_text(query_row).encode('utf-8')).hexdigest() == block['query_sha256']:
            return True
    proposition = proposition if isinstance(proposition, dict) else {}
    paragraph = row.get('paragraph') or {}
    if (row.get('source_hash', paragraph.get('source_hash')) != block['source_hash']
            or paragraph.get('case_id', block['source_case']) != block['source_case']):
        return False
    spans = [row.get('visible_span_bytes'), proposition.get('span_bytes')]
    spans.extend(x.get('span_bytes') for x in supports
                 if x.get('source_hash', block['source_hash']) == block['source_hash']
                 and x.get('case_id', block['source_case']) == block['source_case'])
    a, b = block['source_span_bytes']
    return any(isinstance(span, (list, tuple)) and len(span) == 2
               and all(type(offset) is int for offset in span) and max(a, span[0]) < min(b, span[1])
               for span in spans)


def install_unknown_policy(engine, descriptor):
    """Child-process-only wrappers; no edits to archived model decisions."""
    from pipeline_v2.experiments.context_manager_v2 import survey_policy
    if getattr(engine, '_cloud_unknown_policy', None) is not None:
        raise ValueError('Unknown execution policy already installed')
    original_permit, original_finish = survey_policy.permit, survey_policy.can_finish
    original_feedback = engine._feedback
    block = deepcopy(descriptor['block'])

    def permit(context, key):
        if row_blocked(context, key, block):
            return None
        return original_permit(context, key)

    def can_finish(context, queries=()):
        # Even a semantic defer/revision cannot erase a missing provider receipt.
        return False

    def feedback(context):
        value = deepcopy(original_feedback(context))
        value['external_execution_blocks'] = [{key: block[key] for key in
            ('gate_ref', 'need_id', 'status', 'resend_authorized', 'reason')}]
        return value

    survey_policy.permit, survey_policy.can_finish = permit, can_finish
    engine._feedback = feedback
    engine._cloud_unknown_policy = {'descriptor': descriptor, 'original_permit': original_permit}

    def close():
        if survey_policy.permit is permit:
            survey_policy.permit = original_permit
        if survey_policy.can_finish is can_finish:
            survey_policy.can_finish = original_finish
        engine._feedback = original_feedback
        engine._cloud_unknown_policy = None
    return close


def blocked_only(engine):
    """Stop honestly partial once no independent approved/query work remains."""
    from pipeline_v2.experiments.context_manager_v2 import query_review
    installed = getattr(engine, '_cloud_unknown_policy', None)
    if installed is None:
        return False
    context = engine.context()
    if context.get('survey', {}).get('phase') != 'retrieval':
        return False
    block = installed['descriptor']['block']
    for key, row in context.get('source_gate', {}).items():
        if row.get('status') == 'approved' and key not in context['survey']['consumed'] and not row_blocked(context, key, block):
            return False
    return all(query_review.workflow_complete(query) for query in query_review.queries(engine._events(), context).values())
