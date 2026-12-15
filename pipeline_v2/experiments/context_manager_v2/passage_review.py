from . import shared_query_source_context
"""Bounded passage review for the dual-query CM4 experiment."""
from copy import deepcopy
from hashlib import sha256
import re

from pipeline_v2.agent_harness import SourceExcerpt, ToolResult
from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint, encode
from pipeline_v2.agent_harness.evidence import SourceDrift, normalize_result, source_record
from pipeline_v2.agent_harness.assessment import validate_assessment_state
from . import evidence_packet, citation_contract, citation_navigation
from .prompt_profiles import PromptBudgetExceeded, citation_instructions

VERSION = 'cm4-passage-review-v5'
IDENTITY_RELATIONS = {
    'same_decision': ('select', 'confirmed_identity'),
    'different_decision': ('not_select', 'different_decision'),
    'insufficient_evidence': ('not_select', 'insufficient_identity'),
}
ACTIONS = {'open_candidate_passages', 'conclude_candidate', 'request_identity_check', 'revisit_case_passage', 'read_candidate_identity',
           'read_passage_attribution', 'read_query_citation_context', 'return_to_candidates', 'release_requested_evidence'}


def enabled(query):
    return query is not None and query.get('passage_review', False)


def hit_id(hit):
    return hit.get('hit_ref') or 'hit-' + fingerprint([
        hit['case_id'], hit['source_hash'], hit['span_bytes']])[:20]


def conclusions(context, query):
    return context.get('candidate_conclusions', {}).get(query['query_id'], {})


def case_done(context, query, case):
    return case in conclusions(context, query)


def _case_assessment(query, case, decision):
    return {'source_need_id': query['need_id'], 'candidate_id': case,
            'case_relation': 'supported' if decision['decision'] == 'select' else 'similarity_only',
            'passage_location': 'pinpoint', 'reason': decision['reason'],
            'a_context_refs': decision['a_refs'], 'b_passage_refs': decision['b_refs'],
            'identity_support_refs': decision.get('identity_refs', []),
            'speaker_evidence_refs': [], 'quote_chain_refs': [], 'container_refs': []}


def _raw(engine, case, digest):
    raw = engine.store.raw_reader(case)
    if sha256(raw).hexdigest() != digest:
        raise SourceDrift(case)
    return raw


def _span(raw, start, end):
    start, end = max(0, start), min(len(raw), end)
    while start > 0 and start < len(raw) and raw[start] & 0xc0 == 0x80:
        start -= 1
    while end > start and end < len(raw) and raw[end] & 0xc0 == 0x80:
        end -= 1
    return [start, end]


def _record(engine, case, digest, span, label):
    raw = _raw(engine, case, digest)
    left, right = _span(raw, *span)
    if left >= right:
        raise HarnessError('Reading target is empty')
    text = raw[left:right]
    value = SourceExcerpt(case, digest, (left, right), text.decode('utf-8'),
                          sha256(text).hexdigest(), provenance={
                              'extraction_method': VERSION, 'source_label': label,
                              'semantic_status': 'unverified'})
    record = source_record(value, overlay=True)
    return record


def _merge(spans):
    result = []
    for left, right in sorted(spans):
        if result and left < result[-1][1]:
            result[-1][1] = max(result[-1][1], right)
        else:
            result.append([left, right])
    return result


def _contains(span, ranges):
    at = span[0]
    for left, right in sorted(tuple(span) for span in ranges):
        if left > at:
            break
        at = max(at, right)
    return at >= span[1]


def _gaps(span, ranges):
    cursor, end = span
    result = []
    for left, right in sorted(tuple(value) for value in ranges):
        if right <= cursor or left >= end:
            continue
        if left > cursor:
            result.append([cursor,min(left,end)])
        cursor = max(cursor,right)
    if cursor < end:
        result.append([cursor,end])
    return result


def _unique_rows(engine, rows):
    result = []
    groups = {}
    for row in rows:
        groups.setdefault((row['case_id'],row['source_hash']),[]).append(row)
    for (case,digest), records in groups.items():
        for span in _merge([row['span_bytes'] for row in records]):
            labels = list(dict.fromkeys(row['provenance']['source_label'] for row in records
                         if max(span[0],row['span_bytes'][0]) < min(span[1],row['span_bytes'][1])))
            result.append(_record(engine,case,digest,span,'; '.join(labels)))
    return result


def delivered(engine, case, digest):
    ranges = []
    events = engine._events()
    runtime = getattr(events, 'runtime', None)
    if runtime is not None:
        coverage = getattr(runtime, 'received_coverage', runtime.delivered)
        return deepcopy(coverage.get((case, digest), []))
    requests = {row['request_id']: row for row in events if row['kind'] == 'request_admitted'}
    for event in events:
        if event['kind'] not in ('request_result', 'request_reconciled') or not event.get('received_response'):
            continue
        admission = requests[event['request_id']]
        ranges.extend(row['span_bytes'] for row in admission['excerpts']
                      if row['ref'] in admission['current_payload_source_refs']
                      and row['case_id'] == case and row['source_hash'] == digest)
    return ranges


def _paired_context(engine):
    return getattr(engine, 'evidence_continuity_policy', 'legacy_v1') in ('paired_source_v1', 'paragraph_context_v1')


def _continuity_binding(engine, query, case):
    return {'query_id': query['query_id'], 'need_id': query['need_id'],
            'query_case_id': engine.harness.identity.query_id,
            'query_source_hash': engine.harness.identity.query_source_hash,
            'candidate_id': case,
            'candidate_source_hash': next(h['source_hash'] for h in query['hits'] if h['case_id'] == case)}


def _continuity_value(engine, query, local, case):
    value = local.get('comparison_context')
    binding = _continuity_binding(engine, query, case)
    if value is None:
        return {'version': 'cm4-comparison-context-v1', 'binding': binding, 'windows': {}}
    if (not isinstance(value, dict) or set(value) != {'version', 'binding', 'windows'}
            or value['version'] != 'cm4-comparison-context-v1' or value['binding'] != binding
            or not isinstance(value['windows'], dict)
            or set(value['windows']) - {'query_case', 'candidate_case'}):
        raise HarnessError('Retained comparison context belongs to a different query case or candidate case')
    return deepcopy(value)


def _capture_comparison_context(engine, query, local, case, manifest):
    """Retain the last received active window per side, never a preview target.

    The source text is reconstructed and verified on each view. Only spans from
    the successful request currently being executed may enter this small state.
    """
    target = local.get('extra_target')
    if not target:
        return
    value = _continuity_value(engine, query, local, case)
    binding = value['binding']
    side = 'query_case' if target.get('case_id') == binding['query_case_id'] else 'candidate_case'
    source_case = binding['query_case_id'] if side == 'query_case' else case
    source_hash = binding['query_source_hash'] if side == 'query_case' else binding['candidate_source_hash']
    if (target.get('query_id') != query['query_id'] or target.get('case_id') != source_case
            or target.get('source_hash') != source_hash):
        raise HarnessError('Comparison read target belongs to another source or search query')
    left, right = target['span_bytes']
    cursor = local.get('extra_cursor', left)
    # A compile window is at most 5000 bytes. Retain the exact received part
    # containing its cursor, rather than the entire potentially unread target.
    spans = []
    for row in manifest.get('excerpts', []):
        if row['case_id'] != source_case or row['source_hash'] != source_hash:
            continue
        start, end = max(cursor, left, row['span_bytes'][0]), min(right, row['span_bytes'][1], cursor + 5000)
        if start < end and start == cursor:
            engine.store.verify(row)
            if not _contains([start, end], delivered(engine, source_case, source_hash)):
                raise HarnessError('Comparison context must be receipt-confirmed source evidence')
            spans.append([start, end])
    if not spans:
        return
    span = _span(_raw(engine, source_case, source_hash), *max(spans, key=lambda item: item[1]))
    if span[1] - span[0] > 5000:
        raise HarnessError('Received comparison window exceeds the bounded review read window')
    value['windows'][side] = {'case_id': source_case, 'source_hash': source_hash,
                              'span_bytes': span, 'target': deepcopy(target)}
    local['comparison_context'] = value


def _comparison_rows(engine, query, local, case, *, include_active=False):
    value = _continuity_value(engine, query, local, case)
    binding = value['binding']
    result = []
    active = local.get('extra_target')
    for side, window in value['windows'].items():
        expected_case = binding['query_case_id'] if side == 'query_case' else case
        expected_hash = binding['query_source_hash'] if side == 'query_case' else binding['candidate_source_hash']
        span = window.get('span_bytes', [])
        target = window.get('target', {})
        target_span = target.get('span_bytes', [])
        if (set(window) != {'case_id', 'source_hash', 'span_bytes', 'target'}
                or window['case_id'] != expected_case or window['source_hash'] != expected_hash
                or target.get('case_id') != expected_case or target.get('source_hash') != expected_hash
                or target.get('query_id') != query['query_id']
                or len(span) != 2 or any(type(at) is not int for at in span)
                or not 0 <= span[0] < span[1]
                or len(target_span) != 2 or any(type(at) is not int for at in target_span)
                or span[1] - span[0] > 5000 or not _contains(span, [target_span])
                or not _contains(span, delivered(engine, expected_case, expected_hash))):
            raise HarnessError('Retained comparison window lost its received source binding')
        if not include_active and active and active.get('case_id') == expected_case:
            # The newly requested window supersedes the previous window on
            # this side. Keep the opposite side while it is being compared.
            continue
        result.append(_record(engine, expected_case, expected_hash, span,
            'Retained received ' + side.replace('_', ' ') + ' context for comparison; meaning unverified'))
    return result


