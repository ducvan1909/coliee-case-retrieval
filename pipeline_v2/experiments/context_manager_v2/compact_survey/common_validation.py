"""Shared response parsing, anchor resolution, canonical normalization, and semantic validation helpers."""
from dataclasses import dataclass, field
import json
from typing import Any

from pipeline_v2.experiments.context_manager_v2.anchor_quote import (
    _normalized_text,
    _typographic_text,
)
from .coverage_contract import resolve_unit_anchor_span_with_trailing_ws
from .planner import PlannedBatch
from .schemas import normalize_e_variant, validate_response_against_schema
from .source_repr import SourceUnit
from .tokenizer_runtime import OfflineTokenizerRuntime


@dataclass
class ValidationOutcome:
    valid: bool
    failure_kind: str | None  # None | 'malformed_json' | 'empty_response' | 'truncated_length' | 'output_cap_exceeded' | 'schema_invalid' | 'invalid_source_ref' | 'evidence_mismatch' | 'ambiguous_anchor' | 'missing_coverage' | 'contradictory_coverage' | 'duplicate_result' | 'stale_revision' | 'embedding_budget_exceeded' | 'invalid_continuation'
    errors: list[str] = field(default_factory=list)
    parsed_json: dict[str, Any] | None = None
    canonical_json: dict[str, Any] | None = None
    resolved_needs: list[dict[str, Any]] = field(default_factory=list)
    coverage_summary: dict[str, Any] = field(default_factory=dict)


def canonicalize_parsed_response(parsed: dict[str, Any], *, e_variant: str | None) -> dict[str, Any]:
    """Normalize E1-Compact short keys into canonical internal keys."""
    ev = normalize_e_variant(e_variant or 'E1_Compact')
    if ev != 'E1_Compact':
        return parsed

    norm_needs: list[dict[str, Any]] = []
    for n in parsed.get('needs', []):
        item: dict[str, Any] = {
            'source_refs': list(n['refs']),
            'anchor_quote': n.get('anc'),
            'issue': n.get('iss') or '',
            'proposition': n.get('prop') or '',
            'attribution': n['attr'],
            'reason_code': n['rc'],
            'sufficient_for_search': bool(n['ok']),
            'retrieval_query': n.get('rq', ''),
            'citation_clues': list(n.get('clues', [])),
        }
        norm_needs.append(item)

    norm_mc = [
        {
            'unit_ids': list(m['ids']),
            'direction': m['dir'],
            'missing_context': m['why'],
        }
        for m in parsed.get('mc', [])
    ]
    cont = parsed.get('cont')
    norm_cont = (
        {
            'next_unit_id': cont['next_id'],
            'pending_unit_ids': list(cont['pending_ids']),
            'same_unit': bool(cont.get('same_unit', False)),
            'note': cont.get('note', ''),
        }
        if cont is not None
        else None
    )
    return {
        'schema_version': f'canonical:{ev}',
        'status': parsed['st'],
        'needs': norm_needs,
        'no_search_ids': list(parsed.get('ns', [])),
        'more_context': norm_mc,
        'continuation': norm_cont,
    }


def parse_model_reply_json(
    raw_text: str | None,
    *,
    finish_reason: str = 'stop',
    reported_output_tokens: int | None = None,
    output_cap: int = 1024,
    tokenizer: OfflineTokenizerRuntime | None = None,
) -> tuple[dict[str, Any] | None, str | None, list[str]]:
    """Parse raw model text strictly; reject empty, truncated, or over-cap responses."""
    if finish_reason == 'length':
        return None, 'truncated_length', ['Model response terminated with finish_reason=length']
    if raw_text is None or not str(raw_text).strip():
        return None, 'empty_response', ['Empty model response']

    actual_tokens = (
        reported_output_tokens
        if reported_output_tokens is not None
        else (tokenizer.count_raw_tokens(raw_text) if tokenizer is not None else None)
    )
    if actual_tokens is not None and actual_tokens > output_cap:
        return None, 'output_cap_exceeded', [f'Serialized output tokens {actual_tokens} exceed output_cap {output_cap}']

    try:
        parsed = json.loads(raw_text)
    except (ValueError, TypeError) as exc:
        return None, 'malformed_json', [f'JSON parse error: {exc}']

    if not isinstance(parsed, dict):
        return None, 'schema_invalid', ['Top-level JSON value must be an object']

    return parsed, None, []


