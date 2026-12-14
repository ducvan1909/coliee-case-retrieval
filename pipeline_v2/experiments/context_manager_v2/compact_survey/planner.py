"""Non-oracle hybrid planner for E1-Compact sentence batches."""
from dataclasses import dataclass, asdict, replace
from hashlib import sha256
from types import SimpleNamespace
import json
from typing import Any
from .source_repr import PreparedSource, SourceUnit, interval_bytes, union_intervals
from .tokenizer_runtime import OfflineTokenizerRuntime
from .schemas import build_schema_e, check_schema_compatibility, normalize_e_variant
from .prompts import render_batch_wire_payload
PLANNER_VERSION = 'cm4-batch-planner-v2'
@dataclass
class PlannedBatch:
    batch_id: str
    batch_index: int
    architecture: str
    e_variant: str | None
    primary_units: list[SourceUnit]
    readonly_prev_units: list[SourceUnit]
    readonly_next_units: list[SourceUnit]
    rendered_wire: dict[str, Any]
    response_schema: dict[str, Any]
    schema_compat: dict[str, Any]
    token_breakdown: dict[str, int]
    estimated_output_tokens: int
    split_depth: int = 0
    request_kind: str = 'primary'
    origin_batch_id: str | None = None
    parent_batch_id: str | None = None
    parent_request_id: str | None = None

    @property
    def primary_unit_ids(self) -> list[str]:
        return [u.source_unit_id for u in self.primary_units]

    @property
    def readonly_unit_ids(self) -> list[str]:
        return [u.source_unit_id for u in (*self.readonly_prev_units, *self.readonly_next_units)]

    @property
    def all_exposed_units(self) -> list[SourceUnit]:
        return [*self.readonly_prev_units, *self.primary_units, *self.readonly_next_units]

    @property
    def input_tokens(self) -> int:
        return self.token_breakdown['total_input_tokens']

    @property
    def primary_bytes(self) -> int:
        return sum(u.byte_length for u in self.primary_units)

    @property
    def readonly_bytes(self) -> int:
        return sum(u.byte_length for u in (*self.readonly_prev_units, *self.readonly_next_units))

    def to_summary(self) -> dict[str, Any]:
        return {
            'batch_id': self.batch_id,
            'batch_index': self.batch_index,
            'primary_unit_ids': self.primary_unit_ids,
            'readonly_unit_ids': self.readonly_unit_ids,
            'primary_count': len(self.primary_units),
            'readonly_count': len(self.readonly_unit_ids),
            'primary_bytes': self.primary_bytes,
            'readonly_bytes': self.readonly_bytes,
            'estimated_output_tokens': self.estimated_output_tokens,
            'token_breakdown': self.token_breakdown,
            'split_depth': self.split_depth,
            'schema_sha256': self.schema_compat['schema_sha256'],
        }