def _read_visibility(span, current, received):
    visible = _contains(span, current)
    seen = _contains(span, received)
    return {'read_mode': 'revisit' if seen else 'new_content',
            'currently_visible': visible, 'previously_delivered': seen}


def _intro(engine, case, digest, *, identity_first=False):
    raw = _raw(engine, case, digest)
    text = raw.decode('utf-8')
    boundary = re.search(r'(?m)^\s*\[(?!\d{4}\])\d+\]', text)
    header_end = boundary.start() if boundary else min(len(text), 4000)
    sections = []
    if identity_first:
        sections.append(_record(engine, case, digest, _opening_context(raw),
                                'Literal candidate opening for checking candidate case identity; match unverified'))
    if text[:header_end].strip():
        end = len(text[:header_end].encode('utf-8'))
        sections.append(_record(engine, case, digest, [0, min(end, 1024)],
                                'Literal candidate opening; observed identity fields require semantic checking'))
    summary = re.search(r'(?im)^\s*Summary\s*:\s*', text[:header_end])
    if summary:
        value = text[summary.end():header_end]
        stop = re.search(
            r'(?im)^[ \t]*(?:Counsel|Solicitors of Record|Cases Cited)[ \t]*:'
            r'|^[ \t]*[^\r\n.!?]{1,100} [ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“-] Topic \d+(?:\.\d+)?[ \t]*\r?$'
            r'|[ \t]+[ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“-] Topic \d+(?:\.\d+)?[ \t]*\r?$', value)
        value = (value[:stop.start()] if stop else value).rstrip()
        if (value.strip().replace('<FRAGMENT_SUPPRESSED>', '').strip()
                and not re.search(r'(?i)contains? no summary|no summary (?:is )?(?:available|provided)', value)):
            left = len(text[:summary.end()].encode('utf-8'))
            right = left + len(value.encode('utf-8'))
            sections.append(_record(engine, case, digest, [left, min(right, left + 1400)],
                                    'Literal Summary before Topic; section origin verified, meaning unverified'))
            return sections
    start = header_end
    background = re.search(r'(?im)^\s*(?:Background|Facts|Contexte|Les faits)\s*:?\s*$', text[start:start + 6000])
    if background:
        start += background.end()
        label = 'Literal Background excerpt, automatically selected; meaning unverified'
    else:
        label = 'Literal opening paragraph excerpt, automatically selected; meaning unverified'
    left = len(text[:start].encode('utf-8'))
    if left < len(raw):
        sections.append(_record(engine, case, digest, [left, min(len(raw), left + 900)], label))
    return sections


def identity_regions(raw):
    """Find literal identity lines in the preamble, before quoted/body material."""
    limit = _span(raw, 0, min(len(raw), 8192))[1]
    text = raw[:limit].decode('utf-8')
    boundary = re.search(
        r'(?im)^[ \t]*(?:\[(?!\d{4}\])\d+\]|'
        r'(?:summary|sommaire|rÃƒÆ’Ã‚Â©sumÃƒÆ’Ã‚Â©|counsel|avocats?|solicitors of record|'
        r'cases cited|authorities cited|jurisprudence citÃƒÆ’Ã‚Â©e|statutes cited)'
        r'(?:[ \t]*:|[ \t]*\r?$))', text)
    header = text[:boundary.start()] if boundary else text
    court = re.compile(
        r'(?:Federal Court(?: of Appeal)?|Supreme Court of Canada|'
        r'Cour fÃƒÆ’Ã‚Â©dÃƒÆ’Ã‚Â©rale|Cour d[ÃƒÂ¢Ã¢â€šÂ¬Ã¢â€žÂ¢\x27]appel fÃƒÆ’Ã‚Â©dÃƒÆ’Ã‚Â©rale|Cour suprÃƒÆ’Ã‚Âªme du Canada)', re.I)
    citation = re.compile(
        r'(?:(?:\[)?(?:19|20)\d{2}(?:\])?\s+(?:FC|FCA|CF|CAF|SCC|CSC)\s+\d+|'
        r'\[(?:19|20)\d{2}\]\s*F\.?\s*C\.?\s*J\.?\s*No\.?\s*\d+|'
        r'\d+\s+(?:N\.?\s*R\.?|F\.?\s*T\.?\s*R\.?)\s+\d+)[.]?', re.I)
    labelled = re.compile(
        r'(?:Indexed As|IntitulÃƒÆ’Ã‚Â©|Docket(?: No\.?)?|Dossier|Court File(?: No\.?)?|'
        r'Citation|RÃƒÆ’Ã‚Â©fÃƒÆ’Ã‚Â©rence|Date(?: of (?:Judgment|Decision))?|Date du jugement)\s*:\s*\S.+', re.I)
    date = re.compile(
        r'(?:(?:January|February|March|April|May|June|July|August|September|October|November|December)'
        r'\s+\d{1,2},\s+(?:19|20)\d{2}|'
        r'\d{1,2}\s+(?:janvier|fÃƒÆ’Ã‚Â©vrier|mars|avril|mai|juin|juillet|aoÃƒÆ’Ã‚Â»t|septembre|octobre|novembre|dÃƒÆ’Ã‚Â©cembre)'
        r'\s+(?:19|20)\d{2})[.]?', re.I)
    result = []
    char_offset = 0
    for line in header.splitlines(keepends=True):
        value = line.strip()
        if '<FRAGMENT_SUPPRESSED>' not in value and any(
                pattern.fullmatch(value) for pattern in (court, citation, labelled, date)):
            start = char_offset + len(line) - len(line.lstrip())
            end = start + len(value)
            result.append([len(text[:start].encode('utf-8')), len(text[:end].encode('utf-8'))])
        char_offset += len(line)
    return result


def targets(engine, query, case):
    hits = [hit for hit in query['hits'] if hit['case_id'] == case]
    digest = hits[0]['source_hash']
    raw = _raw(engine, case, digest)
    for hit in hits:
        left, right = hit['span_bytes']
        if hit['source_hash'] != digest or not 0 <= left < right <= len(raw):
            raise HarnessError('Retrieved passage is outside its canonical candidate source')
        raw[left:right].decode('utf-8')
    spans = _merge([_span(raw, hit['span_bytes'][0] - 180, hit['span_bytes'][1] + 180) for hit in hits])
    return [_record(engine, case, digest, span, 'Retrieved passage and adjacent source context') for span in spans]


def _opening_context(raw):
    return _span(raw, 0, min(len(raw), 900))


def _self_identity_spans(raw):
    # The opening is context to inspect even when no metadata line was recognized.
    return [_opening_context(raw), *identity_regions(raw)]


def _identity_role_refs(rows, query, qcase, case, identities):
    anchor = query['source_need'].get('a_anchor') or query['source_need']['a_sources'][0]
    a_windows = [anchor['span_bytes'], *(s['span_bytes'] for s in query['source_need'].get('a_supports', []))]
    hits = [hit['span_bytes'] for hit in query['hits'] if hit['case_id'] == case]

    def overlaps(span, windows):
        return any(max(span[0], left) < min(span[1], right) for left, right in windows)

    return {
        'a_refs': [r['ref'] for r in rows if r['case_id'] == qcase
                   and (overlaps(r['span_bytes'], a_windows)
                        or ('read_query_citation_context' in r['provenance'].get('source_label', '')
                            and overlaps(r['span_bytes'], [[anchor['span_bytes'][0] - 1200,
                                                            anchor['span_bytes'][1] + 1200]])))],
        'b_identity_refs': [r['ref'] for r in rows if r['case_id'] == case
                            and any(_contains(r['span_bytes'], [span]) for span in identities)],
        'b_rule_refs': [r['ref'] for r in rows if r['case_id'] == case and overlaps(r['span_bytes'], hits)],
    }


def _review_role_refs(rows, query, qcase, case, identities, value, citation=False):
    """Qualification on originals, including purpose-bound supplementary reads."""
    rows = list(rows)
    allowed = _identity_role_refs(rows, query, qcase, case, identities)
    if citation:
        # Roles are model assertions, not semantic header/quotation classification.
        allowed['a_refs'] = [r['ref'] for r in rows if r['case_id'] == qcase]
        allowed['b_identity_refs'] = [r['ref'] for r in rows if r['case_id'] == case]
        allowed['b_rule_refs'] = list(allowed['b_identity_refs'])
    for role in evidence_packet.ROLES:
        allowed[role] = list(dict.fromkeys([*allowed[role], *value['roles'][role]]))
    for request in value['read_requests']:
        role = request['role']
        left, right = request['requested_span']
        for row in rows:
            a, b = row['span_bytes']
            if (row['case_id'] == request['case_id'] and row['source_hash'] == request['source_hash']
                    and (left <= a < b <= right if role == 'b_identity_refs'
                         else max(left, a) < min(right, b))):
                if row['ref'] not in allowed[role]:
                    allowed[role].append(row['ref'])
    return allowed


def _target(engine, query, case, kind, span):
    digest = (engine.harness.identity.query_source_hash if case == engine.harness.identity.query_id
              else next(hit['source_hash'] for hit in query['hits'] if hit['case_id'] == case))
    return {'case_id': case, 'source_hash': digest, 'span_bytes': span, 'kind': kind,
            'query_id': query['query_id']}