def resolve_anchor_in_units(
    anchor_quote: str,
    referenced_units: list[SourceUnit],
    raw_bytes: bytes,
    *,
    extend_trailing_ws: bool = False,
) -> tuple[bool, list[dict[str, Any]], str | None]:
    """Resolve an anchor_quote strictly against the referenced primary units only.

    Never guesses or auto-picks the first match when multiple occurrences exist.
    """
    q = anchor_quote.strip()
    if not q:
        return False, [], 'Blank anchor_quote'

    def _find_in_unit(unit: SourceUnit, norm_fn) -> list[dict[str, Any]]:
        unit_text = raw_bytes[unit.byte_start:unit.byte_end].decode('utf-8')
        if norm_fn is None:
            sought = q
            haystack = unit_text
            bounds = list(range(len(unit_text) + 1))
        else:
            sought = norm_fn(q)[0].strip()
            haystack, bounds = norm_fn(unit_text)
        if not sought:
            return []
        hits = []
        pos = haystack.find(sought)
        while pos >= 0:
            c_start = bounds[pos]
            c_end = bounds[pos + len(sought)]
            b_start = unit.byte_start + len(unit_text[:c_start].encode('utf-8'))
            b_end = unit.byte_start + len(unit_text[:c_end].encode('utf-8'))
            if extend_trailing_ws:
                b_start, b_end = resolve_unit_anchor_span_with_trailing_ws(unit, [b_start, b_end], raw_bytes)
            hits.append({
                'source_unit_id': unit.source_unit_id,
                'paragraph_handle': unit.paragraph_handle,
                'span_bytes': [b_start, b_end],
                'text': raw_bytes[b_start:b_end].decode('utf-8'),
            })
            pos = haystack.find(sought, pos + 1)
        return hits

    for norm_fn in (None, _normalized_text):
        all_hits: list[dict[str, Any]] = []
        for u in referenced_units:
            all_hits.extend(_find_in_unit(u, norm_fn))
        if len(all_hits) == 1:
            return True, all_hits, None
        if len(all_hits) > 1:
            return False, all_hits, f'Ambiguous anchor_quote ({len(all_hits)} matches in referenced units)'

    if len(referenced_units)>1:
        ordered=sorted(referenced_units,key=lambda u:u.byte_start)
        if all(a.byte_end==b.byte_start for a,b in zip(ordered,ordered[1:])):
            base,end=ordered[0].byte_start,ordered[-1].byte_end
            text=raw_bytes[base:end].decode('utf-8')
            for normalize in (None,_normalized_text):
                hay,bounds=normalize(text) if normalize else (text,list(range(len(text)+1)))
                sought=normalize(q)[0].strip() if normalize else q
                hits=[]
                pos=hay.find(sought)
                while pos>=0:
                    left=base+len(text[:bounds[pos]].encode('utf-8'))
                    right=base+len(text[:bounds[pos+len(sought)]].encode('utf-8'))
                    hits.append((left,right))
                    pos=hay.find(sought,pos+1)
                if len(hits)>1:
                    return False, [], 'Ambiguous anchor_quote across referenced primary units'
                if hits:
                    left,right=hits[0]
                    spans=[]
                    for unit in ordered:
                        a,b=max(left,unit.byte_start),min(right,unit.byte_end)
                        if a<b:
                            if extend_trailing_ws:
                                a,b=resolve_unit_anchor_span_with_trailing_ws(unit,[a,b],raw_bytes)
                            spans.append({'source_unit_id':unit.source_unit_id,'paragraph_handle':unit.paragraph_handle,
                                'span_bytes':[a,b],'text':raw_bytes[a:b].decode('utf-8')})
                    return True,spans,None

    return False, [], 'anchor_quote does not match verbatim text of referenced primary units'


