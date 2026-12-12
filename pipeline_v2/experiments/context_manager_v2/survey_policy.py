"""Explicit, opt-in model-controlled query case survey; coverage never follows visibility."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from pipeline_v2.agent_harness.contracts import HarnessError, SourceExcerpt, fingerprint
from pipeline_v2.agent_harness.evidence import source_record
from .evidence import unread_spans

VERSION = 'cm4-model-controlled-survey-v1'
POLICY = 'model_controlled_v1'
ACTIONS = {'complete_source_survey', 'resume_source_survey', 'skip_source_region',
           'reopen_source_region', 'read_survey_region', 'show_survey_page', 'skip_before_survey_region'}
ACTIONS.add('source_context_unavailable')
ACTIONS.add('select_source_group_root')
ACTIONS.add('show_source_need_details')
ACTIONS |= {'continue_long_source', 'park_long_source'}
MUTATIONS = ACTIONS | {'assess_source_need', 'assess_source_needs', 'group_source_needs',
    'revise_source_need', 'defer_source_need', 'defer_approved_source_need',
    'resume_approved_source_need', 'revisit_source_need', 'choose_source_span'}


def enabled(context):
    return context.get('survey', {}).get('policy') == POLICY


def one_way(engine=None, context=None):
    """The new source contract locks discovery at its first closure."""
    from .source_gate import QUERY_CONTRACT
    if engine is not None:
        return getattr(engine, 'source_query_contract', None) == QUERY_CONTRACT
    survey = (context or {}).get('survey', {})
    return survey.get('source_query_contract') == QUERY_CONTRACT or any(
        row.get('source_query_contract') == QUERY_CONTRACT
        for row in (context or {}).get('source_gate', {}).values())


def reconcile_context_requests(context):
    """Reconcile after the entire atomic assessment batch, without settling text."""
    from . import source_gate
    source_gate.reconcile_context_needs(context)
    for request in context['survey'].get('context_requests', []):
        target = {**request, 'decision_revision': request.get('decision_revision', 1)}
        if not target.get('source_need_ref'):
            matches = [(key,row) for key,row in context.get('source_gate',{}).items()
                       if row.get('context_request_binding') == request.get('evidence_binding')
                       and row.get('source_hash') == request.get('source_hash')
                       and row.get('paragraph_handle') == request.get('paragraph_handle')]
            if len(matches) == 1:
                key,row = matches[0]
                target.update(source_need_ref=key,stable_source_id=row.get('stable_source_id',key),
                              decision_revision=row.get('decision_revision',1),
                              requires_replacement_lineage=row.get('requires_replacement_lineage',False))
        refs = source_gate.accepted_replacements(context, target)
        if refs:
            request.update(status='resolved', replacement_refs=refs)


def stable_source_id(row):
    spans = row.get('settled_spans') or [(row.get('proposition') or {}).get('span_bytes', row['visible_span_bytes'])]
    return 'source-span-' + fingerprint([row['source_hash'], row['paragraph_handle'], union(spans)])[:24]


def initial():
    return {'policy': POLICY, 'phase': 'survey', 'revision': 0, 'skipped': [],
            'reopened': [], 'history': [], 'closures': [], 'consumed': {}, 'forks': {},
            'pages': {'map': 0, 'hidden': 0, 'needs': 0}}


def union(spans):
    result = []
    for left, right in sorted(spans):
        if left >= right:
            continue
        if result and left <= result[-1][1]:
            result[-1][1] = max(right, result[-1][1])
        else:
            result.append([left, right])
    return result


def subtract(spans, removed):
    return union(gap for span in union(spans) for gap in unread_spans(span, union(removed)))


def intersection(spans, region):
    a, b = region
    return union([max(a, left), min(b, right)] for left, right in spans if a < right and left < b)


def assessed(context, digest):
    from . import source_gate
    spans = [span for (source, _), values in source_gate._settled_spans(context).items()
             if source == digest for span in values]
    # Consumed revisions remain assessed even after an explicit fork replaces
    # their live source-gate row; revision work is tracked separately.
    spans.extend(span for row in context.get('survey', {}).get('consumed', {}).values()
                 if row['source_hash'] == digest for span in row.get('settled_spans', [row['visible_span_bytes']]))
    return union(spans)


def domain(paragraphs):
    return union(row['span_bytes'] for row in paragraphs)


def coverage(context, paragraphs, digest, exposed=()):
    whole = domain(paragraphs)
    clip = lambda spans: union(gap for region in whole for gap in intersection(spans, region))
    done = clip(assessed(context, digest))
    skipped = clip(union(span for row in context['survey']['skipped'] for span in row['spans']))
    remaining = subtract(whole, done)
    count = lambda values: sum(right-left for left, right in union(values))
    return {'source_hash': digest, 'total_bytes': count(whole), 'assessed_bytes': count(done),
            'exposed_bytes': count(clip(union(exposed))),
            'skipped_unassessed_bytes': count(subtract(skipped, done)),
            'unassessed_bytes': count(remaining), 'unassessed_spans': remaining,
            'scope': 'full' if not remaining else 'partial',
            **({'deferred_region_count':len(context['survey']['deferred_regions'])}
               if context['survey'].get('deferred_regions') else {})}


def visible_intervals(context, paragraphs, digest):
    done = assessed(context, digest)
    skipped = union(span for row in context['survey']['skipped'] for span in row['spans'])
    reopened = union(context['survey'].get('reopened', []))
    return union([*subtract(domain(paragraphs), [*done, *skipped]), *reopened])


def pending_intervals(context, paragraphs, digest):
    """Auto-read pending work, including explicitly revised consumed spans."""
    spans = visible_intervals(context, paragraphs, digest)
    pending = subtract(spans, assessed(context, digest))
    pending=union([*pending,*context['survey'].get('revision_work',[])])
    parked=[row['span_bytes'] for row in context['survey'].get('deferred_regions',[]) if row.get('source_hash')==digest]
    from .source_unavailable import spans
    return subtract(pending, [*parked, *spans(context, digest)])


def decision_identity(row):
    fields = ('stable_source_id', 'decision_revision', 'source_hash', 'source_ref', 'paragraph_handle',
              'proposition', 'a_supports', 'group_members', 'group_kind', 'member_revisions', 'group_revision',
              'embedding_query_budget')
    if row.get('source_query_contract'):
        fields += ('source_query_contract','retrieval_query','group_query_args','retrieval_query_budget')
    return fingerprint({key: row[key] for key in fields if key in row})


def refresh_revisions(context):
    survey = context['survey']
    for key, row in context.get('source_gate', {}).items():
        row.setdefault('stable_source_id', stable_source_id(row))
        row.setdefault('decision_revision', 1)
    for key, row in context.get('source_gate', {}).items():
        if row['status'] in ('searched', 'grouped') and key in survey['consumed']:
            continue
        row['member_revisions'] = [{'ref': member,
            'stable_source_id': context['source_gate'][member]['stable_source_id'],
            'decision_revision': context['source_gate'][member]['decision_revision']}
            for member in row.get('group_members', [key]) if member in context['source_gate']]
        row['group_revision'] = fingerprint([row['member_revisions'], row.get('group_kind'), row.get('a_supports', [])])
        if row.get('source_query_contract'):
            row['group_revision']=fingerprint([row['group_revision'],row['source_query_contract'],row.get('retrieval_query'),row.get('group_query_args')])


def normalize(engine, context):
    from . import source_gate
    # Source bytes are verified here before any closure is created.
    raw = engine.store.raw_reader(engine.harness.identity.query_id)
    if sha256(raw).hexdigest() != engine.harness.identity.query_source_hash:
        from pipeline_v2.agent_harness.evidence import SourceDrift
        raise SourceDrift(engine.harness.identity.query_id)
    def check(span, text, digest):
        left, right = span
        if (digest != engine.harness.identity.query_source_hash or type(left) is not int or type(right) is not int
                or not 0 <= left < right <= len(raw)):
            raise HarnessError('Survey source hash/span differs from canonical source')
        try:
            actual = raw[left:right].decode('utf-8')
        except UnicodeDecodeError as exc:
            raise HarnessError('Survey source span is not a UTF-8 boundary') from exc
        if actual != text:
            raise HarnessError('Survey source text differs from canonical source')
    for row in context.get('source_gate', {}).values():
        if row['source_hash'] != engine.harness.identity.query_source_hash:
            raise HarnessError('Survey source hash differs from query source')
        source = engine._state().catalog.get(row['source_ref'])
        if source is None:
            raise HarnessError('Survey source ref is not recorded in this run')
        engine.store.verify(source)
        if row.get('proposition'):
            check(row['proposition']['span_bytes'], row['proposition']['text'], row['source_hash'])
        for support in row.get('a_supports', []):
            check(support['span_bytes'], support['text'], support.get('source_hash'))
            if support.get('source_ref'):
                source = engine._state().catalog.get(support['source_ref'])
                if source is None:
                    raise HarnessError('Survey support ref is not recorded in this run')
                engine.store.verify(source)
    source_gate.group_exact_citations(context, engine.harness.query_paragraphs,
                                      engine.harness.identity.query_id, engine.store.raw_reader)
    source_gate.fit_query_permits(context, engine.harness.identity.query_id, engine._embedding_query_budget)
    refresh_revisions(context)


def embedding_binding(engine):
    root = Path(__file__).resolve().parents[3]
    profile = engine.embedding_profile
    if profile is None:
        profile = json.loads((root / 'pipeline_v2/configs/m3_full.json').read_bytes())
    tokenizer_lock = root / 'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json'
    return fingerprint({'profile': profile, 'tokenizer_lock_sha256': sha256(tokenizer_lock.read_bytes()).hexdigest()})


def close(engine, context, reason, action_id):
    survey = context['survey']
    if one_way(engine):
        if survey.get('closures'):
            raise HarnessError('One-way survey may close only once')
    if survey['phase'] != 'survey' or not reason.strip():
        raise HarnessError('Complete survey requires an open survey and a reason')
    if getattr(engine, 'survey_integrity_policy', None):
        from . import survey_completion
        if not survey_completion.snapshot(engine, context)['ready']:
            raise HarnessError('Strict survey integrity blocks partial survey closure')
    if one_way(engine):
        survey['source_query_contract'] = engine.source_query_contract
    normalize(engine, context)
    entries = {}
    from .source_gate import query_text
    for key, row in context.get('source_gate', {}).items():
        if row['status'] != 'approved' or key in survey['consumed']:
            continue
        entries[key] = {'decision': deepcopy(row), 'decision_fingerprint': decision_identity(row),
                        'query_text': query_text(row), 'query_sha256': sha256(query_text(row).encode()).hexdigest()}
    exposed = engine._runtime.delivered.get((engine.harness.identity.query_id, engine.harness.identity.query_source_hash), [])
    closure = {'action_id': action_id, 'survey_revision': survey['revision'], 'reason': reason.strip(),
        'permits': entries, 'coverage': coverage(context, engine.harness.query_paragraphs,
            engine.harness.identity.query_source_hash, exposed),
        'source_gate': deepcopy(context.get('source_gate', {})),
        'anchor_drafts': deepcopy(context.get('anchor_drafts', {})),
        'embedding_binding': embedding_binding(engine)}
    closure['closure_id'] = 'survey-closure-' + fingerprint(closure)[:24]
    survey['closures'].append(closure)
    survey.update(phase='retrieval', completion=closure['closure_id'])


def current_closure(context):
    survey = context['survey']
    return next((row for row in reversed(survey['closures']) if row['closure_id'] == survey.get('completion')), None)


def permit(context, key):
    from .source_gate import query_text
    survey = context['survey']
    closure = current_closure(context)
    row = context.get('source_gate', {}).get(key)
    if (survey['phase'] != 'retrieval' or closure is None or row is None
            or row['status'] != 'approved' or key in survey['consumed']):
        return None
    entry = closure['permits'].get(key)
    if (entry is None or entry['decision_fingerprint'] != decision_identity(row)
            or entry['query_text'] != query_text(row)):
        return None
    return entry


def consume(context, key, need_id):
    entry = permit(context, key)
    if entry is None:
        raise HarnessError('Search permit is stale or not part of the current survey closure')
    survey = context['survey']
    for member in entry['decision'].get('group_members', [key]):
        if member in context.get('source_gate', {}):
            snapshot = deepcopy(context['source_gate'][member])
            snapshot.update(consumed_need_id=need_id, consumed_closure_id=survey['completion'])
            survey['consumed'][member] = snapshot
    survey.setdefault('consumed_permits', {})[key] = {**deepcopy(entry), 'need_id': need_id,
                                                    'closure_id': survey['completion']}


def revise(context, key):
    survey = context['survey']
    if one_way(context=context) and (survey.get('closures') or survey.get('consumed')):
        raise HarnessError('One-way survey locks source revisions after closure')
    if survey['phase'] != 'survey':
        raise HarnessError('Return to survey before revising source needs')
    row = context['source_gate'][key]
    parent = row.get('grouped_into')
    if parent and parent not in survey['consumed'] and parent in context['source_gate']:
        # Revising an unconsumed member invalidates the live group, not the
        # other independent needs. Never leave a root pointing at a removed ID.
        root = context['source_gate'][parent]
        for member in root.get('group_members', [parent]):
            child = context['source_gate'].get(member)
            if child is None or member in survey['consumed']:
                continue
            child['a_supports'] = child.pop('ungrouped_a_supports', [
                support for support in child.get('a_supports', []) if support['role'] != 'group_member'])
            from .source_gate import restore_ungrouped_query
            restore_ungrouped_query(child)
            for field in ('group_members', 'group_kind', 'group_reason', 'grouped_into', 'group_context', 'member_revisions'):
                child.pop(field, None)
            child['status'] = 'approved'
    stable = row.get('stable_source_id', stable_source_id(row))
    previous = deepcopy(row)
    context.setdefault('source_gate_history', []).append(previous)
    next_revision = max(row.get('decision_revision', 1), survey['forks'].get(stable, 1)) + 1
    survey['forks'][stable] = next_revision
    context['source_gate'].pop(key)
    # Other consumed members remain frozen; they are not reapproved here.
    if key not in survey['consumed']:
        for member in row.get('group_members', []):
            child = context['source_gate'].get(member)
            if child and member not in survey['consumed'] and child.get('grouped_into') == key:
                child.pop('grouped_into', None); child['status'] = 'approved'
                from .source_gate import restore_ungrouped_query
                restore_ungrouped_query(child)
    for field in ('group_members', 'group_kind', 'group_reason', 'grouped_into', 'member_revisions', 'need_id'):
        row.pop(field, None)
    row['a_supports'] = row.pop('ungrouped_a_supports', [s for s in row.get('a_supports', []) if s['role'] != 'group_member'])
    from .source_gate import restore_ungrouped_query
    restore_ungrouped_query(row)
    row.update(status='unresolved', decision='need_more_context', stable_source_id=stable,
               decision_revision=next_revision, resolution_choices=[], validation_message='Explicitly revised source decision.')
    new_key = stable + '@r' + str(next_revision)
    row['source_need_ref'] = new_key
    context['source_gate'][new_key] = row
    survey.setdefault('revision_work', []).append(row['visible_span_bytes'])
    survey['reopened'] = union([*survey['reopened'], row['visible_span_bytes']])


def can_finish(context, queries=()):
    if context['survey']['phase'] != 'retrieval' or current_closure(context) is None:
        return False
    if any(row['status'] == 'approved' and key not in context['survey']['consumed']
           for key, row in context.get('source_gate', {}).items()):
        return False
    from . import query_review
    return all(query_review.workflow_complete(query) for query in queries)


def status(engine, context, *, payload=False):
    digest = engine.harness.identity.query_source_hash
    exposed = engine._runtime.delivered.get((engine.harness.identity.query_id, digest), [])
    cov = coverage(context, engine.harness.query_paragraphs, digest, exposed)
    if payload:
        cov['unassessed_interval_count'] = len(cov.pop('unassessed_spans'))
    return {'policy': POLICY, 'phase': context['survey']['phase'], 'label': 'SURVEY PHASE' if context['survey']['phase']=='survey' else 'RETRIEVAL PHASE',
            'survey_revision': context['survey']['revision'],
            'survey_completed_by_model': context['survey']['phase'] == 'retrieval' and current_closure(context) is not None,
            'survey_completion_count': len(context['survey']['closures']),
            'survey_scope': cov['scope'], 'coverage': cov,
            'completion': context['survey'].get('completion')}


def record(engine, span):
    raw = engine.store.raw_reader(engine.harness.identity.query_id)
    digest = engine.harness.identity.query_source_hash
    if sha256(raw).hexdigest() != digest:
        from pipeline_v2.agent_harness.evidence import SourceDrift
        raise SourceDrift(engine.harness.identity.query_id)
    left, right = span
    if not 0 <= left < right <= len(raw):
        raise HarnessError('Survey region outside source')
    text = raw[left:right].decode('utf-8')
    return source_record(SourceExcerpt(engine.harness.identity.query_id, digest, (left, right), text,
        sha256(text.encode()).hexdigest(), provenance={'extraction_method': VERSION}))


def catalog(engine, state, context, payload, schema, handles):
    """Replace presentation controls, retaining canonical assessment validators."""
    survey = context['survey']
    compact = bool(getattr(getattr(engine, 'input_policy', None), 'bounded_survey', False))
    payload['m6']['source_survey'] = status(engine, context, payload=True)
    from . import query_review, source_gate
    if one_way(engine):
        forbidden = {'resume_source_survey'}
        if survey['phase'] != 'survey':
            forbidden |= {'assess_source_need', 'assess_source_needs', 'choose_source_span',
                          'group_source_needs', 'revise_source_need', 'revisit_source_need',
                          'skip_source_region', 'reopen_source_region', 'skip_before_survey_region',
                          'select_source_group_root', 'complete_source_survey', 'defer_source_need'}
        payload['available_tools'] = [t for t in payload['available_tools'] if t['name'] not in forbidden]
        schema['anyOf'] = [b for b in schema['anyOf'] if b['properties']['action']['const'] not in forbidden]
    active = engine.gate_enabled and query_review.active(engine._events(), context)
    if active:
        return schema
    phase = survey['phase']
    payload['m6'].pop('query_navigation', None)
    payload['m6']['query_targets'] = {}
    payload['m6']['query_maps'] = {}
    remove = {'read_query_passages', 'expand_query_map', 'show_context_page', 'group_source_needs',
              'finish_case_review', 'revisit_source_need', 'revise_source_need', 'show_source_need_page',
              'continue_raw_evidence'}
    if phase == 'survey':
        remove |= {'search_cases_by_issue', 'defer_approved_source_need'}
    else:
        remove |= {'assess_source_need', 'assess_source_needs', 'choose_source_span', 'defer_source_need',
                   'resume_approved_source_need'}
        if one_way(engine):
            remove.discard('resume_approved_source_need')
    payload['available_tools'] = [tool for tool in payload['available_tools'] if tool['name'] not in remove]
    schema['anyOf'] = [branch for branch in schema['anyOf'] if branch['properties']['action']['const'] not in remove]
    def add(name, fields, description):
        schema['anyOf'].append(engine._branch(name, fields))
        payload['available_tools'].append({'name': name, 'description': description,
            'parameters': {'type': 'object', 'additionalProperties': False, 'properties': fields, 'required': list(fields)}})
    def choices(refs):
        return {'region_ref': {'type': 'string', 'enum': list(refs)}}
    reason = {'type': 'string', 'minLength': 4, 'maxLength': 240}
    from . import source_unavailable
    unavailable = source_unavailable.offered(engine, context, payload)
    if phase == 'survey' and unavailable:
        add('source_context_unavailable', {
            'request_id': {'type': 'string', 'enum': unavailable},
            'reason': reason,
        }, 'Record that the primary query case source remains insufficient after reading available neighbor context. Retain this span as unresolved and continue the survey.')

    digest = engine.harness.identity.query_source_hash
    pending = visible_intervals(context, engine.harness.query_paragraphs, digest)
    full = domain(engine.harness.query_paragraphs)
    hidden = subtract(full, pending)
    boundaries=(engine._boundary_index()
                if getattr(engine,'survey_boundary_policy','legacy_v1')=='sentence_v1' else None)
    # Paragraph and region coordinates remain absolute; a disjoint remainder is
    # split into separate source-stable handles, never concatenated text.
    groups = {}
    for name, spans in [('map', pending), ('hidden', hidden)]:
        rows = []
        for paragraph in engine.harness.query_paragraphs:
            for span in intersection(spans, paragraph['span_bytes']):
                # Readers stay bounded; longer regions are offered as several
                # absolute intervals, without changing the paragraph identity.
                left, right = span
                raw = engine.store.raw_reader(engine.harness.identity.query_id)
                while left < right:
                    end = (boundaries.window_end(left,right) if boundaries is not None
                           else min(right,left+1024))
                    while end < right and raw[end] & 0xc0 == 0x80:
                        end -= 1
                    ref = 'survey-region-' + fingerprint([digest, left, end])[:20]
                    handles[ref] = {'kind': 'survey_region', 'source_hash': digest, 'span_bytes': [left, end],
                                    'paragraph_handle': paragraph['handle']}
                    info = {'region_ref': ref, 'paragraph_handle': paragraph['handle'], 'span_bytes': [left, end]}
                    if name == 'hidden':
                        info['hidden_reasons'] = []
                        if intersection(assessed(context, digest), [left, end]):
                            info['hidden_reasons'].append('assessed_source_span')
                        if any(intersection(row['spans'], [left, end]) for row in survey['skipped']):
                            info['hidden_reasons'].append('explicitly_skipped')
                    rows.append(info)
                    left = end
        start = survey.get('pages', {}).get(name, 0)
        if start >= len(rows): start = 0
        groups[name] = {'total': len(rows), 'offset': start, 'items': rows[start:start+5]}
        for offset in (start-5, start+5):
            if 0 <= offset < len(rows):
                ref = 'survey-page-' + fingerprint([name, offset, survey['revision']])[:20]
                handles[ref] = {'kind': 'survey_page', 'section': name, 'offset': offset}
                groups[name].setdefault('pages', []).append(ref)
    needs = list(context.get('source_gate', {}).items())
    start = survey.get('pages', {}).get('needs', 0)
    if start >= len(needs): start = 0
    need_page = needs[start:start+5]
    groups['needs'] = {'total': len(needs), 'offset': start, 'items': {
        key: {'status': row['status'], 'stable_source_id': row.get('stable_source_id', key),
              'decision_revision': row.get('decision_revision', 1), 'span_bytes': row['visible_span_bytes'],
              'preview': (row.get('proposition') or {}).get('text', '')[:320],
              'preview_truncated': len((row.get('proposition') or {}).get('text', '')) > 320,
              'members': row.get('member_revisions', []),
              'consumed': key in survey['consumed']} for key, row in need_page}}
    for offset in (start-5, start+5):
        if 0 <= offset < len(needs):
            ref = 'survey-page-' + fingerprint(['needs', offset, survey['revision']])[:20]
            handles[ref] = {'kind': 'survey_page', 'section': 'needs', 'offset': offset}
            groups['needs'].setdefault('pages', []).append(ref)
    payload['m6']['survey_browser'] = groups
    pages = [ref for group in groups.values() for ref in group.get('pages', [])]
    if pages:
        add('show_survey_page', {'page_ref': {'type': 'string', 'enum': pages}}, 'View another map, hidden-region or source-need page; no coverage changes.')
    visible = {row['region_ref']: handles[row['region_ref']] for section in ('map','hidden') for row in groups[section]['items']}
    # A fitted prefix can require more context before any semantic assessment.
    # Keep a read-only route to its first omitted tail; the unassessed map still
    # starts at the original interval and would otherwise offer the same prefix.
    read = context.get('survey_read', {})
    tails = read.get('pending_spans', []) if read.get('source_hash') == digest else []
    if tails:
        left, right = tails[0]
        paragraph = next((row for row in engine.harness.query_paragraphs
                          if row['span_bytes'][0] <= left < row['span_bytes'][1]), None)
        if paragraph is not None:
            raw = engine.store.raw_reader(engine.harness.identity.query_id)
            end = min(right, paragraph['span_bytes'][1], left + 1024)
            while end < len(raw) and raw[end] & 0xc0 == 0x80:
                end -= 1
            if end > left:
                ref = 'survey-region-' + fingerprint([digest, left, end])[:20]
                handles[ref] = {'kind':'survey_region', 'source_hash':digest,
                                'span_bytes':[left,end], 'paragraph_handle':paragraph['handle']}
                visible[ref] = handles[ref]
                groups['read_continuations'] = {'items':[{'region_ref':ref,
                    'paragraph_handle':paragraph['handle'], 'span_bytes':[left,end]}]}
    selected = context.get('source_gate', {}).get(survey.get('group_root'))
    selected_ref = survey.get('group_root')
    if selected is None or selected['status'] != 'approved' or selected_ref in survey['consumed']:
        selected = None
    if phase == 'survey' and selected is not None:
        groups['needs']['selected_group_root'] = {
            'source_need_ref': selected_ref, 'span_bytes': selected['visible_span_bytes'],
            'preview': (selected.get('proposition') or {}).get('text', '')[:320],
            'members': selected.get('member_revisions', [])}
    details = survey.get('need_details', {}) if compact else {}
    detail_key = details.get('source_need_ref')
    detail_row = context.get('source_gate', {}).get(detail_key)
    if compact:
        detail_choices = list(dict.fromkeys([*(key for key, _ in need_page),
            *([selected_ref] if selected is not None else [])]))
        if detail_choices:
            add('show_source_need_details', {
                'source_need_ref': {'type':'string', 'enum':detail_choices},
                'member_offset': {'type':'integer', 'minimum':0}},
                'View the source decision, attribution/support context and five group members. '
                'member_offset is 0, 5, 10, ... below member_count. Previews are not new raw evidence; '
                'use read_refs for original text. This does not revise, assess or expose source bytes.')
            if detail_row is not None and detail_key in detail_choices:
                already_visible = {'properties': {
                    'source_need_ref': {'const':detail_key},
                    'member_offset': {'const':details.get('member_offset',0)}},
                    'required':['source_need_ref','member_offset']}
                schema['anyOf'][-1]['properties']['args']['not'] = deepcopy(already_visible)
                payload['available_tools'][-1]['parameters']['not'] = deepcopy(already_visible)
        if detail_row is not None and detail_key in detail_choices:
            member_keys = detail_row.get('group_members', [detail_key])
            start = details.get('member_offset', 0)
            groups['need_details'] = {
                'source_need_ref': detail_key, 'status':detail_row['status'],
                'stable_source_id':detail_row.get('stable_source_id',detail_key),
                'decision_revision':detail_row.get('decision_revision',1),
                'consumed':detail_key in survey['consumed'],
                'span_bytes':detail_row['visible_span_bytes'],
                'proposition': deepcopy(detail_row.get('proposition')),
                'attribution':detail_row.get('attribution'),
                'reason':detail_row.get('reason'),
                **({'retrieval_query':detail_row['retrieval_query'],'query_origin':'model-generated search text; not legal evidence'}
                   if 'retrieval_query' in detail_row else {}),
                'a_supports':deepcopy([item for item in detail_row.get('a_supports', [])
                                       if item.get('role') != 'group_member']),
                'group_kind':detail_row.get('group_kind'),
                'group_reason':detail_row.get('group_reason'),
                'member_count':len(member_keys), 'member_offset':start,
                'members': {key:{'status':item['status'], 'span_bytes':item['visible_span_bytes'],
                    'preview':(item.get('proposition') or {}).get('text','')[:160],
                    'preview_truncated':len((item.get('proposition') or {}).get('text',''))>160}
                    for key in member_keys[start:start+5]
                    if (item := context['source_gate'].get(key) or survey['consumed'].get(key))}}
    read_needs = list(need_page)
    if phase == 'survey' and selected is not None and selected_ref not in dict(read_needs):
        read_needs.append((selected_ref, selected))
    # Every listed need/member and the pinned root retain an explicit route
    # back to original text, even when grouping spans several needs pages.
    for key, row in read_needs:
        member_keys = row.get('group_members', [key])
        if compact:
            start = details.get('member_offset',0) if key == detail_key else 0
            member_keys = member_keys[start:start+5]
        for member in member_keys:
            item = context['source_gate'].get(member) or survey['consumed'].get(member)
            if item:
                span = (item.get('proposition') or {}).get('span_bytes', item['visible_span_bytes'])
                ref = 'survey-region-' + fingerprint([digest, *span])[:20]
                handles[ref] = {'kind':'survey_region', 'source_hash':digest, 'span_bytes':span,
                                'paragraph_handle':item['paragraph_handle']}
                visible[ref] = handles[ref]
                target = groups['needs']['items'].get(key, groups['needs'].get('selected_group_root'))
                target.setdefault('read_refs', []).append(ref)
                detail_member = groups.get('need_details', {}).get('members', {}).get(member)
                if key == detail_key and detail_member is not None:
                    detail_member['read_ref'] = ref
    if visible:
        add('read_survey_region', choices(visible), 'Read exactly this original interval. Reading does not assess, skip or revise any source decision.')
    if phase == 'survey' and getattr(engine,'survey_boundary_policy','legacy_v1')=='sentence_v1':
        draft=survey.get('long_sentence_draft')
        if draft:
            refs=list(dict.fromkeys([*[row['ref'] for row in payload.get('excerpts',[])
                                       if row['case_id']==engine.harness.identity.query_id],
                                     *draft.get('source_refs',[])]))
            fields={'note':{'type':'string','maxLength':240},
                    'pending_conditions':{'type':'array','maxItems':3,'items':{'type':'string','maxLength':96}},
                    'attribution':{'type':'string','enum':['court','party','quoted_source','lower_tribunal','unknown']},
                    'source_refs':{'type':'array','maxItems':4,'items':{'type':'string','enum':refs}}}
            if draft.get('offered_cursor',draft.get('cursor',draft['scope'][0]))<draft['scope'][1]:
                add('continue_long_source',fields,'Retain a bounded provisional note and read the next source fragment. Notes are not raw evidence; preserve uncertainty and pending conditions. No assessment follows from reading.')
            add('park_long_source',{'reason':reason},'Park this long-source scope as unresolved and continue other survey work. This does not assess, skip as irrelevant, or certify this source.')
    if phase == 'survey':
        from . import survey_completion
        strict_survey = survey_completion.enabled(context)
        strict_ready = survey_completion.snapshot(engine, context)['ready'] if strict_survey else True
        map_refs = [row['region_ref'] for row in groups['map']['items']]
        if map_refs and not strict_survey:
            add('skip_source_region', {**choices(map_refs), 'reason': reason}, 'Skip only unassessed bytes of this displayed interval. It remains unassessed and can be reopened.')
            add('skip_before_survey_region', {**choices(map_refs), 'reason': reason}, 'Go to this source interval and explicitly SKIP all earlier unassessed source intervals. Earlier bytes remain unassessed and reopenable; they are not implicitly read.')
        if visible:
            add('reopen_source_region', choices(visible), 'Show this interval again. Preserve skip history, assessments and consumed decisions; reading is not a revision.')
        if not strict_survey or strict_ready:
            add('complete_source_survey', {'reason': reason}, 'Complete the survey and move to retrieval when you judge no additional query case reading is needed to establish source needs. Unread and unresolved work remains explicit; this does not certify full query case coverage.')
        approved = [key for key, row in need_page if row['status'] == 'approved' and key not in survey['consumed']]
        selectable = [key for key in approved if key != survey.get('group_root')]
        if selectable:
            add('select_source_group_root', {'source_need_ref': {'type':'string','enum':selectable}},
                'Pin one approved unconsumed source need while browsing another needs page. This does not group or judge authority identity.')
        group_choices = list(dict.fromkeys([*approved, *([selected_ref] if selected is not None else [])]))
        if len(group_choices) >= 2:
            from .source_gate import is_query_contract,query_schema
            query_group = is_query_contract(getattr(engine,'source_query_contract',None))
            group_field = {'retrieval_query':query_schema(engine.source_query_contract)} if query_group else {'reason':reason}
            add('group_source_needs', {'source_need_refs': {'type':'array','minItems':2,'maxItems':3,
                'items':{'type':'string','enum':group_choices}}, **group_field}, 'Confirm these source needs identify the same decision; the pinned root remains available across needs pages. Keep uncertain or different authorities separate.' +
                (' Write one retrieval_query for this exact combined source need in this same action.' if query_group else ''))
        if need_page:
            add('revise_source_need', {'source_need_ref': {'type':'string','enum':[key for key,_ in need_page]}},
                'Revise this unconsumed source decision before the one-way survey closes.' if one_way(engine) else
                'Explicitly revise a source decision. Consumed members fork a new revision; prior queries remain immutable.')
    else:
        if not one_way(engine):
            add('resume_source_survey', {'reason': reason}, 'Return to survey to read, add or explicitly revise source needs. Old query results and closures remain immutable.')
        if can_finish(context, query_review.queries(engine._events(), context).values()):
            add('finish_case_review', {'reason': {'type':'string','enum':['complete_policy']}}, 'Finish this run with explicit full/partial source coverage and unresolved needs. Partial coverage is not a completeness claim.')
    feedback = payload['last_action_feedback']
    for field in ('unresolved_source_needs', 'unresolved_source_need_page'):
        payload['m6'].pop(field, None)
    allowed = {tool['name'] for tool in payload['available_tools']}
    for field in ('navigation_options', 'evidence_options'):
        if field in feedback:
            feedback[field] = [option for option in feedback[field] if option.get('tool') in allowed]
    if 'review_progress' in feedback:
        feedback['review_progress']['complete_policy_allowed'] = can_finish(
            context, query_review.queries(engine._events(), context).values())
        feedback['review_progress']['source_survey_scope'] = payload['m6']['source_survey']['survey_scope']
    feedback['guidance'] = ('SURVEY PHASE: identify source needs; you decide when to complete the survey. Unread/skipped/unresolved intervals remain explicit.' if phase == 'survey' else 'RETRIEVAL PHASE: search approved closure-bound permits, defer them explicitly, or return to survey. Missing query case coverage remains explicit.')
    if one_way(engine) and phase == 'retrieval':
        feedback['guidance'] = ('RETRIEVAL PHASE: search or explicitly defer the locked closure-bound permits, '
            'review candidates and read additional query case/candidate case evidence when needed. Source discovery is closed; '
            'missing coverage and unresolved work remain explicit.')
    if payload['m6'].get('survey_read', {}).get('pending_spans'):
        feedback['guidance'] += (' This request contains only the offered source interval; its requested tail is still unread. '
            'Assess only supported visible spans, or choose read_survey_region with the read_continuations ref to read the omitted tail before assessing. '
            'After accepted assessments, the next request can continue from the first unsettled byte.')
    feedback['next_options'] = [tool['name'] for tool in payload['available_tools']]
    requests = survey.get('context_requests', [])
    previous = {row['evidence_binding'] for row in requests}
    blocked = {ref:source_gate.context_evidence_binding(payload,row['paragraph_handle'],list(row['span_bytes']))
               for ref,row in payload['m6'].get('a_paragraphs',{}).items()}
    blocked = {ref:binding for ref,binding in blocked.items() if binding in previous}
    repeated = bool(blocked)
    # Include current evidence bindings for prior narrower anchors as well.
    payload['m6']['requested_context_bindings'] = [row['evidence_binding'] for row in requests
        if row['evidence_binding'] == source_gate.context_evidence_binding(payload,row['paragraph_handle'],row.get('target_span',row['evidence_span']))]
    current_requests=[row for row in requests if row['evidence_binding'] in payload['m6']['requested_context_bindings']]
    blocked_segments={ref for ref,item in payload['m6'].get('source_gate_segments',{}).items()
        if 'span_bytes' in item and any(list(item['span_bytes'])==row.get('target_span',row['evidence_span'])
               and payload['m6']['a_paragraphs'][item['paragraph_ref']]['paragraph_handle']==row['paragraph_handle']
               for row in current_requests)}
    repeated = repeated or bool(current_requests)
    if requests:
        payload['m6']['source_context_request'] = deepcopy(requests[-1])
    if repeated:
        # Exclude only unchanged-evidence requests, retaining genuine semantic
        # decisions and all explicit source navigation. Host validation repeats
        # the binding check even for actions submitted outside this schema.
        def prune(node):
            if isinstance(node, dict):
                if 'anyOf' in node:
                    kept=[]
                    for branch in node['anyOf']:
                        fields=branch.get('properties',{})
                        if 'action' in fields:
                            fields=fields.get('args',{}).get('properties',{})
                        if fields.get('decision',{}).get('enum') == ['need_more_context']:
                            if 'proposition_ref' in fields:
                                refs=fields['proposition_ref']['enum']
                                fields['proposition_ref']['enum']=[ref for ref in refs if ref not in blocked_segments]
                                if not fields['proposition_ref']['enum']: continue
                            refs=fields['paragraph_ref']['enum']
                            blocked_paragraphs = set(blocked)
                            fields['paragraph_ref']['enum']=[ref for ref in refs if ref not in blocked_paragraphs]
                            if not fields['paragraph_ref']['enum']: continue
                        kept.append(branch)
                    node['anyOf']=kept
                for value in node.values(): prune(value)
            elif isinstance(node,list):
                for value in node: prune(value)
        prune(schema)
        for tool in payload['available_tools']: prune(tool['parameters'])
        feedback['guidance'] += (' This exact query case evidence already requested more context. Choose another offered source read, '
            'resolve a supported decision or record source_context_unavailable when offered; repeating the same request adds no context.')
    return schema