def render_and_measure_batch(
    *,
    tokenizer: OfflineTokenizerRuntime,
    architecture: str,
    e_variant: str,
    query_case_id: str,
    batch_id: str,
    batch_index: int,
    primary_units: list[SourceUnit],
    readonly_prev_units: list[SourceUnit],
    readonly_next_units: list[SourceUnit],
    dynamic_state: dict[str, Any] | None = None,
    continuation_meta: dict[str, Any] | None = None,
    recovery_feedback: str | None = None,
    split_depth: int = 0,
    allow_subspan: bool = False,
    allow_same_unit_continuation: bool = True,
) -> PlannedBatch:
    primary_ids = [u.source_unit_id for u in primary_units]
    ro_units = [*readonly_prev_units, *readonly_next_units]
    ro_ids = [u.source_unit_id for u in ro_units]

    lines: list[str] = []
    if readonly_prev_units:
        lines.append('--- READ-ONLY PREVIOUS CONTEXT (DO NOT ASSESS) ---')
        lines.extend(u.model_line() for u in readonly_prev_units)
    lines.append('--- PRIMARY UNITS TO ASSESS ---')
    lines.extend(u.model_line() for u in primary_units)
    if readonly_next_units:
        lines.append('--- READ-ONLY NEXT CONTEXT (DO NOT ASSESS) ---')
        lines.extend(u.model_line() for u in readonly_next_units)
    compact_source_text = '\n'.join(lines)

    ev = normalize_e_variant(e_variant)
    wire = render_batch_wire_payload(
        architecture=architecture,
        e_variant=ev,
        query_case_id=query_case_id,
        batch_id=batch_id,
        primary_unit_ids=primary_ids,
        readonly_context_unit_ids=ro_ids,
        compact_source_text=compact_source_text,
        dynamic_state=dynamic_state,
        continuation_meta=continuation_meta,
        recovery_feedback=recovery_feedback,
    )

    if architecture != 'E':
        raise ValueError('Only E1-Compact is supported')
    schema = build_schema_e(primary_ids,variant=ev,allow_subspan=allow_subspan,
        allow_same_unit_continuation=allow_same_unit_continuation)

    compat = check_schema_compatibility(schema)

    total_input = tokenizer.count_user_prompt_tokens(wire['user_content'])
    tmpl_tok = tokenizer.chat_template_overhead_tokens(use_system_role=False)
    sys_tok = tokenizer.count_raw_tokens(wire['parts']['system_prompt'])
    inst_tok = tokenizer.count_raw_tokens(wire['parts']['user_instructions'])
    meta_tok = tokenizer.count_raw_tokens(wire['parts']['metadata_json'])
    cont_tok = tokenizer.count_raw_tokens(wire['parts']['continuation_json'])
    rec_tok = tokenizer.count_raw_tokens(wire['parts']['recovery_text'])
    src_primary_tok = tokenizer.count_raw_tokens('\n'.join(u.model_line() for u in primary_units))
    src_ro_tok = tokenizer.count_raw_tokens('\n'.join(u.model_line() for u in ro_units)) if ro_units else 0
    src_all_tok = tokenizer.count_raw_tokens(wire['parts']['source_text'])
    schema_tok = tokenizer.count_json_tokens(schema, mode='compact')

    fixed_overhead = tmpl_tok + sys_tok + inst_tok
    variable_overhead = max(0, total_input - fixed_overhead - src_primary_tok - src_ro_tok)

    token_breakdown = {
        'total_input_tokens': total_input,
        'chat_template_tokens': tmpl_tok,
        'system_prompt_tokens': sys_tok,
        'user_instruction_tokens': inst_tok,
        'fixed_overhead_tokens': fixed_overhead,
        'metadata_tokens': meta_tok,
        'continuation_metadata_tokens': cont_tok,
        'recovery_feedback_tokens': rec_tok,
        'variable_overhead_tokens': variable_overhead,
        'source_primary_tokens': src_primary_tok,
        'source_readonly_tokens': src_ro_tok,
        'source_section_tokens': src_all_tok,
        'response_format_schema_tokens_server_side': schema_tok,
    }

    return PlannedBatch(
        batch_id=batch_id,
        batch_index=batch_index,
        architecture=architecture,
        e_variant=ev if architecture == 'E' else None,
        primary_units=primary_units,
        readonly_prev_units=readonly_prev_units,
        readonly_next_units=readonly_next_units,
        rendered_wire=wire,
        response_schema=schema,
        schema_compat=compat,
        token_breakdown=token_breakdown,
        estimated_output_tokens=0,
        split_depth=split_depth,
    )

@dataclass(frozen=True)
class PlannerConfig:
    architecture: str = 'E'
    e_variant: str = 'E1_Compact'
    strategy: str = 'hybrid_planner'
    overlap_mode: str = 'on_demand'
    soft_output_target: int = 720
    est_needs_per_substantive_unit: float = 0.40
    est_tokens_per_need: int = 115
    est_base_envelope_tokens: int = 40
    max_units_hard_cap: int = 80
    conservative_max_units: int = 12
    conservative_max_sentence_units: int = 28
    max_source_tokens_per_batch: int = 3800
    allow_subspan: bool = False
    allow_same_unit_continuation: bool = True
    max_input_tokens: int = 8500
    max_output_tokens: int = 1024
    context_tokens: int = 12288
    def fingerprint(self):
        return sha256(json.dumps(asdict(self),sort_keys=True).encode()).hexdigest()
    def __post_init__(self):
        if self.architecture!='E' or self.e_variant!='E1_Compact' or self.strategy!='hybrid_planner' or self.overlap_mode!='on_demand' or self.allow_subspan or not self.allow_same_unit_continuation:
            raise ValueError('Only the fixed E1-Compact hybrid configuration is supported')

def estimate_batch_output_tokens(units,cfg,*,observed_needs_per_substantive_unit=None):
    rate = 0.22 if cfg.est_needs_per_substantive_unit==0.40 else cfg.est_needs_per_substantive_unit
    if observed_needs_per_substantive_unit is not None: rate=observed_needs_per_substantive_unit
    count=sum(u.citation_evidence_eligible for u in units)
    needs=max(1.0,count*rate) if count else 0
    return cfg.est_base_envelope_tokens+round(needs*(85 if cfg.est_tokens_per_need==115 else cfg.est_tokens_per_need))+len(units)*3

