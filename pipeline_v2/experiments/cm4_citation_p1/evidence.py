"""Mechanical literal expansion; no citation identity judgment or gold lookup."""
from copy import deepcopy
import re

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.cm4_citation_probe.core import digest

POLICY_ID = 'uniform-role-context-1200-literal-pointer-v1'
WINDOW = 1200
MAX_POINTERS = 20
MAX_OCCURRENCES = 20
POINTER = re.compile(r'\bat\s+para(?:s|graphs?|graph)?\.?\s*\[?(\d{1,5})\]?(?!\w)', re.I)


def span(raw, left, right):
    left, right = max(0, left), min(len(raw), right)
    while 0 < left < len(raw) and raw[left] & 0xc0 == 0x80:
        left -= 1
    while left < right < len(raw) and raw[right] & 0xc0 == 0x80:
        right += 1
    return [left, right]


def merge(spans):
    result = []
    for left, right in sorted(spans):
        if result and left <= result[-1][1]:
            result[-1][1] = max(right, result[-1][1])
        else:
            result.append([left, right])
    return result


def subtract(target, old):
    at, end = target
    result = []
    for left, right in merge(old):
        if right <= at or left >= end:
            continue
        if left > at:
            result.append([at, left])
        at = max(at, right)
    if at < end:
        result.append([at, end])
    return result


def expand(payload, raw_sources):
    """Return payload + host-only plan. raw_sources maps case IDs to verified bytes."""
    value = deepcopy(payload)
    old = value['excerpts']
    roles = value['m6']['identity_check']['roles']
    by_ref = {r['ref']: r for r in old}
    a_cases = {by_ref[r]['case_id'] for r in roles['a_refs']}
    b_cases = {by_ref[r]['case_id'] for k in ('b_identity_refs', 'b_rule_refs') for r in roles[k]}
    if len(a_cases) != 1 or len(b_cases) != 1 or a_cases == b_cases:
        raise HarnessError('P1 requires an unambiguous original query case / candidate case source pair')
    a_case, b_case = next(iter(a_cases)), next(iter(b_cases))
    requests = []
    for role, refs in roles.items():
        for ref in refs:
            row = by_ref[ref]
            requests.append({'case_id': row['case_id'], 'role': role,
                'span_bytes': span(raw_sources[row['case_id']], row['span_bytes'][0]-WINDOW,
                                   row['span_bytes'][1]+WINDOW),
                'purpose': 'adjacent_literal_context', 'original_refs': [ref]})
    # Only a literal citation pointer from the query case is used; its own [N]
    # never triggers candidate case reads.
    pointers, unfulfilled = [], []
    a_raw, b_raw = raw_sources[a_case], raw_sources[b_case]
    for target in merge([by_ref[r]['span_bytes'] for r in roles['a_refs']]):
        text = a_raw[slice(*target)].decode('utf-8')
        for match in POINTER.finditer(text):
            if re.match(r'\s*(?:[-–,]|and\b|to\b)\s*\[?\d', text[match.end():], re.I):
                unfulfilled.append({'reason': 'unsupported_pointer_range_or_list',
                    'literal': text[match.start():match.end()+30]})
                continue
            start = target[0] + len(text[:match.start()].encode('utf-8'))
            pointers.append({'number': int(match.group(1)), 'a_span_bytes':
                             [start, start+len(match.group().encode('utf-8'))]})
    pointers = list({fingerprint(p): p for p in pointers}.values())
    b_text = b_raw.decode('utf-8')
    for i, pointer in enumerate(pointers):
        if i >= MAX_POINTERS:
            unfulfilled.append({**pointer, 'reason': 'pointer_cap'})
            continue
        markers = list(re.finditer(r'(?m)^[ \t]*(?:["“‘\'][ \t]*)?\['+str(pointer['number'])+r'\]', b_text))
        if not markers:
            unfulfilled.append({**pointer, 'reason': 'no_literal_B_marker'})
        for n, marker in enumerate(markers):
            if n >= MAX_OCCURRENCES:
                unfulfilled.append({**pointer, 'reason': 'marker_occurrence_cap',
                                    'omitted_occurrences': len(markers)-MAX_OCCURRENCES})
                break
            left = len(b_text[:marker.start()].encode('utf-8'))
            right = len(b_text[:marker.end()].encode('utf-8'))
            requests.append({'case_id': b_case, 'role': 'b_rule_refs',
                'span_bytes': span(b_raw, left-WINDOW, right+WINDOW),
                'purpose': 'literal_A_pointer_B_marker_unverified',
                'original_refs': list(roles['a_refs']), 'pointer': pointer})
    added, lineage = [], []
    for case in sorted(raw_sources):
        raw = raw_sources[case]
        targets = [r for r in requests if r['case_id'] == case]
        old_spans = [r['span_bytes'] for r in old if r['case_id'] == case]
        for target in merge([r['span_bytes'] for r in targets]):
            for piece in subtract(target, old_spans):
                selected = [r for r in targets if max(piece[0],r['span_bytes'][0]) < min(piece[1],r['span_bytes'][1])]
                # Split at role boundaries, so a ref is never qualified from unrelated bytes.
                edges = sorted({piece[0], piece[1], *(max(piece[0],r['span_bytes'][0]) for r in selected),
                                *(min(piece[1],r['span_bytes'][1]) for r in selected)})
                for left, right in zip(edges, edges[1:]):
                    active = [r for r in selected if r['span_bytes'][0] <= left < right <= r['span_bytes'][1]]
                    if not active:
                        continue
                    text = raw[left:right].decode('utf-8')
                    ref = 'p1-' + fingerprint([case,digest(raw),[left,right]])[:20]
                    row = {'case_id': case, 'ref': ref, 'span_bytes': [left,right], 'text': text,
                           'structure': [], 'provenance': {'source_label': 'Supplemental literal context; attribution and source identity unverified'}}
                    added.append(row)
                    for role in {r['role'] for r in active}:
                        roles[role].append(ref)
                    lineage.append({'ref': ref, 'case_id': case, 'source_hash': digest(raw),
                        'span_bytes': [left,right], 'text_sha256': digest(raw[left:right]),
                        'roles': sorted({r['role'] for r in active}),
                        'original_refs': sorted({x for r in active for x in r['original_refs']}),
                        'purposes': sorted({r['purpose'] for r in active})})
    value['excerpts'] = [*old, *added]
    value['current_payload_source_refs'] = [*value['current_payload_source_refs'], *(r['ref'] for r in added)]
    return value, {'policy_id': POLICY_ID, 'window_bytes': WINDOW, 'max_pointers': MAX_POINTERS,
        'max_marker_occurrences': MAX_OCCURRENCES, 'source_hashes': {k:digest(v) for k,v in raw_sources.items()},
        'requested_spans': requests, 'supplemental_planned_delivery': lineage,
        'literal_pointers': pointers, 'unfulfilled': unfulfilled,
        'coverage_status': 'offline_plan_not_historical_or_model_receipt',
        'limits': 'Bounded literal windows; no complete-quotation or citation-identity assertion.'}