def validate_needs_list(
    batch: PlannedBatch,
    needs: list[dict[str, Any]],
    raw_bytes: bytes,
    tokenizer: OfflineTokenizerRuntime,
    *,
    seen_need_signatures: set[str] | None = None,
    require_rq: bool = True,
    extend_trailing_ws: bool = True,
) -> tuple[bool, str | None, list[str], list[dict[str, Any]]]:
    """Validate source_refs membership, anchor/subspan resolution, embedding query budget, and duplicates."""
    primary_map = {u.source_unit_id: u for u in batch.primary_units}
    ro_ids = set(batch.readonly_unit_ids)
    resolved_list: list[dict[str, Any]] = []
    local_sigs: set[str] = set()

    # Count how many needs reference each single unit to detect unanchored multi-need ambiguity
    single_unit_need_counts: dict[str, int] = {}
    for need in needs:
        refs = need.get('source_refs', [])
        for ref in refs:
            single_unit_need_counts[ref] = single_unit_need_counts.get(ref, 0) + 1

    for need in needs:
        refs=need.get('source_refs',[])
        if need.get('anchor_quote') is None and (not refs or any(single_unit_need_counts.get(ref,0)>1 for ref in refs)):
            return False, 'ambiguous_anchor', ['Null anchor requires every referenced primary sentence to be exclusive to one need'], []

    for idx, need in enumerate(needs):
        refs = need.get('source_refs', [])
        if not refs:
            return False, 'schema_invalid', [f'need[{idx}]: empty source_refs'], []
        if len(set(refs)) != len(refs):
            return False, 'duplicate_result', [f'need[{idx}]: duplicate unit ID in source_refs'], []

        for r in refs:
            if r in ro_ids:
                return False, 'invalid_source_ref', [f'need[{idx}]: references read-only context unit {r!r}'], []
            if r not in primary_map:
                return False, 'invalid_source_ref', [f'need[{idx}]: unit {r!r} not in primary_unit_ids'], []

        ref_units = [primary_map[r] for r in refs]
        anc_quote = need.get('anchor_quote')

        for u in ref_units:
            if not 0 <= u.byte_start < u.byte_end <= len(raw_bytes) or u.source_sha256 != __import__('hashlib').sha256(raw_bytes).hexdigest() or u.original_text_sha256 != __import__('hashlib').sha256(raw_bytes[u.byte_start:u.byte_end]).hexdigest() or raw_bytes[u.byte_start:u.byte_end].decode('utf-8') != u.text:
                return False, 'evidence_mismatch', ['Source identity/hash mismatch'], []

        if anc_quote is None:
            # Null anchor_quote is ONLY valid when referencing whole sentence unit(s) with unambiguous 1-need mapping
            if any(u.sentence_id is None for u in ref_units):
                return False, 'evidence_mismatch', [
                    f'need[{idx}]: null anchor_quote is forbidden on paragraph-level unit {refs}'
                ], []
            if any(single_unit_need_counts.get(r, 0) > 1 for r in refs):
                return False, 'ambiguous_anchor', [
                    f'need[{idx}]: multiple needs sharing {refs} require explicit anchor_quote disambiguation'
                ], []
            anchor_hits = [
                {
                    'source_unit_id': u.source_unit_id,
                    'paragraph_handle': u.paragraph_handle,
                    'span_bytes': [u.byte_start, u.byte_end],
                    'text': raw_bytes[u.byte_start:u.byte_end].decode('utf-8'),
                }
                for u in ref_units
            ]
            anchor_mode = 'full_unit_ref'
        else:
            ok_anchor, anchor_hits, anchor_err = resolve_anchor_in_units(
                anc_quote,
                ref_units,
                raw_bytes,
                extend_trailing_ws=extend_trailing_ws,
            )
            if not ok_anchor:
                fail_k = 'ambiguous_anchor' if (anchor_err and 'Ambiguous' in anchor_err) else 'anchor_not_found'
                detail = f'need[{idx}]: {anchor_err}'
                if fail_k == 'anchor_not_found':
                    detail += f'; copy exact verbatim characters from {refs} (including punctuation/quotes), or set anc=null if referencing exclusive whole sentence unit(s)'
                return False, fail_k, [detail], []
            if {hit['source_unit_id'] for hit in anchor_hits} != set(refs):
                return False, 'anchor_coverage_mismatch', [
                    f'need[{idx}]: anchor_quote did not match every unit in refs {refs}; set anc=null when referencing whole exclusive sentence unit(s), or ensure anc matches all refs'
                ], []
            anchor_mode = 'verbatim_quote'

        ref_text_joined = ' '.join(raw_bytes[u.byte_start:u.byte_end].decode('utf-8') for u in ref_units)
        for clue in need.get('citation_clues', []):
            if clue.strip() and clue.strip() not in ref_text_joined:
                if _normalized_text(clue)[0].strip() not in _normalized_text(ref_text_joined)[0]:
                    return False, 'evidence_mismatch', [f'need[{idx}]: citation_clue {clue!r} not observed in referenced text'], []

        rq = (need.get('retrieval_query') or '').strip()
        if require_rq:
            if not rq:
                return False, 'schema_invalid', [f'need[{idx}]: missing retrieval_query'], []
            emb = tokenizer.embedding_query_budget(rq)
            if not emb['accepted']:
                return False, 'embedding_budget_exceeded', [
                    f"need[{idx}]: retrieval_query uses {emb['input_tokens']} > {emb['max_tokens']} embedding tokens"
                ], []
        else:
            emb = {'input_tokens': 0, 'max_tokens': tokenizer.caps.embedding_max_tokens, 'accepted': True, 'deferred_to_downstream': True}

        # Deterministic deduplication signature across span + attribution + reason + rq (or anchor if minimal)
        sig = json.dumps(
            {
                'spans': sorted(h['span_bytes'] for h in anchor_hits),
                'attr': need['attribution'],
                'rc': need['reason_code'],
                'rq': rq.lower(),
                'issue': (need.get('issue') or '').strip().lower(),
                'anc': (anc_quote or '').strip().lower(),
            },
            sort_keys=True,
        )
        if seen_need_signatures is not None and sig in seen_need_signatures:
            return False, 'duplicate_result', [f'need[{idx}]: duplicate need matches prior_response on same span/query'], []
        if sig in local_sigs:
            return False, 'duplicate_result', [f'need[{idx}]: duplicate need on same span/query'], []
        local_sigs.add(sig)

        resolved_list.append({
            **need,
            'anchor_resolution_mode': anchor_mode,
            'resolved_anchors': anchor_hits,
            'embedding_query_budget': emb,
            'batch_id': batch.batch_id,
            'signature': sig,
        })

    return True, None, [], resolved_list