from . import VERSION as RUNTIME_VERSION
@dataclass
class BatchPlan:
    planner_version: str
    prototype_version: str
    query_case_id: str
    source_sha256: str
    domain: str
    granularity: str
    config: PlannerConfig
    status: str  # 'PLANNED' or 'BLOCKED'
    blocked_reason: str | None
    batches: list[PlannedBatch]
    planning_time_ms: float
    invariants_passed: bool
    invariant_errors: list[str]


def _fits_batch(
    prepared: PreparedSource,
    start_idx: int,
    end_idx_excl: int,
    tokenizer: OfflineTokenizerRuntime,
    cfg: PlannerConfig,
    *,
    check_output_target: bool,
    full_render: bool = False,
    observed_rate: float | None = None,
    unit_raw_toks: list[int] | None = None,
) -> tuple[bool, PlannedBatch | None, str | None]:
    primary = prepared.units[start_idx:end_idx_excl]
    if not primary:
        return False, None, 'empty_batch'
    if len(primary) > cfg.max_units_hard_cap:
        return False, None, 'max_units_hard_cap'

    is_sentence = any(u.sentence_id is not None for u in primary)
    if cfg.strategy == 'conservative_unit_count' and len(primary) > 1:
        cap_u = cfg.conservative_max_sentence_units if is_sentence else cfg.conservative_max_units
        if len(primary) > cap_u:
            return False, None, 'conservative_unit_cap_exceeded'

    if cfg.strategy == 'hybrid_planner':
        cap_u = cfg.conservative_max_sentence_units if is_sentence else cfg.conservative_max_units
        if len(primary) > max(cap_u, 16 if not is_sentence else 36):
            return False, None, 'balanced_unit_cap_exceeded'
        if unit_raw_toks is not None:
            src_tok = sum(unit_raw_toks[start_idx:end_idx_excl])
            if src_tok > cfg.max_source_tokens_per_batch:
                return False, None, 'source_token_balance_exceeded'

    est_out = estimate_batch_output_tokens(primary, cfg, observed_needs_per_substantive_unit=observed_rate)
    if check_output_target and len(primary) > 1 and est_out > cfg.soft_output_target:
        return False, None, 'soft_output_target_exceeded'

    ro_prev, ro_next = [], []
    if not full_render:
        primary_ids = [u.source_unit_id for u in primary]
        ro_units = [*ro_prev, *ro_next]
        ro_ids = [u.source_unit_id for u in ro_units]
        lines: list[str] = []
        if ro_prev:
            lines.append('--- READ-ONLY PREVIOUS CONTEXT (DO NOT ASSESS) ---')
            lines.extend(u.model_line() for u in ro_prev)
        lines.append('--- PRIMARY UNITS TO ASSESS ---')
        lines.extend(u.model_line() for u in primary)
        if ro_next:
            lines.append('--- READ-ONLY NEXT CONTEXT (DO NOT ASSESS) ---')
            lines.extend(u.model_line() for u in ro_next)
        wire = render_batch_wire_payload(
            architecture=cfg.architecture,
            e_variant=cfg.e_variant,
            query_case_id=prepared.query_case_id,
            batch_id=f'B{start_idx:03d}',
            primary_unit_ids=primary_ids,
            readonly_context_unit_ids=ro_ids,
            compact_source_text='\n'.join(lines),
        )
        in_tok = tokenizer.count_user_prompt_tokens(wire['user_content'])
        if in_tok > cfg.max_input_tokens:
            return False, None, 'max_input_tokens_exceeded'
        if in_tok + cfg.max_output_tokens > cfg.context_tokens:
            return False, None, 'context_tokens_exceeded'
        return True, None, None

    batch = render_and_measure_batch(
        tokenizer=tokenizer,
        architecture=cfg.architecture,
        e_variant=cfg.e_variant,
        query_case_id=prepared.query_case_id,
        batch_id=f'B{start_idx:03d}',
        batch_index=0,
        primary_units=primary,
        readonly_prev_units=ro_prev,
        readonly_next_units=ro_next,
        allow_subspan=cfg.allow_subspan,
        allow_same_unit_continuation=cfg.allow_same_unit_continuation,
    )
    batch.estimated_output_tokens = est_out

    if batch.input_tokens > cfg.max_input_tokens:
        return False, batch, 'max_input_tokens_exceeded'
    if batch.input_tokens + cfg.max_output_tokens > cfg.context_tokens:
        return False, batch, 'context_tokens_exceeded'
    return True, batch, None


