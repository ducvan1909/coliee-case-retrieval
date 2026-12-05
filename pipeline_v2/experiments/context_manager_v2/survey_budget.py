"""Bounded survey presentation; canonical evidence and validators stay at host."""
from copy import deepcopy
import re

VERSION = 'cm4-survey-budget-projection-v1'


def sparse_ends(values):
    """Bound fit probes while still trying the smallest legal boundary.

    This does not assume rendered token counts are monotonic. Every chosen
    request is counted exactly; skipped larger endpoints are only efficiency
    opportunities, never a reason to admit an uncounted request.
    """
    points = sorted(set(values), reverse=True)
    index = 0
    while index < len(points):
        yield points[index]
        index = 2 * index + 1
    if points and index != len(points)-1:
        yield points[-1]


def minimal_source_packet(payload, schema):
    """Bound navigation metadata without dropping source/draft uncertainty."""
    keep = {'assess_source_need', 'assess_source_needs', 'continue_long_source',
            'park_long_source', 'complete_source_survey'}
    payload = deepcopy(payload)
    schema = deepcopy(schema)
    payload['available_tools'] = [t for t in payload['available_tools'] if t['name'] in keep]
    schema['anyOf'] = [b for b in schema['anyOf'] if b['properties']['action']['const'] in keep]
    m6 = payload['m6']
    for key in ('survey_browser', 'source_gate_permits', 'approved_source_needs',
                'unresolved_source_needs', 'closable_anchor_drafts', 'anchor_replacements'):
        m6.pop(key, None)
    feedback = payload.get('last_action_feedback', {})
    for key in ('next_options', 'navigation_options', 'evidence_options'):
        feedback.pop(key, None)
    feedback['source_catalog_scope'] = 'minimal_current_source_and_long_draft; full history remains at host'
    return payload, schema


def enabled(payload):
    return payload.get('m6', {}).get('source_survey', {}).get('policy') == 'model_controlled_v1'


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


def project(payload):
    """Input is already a detached model view, never the dispatch payload."""
    m6 = payload['m6']
    if m6.get('survey_projection') == VERSION:
        return payload
    m6['survey_projection'] = VERSION
    settled = union(m6.get('settled_source_spans', []))
    windows = [row['span_bytes'] for row in payload.get('excerpts', [])
               if row.get('case_id') == payload.get('query_id')]
    # Query identifiers can be absent from compact fixtures; paragraph windows
    # are still the authoritative query case-side table and include visible supports.
    windows.extend(row['span_bytes'] for row in m6.get('a_paragraphs', {}).values())
    m6['settled_source_spans'] = union([max(a, left), min(b, right)]
        for a, b in windows for left, right in settled if a < right and left < b)
    m6['settled_source_summary'] = {'interval_count': len(settled),
                                  'bytes': sum(b-a for a, b in settled),
                                  'scope': 'visible_query_windows_only'}
    browser = m6.get('survey_browser', {})
    needs = browser.get('needs', {})
    for row in [*needs.get('items', {}).values(), *([needs['selected_group_root']]
                if needs.get('selected_group_root') else [])]:
        preview = row.get('preview', '')
        row['preview'] = preview[:96]
        row['preview_truncated'] = row.get('preview_truncated', False) or len(preview) > 96
        row['member_count'] = len(row.pop('members', []))
        row.pop('stable_source_id', None)
        row.pop('decision_revision', None)
    request = m6.get('source_context_request')
    if request:
        relevant = any(a < span[1] and span[0] < b for a, b in windows
            for key in ('evidence_span','target_span','offered_span') if (span := request.get(key)))
        if relevant:
            m6['source_context_request'] = {key: deepcopy(request[key]) for key in (
                'status', 'paragraph_handle', 'evidence_span', 'target_span', 'offered_span',
                'reason', 'reason_code', 'blocker') if key in request}
        else:
            m6.pop('source_context_request', None)
    feedback = payload.get('last_action_feedback', {})
    # The tool menu already lists these routes. Keep repair/progress/blockers and
    # actual action feedback, rather than dropping potentially relevant errors.
    feedback.pop('next_options', None)
    return payload


def prefix_ends(raw, start, end, logical_scope=None):
    """Largest first, then complete sentence/clause boundaries, never words.

    A genuine complete logical remainder is eligible even when short. A capped
    window can be partial, but must contain a multiword context, rather than a
    leftover character from a prior budget fit. Boundaries are syntactic hints,
    not host judgments that a legal proposition is semantically complete.
    """
    text = raw[start:end].decode('utf-8')
    complete = logical_scope is None or end == logical_scope[1]
    candidates = {end} if complete or len(re.findall(r'\w+', text)) >= 4 else set()
    abbreviations = {'v', 'vs', 'no', 'nos', 'inc', 'ltd', 'co', 'corp', 'mr', 'ms',
                     'mrs', 'dr', 'hon', 'jr', 'sr', 'prof', 'j', 'jj', 'para', 'paras',
                     'p', 'pp', 'vol', 'art', 's', 'ss'}
    for match in re.finditer(r'[.!?;](?:[\"\u201d\u2019\')\]]*)(?=\s|$)', text):
        prefix = text[:match.end()]
        if text[match.start()] == '.':
            token = re.search(r'([\w.]+)\.$', text[:match.start()+1])
            if token and (token[1].lower() in abbreviations or
                          re.fullmatch(r'(?:[A-Za-z]\.)+[A-Za-z]', token[1])):
                continue
        if len(re.findall(r'\w+', prefix)) < 4:
            continue
        candidates.add(start + len(prefix.encode('utf-8')))
    return sorted(candidates, reverse=True)
