"""Bounded review selections and literal display unions; no semantic decisions."""
from copy import deepcopy
from hashlib import sha256

from pipeline_v2.agent_harness import SourceExcerpt
from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.agent_harness.evidence import source_record, SourceDrift
from pipeline_v2.runtime_timing import timed

VERSION = 'cm4-evidence-packet-v1'
ROLES = ('a_refs', 'b_identity_refs', 'b_rule_refs')
MAX_ROLE_REFS = 8
MAX_UNIQUE_REFS = 16
MAX_READ_REQUESTS = 8
READ_ACTIONS = {'continue_raw_evidence', 'read_candidate_identity', 'read_passage_attribution',
                'read_query_citation_context', 'revisit_case_passage', 'read_case_passages',
                'return_to_candidates'}


def binding(engine, query, case):
    return {'query_id': query['query_id'], 'need_id': query['need_id'],
            'query_case_id': engine.harness.identity.query_id,
            'query_source_hash': engine.harness.identity.query_source_hash,
            'candidate_id': case,
            'candidate_source_hash': next(h['source_hash'] for h in query['hits'] if h['case_id'] == case)}


def draft(engine, local, query, case):
    expected = binding(engine, query, case)
    value = local.get('review_evidence')
    if value is None:
        return {'version': VERSION, 'binding': expected, 'revision': 0,
                'roles': {role: [] for role in ROLES}, 'read_requests': []}
    if value.get('version') != VERSION or value.get('binding') != expected:
        raise HarnessError('Review evidence belongs to a different pair or source')
    return deepcopy(value)


def retain_schema():
    return {'type': 'object', 'properties': {
        role: {'type': 'array', 'items': {'type': 'string'}, 'maxItems': MAX_ROLE_REFS}
        for role in ROLES}, 'required': list(ROLES), 'additionalProperties': False}


def controls_schema():
    return {
        'ready': {'type': 'boolean'},
        'missing_reason': {'type': 'string', 'maxLength': 160},
        'release_requests': {'type': 'array', 'maxItems': MAX_READ_REQUESTS,
            'items': {'type': 'object', 'properties': {
                'request_key': {'type': 'string'},
                'reason': {'type': 'string', 'minLength': 4, 'maxLength': 160}},
                'required': ['request_key', 'reason'], 'additionalProperties': False}}}


def gaps(span, coverage):
    at, end = span
    out = []
    for left, right in sorted(coverage):
        if right <= at or left >= end:
            continue
        if left > at:
            out.append([at, min(left, end)])
        at = max(at, right)
    if at < end:
        out.append([at, end])
    return out


def selected_refs(value):
    return list(dict.fromkeys(ref for role in ROLES for ref in value['roles'][role]))


def replace(value, roles, current, catalog, received, allowed):
    if set(roles) != set(ROLES):
        raise HarnessError('retain_evidence requires the three role arrays')
    normalized = {}
    prior = set(selected_refs(value))
    bind = value['binding']
    for role in ROLES:
        values = roles[role]
        if not isinstance(values, list) or any(not isinstance(ref, str) for ref in values):
            raise HarnessError('Evidence refs must be arrays of strings')
        values = list(dict.fromkeys(values))
        if len(values) > MAX_ROLE_REFS:
            raise HarnessError('Evidence role cap exceeded; replace or drop refs explicitly')
        side = bind['query_case_id'] if role == 'a_refs' else bind['candidate_id']
        digest = bind['query_source_hash'] if role == 'a_refs' else bind['candidate_source_hash']
        for ref in values:
            row = current.get(ref) or (catalog.get(ref) if ref in prior else None)
            if (row is None or ref not in received or row['case_id'] != side
                    or row['source_hash'] != digest or ref not in allowed.get(role, [])):
                raise HarnessError('Evidence selection needs received refs in the current pair and role')
        normalized[role] = values
    if len(set(ref for refs in normalized.values() for ref in refs)) > MAX_UNIQUE_REFS:
        raise HarnessError('Evidence unique-ref cap exceeded; replace or drop refs explicitly')
    result = deepcopy(value)
    if normalized != result['roles']:
        result['roles'] = normalized
        result['revision'] += 1
        result.pop('model_readiness', None)
    return result


def add_request(value, target, role):
    scope = target.get('requested_span', target['span_bytes'])
    entry = {'case_id': target['case_id'], 'source_hash': target['source_hash'],
             'requested_span': list(scope), 'role': role}
    key = fingerprint(entry)[:20]
    if any(row['request_key'] == key for row in value['read_requests']):
        return
    active = [row for row in value['read_requests'] if row['status'] == 'pending']
    if len(active) >= MAX_READ_REQUESTS:
        raise HarnessError('Read-request cap exceeded; resolve or release a requested scope')
    # Resolved work remains in its durable action event, not an unbounded draft list.
    value['read_requests'] = [*active, {**entry, 'request_key': key, 'status': 'pending'}]
    value['revision'] += 1
    value.pop('model_readiness', None)


def refresh(value, delivered):
    coverage = {}
    for row in value['read_requests']:
        if row['status'] != 'pending':
            continue
        key = row['case_id'], row['source_hash']
        if key not in coverage:
            coverage[key] = delivered(*key)
        if not gaps(row['requested_span'], coverage[key]):
            row['status'] = 'received'