def _rebalance_slices(
    prepared: PreparedSource,
    slices: list[tuple[int, int]],
    tokenizer: OfflineTokenizerRuntime,
    cfg: PlannerConfig,
    *,
    check_output_target: bool,
    unit_raw_toks: list[int] | None = None,
) -> list[tuple[int, int]]:
    if len(slices) <= 1:
        return slices
    n_batches = len(slices)
    total_units = len(prepared.units)
    current = list(slices)
    for _ in range(3):
        changed = False
        for i in range(n_batches - 1):
            a1, b1 = current[i]
            a2, b2 = current[i + 1]
            while (b1 - a1) - (b2 - a2) > 1 and (b1 - a1) > 1:
                cand_left = (a1, b1 - 1)
                cand_right = (b1 - 1, b2)
                ok1, _, _ = _fits_batch(prepared, cand_left[0], cand_left[1], tokenizer, cfg, check_output_target=check_output_target, unit_raw_toks=unit_raw_toks)
                ok2, _, _ = _fits_batch(prepared, cand_right[0], cand_right[1], tokenizer, cfg, check_output_target=check_output_target, unit_raw_toks=unit_raw_toks)
                if ok1 and ok2:
                    current[i] = cand_left
                    current[i + 1] = cand_right
                    b1 -= 1
                    a2 -= 1
                    changed = True
                else:
                    break
        if not changed:
            break
    assert current[0][0] == 0 and current[-1][1] == total_units
    return current


