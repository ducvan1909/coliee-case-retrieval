"""Immutable writer-visible query case evidence, shared by both review phases."""
from copy import deepcopy
from hashlib import sha256

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint

POLICY = 'writer_source_v1'
VERSION = 'cm4-query-source-context-v1'


def support_signature(values):
    return [{key: deepcopy(row.get(key)) for key in ('role', 'span_bytes', 'text')} for row in values]


def freeze(rows, *, query_case, source_hash, request_id, payload_sha256, retrieval_query, origin_need_id=None, target_span=None, target_supports=None):
    selected = [deepcopy(row) for row in rows
                if row['case_id'] == query_case and row['source_hash'] == source_hash]
    if not selected or not request_id or not retrieval_query.strip():
        raise HarnessError('Writer source context needs received source rows and an accepted search query')
    result = {'version': VERSION, 'query_case': query_case, 'source_hash': source_hash,
              'writer_request_id': request_id, 'writer_payload_sha256': payload_sha256,
              'retrieval_query': retrieval_query, 'rows': selected,
              'origin_need_id': origin_need_id, 'target_span': deepcopy(target_span),
              'target_supports': support_signature(target_supports or [])}
    result['context_id'] = fingerprint(result)
    validate(result)
    return result


def validate(value):
    if value.get('version') != VERSION or value.get('context_id') != fingerprint(
            {key: item for key, item in value.items() if key != 'context_id'}):
        raise HarnessError('Writer source context binding changed')
    for row in value['rows']:
        left, right = row['span_bytes']
        text = row['text'].encode('utf-8')
        if (row['case_id'] != value['query_case'] or row['source_hash'] != value['source_hash']
                or right - left != len(text) or sha256(text).hexdigest() != row['text_sha256']):
            raise HarnessError('Writer source context literal evidence changed')
    return value


def capture(engine, context, before, manifest, admission):
    if getattr(engine, 'query_source_context_policy', 'legacy') != POLICY:
        return
    # Admission excerpts are canonical provenance for exactly the projected wire rows.
    # Only bind accepted search queries created by this response, never previews.
    previous = before.get('source_gate', {})
    import json
    wire = json.loads(admission['payload'])
    aliases = manifest.get('wire_aliases', {})
    visible = {aliases.get(row['ref'], row['ref']): row['text'] for row in wire.get('excerpts', [])}
    rows = [row for row in admission['excerpts'] if visible.get(row['ref']) == row['text']]
    for key, decision in context.get('source_gate', {}).items():
        old = previous.get(key)
        if (decision.get('decision') != 'search_needed' or not decision.get('retrieval_query')
                or decision == old):
            continue
        # Navigation or ungroup restoration does not create a new writer output.
        if old and decision.get('retrieval_query') == old.get('retrieval_query') and (
                decision.get('requested_args') == old.get('requested_args')
                and decision.get('group_query_args') == old.get('group_query_args')):
            continue
        decision['query_source_context'] = freeze(rows,
            query_case=engine.harness.identity.query_id,
            source_hash=engine.harness.identity.query_source_hash,
            request_id=admission['request_id'], payload_sha256=manifest['payload_sha256'],
            retrieval_query=decision['retrieval_query'], origin_need_id=key,
            target_span=decision['proposition']['span_bytes'], target_supports=decision.get('a_supports', []))


def for_query(engine, query):
    value = query['source_need'].get('query_source_context')
    if value is None:
        if getattr(engine, 'query_source_context_policy', 'legacy') == POLICY:
            raise HarnessError('Search query has no witnessed writer source context')
        return None
    validate(value)
    if (value['query_case'] != engine.harness.identity.query_id
            or value['source_hash'] != engine.harness.identity.query_source_hash
            or value['retrieval_query'] != query['source_need'].get('retrieval_query')
            or value['origin_need_id'] != query['source_need'].get('source_gate_ref')
            or value['target_span'] != (query['source_need'].get('a_anchor') or {}).get('span_bytes')
            or value['target_supports'] != support_signature(query['source_need'].get('a_supports', []))):
        raise HarnessError('Writer source context belongs to another search query or source')
    for row in value['rows']:
        engine.store.verify(row)
    return value


def include(engine, query, rows):
    value = for_query(engine, query)
    if value is None:
        return rows
    # Exact duplicates only: no gap bytes or silent source slicing.
    unique = {row['ref']: row for row in rows}
    for row in value['rows']:
        unique.setdefault(row['ref'], deepcopy(row))
    return list(unique.values())


def metadata(engine, query, payload):
    value = for_query(engine, query)
    if value is not None:
        payload['m6']['query_source_context'] = {
            'context_id': value['context_id'], 'retrieval_query': value['retrieval_query'],
            'source_refs': [row['ref'] for row in value['rows']],
            'meaning': 'Literal query case context received by the search query writer. '
                       'The search query is a retrieval hint, not identity evidence. '
                       'Displayed context does not expand or bind the selected citation target.'}