def validate_schema_and_continuation(
    batch: PlannedBatch,
    parsed: dict[str, Any],
    canonical: dict[str, Any] | None = None,
) -> tuple[bool, str | None, list[str]]:
    ok_schema, schema_errs = validate_response_against_schema(parsed, batch.response_schema)
    if not ok_schema:
        return False, 'schema_invalid', schema_errs

    can = canonical if canonical is not None else canonicalize_parsed_response(parsed, e_variant=batch.e_variant)
    primary_set = set(batch.primary_unit_ids)
    ro_set = set(batch.readonly_unit_ids)
    status = can['status']
    more_ctx = can['more_context']
    cont = can['continuation']

    for idx, mc in enumerate(more_ctx):
        for uid in mc['unit_ids']:
            if uid in ro_set:
                return False, 'invalid_source_ref', [f'more_context[{idx}]: read-only unit {uid!r} cannot be requested as primary']
            if uid not in primary_set:
                return False, 'invalid_source_ref', [f'more_context[{idx}]: unknown/out-of-batch unit {uid!r}']

    if status == 'complete':
        if cont is not None:
            return False, 'invalid_continuation', ['status=complete must have continuation=null']
        if more_ctx:
            return False, 'missing_coverage', ['status=complete cannot have unresolved more_context requests']
    elif status == 'context_required':
        if not more_ctx:
            return False, 'schema_invalid', ['status=context_required requires nonempty more_context']
    elif status == 'continuation_required':
        if cont is None:
            return False, 'invalid_continuation', ['status=continuation_required requires non-null continuation']
        if cont['next_unit_id'] not in primary_set:
            return False, 'invalid_source_ref', [f"continuation.next_unit_id {cont['next_unit_id']!r} not in primary_unit_ids"]
        for uid in cont['pending_unit_ids']:
            if uid not in primary_set:
                return False, 'invalid_source_ref', [f'continuation.pending_unit_ids {uid!r} not in primary_unit_ids']
        if cont['next_unit_id'] not in cont['pending_unit_ids']:
            return False, 'invalid_continuation', ['continuation.next_unit_id must belong to pending_unit_ids']

    return True, None, []