def _automatic_metadata(packet):
    """Keep navigation provenance compact; raw source rows carry hashes and refs."""
    value = packet['metadata']
    return {key: deepcopy(value[key]) for key in ('version', 'original_A_anchor', 'original_A_supports',
            'original_B_hits', 'pointers', 'omitted_targets', 'supplement_bytes')} | {
        'context_targets': [
            {key: deepcopy(target[key]) for key in ('side', 'kind', 'requested_span_bytes') if key in target}
            for target in value['targets'] if 'requested_span_bytes' in target],
        'meaning': 'Literal context, not a new citation target or identity verdict. Original query case scope is preserved. '
                   'Only refs offered for each role can be selected.'}


def _identity_view(engine, state, context, query, packet):
    if packet['query_id'] != query['query_id'] or packet['case_id'] != context['passage_session']['candidate_id']:
        raise HarnessError('Identity packet belongs to a different query or candidate')
    rows = evidence_packet.rows_for_packet(engine, state, query, context['passage_session'], packet)
    rows = shared_query_source_context.include(engine, query, rows)
    if _paired_context(engine):
        rows.extend(_comparison_rows(engine, query, context['passage_session'], packet['case_id'], include_active=True))
        rows.extend(_intro(engine, packet['case_id'],
            next(h['source_hash'] for h in query['hits'] if h['case_id'] == packet['case_id']),
            identity_first=True))
        # Selected packet refs remain intact: supplemental context is display
        # evidence, not an automatic expansion of the selected citation target.
        by_ref = {row['ref']: row for row in rows}
        rows = list(by_ref.values())
    automatic = getattr(engine, 'automatic_citation_evidence', None)
    automatic_packet = automatic(query, packet['case_id']) if callable(automatic) else None
    if automatic_packet is not None:
        by_ref = {row['ref']: row for row in rows}
        for row in automatic_packet['rows']:
            by_ref.setdefault(row['ref'], row)
        rows = list(by_ref.values())
    for row in rows:
        engine.store.verify(row)
    shared = shared_query_source_context.for_query(engine, query)
    if shared is not None:
        if packet.get('query_source_context_id') != shared['context_id']:
            raise HarnessError('Frozen packet writer context changed')
        packet = deepcopy(packet)
        packet['a_refs'] = list(dict.fromkeys([*packet['a_refs'], *[r['ref'] for r in shared['rows']]]))
    def refs(values):
        return {'type': 'array', 'items': {'type': 'string', 'enum': values}, 'maxItems': len(values)}
    fields = {'decision': {'type': 'string', 'enum': ['select', 'not_select']},
              'reason': {'type': 'string', 'minLength': 4, 'maxLength': 240},
              'disposition': {'type': 'string', 'enum': ['confirmed_identity', 'different_decision', 'insufficient_identity']},
              'bridge': {'type': 'string', 'maxLength': 240},
              'a_refs': refs(packet['a_refs']), 'b_refs': refs(packet['b_rule_refs']),
              'identity_refs': refs(packet['b_identity_refs'])}
    if citation_contract.enabled(engine):
        native_args = citation_contract.native_parameters(packet['a_refs'],packet['b_identity_refs'],
            packet['b_rule_refs'],target_status=packet['source_hypothesis']['target_status'],
            max_a_refs=evidence_packet.MAX_ROLE_REFS if shared is not None else None)
        fields = native_args['properties']
    elif getattr(engine, 'survey_first', False):
        fields.pop('decision')
        fields.pop('disposition')
        fields['identity_relation'] = {'type': 'string', 'enum': list(IDENTITY_RELATIONS)}
        fields['a_refs']['minItems'] = 1
        fields['identity_refs']['minItems'] = 1
    tools = [{'name': 'conclude_candidate', 'description':
              'Decide only whether the authority cited by the query case is this candidate case. Identify an independent identity bridge. '
              'A shared legal rule or candidate case quoting another case is insufficient. Return not_select if this packet is insufficient.',
              'parameters': {'type': 'object', 'properties': fields, 'required': list(fields), 'additionalProperties': False}}]
    if getattr(engine, 'survey_first', False):
        tools[0]['description'] = (
            'Compare the query case authority with candidate case itself. Return same_decision only with a specific identity bridge, '
            'after checking visible court, date, docket and outcome contradictions. Return different_decision '
            'for evidence of another decision, or insufficient_evidence when the bridge is missing. '
            'Use refs on both sides and explain the match, contradiction or missing fact briefly. '
            'A shared rule or candidate case quoting another case does not establish identity. The host maps your label to a conclusion.')
    if citation_contract.enabled(engine):
        tools[0]['description'] = citation_instructions(getattr(engine,'citation_prompt_version','citation_v1'))
        tools[0]['parameters'] = deepcopy(native_args)
    feedback = {'guidance': tools[0]['description'], 'next_options': ['conclude_candidate']}
    if (citation_contract.enabled(engine)
            and getattr(getattr(engine,'input_policy',None),'compact_v2',False)):
        # The frozen identity_only instructions already contain the complete
        # citation contract. Repeat only the action purpose in the tool menu.
        tools[0]['description'] = 'Conclude this scoped query case-to-candidate case citation using the supplied evidence and role refs.'
        feedback = {'next_options':['conclude_candidate']}
    payload = engine._payload_base(state, rows, [], feedback)
    payload['available_tools'] = tools
    payload['m6'] = {'cm_context': {'need_id': query['need_id'], 'candidate_id': packet['case_id'], 'mode': 'identity_check'},
                     'query_review': {'query_id': query['query_id']},
                     'identity_check': {'packet_id': packet['packet_id'], 'roles': {
                         key: packet[key] for key in ('a_refs', 'b_identity_refs', 'b_rule_refs')}}}
    shared_query_source_context.metadata(engine, query, payload)
    if automatic_packet is not None:
        payload['m6']['automatic_evidence'] = _automatic_metadata(automatic_packet)
    if citation_contract.enabled(engine):
        payload['m6']['identity_check']['source_hypothesis'] = deepcopy(packet['source_hypothesis'])
        payload['m6']['identity_check']['contract_version'] = citation_contract.VERSION
        payload['m6']['identity_check']['schema_policy'] = citation_contract.NATIVE_SCHEMA_POLICY
        payload['m6']['identity_check']['citation_prompt_version'] = getattr(engine,'citation_prompt_version','citation_v1')
    if packet.get('missing_reason'):
        payload['m6']['identity_check']['missing_reason'] = packet['missing_reason']
    branch = engine._branch('conclude_candidate',fields)
    if citation_contract.enabled(engine):
        branch['properties']['args'] = deepcopy(native_args)
    return payload, {'type': 'object', 'anyOf': [branch]}, {}, rows