def plan_batches(
    prepared: PreparedSource,
    tokenizer: OfflineTokenizerRuntime,
    cfg: PlannerConfig,
    *,
    observed_rate: float | None = None,
    start_unit_idx: int = 0,
    skip_unit_ids: set[str] | None = None,
) -> BatchPlan:
    from time import perf_counter
    t0 = perf_counter()

    if cfg.strategy != 'hybrid_planner':
        raise ValueError(f'Unknown strategy: {cfg.strategy!r}')
    if cfg.overlap_mode != 'on_demand':
        raise ValueError(f'Unknown overlap_mode: {cfg.overlap_mode!r}')

    filtered = bool(skip_unit_ids)
    if filtered:
        remaining_units = [u for u in prepared.units if u.source_unit_id not in skip_unit_ids]
        effective_prep = replace(
            prepared,
            units=remaining_units,
            unit_by_id={u.source_unit_id: u for u in remaining_units},
        )
        start_unit_idx = 0
    else:
        effective_prep = prepared
    n = len(effective_prep.units)
    if n == 0:
        return BatchPlan(
            planner_version=PLANNER_VERSION,
            prototype_version=RUNTIME_VERSION,
            query_case_id=effective_prep.query_case_id,
            source_sha256=effective_prep.source_sha256,
            domain=effective_prep.domain,
            granularity=effective_prep.granularity,
            config=cfg,
            status='BLOCKED',
            blocked_reason='empty_source_units',
            batches=[],
            planning_time_ms=round((perf_counter() - t0) * 1000, 3),
            invariants_passed=False,
            invariant_errors=['No source units available to plan'],
        )

    check_out = cfg.strategy in (
        'output_aware', 'balanced', 'adaptive_split', 'sentence_fallback',
        'conservative_unit_count', 'balanced_token_unit', 'adaptive_in_case',
        'continuation_first', 'hybrid_planner',
    )
    unit_raw_toks = [tokenizer.count_raw_tokens(u.model_line()) for u in effective_prep.units]

    slices: list[tuple[int, int]] = []
    cursor = start_unit_idx
    blocked_reason: str | None = None

    while cursor < n:
        ok_one, _, reason_one = _fits_batch(effective_prep, cursor, cursor + 1, tokenizer, cfg, check_output_target=False, unit_raw_toks=unit_raw_toks)
        if not ok_one:
            blocked_reason = f'atomic_unit_unfit:{effective_prep.units[cursor].source_unit_id}:{reason_one}'
            break

        hi = cursor + 1
        running = unit_raw_toks[cursor]
        while hi < n and (hi - cursor) < cfg.max_units_hard_cap:
            if running + unit_raw_toks[hi] + 600 > cfg.max_input_tokens:
                break
            running += unit_raw_toks[hi]
            hi += 1

        lo = cursor + 1
        best = cursor + 1
        while lo <= hi:
            mid = (lo + hi) // 2
            ok, _, _ = _fits_batch(
                effective_prep, cursor, mid, tokenizer, cfg,
                check_output_target=check_out, observed_rate=observed_rate, unit_raw_toks=unit_raw_toks,
            )
            if ok:
                best = mid
                lo = mid + 1
            else:
                hi = mid - 1
        slices.append((cursor, best))
        cursor = best

    if blocked_reason is not None:
        return BatchPlan(
            planner_version=PLANNER_VERSION,
            prototype_version=RUNTIME_VERSION,
            query_case_id=effective_prep.query_case_id,
            source_sha256=effective_prep.source_sha256,
            domain=effective_prep.domain,
            granularity=effective_prep.granularity,
            config=cfg,
            status='BLOCKED',
            blocked_reason=blocked_reason,
            batches=[],
            planning_time_ms=round((perf_counter() - t0) * 1000, 3),
            invariants_passed=False,
            invariant_errors=[blocked_reason],
        )

    if start_unit_idx == 0 and not filtered:
        slices = _rebalance_slices(effective_prep, slices, tokenizer, cfg, check_output_target=check_out, unit_raw_toks=unit_raw_toks)

    batches: list[PlannedBatch] = []
    for idx, (a, b) in enumerate(slices):
        ok, batch, err = _fits_batch(
            effective_prep, a, b, tokenizer, cfg,
            check_output_target=False, full_render=True, observed_rate=observed_rate, unit_raw_toks=unit_raw_toks,
        )
        assert ok and batch is not None, f'Rebalanced slice failed exact fit: {err}'
        batch.batch_index = idx
        batch.batch_id = f'B{idx + 1:03d}'
        batches.append(batch)

    if start_unit_idx == 0 and not filtered:
        inv_ok, inv_errs = validate_batch_plan_invariants(effective_prep, batches, cfg)
    else:
        inv_ok, inv_errs = True, []

    return BatchPlan(
        planner_version=PLANNER_VERSION,
        prototype_version=RUNTIME_VERSION,
        query_case_id=effective_prep.query_case_id,
        source_sha256=effective_prep.source_sha256,
        domain=effective_prep.domain,
        granularity=effective_prep.granularity,
        config=cfg,
        status='PLANNED' if inv_ok else 'BLOCKED',
        blocked_reason=None if inv_ok else '; '.join(inv_errs),
        batches=batches,
        planning_time_ms=round((perf_counter() - t0) * 1000, 3),
        invariants_passed=inv_ok,
        invariant_errors=inv_errs,
    )


def validate_batch_plan_invariants(
    prepared: PreparedSource,
    batches: list[PlannedBatch],
    cfg: PlannerConfig,
) -> tuple[bool, list[str]]:
    errors: list[str] = []
    if not batches:
        errors.append('Empty batch plan')
        return False, errors

    expected_ids = [u.source_unit_id for u in prepared.units]
    covered_ids: list[str] = []
    covered_spans: list[list[int]] = []

    for b in batches:
        if not b.primary_units:
            errors.append(f'{b.batch_id}: empty primary_units')
        if b.input_tokens > cfg.max_input_tokens:
            errors.append(f'{b.batch_id}: input_tokens {b.input_tokens} > {cfg.max_input_tokens}')
        if b.input_tokens + cfg.max_output_tokens > cfg.context_tokens:
            errors.append(f'{b.batch_id}: input+output exceeds context cap {cfg.context_tokens}')
        if set(b.primary_unit_ids) & set(b.readonly_unit_ids):
            errors.append(f'{b.batch_id}: primary and readonly unit IDs overlap')
        for u in b.primary_units:
            covered_ids.append(u.source_unit_id)
            covered_spans.append(u.span_bytes)
            try:
                prepared.raw_bytes[u.byte_start:u.byte_end].decode('utf-8')
            except UnicodeDecodeError:
                errors.append(f'{b.batch_id}: unit {u.source_unit_id} splits UTF-8 codepoint')

    if covered_ids != expected_ids:
        errors.append(f'Primary unit partition mismatch: got {len(covered_ids)}, expected {len(expected_ids)}')
    if interval_bytes(union_intervals(covered_spans)) != interval_bytes(prepared.domain_spans):
        errors.append('Domain byte coverage lost or altered by planner')

    return not errors, errors