def release(value, releases):
    rows = {row['request_key']: row for row in value['read_requests']}
    seen = set()
    for item in releases:
        key, reason = item.get('request_key'), item.get('reason', '')
        if key not in rows or key in seen or not isinstance(reason, str) or not 4 <= len(reason.strip()) <= 160:
            raise HarnessError('Release needs a known request key and an explicit reason')
        seen.add(key)
        rows[key].update(status='released', resolution_reason=reason)
    if releases:
        value['revision'] += 1
        value.pop('model_readiness', None)


def require_ready(value, *, ready=True, missing_reason=''):
    pending = [row['request_key'] for row in value['read_requests'] if row['status'] == 'pending']
    if pending:
        raise HarnessError('Unread requested evidence; continue or explicitly release scope ' + ','.join(pending))
    if ready is not True:
        raise HarnessError('Evidence is not ready; read more or leave this candidate pending')
    if not isinstance(missing_reason, str) or len(missing_reason) > 160:
        raise HarnessError('Missing-evidence reason is too long')
    value['model_readiness'] = {'status': 'ready', 'missing_reason': missing_reason}


@timed('review_packet_assemble')
def assemble(engine, roles, records):
    """Return deduplicated rows, role mapping and host-only original lineage.

    Every union is covered by selected originals; no gap bytes are invented.
    Original records/provenance remain untouched in the catalog.
    """
    unique = list(dict.fromkeys(ref for role in ROLES for ref in roles[role]))
    groups = {}
    for ref in unique:
        row = records.get(ref)
        if row is None:
            raise HarnessError('Selected evidence is missing from its canonical catalog')
        engine.store.verify(row)
        groups.setdefault((row['case_id'], row['source_hash']), []).append(row)
    rows, lineage, mapping = [], [], {}
    for (case, digest), originals in sorted(groups.items()):
        blocks = []
        for row in sorted(originals, key=lambda r: (*r['span_bytes'], r['ref'])):
            left, right = row['span_bytes']
            if blocks and left <= blocks[-1][1]:
                blocks[-1][1] = max(blocks[-1][1], right)
                blocks[-1][2].append(row)
            else:
                blocks.append([left, right, [row]])
        for left, right, members in blocks:
            if len(members) == 1:
                view = deepcopy(members[0])
            else:
                raw = engine.store.raw_reader(case)
                if sha256(raw).hexdigest() != digest:
                    raise SourceDrift(case)
                components = {}
                for row in members:
                    for component in row.get('provenance', {}).get('components', []):
                        components.setdefault(fingerprint(component), deepcopy(component))
                provenance = {'extraction_method': VERSION,
                              'source_label': 'Selected literal evidence; source relationship unverified',
                              'semantic_status': 'unverified'}
                if components:
                    provenance['components'] = list(components.values())
                text = raw[left:right]
                view = source_record(SourceExcerpt(case, digest, (left, right), text.decode('utf-8'),
                                     sha256(text).hexdigest(), provenance=provenance), overlay=True)
            rows.append(view)
            refs = [r['ref'] for r in members]
            lineage.append({'ref': view['ref'], 'case_id': case, 'source_hash': digest,
                            'span_bytes': [left, right], 'original_refs': refs,
                            'original_fingerprints': [fingerprint(r) for r in members]})
            mapping.update({ref: view['ref'] for ref in refs})
    role_views = {role: list(dict.fromkeys(mapping[ref] for ref in roles[role])) for role in ROLES}
    return rows, role_views, lineage


def packet(engine, query, case, value, records):
    rows, roles, lineage = assemble(engine, value['roles'], records)
    result = {'version': VERSION, 'query_id': query['query_id'], 'case_id': case,
              'binding': deepcopy(value['binding']), 'selected': deepcopy(value['roles']),
              **roles, 'display': lineage,
              'missing_reason': value.get('model_readiness', {}).get('missing_reason', '')}
    result['packet_id'] = fingerprint(result)
    return result, rows


def rows_for_packet(engine, state, query, local, packet):
    if packet.get('version') != VERSION:
        raise HarnessError('Unsupported frozen evidence-packet version')
    if packet.get('binding') != binding(engine, query, local['candidate_id']):
        raise HarnessError('Frozen packet belongs to a different source or pair')
    catalog = state.catalog
    rows, roles, lineage = assemble(engine, packet['selected'], catalog)
    expected = {key: value for key, value in packet.items() if key != 'packet_id'}
    if fingerprint(expected) != packet['packet_id'] or lineage != packet['display'] or any(
            roles[role] != packet[role] for role in ROLES):
        raise HarnessError('Frozen evidence packet or original provenance changed')
    return rows


def thaw(context, reset):
    """Apply the small durable admission transition; dry previews mutate only a clone."""
    local = context['passage_session']
    if local.get('identity_packet', {}).get('packet_id') != reset['packet_id']:
        raise HarnessError('Cannot reset a different frozen evidence packet')
    local.pop('identity_packet')
    if local.get('review_evidence'):
        local['review_evidence'].pop('model_readiness', None)
    local['last_read_feedback'] = reset['reason']
    context['revision'] += 1