def compile_view(engine, state, context, query, byte_limit, *, project_actions=True):
    """Build only source text and valid choices; retrieval scores stay outside."""
    from . import query_review
    local = context.get('passage_session', {})
    if local.get('identity_packet') and not case_done(context, query, local.get('candidate_id')):
        return _identity_view(engine, state, context, query, local['identity_packet'])
    active_case = local.get('candidate_id')
    rows, handles, tools, branches = [], {}, [], []
    def add(name, fields, description, optional=None):
        optional = optional or {}
        tools.append({'name': name, 'description': description,
                      'parameters': {'type': 'object', 'properties': {**fields, **optional},
                                     'required': list(fields), 'additionalProperties': False}})
        branch = engine._branch(name, {**fields, **optional})
        branch['properties']['args']['required'] = list(fields)
        branches.append(branch)
    def choice(values):
        return {'type': 'string', 'enum': list(values)}
    def references(values):
        values = list(dict.fromkeys(values))
        # maxItems=0 already permits only []; an empty enum adds an avoidable
        # structured-decoder compatibility risk for unavailable identity refs.
        return {'type': 'array', 'items': choice(values) if values else {'type': 'string'},
                'maxItems': len(values)}
    cases = sorted(query['candidate_ids'])
    seen = set(query['survey_exposed'])
    offset = local.get('survey_offset', 0)
    cards = []
    next_unseen_page = None
    unseen_after_page = set(cases) - seen
    if not active_case:
        for case in cases[offset:offset + engine.page_size]:
            hits = [hit for hit in query['hits'] if hit['case_id'] == case]
            first = min(hits, key=lambda hit: hit['span_bytes'][0])
            received = delivered(engine, case, first['source_hash'])
            values = conclusions(context, query)
            cards.append({'case_id': case, 'passage_count': len(hits),
                          'preview': engine._survey_preview(first),
                          'review_complete': case_done(context, query, case),
                          'passages_received': sum(_contains(hit['span_bytes'], received) for hit in hits),
                          'conclusion_status': 'final' if case in values else 'pending',
                          'decision': values.get(case, {}).get('decision', 'not_select'),
                          'selected': values.get(case, {}).get('decision') == 'select'})
            if citation_navigation.enabled(engine):
                accepted = values.get(case)
                if (accepted and accepted.get('status') == 'final'
                        and accepted.get('contract_version') == citation_contract.VERSION):
                    cards[-1]['accepted_conclusion'] = {
                        'citation_relation': accepted['citation_relation'],
                        'reason': accepted['reason'],
                        **{key: accepted[key] for key in ('identity_packet_id','hypothesis_id','revision')
                           if key in accepted}}
                else:
                    cards[-1]['accepted_conclusion'] = None
        unseen_after_page.difference_update(card['case_id'] for card in cards)
        unseen = next((i for i, case in enumerate(cases) if case in unseen_after_page), None)
        pages = {}
        page_offsets = []
        if offset > 0:
            page_offsets.append(max(0,offset-engine.page_size))
        if offset+engine.page_size < len(cases):
            page_offsets.append(offset+engine.page_size)
        if unseen is not None:
            page_offsets.append((unseen//engine.page_size)*engine.page_size)
        for index in sorted(set(page_offsets)):
            if index != offset:
                ref = 'page-' + fingerprint([query['query_id'], index])[:16]
                handles[ref] = {'kind': 'survey_page', 'offset': index}
                pages[ref] = index
                if unseen is not None and index == (unseen // engine.page_size) * engine.page_size:
                    next_unseen_page = ref
        if pages:
            add('show_context_page', {'page_ref': choice(pages)},
                'View another candidate page. Use next_unseen_page to reach candidate cards not yet shown.')
        options = {}
        for card in cards:
            if getattr(engine, 'survey_first', False) and card['review_complete']:
                continue
            ref = 'case-' + fingerprint([query['query_id'], card['case_id']])[:16]
            handles[ref] = {'kind': 'candidate', 'case_id': card['case_id']}
            options[ref] = card['case_id']
            card['candidate_ref'] = ref
        if options:
            add('open_candidate_passages', {'candidate_ref': choice(options)},
                'Open or resume a candidate and its grouped passages from this search. Choose how much to read; completed candidates may be revisited.')
        if not unseen_after_page and all(case_done(context, query, case) for case in query['candidate_ids']):
            add('conclude_search_query', {'reason': {'type': 'string', 'minLength': 4, 'maxLength': 240}},
                'Conclude after seeing the shortlist. Unread or unfinished cases stay pending.')
    hit_view = []
    if active_case:
        case = active_case
        qcase, qdigest = engine.harness.identity.query_id, engine.harness.identity.query_source_hash
        anchor = query['source_need'].get('a_anchor') or query['source_need'].get('a_sources', [{}])[0]
        if not anchor.get('span_bytes'):
            raise HarnessError('Passage review requires the canonical query anchor span')
        arow = _record(engine, qcase, qdigest, anchor['span_bytes'], 'Literal query proposition')
        rows.append(arow)
        for support in query['source_need'].get('a_supports', []):
            row = _record(engine, qcase, qdigest, support['span_bytes'],
                          'Literal query support: ' + support['role'])
            if (support['case_id'] != qcase or support['source_hash'] != qdigest
                    or support['text'] != row['text']):
                raise HarnessError('Query support differs from the approved source')
            rows.append(row)
        primary_row = len(rows)
        identity_enabled = getattr(engine, 'identity_check_enabled', False)
        all_regions = targets(engine, query, case)
        extra = local.get('extra_target')
        if extra:
            regions = [_record(engine, extra['case_id'], extra['source_hash'], extra['span_bytes'], extra['kind'])]
        else:
            regions = all_regions
        region_index = local.get('region_index', 0) if not extra else 0
        region_index = min(region_index, len(regions) - 1)
        record = regions[region_index]
        left, right = record['span_bytes']
        cursor = local.get('extra_cursor',left) if extra else local.get('cursor', left)
        cursor = min(max(cursor, left), right)
        end = min(right, cursor + byte_limit)
        rows.append(_record(engine, record['case_id'], record['source_hash'], [cursor, end],
                            record['provenance']['source_label']))
        if extra:
            primary = all_regions[min(local.get('region_index',0),len(all_regions)-1)]
            at = local.get('cursor',primary['span_bytes'][0])
            rows.append(_record(engine,case,primary['source_hash'],
                                [at,min(primary['span_bytes'][1],at+byte_limit)],
                                'Retrieved passage for comparison with additional evidence'))
        for ref in (() if identity_enabled else local.get('support_refs', [])):
            if ref in state.catalog:
                rows.append(deepcopy(state.catalog[ref]))
        if not extra or _paired_context(engine):
            digest = next(h['source_hash'] for h in query['hits'] if h['case_id']==case)
            rows.extend(_intro(engine, case, digest, identity_first=identity_enabled))
        if _paired_context(engine):
            rows.extend(_comparison_rows(engine, query, local, case))
        # A compact single window is the minimum payload. Larger budgets include all merged regions.
        if not extra and cursor == left and sum(r['span_bytes'][1]-r['span_bytes'][0] for r in all_regions) <= byte_limit:
            rows[primary_row:primary_row + 1] = all_regions
        rows = _unique_rows(engine,rows)
        rows = shared_query_source_context.include(engine, query, rows)
        automatic = getattr(engine, 'automatic_citation_evidence', None)
        automatic_packet = automatic(query, case) if callable(automatic) else None
        if automatic_packet is not None:
            # Keep original anchor/support refs separate from supplemental context.
            # This adds literal evidence, not a host decision about the cited source.
            by_ref = {row['ref']: row for row in rows}
            for row in automatic_packet['rows']:
                engine.store.verify(row)
                by_ref.setdefault(row['ref'], row)
            rows = list(by_ref.values())
        digest = next(h['source_hash'] for h in query['hits'] if h['case_id']==case)
        raw = _raw(engine, case, digest)
        identity_spans = _self_identity_spans(raw) if identity_enabled else []
        if identity_enabled:
            visible_b = [r['span_bytes'] for r in rows if r['case_id'] == case]
            existing_spans = {tuple(span) for span in visible_b}
            for span in identity_spans[:6]:
                key = tuple(span)
                if key not in existing_spans and _contains(span, visible_b):
                    rows.append(_record(engine, case, digest, span,
                                        'Literal candidate self-identity context; match unverified'))
                    existing_spans.add(key)
        rows = [deepcopy(state.catalog.get(row['ref'], row)) for row in rows]
        ranges = delivered(engine, case, digest)
        ranges += [r['span_bytes'] for r in rows if r['case_id'] == case]
        b_refs = [r['ref'] for r in rows if r['case_id'] == case]
        conclusion = conclusions(context, query).get(case)
        review_draft = evidence_packet.draft(engine, local, query, case) if identity_enabled else None
        if review_draft:
            evidence_packet.refresh(review_draft, lambda c, h: delivered(engine, c, h))
        role_refs = (_review_role_refs(rows, query, qcase, case, identity_spans, review_draft, citation_contract.enabled(engine))
                     if review_draft else _identity_role_refs(rows, query, qcase, case, identity_spans))
        for hit in sorted(query['hits'], key=lambda row: (row['case_id'], row['span_bytes'], hit_id(row))):
            if hit['case_id'] == case:
                hit_view.append({'hit_ref': hit_id(hit), 'source_span': hit['span_bytes'],
                                 'read_complete': _contains(hit['span_bytes'], ranges)})
        if conclusion is None:
            # xgrammar rejects uniqueItems; execute() validates duplicate refs.
            negative_fields = {
                'decision': choice(('not_select',) if identity_enabled else ('select', 'not_select')),
                'reason': {'type': 'string', 'minLength': 4, 'maxLength': 240},
                'a_refs': references(r['ref'] for r in rows if r['case_id'] == qcase),
                'b_refs': references(b_refs),
                'identity_refs': references((ref for ref in role_refs['b_identity_refs']
                                             if ref in {r['ref'] for r in rows})
                                            if identity_enabled else (r['ref'] for r in rows))}
            if identity_enabled:
                can_compare_identity = bool(negative_fields['a_refs']['maxItems']
                                            and negative_fields['identity_refs']['maxItems'])
                negative_fields['disposition'] = choice(('different_decision', 'insufficient_identity')
                                                       if can_compare_identity else ('insufficient_identity',))
            if not citation_contract.enabled(engine):
                add('conclude_candidate', negative_fields,
                    'Finalize not_select once for this search after your identity review. If evidence is still missing and you want to keep checking, read more or leave temporarily.'
                    if identity_enabled else 'Finalize this candidate once for this search with current evidence.',
                    evidence_packet.controls_schema() if identity_enabled else None)
                if identity_enabled and all(role_refs.values()):
                    add('request_identity_check', {role: {**references(refs), 'minItems': 1,
                                                        'maxItems': min(len(refs), evidence_packet.MAX_ROLE_REFS)}
                                                   for role, refs in role_refs.items()},
                        'After reading, request one identity-only decision using query case authority context, candidate case self-identity and candidate case rule context. '
                        'Choose received evidence for all three roles. No proposed select reason is supplied.',
                        evidence_packet.controls_schema())
            elif role_refs['a_refs']:
                direct_args = citation_contract.native_parameters(role_refs['a_refs'],
                    role_refs['b_identity_refs'],role_refs['b_rule_refs'],
                    relations=('cites_other','unresolved'),optional=evidence_packet.controls_schema())
                direct_fields = {key:direct_args['properties'][key] for key in
                                 citation_contract.final_fields([],[],[])}
                add('conclude_candidate', direct_fields,
                    'Finalize this source target as cites_other only with evidence it is not the candidate case; '
                    'that label asserts a single clear source target in your chosen query case refs. '
                    'Otherwise use unresolved. This is not a whole-case negative. '
                    'Select requires the existing final check first.', evidence_packet.controls_schema())
                tools[-1]['parameters'] = deepcopy(direct_args)
                branches[-1]['properties']['args'] = deepcopy(direct_args)
                fields = {role: {**references(refs), 'minItems': 1 if role == 'a_refs' else 0,
                                  'maxItems': min(len(refs), evidence_packet.MAX_ROLE_REFS)}
                          for role, refs in role_refs.items()}
                fields['target_status'] = choice(('bound', 'unbound'))
                add('request_identity_check', fields,
                    'Prepare the citation decision. Choose received query case evidence for one logical source target; '
                    'bound means that source scope is clear, not that its identity is known. '
                    'Use unbound if multiple sources are still ambiguous. candidate case identity/rule roles may be empty '
                    'when evidence is missing; missing evidence permits only unresolved. No extra judge is called.',
                    evidence_packet.controls_schema())
        reading = {}
        if extra and end < right:
            ref = 'continue-' + fingerprint([query['query_id'],extra,end])[:16]
            handles[ref] = {'kind':'extra_continuation','cursor':end}
            reading[ref] = record['span_bytes']
        for i, region in enumerate(all_regions):
            visible = _contains(region['span_bytes'], [r['span_bytes'] for r in rows if r['case_id'] == case])
            reload_region = not visible and (extra or i != region_index)
            if reload_region or not _contains(region['span_bytes'], ranges):
                at = region['span_bytes'][0]
                if not extra and i == region_index and not reload_region:
                    at = end
                if at >= region['span_bytes'][1]:
                    continue
                ref = 'continue-' + fingerprint([query['query_id'],case,i,at])[:16]
                handles[ref] = {'kind':'continuation','region_index':i,'cursor':at}
                reading[ref] = region['span_bytes']
        if reading:
            add('continue_raw_evidence', {'context_ref': choice(reading)}, 'Continue or revisit another source region in this candidate group.')
        add('return_to_candidates', {'reason': {'type': 'string', 'minLength': 4, 'maxLength': 240}},
            'Leave this candidate at any time. Reading position is saved; leaving does not finalize a pending candidate.')
        add('read_case_passages', {'focus':{'type':'string','minLength':4,'maxLength':160}},
            'Search for a different legal phrase inside the current candidate case.')
        if citation_navigation.enabled(engine):
            tools[-1]['description'] = (
                'Read this candidate case by literal paragraph_number (optional one-based occurrence for repeated markers), '
                'or search with focus. Choose one route. Missing/repeated markers are structural facts, '
                'not citation findings; delivery/readiness is counted only after receiving the next payload.')
        revisit = {}
        for target in local.get('search_revisit_targets', []):
            if target['query_id'] != query['query_id'] or target['case_id'] != case or target['source_hash'] != digest:
                raise HarnessError('Within-case revisit target belongs to a different source')
            ref = 'revisit-' + fingerprint(target)[:16]
            handles[ref] = target
            revisit[ref] = target['span_bytes']
        if revisit:
            add('revisit_case_passage', {'target_ref': choice(revisit)},
                'Intentionally reopen a previously received within-case search hit. This is not new source coverage.')
        primary = all_regions[min(local.get('region_index',0),len(all_regions)-1)]
        primary_left, primary_right = primary['span_bytes']
        purpose = {
            'read_passage_attribution': (case, _span(raw, primary_left-1200,primary_right+1200)),
            'read_query_citation_context': (qcase, _span(_raw(engine,qcase,qdigest),anchor['span_bytes'][0]-1200,anchor['span_bytes'][1]+1200)),
        }
        citation_regions = []
        for kind,(target_case,span) in purpose.items():
            target = _target(engine,query,target_case,
                             'Literal context before/after passage (within approximately 1200 bytes); speaker and quote source unverified'
                             if kind == 'read_passage_attribution' else kind,span)
            current = [r['span_bytes'] for r in rows if r['case_id']==target_case]
            prior = delivered(engine,target_case,target['source_hash']) + current
            gaps = _gaps(span,prior)
            if not gaps and (kind == 'read_passage_attribution' or identity_enabled or _paired_context(engine)):
                gaps = _gaps(span, current)
            query_options = []
            if kind == 'read_query_citation_context' and citation_contract.enabled(engine):
                if citation_navigation.enabled(engine):
                    # Nearby anchor/support blocks first, before the general query case index.
                    # Locating surrounding text never changes the selected source target.
                    a_raw = _raw(engine, qcase, qdigest)
                    near_spans = [anchor['span_bytes'], *[
                        support['span_bytes'] for support in query['source_need'].get('a_supports', [])]]
                    for pspan in citation_navigation.nearby_context(a_raw, near_spans):
                        if _paired_context(engine) and _contains(pspan, current):
                            continue
                        region = _target(engine, query, qcase, 'read_query_citation_context', pspan)
                        region['requested_span'] = list(pspan)
                        region['read_mode'] = 'new_content' if _gaps(pspan, delivered(engine,qcase,qdigest)) else 'revisit'
                        if _paired_context(engine):
                            region.update(_read_visibility(pspan, current, delivered(engine, qcase, qdigest)))
                        key = 'target-' + fingerprint(region)[:16]
                        handles[key] = region
                        query_options.append(key)
                        citation_regions.append({'target_ref': key, 'span_bytes': pspan,
                            'near_original_scope': True,
                            'meaning': 'Literal blocks around original query case anchor/support; attribution unverified.'})
                # Reuse the existing query case context read action, with a bounded
                # page of mechanical source regions. Discovery can start from
                # a generic rule and later locate query case's actual reference elsewhere.
                paragraphs = list(engine.harness.query_paragraphs)
                offset = min(local.get('a_regions_offset', 0), max(0, len(paragraphs)-1))
                a_raw = _raw(engine, qcase, qdigest)
                for paragraph in paragraphs[offset:offset+12]:
                    pspan = list(paragraph['span_bytes'])
                    if _paired_context(engine) and _contains(pspan, current):
                        continue
                    region = _target(engine, query, qcase, 'read_query_citation_context', pspan)
                    region['requested_span'] = list(pspan)
                    region['read_mode'] = 'new_content' if _gaps(pspan, delivered(engine,qcase,qdigest)) else 'revisit'
                    if _paired_context(engine):
                        region.update(_read_visibility(pspan, current, delivered(engine, qcase, qdigest)))
                    key = 'target-' + fingerprint(region)[:16]
                    handles[key] = region
                    query_options.append(key)
                    citation_regions.append({'target_ref': key, 'span_bytes': pspan,
                        'preview': a_raw[slice(*pspan)].decode('utf-8')[:80]})
                for next_offset in (offset-12, offset+12):
                    if 0 <= next_offset < len(paragraphs):
                        page = {'kind': 'citation_query_regions_page', 'query_id': query['query_id'],
                                'offset': next_offset, 'case_id': qcase, 'source_hash': qdigest}
                        key = 'target-' + fingerprint(page)[:16]
                        handles[key] = page
                        query_options.append(key)
                        citation_regions.append({'target_ref': key, 'page_offset': next_offset,
                                                  'meaning': 'Show query case region previews; this does not read or assess raw.'})
            if not gaps and not query_options:
                continue
            if gaps:
                target['requested_span'] = list(span)
                target['read_mode'] = 'new_content' if _gaps(gaps[0],delivered(engine,target_case,target['source_hash'])) else 'revisit'
                target['span_bytes'] = gaps[0]
                if _paired_context(engine):
                    target.update(_read_visibility(target['span_bytes'], current,
                        delivered(engine, target_case, target['source_hash'])))
                ref = 'target-' + fingerprint(target)[:16]
                handles[ref] = target
                query_options.insert(0, ref)
            add(kind, {'target_ref':choice(query_options)},
                'Read before/after passage context so you can check speaker and quotation source; the host expands approximately 1200 bytes and does not identify attribution semantically.'
                if kind == 'read_passage_attribution' else 'Read literal context around the query citation; meaning remains to be checked.')
        identity_options = []
        prior_identity = [row['span_bytes'] for row in rows if row['case_id'] == case]
        if not identity_enabled and not _paired_context(engine):
            prior_identity += delivered(engine, case, digest)
        for span in identity_spans if identity_enabled else identity_regions(raw):
            if _contains(span, prior_identity):
                continue
            target = _target(engine, query, case,
                             'Literal candidate opening or preamble line; self-identity match unverified', span)
            if _paired_context(engine):
                target.update(_read_visibility(span, prior_identity, delivered(engine, case, digest)))
            ref = 'identity-' + fingerprint(target)[:16]
            handles[ref] = target
            identity_options.append(ref)
        if identity_options:
            add('read_candidate_identity', {'target_ref': choice(identity_options)},
                'Read or reopen the candidate opening or a preamble line to check which candidate case itself is.')
            if _paired_context(engine):
                tools[-1]['description'] = (
                    'Read candidate case identity not currently visible. reading_options distinguish new_content '
                    'from revisit of already received bytes; revisit does not add source coverage.')
    feedback = {'guidance': ('Choose a candidate to open directly, view another candidate page, or conclude this search.' if not active_case else
                             'Read this candidate group and decide when to finalize once, or return temporarily at any time. Reading depth is your decision. A final conclusion is locked even if you read more.'),
                'last_action':engine._feedback(context)['last_action'],
                'next_options':[tool['name'] for tool in tools]}
    if active_case and identity_enabled and conclusion is None:
        feedback['guidance'] = (
            'Check identity first: compare the authority cited by the query case with the opening and other evidence identifying candidate case itself. '
            'Opening and preamble excerpts are clues. If the bridge is unclear, read more or leave this candidate pending. '
            'When ready to select, request the final identity check.')
    if active_case and _paired_context(engine):
        feedback['comparison_context'] = {
            'query_case_context_retained': 'query_case' in _continuity_value(engine, query, local, active_case)['windows'],
            'candidate_case_context_retained': 'candidate_case' in _continuity_value(engine, query, local, active_case)['windows'],
            'meaning': 'Retained raw evidence stays visible for comparison; read_mode=revisit adds no new source coverage. '
                       'Context does not identify the cited authority or finalize a candidate case.'}
    if not active_case and next_unseen_page:
        feedback['guidance'] = (
            f'{len(unseen_after_page)} candidate cards remain on unseen pages. '
            'Open a displayed candidate or use show_context_page with next_unseen_page before concluding.')
    if local.get('last_read_feedback'):
        feedback['last_read_feedback'] = local['last_read_feedback']
    payload = engine._payload_base(state, rows, [], feedback)
    payload['m6'] = {'cm_context':{'need_id':query['need_id'],'candidate_id':active_case,'mode':'assessment' if active_case else 'results'},
                     'query_review':{'query_id':query['query_id']},
                     'cm_page':{'candidates':cards}, 'passages':hit_view,
                     'reading_options':{ref:value for ref,value in handles.items() if value.get('kind')!='candidate'}}
    if active_case:
        shared_query_source_context.metadata(engine, query, payload)
    if active_case and citation_contract.enabled(engine):
        payload['m6']['query_source_regions'] = citation_regions
        if automatic_packet is not None:
            payload['m6']['automatic_evidence'] = _automatic_metadata(automatic_packet)
        if citation_navigation.enabled(engine):
            payload['m6']['candidate_source_structure'] = {
                'case_id': active_case, 'source_hash': digest, **citation_navigation.structure(raw)}
    payload['m6']['candidate_navigation'] = {'total': len(cases), 'offset': offset,
                                            'cards_received': len(seen), 'cards_unseen': len(set(cases)-seen)}
    if not active_case:
        payload['m6']['candidate_navigation'].update(
            unseen_after_this_page=len(unseen_after_page), next_unseen_page=next_unseen_page,
            cases_pending=sum(not case_done(context, query, case) for case in cases))
    if active_case:
        conclusion = conclusions(context, query).get(active_case)
        payload['m6']['candidate_progress'] = {
            'case_id': active_case, 'passage_count': len(hit_view),
            'passages_read_complete': sum(hit['read_complete'] for hit in hit_view),
            'conclusion_status': 'final' if conclusion else 'pending',
            'decision': conclusion['decision'] if conclusion else 'not_select',
            'conclusion': deepcopy(conclusion)}
        if identity_enabled:
            selected = evidence_packet.selected_refs(review_draft)
            if selected:
                payload['m6']['retained_evidence'] = review_draft['roles']
            pending = [r for r in review_draft['read_requests'] if r['status'] == 'pending']
            if pending:
                payload['m6']['requested_evidence'] = [
                    {'request_key': r['request_key'], 'role': r['role'],
                     'span_bytes': r['requested_span']} for r in pending]
            # Full optional decoder contract is retained. The prompt projection
            # factors its repeated descriptors into one shared short instruction.
            for tool, branch in zip(tools, branches):
                if tool['name'] in evidence_packet.READ_ACTIONS:
                    optionals = {'retain_evidence': evidence_packet.retain_schema(),
                                 **evidence_packet.controls_schema()}
                    tool['parameters']['properties'].update(deepcopy(optionals))
                    branch['properties']['args']['properties'].update(deepcopy(optionals))
            if citation_navigation.enabled(engine):
                for tool, branch in zip(tools, branches):
                    if tool['name'] == 'read_case_passages':
                        parameters = citation_navigation.read_parameters(tool['parameters'])
                        tool['parameters'] = deepcopy(parameters)
                        branch['properties']['args'] = deepcopy(parameters)
    if local.get('search_feedback'):
        payload['m6']['within_case_search'] = deepcopy(local['search_feedback'])
    if active_case and automatic_packet is not None and getattr(engine, 'fixed_automatic_packet', False):
        # Last controlled-packet experiment: keep phases and final contract,
        # while avoiding navigation descriptors for reads this trial does not execute.
        allowed = {'conclude_candidate', 'request_identity_check', 'return_to_candidates'}
        paired = [(tool, branch) for tool, branch in zip(tools, branches) if tool['name'] in allowed]
        tools, branches = [p[0] for p in paired], [p[1] for p in paired]
        handles = {}
        payload['m6']['reading_options'] = {}
        payload['m6']['query_source_regions'] = []
        payload['m6']['fixed_automatic_packet'] = True
        payload['last_action_feedback']['guidance'] = (
            'This experiment supplies a fixed literal evidence packet. Decide from this packet; '
            'unresolved is available when evidence is insufficient. No additional reads are offered. '
            'You may leave candidate case pending. Positive decisions still use the existing final check.')
        payload['last_action_feedback']['next_options'] = [tool['name'] for tool in tools]
    payload['available_tools'] = tools
    if citation_contract.enabled(engine):
        payload['m6']['citation_schema_policy'] = citation_contract.NATIVE_SCHEMA_POLICY
        payload['m6']['citation_prompt_version'] = getattr(engine,'citation_prompt_version','citation_v1')
    compiled = (payload, {'type':'object','anyOf':branches}, handles, rows)
    if project_actions and getattr(engine, 'action_contract_enabled', False) and active_case and identity_enabled:
        from . import action_contract
        return action_contract.project(engine, context, query, compiled)
    return compiled


def execute(engine, db, state, context, query, action, manifest, action_id):
    # The entry point is also used by offline tooling with a public StateView.
    # Writes always operate on the writer-synchronized internal state.
    if getattr(engine, '_runtime', None) is not None:
        state = engine._state(db)
    from . import action_contract
    action_contract.validate_visibility(engine, state, context, query, manifest)
    name, args = action['action'], action['args']
    if manifest.get('review_evidence_visibility') is not None:
        refs = [ref for field in ('a_refs', 'b_refs', 'identity_refs') for ref in args.get(field, [])]
        refs.extend(ref for values in args.get('retain_evidence', {}).values() for ref in values)
        if any(ref not in state.delivered for ref in refs):
            raise HarnessError('Review action requires receipt-confirmed evidence refs')
    if name == 'release_requested_evidence':
        from . import action_contract, grammar_compat
        grammar_compat.check_reason(action)
        return action_contract.release(engine, db, state, context, query, action, action_id, manifest)
    local = context.setdefault('passage_session', {})
    local.pop('last_read_feedback', None)
    accepted, invalidated = [], []
    identity_enabled = getattr(engine, 'identity_check_enabled', False)
    active_case = local.get('candidate_id')
    if active_case and _paired_context(engine):
        _capture_comparison_context(engine, query, local, active_case, manifest)
    if identity_enabled and active_case:
        value = evidence_packet.draft(engine, local, query, active_case)
        evidence_packet.refresh(value, lambda c, h: delivered(engine, c, h))
        if args.get('release_requests'):
            evidence_packet.release(value, args['release_requests'])
        if 'retain_evidence' in args:
            current, catalog, received = state.current_records, state.catalog, state.delivered
            candidates = [*current.values(), *(catalog[ref] for ref in evidence_packet.selected_refs(value)
                                                if ref in catalog and ref not in current)]
            allowed = _review_role_refs(candidates, query, engine.harness.identity.query_id,
                active_case, _self_identity_spans(_raw(engine, active_case, value['binding']['candidate_source_hash'])), value, citation_contract.enabled(engine))
            value = evidence_packet.replace(value, args['retain_evidence'], current, catalog, received, allowed)
            for ref in evidence_packet.selected_refs(value):
                engine.store.verify(catalog.get(ref) or current[ref])
        local['review_evidence'] = value
    if name == 'show_context_page':
        local['survey_offset'] = manifest['handles'][args['page_ref']]['offset']
    elif name == 'open_candidate_passages':
        case = manifest['handles'][args['candidate_ref']]['case_id']
        if getattr(engine, 'survey_first', False) and case_done(context, query, case):
            raise HarnessError('Candidate conclusion is already final and locked')
        offset = local.get('survey_offset', 0)
        saved = context.get('passage_positions', {}).get(query['query_id'], {}).get(case, {})
        local.clear()
        local.update(deepcopy(saved))
        local.update(candidate_id=case, survey_offset=offset)
        local.setdefault('region_index', 0)
        local.pop('leave_reason', None)
        context.get('passage_positions', {}).get(query['query_id'], {}).pop(case, None)
        if identity_enabled:
            local['review_evidence'] = evidence_packet.draft(engine, local, query, case)
        context.update(candidate_id=case,mode='assessment',stage='reading')
    elif name == 'return_to_candidates':
        if not args['reason'].strip():
            raise HarnessError('Leaving a candidate needs a nonblank reason')
        case = local['candidate_id']
        saved = deepcopy(local)
        saved['leave_reason'] = args['reason']
        context.setdefault('passage_positions', {}).setdefault(query['query_id'], {})[case] = saved
        offset = local.get('survey_offset', 0)
        local.clear()
        local['survey_offset'] = offset
        context.update(candidate_id=None, mode='results', stage='ready')
    elif name == 'continue_raw_evidence':
        target=manifest['handles'][args['context_ref']]
        if target['kind']=='extra_continuation':
            local['extra_cursor']=target['cursor']
        else:
            if local.get('extra_target') and not identity_enabled:
                extra=local['extra_target']
                supporting=[row['ref'] for row in manifest['excerpts']
                            if row['case_id']==extra['case_id']
                            and max(row['span_bytes'][0],extra['span_bytes'][0]) < min(row['span_bytes'][1],extra['span_bytes'][1])]
                local['support_refs']=list(dict.fromkeys([*local.get('support_refs',[]),*supporting]))[-3:]
            local.pop('extra_target',None)
            local.pop('extra_cursor',None)
            local.update(region_index=target['region_index'],cursor=target['cursor'])
    elif name in ('read_candidate_identity','read_passage_attribution','read_query_citation_context'):
        chosen_target = manifest['handles'][args['target_ref']]
        if chosen_target.get('kind') == 'citation_query_regions_page':
            if (not citation_contract.enabled(engine) or chosen_target['query_id'] != query['query_id']
                    or chosen_target['case_id'] != engine.harness.identity.query_id):
                raise HarnessError('query case source region page belongs to another citation context')
            local['a_regions_offset'] = chosen_target['offset']
            context['revision'] += 1
            result = normalize_result(ToolResult({'citation_regions_page': True,
                'raw_delivered': False, 'new_source_coverage': False}), state)
            engine.harness._write(db, state, 'action_result', action_id=action_id, status='success',
                result=result, reason=None, reload_refs=[], invalidated_assessments=[], assessments=[],
                pending_assessments=[], final=None, local_elapsed_ms=0, cm_context=context)
            return
        if local.get('extra_target'):
            previous = local['extra_target']
            local.setdefault('purpose_positions',{})[fingerprint(previous)] = local.get('extra_cursor',previous['span_bytes'][0])
            if identity_enabled:
                while len(local['purpose_positions']) > evidence_packet.MAX_READ_REQUESTS:
                    local['purpose_positions'].pop(next(iter(local['purpose_positions'])))
        target = deepcopy(manifest['handles'][args['target_ref']])
        if identity_enabled:
            role = {'read_candidate_identity': 'b_identity_refs', 'read_passage_attribution': 'b_rule_refs',
                    'read_query_citation_context': 'a_refs'}[name]
            evidence_packet.add_request(local['review_evidence'], target, role)
        local['extra_target'] = target
        saved = local.get('purpose_positions',{}).get(fingerprint(target),target['span_bytes'][0])
        local['extra_cursor'] = saved if saved < target['span_bytes'][1] else target['span_bytes'][0]
    elif name == 'revisit_case_passage':
        target = manifest['handles'].get(args['target_ref'], {})
        case = local['candidate_id']
        digest = next(h['source_hash'] for h in query['hits'] if h['case_id'] == case)
        if (target not in local.get('search_revisit_targets', []) or target.get('case_id') != case
                or target.get('source_hash') != digest or target.get('query_id') != query['query_id']):
            raise HarnessError('Revisit target outside current candidate search')
        _raw(engine, case, digest)
        if not _contains(target['span_bytes'], delivered(engine, case, digest)):
            raise HarnessError('Revisit target has not been received')
        local['extra_target'] = deepcopy(target)
        if identity_enabled:
            evidence_packet.add_request(local['review_evidence'], target, 'b_rule_refs')
        local.pop('extra_cursor', None)
    elif name == 'read_case_passages' and 'paragraph_number' in args:
        if not citation_navigation.enabled(engine) or 'focus' in args:
            raise HarnessError('Choose either literal paragraph navigation or focus search')
        case = local['candidate_id']
        digest = next(row['source_hash'] for row in query['hits'] if row['case_id'] == case)
        raw = _raw(engine, case, digest)
        found = citation_navigation.resolve(raw, args['paragraph_number'], args.get('occurrence'))
        local['search_feedback'] = {**found, 'case_id': case, 'source_hash': digest,
                                    'raw_delivered': False}
        if found['status'] == 'literal_target':
            target = _target(engine, query, case,
                             'Literal numbered candidate case block; citation identity and attribution unverified', found['span_bytes'])
            target['requested_span'] = list(found['span_bytes'])
            prior = delivered(engine, case, digest)
            gaps = _gaps(target['span_bytes'], prior)
            target['read_mode'] = 'new_content' if gaps else 'revisit'
            if identity_enabled:
                evidence_packet.add_request(local['review_evidence'], target, 'b_rule_refs')
            local['extra_target'] = target
            local['extra_cursor'] = gaps[0][0] if gaps else target['span_bytes'][0]
    elif name == 'read_case_passages':
        case = local['candidate_id']
        if len(args['focus'].split()) < 2:
            raise HarnessError('Within-case reading needs at least two words')
        digest = next(row['source_hash'] for row in query['hits'] if row['case_id'] == case)
        raw = _raw(engine, case, digest)
        result = engine.harness.m3.search_case({'case_id': case, 'text': args['focus'], 'limit': 3})
        prior = delivered(engine, case, digest)
        old, fresh = [], []
        for hit in result.observation.get('hits', [])[:3]:
            span = hit.get('span_bytes')
            if not span:
                continue
            if (hit.get('case_id', case) != case or hit.get('source_hash', digest) != digest
                    or len(span) != 2 or any(type(at) is not int for at in span)
                    or not 0 <= span[0] < span[1] <= len(raw)):
                raise HarnessError('Within-case search returned a different candidate source or invalid span')
            raw[span[0]:span[1]].decode('utf-8')
            target = _target(engine, query, case, 'Literal within-candidate search hit; meaning unverified', list(span))
            gaps = _gaps(span, prior)
            if gaps:
                fresh.append((target, gaps))
            else:
                old.append(target)
        local['search_revisit_targets'] = old
        if fresh:
            target, gaps = fresh[0]
            local['extra_target'] = target
            local['extra_cursor'] = gaps[0][0]
            if identity_enabled:
                evidence_packet.add_request(local['review_evidence'], target, 'b_rule_refs')
            local['search_feedback'] = {'status': 'new_content', 'span_bytes': target['span_bytes'],
                                        'new_spans': gaps, 'new_bytes': sum(r-l for l,r in gaps),
                                        'note': 'Located source bytes not yet received at search time. Delivery is counted only after the next payload receipt; legal relevance remains unverified.'}
        else:
            local['search_feedback'] = {'status': 'already_read' if old else 'no_hits',
                                        'new_spans': [], 'new_bytes': 0,
                                        'note': 'Use an explicit revisit target to reopen an old hit.' if old else 'No matching passage found inside the current candidate.'}
    elif name == 'request_identity_check':
        case = local.get('candidate_id')
        if not getattr(engine, 'identity_check_enabled', False) or case_done(context, query, case):
            raise HarnessError('Identity check unavailable for this candidate')
        if local.get('identity_packet'):
            raise HarnessError('Identity packet is already frozen')
        current, catalog = state.current_records, state.catalog
        value = local['review_evidence']
        candidates = [*current.values(), *(catalog[ref] for ref in evidence_packet.selected_refs(value)
                                           if ref in catalog and ref not in current)]
        digest = value['binding']['candidate_source_hash']
        allowed = _review_role_refs(candidates, query, engine.harness.identity.query_id,
                                   case, _self_identity_spans(_raw(engine, case, digest)), value, citation_contract.enabled(engine))
        roles = {role: args[role] for role in evidence_packet.ROLES}
        if not all(roles.values()) and not citation_contract.enabled(engine):
            raise HarnessError('Identity check needs nonempty references for all three roles')
        value = evidence_packet.replace(value, roles, current, catalog, state.delivered, allowed)
        evidence_packet.require_ready(value, ready=args.get('ready', True),
                                      missing_reason=args.get('missing_reason', ''))
        packet, _ = evidence_packet.packet(engine, query, case, value, catalog)
        shared = shared_query_source_context.for_query(engine, query)
        if shared is not None:
            packet['query_source_context_id'] = shared['context_id']
            packet['query_context_refs'] = [r['ref'] for r in shared['rows']]
            packet['packet_id'] = fingerprint({k:v for k,v in packet.items() if k != 'packet_id'})
        if citation_contract.enabled(engine):
            if case not in query['raw_exposed'] or not roles['a_refs']:
                raise HarnessError('Citation check requires received query case scope and an opened candidate case')
            packet['source_hypothesis'] = citation_contract.hypothesis(query,
                engine.harness.identity.query_source_hash,
                [catalog[ref] for ref in roles['a_refs']], args.get('target_status', 'unbound'))
            packet['contract_version'] = citation_contract.VERSION
            packet['packet_id'] = fingerprint({key: item for key, item in packet.items() if key != 'packet_id'})
        try:
            engine._fit_review_packet(state, context, query, packet)
        except PromptBudgetExceeded as exc:
            # The selection itself was valid. Persist it as a draft so an unfit
            # freeze cannot lose refs selected for the first time in this action.
            local['review_evidence'] = value
            local['last_read_feedback'] = ('packet_unfit: selected evidence retained; choose shorter received refs or drop explicitly. ' + str(exc))[:240]
        else:
            local['review_evidence'] = value
            local['identity_packet'] = packet
    elif name == 'conclude_candidate':
        case = local.get('candidate_id')
        if case not in query['candidate_ids']:
            raise HarnessError('No active candidate from this search')
        if case_done(context, query, case):
            raise HarnessError('Candidate conclusion is already final and locked')
        packet = local.get('identity_packet')
        if citation_contract.enabled(engine):
            if packet is None:
                if args.get('citation_relation') not in ('cites_other', 'unresolved'):
                    raise HarnessError('Positive citation decisions require the frozen citation packet')
                value = local['review_evidence']
                evidence_packet.require_ready(value, ready=args.get('ready', True),
                                              missing_reason=args.get('missing_reason', ''))
                current = state.current_records
                permitted = _review_role_refs(current.values(), query, engine.harness.identity.query_id,
                    case, _self_identity_spans(_raw(engine, case, value['binding']['candidate_source_hash'])),
                    value, True)
                roles = {'a_refs': args['a_refs'], 'b_identity_refs': args['identity_refs'],
                         'b_rule_refs': args['b_refs']}
                if any(not set(refs) <= set(permitted[role]) for role, refs in roles.items()):
                    raise HarnessError('Direct citation conclusion refs are outside current roles')
                if case not in query['raw_exposed']:
                    raise HarnessError('Unopened candidate case remains pending')
                packet = {'query_id': query['query_id'], 'case_id': case,
                          'contract_version': citation_contract.VERSION,
                          'binding': deepcopy(value['binding']), **deepcopy(roles),
                          'source_hypothesis': citation_contract.hypothesis(query,
                              engine.harness.identity.query_source_hash,
                              [current[ref] for ref in args['a_refs']],
                              'bound' if args['citation_relation'] == 'cites_other' else 'unbound'),
                          'direct_received_evidence': True,
                          'missing_reason': value.get('model_readiness', {}).get('missing_reason', '')}
                packet['packet_id'] = fingerprint(packet)
            args = {key: args[key] for key in citation_contract.final_fields([], [], [])}
            record = citation_contract.validate(args, packet, query, case, state.current_records,
                                               state.delivered, engine.harness.identity.query_id)
            for ref in set(args['a_refs'] + args['identity_refs'] + args['b_refs']):
                engine.store.verify(state.current_records[ref])
            record.update(action_id=action_id,
                request_id=state.active_action.get('request_id'),
                source_binding=deepcopy(packet['binding']))
            context.setdefault('source_hypotheses', {})[record['hypothesis_id']] = deepcopy(packet['source_hypothesis'])
            context.setdefault('citation_edges', {})[action_id] = deepcopy(record)
            context.setdefault('candidate_conclusions', {}).setdefault(query['query_id'], {})[case] = record
            local.pop('identity_packet', None)
        elif identity_enabled and packet is None and args['decision'] == 'not_select':
            value = local['review_evidence']
            evidence_packet.require_ready(value, ready=args.get('ready', True),
                                          missing_reason=args.get('missing_reason', ''))
            disposition = args.get('disposition')
            if disposition not in ('different_decision', 'insufficient_identity'):
                raise HarnessError('Direct not_select requires an explicit identity disposition')
            if disposition == 'different_decision' and (not args['a_refs'] or not args['identity_refs']):
                raise HarnessError('Different decision requires received query case and candidate identity evidence')
            current = state.current_records
            permitted = _review_role_refs(current.values(), query, engine.harness.identity.query_id, case,
                _self_identity_spans(_raw(engine, case, value['binding']['candidate_source_hash'])), value, citation_contract.enabled(engine))
            if (not set(args['identity_refs']) <= set(permitted['b_identity_refs'])
                    or not set(args['a_refs']) <= set(permitted['a_refs'])):
                raise HarnessError('Direct conclusion requires query case context and candidate case self-identity role evidence')
        if not citation_contract.enabled(engine):
            if getattr(engine, 'survey_first', False) and packet:
                relation = args.get('identity_relation')
                if relation not in IDENTITY_RELATIONS or 'decision' in args or 'disposition' in args:
                    raise HarnessError('Identity conclusion requires a valid relation label')
                if not args.get('a_refs') or not args.get('identity_refs') or not args.get('bridge', '').strip():
                    raise HarnessError('Identity relation requires both evidence sides and a comparison')
                decision, disposition = IDENTITY_RELATIONS[relation]
                args = {**args, 'decision': decision, 'disposition': disposition}
            if args['decision'] not in ('select', 'not_select') or not args['reason'].strip():
                raise HarnessError('Candidate conclusion needs a valid decision and reason')
            packet = local.get('identity_packet')
            if getattr(engine, 'identity_check_enabled', False):
                if args['decision'] == 'select' and packet is None:
                    raise HarnessError('Select requires the identity-only check first')
                if packet:
                    if packet['query_id'] != query['query_id'] or packet['case_id'] != case:
                        raise HarnessError('Identity packet belongs to a different query or candidate')
                    for key, role in (('a_refs', 'a_refs'), ('b_refs', 'b_rule_refs'), ('identity_refs', 'b_identity_refs')):
                        if not set(args[key]) <= set(packet[role]):
                            raise HarnessError('Conclusion evidence is outside the frozen identity role')
                    if args.get('disposition') not in ('confirmed_identity', 'different_decision', 'insufficient_identity'):
                        raise HarnessError('Identity check requires a disposition')
                    if args['decision'] == 'select' and (args['disposition'] != 'confirmed_identity' or not args.get('bridge', '').strip()):
                        raise HarnessError('Select requires an explicit identity bridge')
                    if args['decision'] == 'not_select' and args['disposition'] == 'confirmed_identity':
                        raise HarnessError('Negative identity conclusion requires its negative disposition')
            for side, refs in ((engine.harness.identity.query_id, args['a_refs']), (case, args['b_refs'])):
                if len(refs) != len(set(refs)):
                    raise HarnessError('Duplicate evidence refs')
                for ref in refs:
                    record = state.current_records.get(ref)
                    if record is None or record['case_id'] != side:
                        raise HarnessError('Conclusion ref outside the current pair')
                    engine.store.verify(record)
            if len(args['identity_refs']) != len(set(args['identity_refs'])):
                raise HarnessError('Duplicate identity refs')
            for ref in args['identity_refs']:
                record = state.current_records.get(ref)
                if record is None or record['case_id'] not in (engine.harness.identity.query_id, case):
                    raise HarnessError('Identity evidence outside the current pair')
                engine.store.verify(record)
            if args['decision'] == 'select':
                if not args['a_refs'] or not args['b_refs']:
                    raise HarnessError('Select requires current query case and candidate case evidence')
                if not any(state.current_records[ref]['case_id'] == case for ref in args['identity_refs']):
                    raise HarnessError('Select requires explicit candidate identity evidence refs')
            prior_selected = any(
                final.get(case, {}).get('decision') == 'select'
                and final[case].get('need_id') == query['need_id']
                for final in context.get('candidate_conclusions', {}).values())
            if args['a_refs'] and args['b_refs'] and not (args['decision'] == 'not_select' and prior_selected):
                accepted, pending, invalidated = validate_assessment_state({'assessments': [
                    _case_assessment(query, case, args)]}, state, action_id)
                invalidated = [key for key in invalidated
                               if (state.assessments[key]['source_need_id'], state.assessments[key]['candidate_id'])
                               == (query['need_id'], case)]
                if pending:
                    raise HarnessError('Candidate conclusion did not satisfy evidence validation')
            context.setdefault('candidate_conclusions', {}).setdefault(query['query_id'], {})[case] = {
                **deepcopy(args), 'status': 'final', 'action_id': action_id,
                'need_id': query['need_id'], 'query_id': query['query_id']}
            if packet:
                context['candidate_conclusions'][query['query_id']][case]['identity_packet_id'] = packet['packet_id']
                local.pop('identity_packet')
        if getattr(engine, 'survey_first', False):
            offset = local.get('survey_offset', 0)
            local.clear()
            local['survey_offset'] = offset
            context.update(candidate_id=None, mode='results', stage='ready')
        else:
            local.pop('review_evidence', None)
        context.get('passage_positions', {}).get(query['query_id'], {}).pop(case, None)
    elif name == 'assess_passages':
        raise HarnessError('Per-passage assessment is unavailable; candidates have one final conclusion')
    elif name == 'conclude_search_query':
        if not args['reason'].strip():
            raise HarnessError('Query conclusion needs a nonblank reason')
        if set(query['candidate_ids']) - set(query['survey_exposed']):
            raise HarnessError('Show the remaining shortlist pages before concluding this search')
        pending=[case for case in query['candidate_ids'] if not case_done(context,query,case)]
        if pending:
            raise HarnessError('Conclude every pending candidate before concluding this search')
        unfinished=[case for case in query['candidate_ids']
                    if conclusions(context, query).get(case, {}).get('citation_relation') == 'unresolved']
        selected=any(r['decision']=='select' for r in conclusions(context,query).values())
        context.setdefault('query_conclusions',{})[query['query_id']]={
            'outcome':'partially_resolved' if unfinished else 'resolved' if selected else 'no_supported_source_found',
            'reason':args['reason'],'unresolved_reason':args['reason'] if unfinished else '',
            'remaining_source_need':'','unresolved_candidate_ids':unfinished,
            'workflow_complete':True,'workflow_pending_candidate_ids':[],
            'not_read_candidate_ids':[c for c in query['candidate_ids'] if c not in query['raw_exposed']]}
        summarizer = getattr(engine, 'canonical_citation_query_summary', None)
        if callable(summarizer) and getattr(getattr(engine,'input_policy',None),'compact_v2',False):
            summary = summarizer(context, query, args['reason'])
            conclusion = context['query_conclusions'][query['query_id']]
            conclusion['model_reason'] = args['reason']
            conclusion['canonical_summary'] = summary
            counts = summary['relation_counts']
            reason = ('Locked citation decisions: ' + ', '.join(f'{key}={counts[key]}' for key in
                      ('cites_B', 'cites_other', 'unresolved')) +
                      f"; pending={len(summary['pending'])}. Unresolved remains insufficient evidence.")
            conclusion['reason'] = reason
            conclusion['unresolved_reason'] = reason if unfinished else ''
        context.pop('passage_session',None)
        context.update(candidate_id=None,mode='query',stage='ready',offset=0,back=[])
        engine._clear_query_span_view(context)
    else:
        raise HarnessError('Unsupported passage-review action')
    context['revision']+=1
    registrations = tuple({'case_id':hit['case_id'],'source_hash':hit['source_hash']}
                          for hit in query['hits'])
    result = normalize_result(ToolResult({},source_requests=registrations),state)
    engine.harness._write(db,state,'action_result',action_id=action_id,status='success',result=result,
        reason=None,reload_refs=[],invalidated_assessments=invalidated,assessments=accepted,
        pending_assessments=[],final=None,local_elapsed_ms=0,cm_context=context)
