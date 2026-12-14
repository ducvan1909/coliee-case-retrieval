"""Adapt validated compact evidence into the inherited source-bound v5 contract."""
from typing import Any
from pipeline_v2.agent_harness.contracts import fingerprint
from .. import source_gate, survey_policy
from .source_repr import PreparedSource
from .tokenizer_runtime import OfflineTokenizerRuntime
def adapt_need_to_source_gate_row(
    need: dict[str, Any],
    prepared: PreparedSource,
    tokenizer: OfflineTokenizerRuntime,
    *,
    decision_revision: int = 1,
    superseded_parents: list[dict[str, Any]] | None = None,
    provenance_kind: str = 'model_or_replay',
) -> tuple[str, dict[str, Any]]:
    """Adapt one validated compact search need to the inherited source-gate contract."""
    anchors = need.get('resolved_anchors') or []
    if not anchors:
        raise ValueError('Cannot build source-bound permit without resolved verbatim anchor')

    primary_anchor = anchors[0]
    p_start, p_end = primary_anchor['span_bytes']
    raw_slice = prepared.raw_bytes[p_start:p_end]
    verbatim_text = raw_slice.decode('utf-8')
    if verbatim_text != primary_anchor['text']:
        raise ValueError('Evidence tampering detected: anchor text differs from canonical raw bytes')

    primary_unit = prepared.unit_by_id[primary_anchor['source_unit_id']]
    source_ref = fingerprint({
        'case_id': prepared.query_case_id,
        'source_hash': prepared.source_sha256,
        'span_bytes': primary_unit.span_bytes,
    })

    a_supports: list[dict[str, Any]] = []
    settled_spans: list[list[int]] = []
    for idx, anc in enumerate(anchors):
        a_l, a_r = anc['span_bytes']
        a_txt = prepared.raw_bytes[a_l:a_r].decode('utf-8')
        if a_txt != anc['text']:
            raise ValueError('Evidence tampering detected on secondary anchor')
        settled_spans.append([a_l, a_r])
        if idx > 0:
            u = prepared.unit_by_id[anc['source_unit_id']]
            u_ref = fingerprint({
                'case_id': prepared.query_case_id,
                'source_hash': prepared.source_sha256,
                'span_bytes': u.span_bytes,
            })
            a_supports.append({
                'role': 'group_member',
                'case_id': prepared.query_case_id,
                'source_hash': prepared.source_sha256,
                'source_ref': u_ref,
                'span_bytes': [a_l, a_r],
                'text': a_txt,
            })

    sufficient = bool(need.get('sufficient_for_search', True))
    rq = (need.get('retrieval_query') or '').strip()
    if rq:
        emb_budget = tokenizer.embedding_query_budget(rq)
        if sufficient and not emb_budget['accepted']:
            raise ValueError('Cannot authorize search permit when retrieval_query exceeds 448 embedding tokens')
        contract_ver = source_gate.QUERY_CONTRACT
        decision = 'search_needed' if sufficient else 'need_more_context'
        status = 'approved' if sufficient else 'unresolved'
    else:
        raise ValueError('E1-Compact requires retrieval_query')

    prop_obj = {
        'source_ref': source_ref,
        'span_bytes': [p_start, p_end],
        'text': verbatim_text,
    }
    row: dict[str, Any] = {
        'bound_mode': True,
        'source_query_contract': contract_ver,
        'decision': decision,
        'proposed_decision': 'search_needed',
        'status': status,
        'case_id': prepared.query_case_id,
        'source_hash': prepared.source_sha256,
        'source_ref': source_ref,
        'paragraph_handle': primary_unit.paragraph_handle,
        'paragraph_span_bytes': primary_unit.span_bytes,
        'visible_span_bytes': [p_start, p_end],
        'settled_spans': settled_spans,
        'proposition': prop_obj,
        'a_supports': a_supports,
        'attribution': need['attribution'],
        'reason_code': need['reason_code'],
        'retrieval_query': rq,
        'retrieval_query_budget': emb_budget,
        'sufficient_for_search': sufficient,
        'context_complete': sufficient,
        'paragraph_complete': True,
        'inferred_issue_label': need.get('issue', ''),
        'inferred_proposition_summary': need.get('proposition', ''),
        'model_citation_clues': list(need.get('citation_clues', [])),
        'decision_revision': decision_revision,
        'replacement_context_parents': list(superseded_parents or []),
        'provenance_kind': provenance_kind,
    }

    stable_id = survey_policy.stable_source_id(row)
    key = 'gate-' + fingerprint([
        source_gate.BOUND_VERSION,
        prepared.source_sha256,
        primary_unit.paragraph_handle,
        [p_start, p_end],
        need.get('issue', '') or rq[:80],
        decision_revision,
    ])[:24]
    row['stable_source_id'] = stable_id
    row['source_need_ref'] = key
    if status == 'approved':
        row['need_id'] = source_gate.search_need_id(row, prepared.source_sha256, prop_obj, a_supports)
        row['embedding_query_budget'] = tokenizer.embedding_query_budget(source_gate.query_text(row))
    return key, row

def adapt_negative_unit_to_source_gate_row(
    unit_id: str,
    prepared: PreparedSource,
    *,
    decision_revision: int = 1,
    provenance_kind: str = 'explicit_negative',
) -> tuple[str, dict[str, Any]]:
    unit = prepared.unit_by_id[unit_id]
    return adapt_negative_span_to_source_gate_row(
        span_bytes=unit.span_bytes,
        paragraph_handle=unit.paragraph_handle,
        prepared=prepared,
        decision_revision=decision_revision,
        provenance_kind=provenance_kind,
    )

def adapt_negative_span_to_source_gate_row(
    *,
    span_bytes: list[int],
    paragraph_handle: str,
    prepared: PreparedSource,
    decision_revision: int = 1,
    provenance_kind: str = 'explicit_negative',
) -> tuple[str, dict[str, Any]]:
    sa, sb = int(span_bytes[0]), int(span_bytes[1])
    source_ref = fingerprint({
        'case_id': prepared.query_case_id,
        'source_hash': prepared.source_sha256,
        'span_bytes': [sa, sb],
    })
    row: dict[str, Any] = {
        'bound_mode': True,
        'source_query_contract': source_gate.QUERY_CONTRACT,
        'decision': 'no_search_needed',
        'proposed_decision': 'no_search_needed',
        'status': 'screened',
        'case_id': prepared.query_case_id,
        'source_hash': prepared.source_sha256,
        'source_ref': source_ref,
        'paragraph_handle': paragraph_handle,
        'paragraph_span_bytes': [sa, sb],
        'visible_span_bytes': [sa, sb],
        'settled_spans': [[sa, sb]],
        'proposition': None,
        'a_supports': [],
        'attribution': 'unknown',
        'reason_code': 'legal_proposition',
        'context_complete': True,
        'paragraph_complete': True,
        'decision_revision': decision_revision,
        'provenance_kind': provenance_kind,
    }
    key = 'gate-' + fingerprint([
        source_gate.BOUND_VERSION,
        prepared.source_sha256,
        paragraph_handle,
        [sa, sb],
        'no_search_needed',
        decision_revision,
    ])[:24]
    row['stable_source_id'] = survey_policy.stable_source_id(row)
    row['source_need_ref'] = key
    return key, row