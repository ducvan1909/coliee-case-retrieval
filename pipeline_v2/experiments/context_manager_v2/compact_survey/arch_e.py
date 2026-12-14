"""E1-Compact response and exact byte coverage validation."""
import re
from typing import Any

from .common_validation import (
    ValidationOutcome,
    canonicalize_parsed_response,
    parse_model_reply_json,
    validate_needs_list,
    validate_schema_and_continuation,
)
from .coverage_contract import intersect_intervals
from .planner import PlannedBatch
from .schemas import normalize_e_variant
from .source_repr import subtract_intervals, union_intervals
from .tokenizer_runtime import OfflineTokenizerRuntime

ARCH_E_VERSION = 'cm4-arch-e-full-coverage-v2'
_RANGE_RE = re.compile(r'^([A-Za-z0-9_.]+)\.\.([A-Za-z0-9_.]+)$')


def _expand_no_search_e1(
    primary_ids: list[str],
    ro_set: set[str],
    raw_ids: list[str],
) -> tuple[bool, str | None, list[str], list[str]]:
    p_set = set(primary_ids)
    seen: set[str] = set()
    ordered: list[str] = []
    for uid in raw_ids:
        if uid in ro_set:
            return False, 'invalid_source_ref', [f'E1 no_search_ids contains read-only unit {uid!r}'], []
        if uid not in p_set:
            return False, 'invalid_source_ref', [f'E1 no_search_ids contains out-of-batch/unknown unit {uid!r}'], []
        if uid in seen:
            return False, 'duplicate_result', [f'E1 no_search_ids contains duplicate unit {uid!r}'], []
        seen.add(uid)
        ordered.append(uid)
    return True, None, [], ordered


def validate_e_batch_response(
    batch: PlannedBatch,
    raw_reply: str | None,
    raw_bytes: bytes,
    tokenizer: OfflineTokenizerRuntime,
    *,
    finish_reason: str = 'stop',
    reported_output_tokens: int | None = None,
    output_cap: int = 1024,
    seen_need_signatures: set[str] | None = None,
) -> ValidationOutcome:
    variant = normalize_e_variant(batch.e_variant or 'E1_Compact')
    parsed, fail_kind, parse_errs = parse_model_reply_json(
        raw_reply,
        finish_reason=finish_reason,
        reported_output_tokens=reported_output_tokens,
        output_cap=output_cap,
        tokenizer=tokenizer,
    )
    if parsed is None:
        return ValidationOutcome(valid=False, failure_kind=fail_kind, errors=parse_errs)

    from .schemas import validate_response_against_schema
    ok, errors = validate_response_against_schema(parsed, batch.response_schema)
    if not ok:
        return ValidationOutcome(False, 'schema_invalid', errors, parsed_json=parsed)
    canonical = canonicalize_parsed_response(parsed, e_variant=variant)
    ok_sc, sc_fail, sc_errs = validate_schema_and_continuation(batch, parsed, canonical=canonical)
    if not ok_sc:
        return ValidationOutcome(valid=False, failure_kind=sc_fail, errors=sc_errs, parsed_json=parsed, canonical_json=canonical)

    require_rq = True
    ok_needs, n_fail, n_errs, resolved_needs = validate_needs_list(
        batch,
        canonical['needs'],
        raw_bytes,
        tokenizer,
        seen_need_signatures=seen_need_signatures,
        require_rq=require_rq,
        extend_trailing_ws=True,
    )
    if not ok_needs:
        return ValidationOutcome(valid=False, failure_kind=n_fail, errors=n_errs, parsed_json=parsed, canonical_json=canonical)

    primary_ids = batch.primary_unit_ids
    ro_set = set(batch.readonly_unit_ids)
    need_unit_ids = {r for need in resolved_needs for r in need['source_refs']}
    context_ids = {uid for mc in canonical['more_context'] for uid in mc['unit_ids']}
    cont = canonical['continuation']
    pending_ids = set(cont['pending_unit_ids']) if cont else set()
    same_unit_cont = bool(cont and cont.get('same_unit'))

    ok_cov, c_fail, c_errs, no_search_list = _expand_no_search_e1(primary_ids, ro_set, canonical['no_search_ids'])

    if not ok_cov:
        return ValidationOutcome(valid=False, failure_kind=c_fail, errors=c_errs, parsed_json=parsed, canonical_json=canonical)

    no_search_set = set(no_search_list)
    both_need_and_no = need_unit_ids & no_search_set
    if both_need_and_no:
        return ValidationOutcome(
            valid=False,
            failure_kind='contradictory_coverage',
            errors=[f'Units marked both search_needed and no_search_needed: {sorted(both_need_and_no)}'],
            parsed_json=parsed,
            canonical_json=canonical,
        )
    both_ctx_and_no = context_ids & no_search_set
    if both_ctx_and_no:
        return ValidationOutcome(
            valid=False,
            failure_kind='contradictory_coverage',
            errors=[f'Units marked both more_context and no_search_needed: {sorted(both_ctx_and_no)}'],
            parsed_json=parsed,
            canonical_json=canonical,
        )
    both_pend_and_no = pending_ids & no_search_set
    if both_pend_and_no:
        return ValidationOutcome(
            valid=False,
            failure_kind='contradictory_coverage',
            errors=[f'Units marked both pending_continuation and no_search_needed: {sorted(both_pend_and_no)}'],
            parsed_json=parsed,
            canonical_json=canonical,
        )

    # Disallow pending_ids overlapping need_unit_ids unless same_unit continuation is declared for next_unit_id
    overlap_need_pend = need_unit_ids & pending_ids
    if overlap_need_pend:
        if not (same_unit_cont and overlap_need_pend == {cont['next_unit_id']}):
            return ValidationOutcome(
                valid=False,
                failure_kind='contradictory_coverage',
                errors=[f'pending_unit_ids overlaps needs without same_unit continuation cursor: {sorted(overlap_need_pend)}'],
                parsed_json=parsed,
                canonical_json=canonical,
            )

    covered_union = need_unit_ids | no_search_set | context_ids | pending_ids
    missing = [uid for uid in primary_ids if uid not in covered_union]
    if missing:
        return ValidationOutcome(
            valid=False,
            failure_kind='missing_coverage',
            errors=[f'Missing explicit coverage for primary units: {missing}'],
            parsed_json=parsed,
            canonical_json=canonical,
        )

    # Track byte-level coverage per unit (distinguishing partial anchors vs full-unit vs explicit remaining_no_search)
    partial_unit_warnings: list[str] = []
    explicit_negative_subspans: list[dict[str, Any]] = []
    unit_by_id = {u.source_unit_id: u for u in batch.primary_units}
    pos_spans_by_uid: dict[str, list[list[int]]] = {}
    rem_ns_by_uid: dict[str, bool] = {}

    for need in resolved_needs:
        for anc in need['resolved_anchors']:
            uid = anc['source_unit_id']
            pos_spans_by_uid.setdefault(uid, []).append(anc['span_bytes'])
            if need.get('remaining_no_search'):
                rem_ns_by_uid[uid] = True

    for uid, spans in pos_spans_by_uid.items():
        u = unit_by_id[uid]
        u_pos = intersect_intervals(spans, [[u.byte_start, u.byte_end]])
        rem = subtract_intervals([[u.byte_start, u.byte_end]], u_pos)
        rem_subst = [r for r in rem if raw_bytes[r[0]:r[1]].strip()]
        if rem_subst:
            if rem_ns_by_uid.get(uid):
                for ra, rb in rem:
                    explicit_negative_subspans.append({
                        'source_unit_id': uid,
                        'paragraph_handle': u.paragraph_handle,
                        'span_bytes': [ra, rb],
                        'provenance': 'explicit_remaining_no_search',
                    })
            else:
                partial_unit_warnings.append(uid)

    if same_unit_cont and any(n['anchor_resolution_mode']=='full_unit_ref'
            and cont['next_unit_id'] in n['source_refs'] for n in resolved_needs):
        return ValidationOutcome(False,'ambiguous_anchor',['Null anchor cannot finalize an open same-unit continuation'],
            parsed_json=parsed,canonical_json=canonical)

    partial_cont_ids = sorted(need_unit_ids & pending_ids) if same_unit_cont else []
    fully_assessed_ids = [
        u for u in primary_ids
        if u in (need_unit_ids | no_search_set) and u not in partial_cont_ids and u not in partial_unit_warnings
    ]

    coverage_summary = {
        'architecture': 'E',
        'e_variant': variant,
        'status': canonical['status'],
        'primary_unit_ids': primary_ids,
        'search_needed_ids': [u for u in primary_ids if u in need_unit_ids],
        'no_search_needed_ids': [u for u in primary_ids if u in no_search_set],
        'needs_more_context_ids': [u for u in primary_ids if u in context_ids],
        'pending_continuation_ids': [u for u in primary_ids if u in pending_ids],
        'partially_assessed_continuation_ids': partial_cont_ids,
        'explicit_negative_subspans': explicit_negative_subspans,
        'explicit_coverage_ratio': round(len(covered_union) / len(primary_ids), 4),
        'fully_assessed_ids': fully_assessed_ids,
        'partial_unit_anchor_units': sorted(set(partial_unit_warnings)),
        'completion_semantics': (
            'explicit_full_unit_coverage'
            if canonical['status'] == 'complete' and not partial_unit_warnings
            else 'explicit_partial_unit_coverage' if canonical['status'] == 'complete'
            else 'partial_batch_coverage'
        ),
    }

    return ValidationOutcome(
        valid=True,
        failure_kind=None,
        errors=[],
        parsed_json=parsed,
        canonical_json=canonical,
        resolved_needs=resolved_needs,
        coverage_summary=coverage_summary,
    )
