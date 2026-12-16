"""Pure baseline candidate selection and passage evidence selection.

Inputs are the validated scored passages for one search query. Score and
preparation validation remain the responsibility of DualSearch.finish.
"""

from copy import deepcopy
from dataclasses import dataclass


@dataclass(frozen=True)
class BaselineShortlist:
    ranked_passages: list
    hits: list
    candidate_case_ids: tuple
    evidence_hit_refs_by_candidate: dict


def select_baseline_shortlist(scored_passages, *, review_limit):
    """Select Top K passages, then candidate cases in first-hit order.

    The passage limit is deliberately applied before candidate deduplication.
    Evidence refs include only selected hits, in their global passage order;
    they never borrow passages from another search query or below the cutoff.
    All passage fields are preserved and the caller's rows are untouched.
    """
    ranked_passages = sorted(deepcopy(scored_passages),
                             key=lambda row: (-row['score'], row['case_rank'], row['hit_ref']))
    hits = [{**row, 'rank': rank}
            for rank, row in enumerate(ranked_passages[:review_limit], 1)]
    evidence = {}
    for hit in hits:
        evidence.setdefault(hit['case_id'], []).append(hit['hit_ref'])
    return BaselineShortlist(
        ranked_passages=ranked_passages,
        hits=hits,
        candidate_case_ids=tuple(evidence),
        evidence_hit_refs_by_candidate={case: tuple(refs) for case, refs in evidence.items()},
    )


# These adapters are host-only offline APIs, never part of a ToolResult.
from dataclasses import asdict
from hashlib import sha256
from math import isfinite

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint


@dataclass(frozen=True)
class ShortlistScope:
    run_id: str
    query_case_id: str
    search_query_id: str
    preparation_binding: str


@dataclass(frozen=True)
class BoundBaselineShortlist:
    baseline: BaselineShortlist
    scope: ShortlistScope
    review_limit: int
    binding: str


def _validate_scope(scope):
    if (type(scope) is not ShortlistScope
            or any(type(value) is not str or not value.strip() for value in asdict(scope).values())):
        raise HarnessError('Invalid shortlist host scope')


def _validate_baseline(baseline, scope, review_limit):
    if (type(baseline) is not BaselineShortlist or type(review_limit) is not int
            or review_limit < 1 or type(baseline.ranked_passages) is not list
            or type(baseline.hits) is not list or type(baseline.candidate_case_ids) is not tuple
            or type(baseline.evidence_hit_refs_by_candidate) is not dict):
        raise HarnessError('Invalid baseline shortlist')
    refs = set()
    sources = {}
    for row in baseline.ranked_passages:
        if type(row) is not dict:
            raise HarnessError('Invalid baseline passage')
        case = row.get('case_id')
        digest = row.get('source_hash')
        span = row.get('span_bytes')
        score = row.get('score')
        ref = row.get('hit_ref')
        if (type(case) is not str or not case.strip() or case == scope.query_case_id
                or type(digest) is not str or len(digest) != 64
                or any(c not in '0123456789abcdef' for c in digest)
                or type(span) is not list or len(span) != 2
                or any(type(n) is not int for n in span) or not 0 <= span[0] < span[1]
                or type(score) not in (int, float) or not isfinite(score)
                or type(row.get('case_rank')) is not int or row['case_rank'] < 1
                or type(ref) is not str or ref != fingerprint([case, digest, span]) or ref in refs):
            raise HarnessError('Invalid baseline passage')
        refs.add(ref)
        if case in sources and sources[case] != digest:
            raise HarnessError('Conflicting candidate case source')
        sources[case] = digest
        open_ref = row.get('open_ref')
        if (type(open_ref) is not dict or open_ref.get('case_id') != case
                or open_ref.get('source_hash') != digest):
            raise HarnessError('Invalid baseline passage source')
        origins = row.get('origins')
        if (type(origins) is not list or any(
                type(origin) is not dict or type(origin.get('open_ref')) is not dict
                or origin['open_ref'].get('case_id') != case
                or origin['open_ref'].get('source_hash') != digest for origin in origins)):
            raise HarnessError('Invalid baseline passage origins')
        if 'preview' in row:
            preview = row['preview']
            if type(preview) is not dict or type(preview.get('text')) is not str:
                raise HarnessError('Invalid baseline passage preview')
            preview_span = preview.get('span_bytes')
            encoded = preview['text'].encode('utf-8')
            if (type(preview_span) is not list or len(preview_span) != 2
                    or any(type(n) is not int for n in preview_span)
                    or not span[0] <= preview_span[0] < preview_span[1] <= span[1]
                    or preview_span[1] - preview_span[0] != len(encoded)
                    or preview.get('text_sha256') != sha256(encoded).hexdigest()):
                raise HarnessError('Invalid baseline passage preview')
        for key, expected in (('run_id', scope.run_id), ('query_case_id', scope.query_case_id),
                              ('search_query_id', scope.search_query_id),
                              ('preparation_binding', scope.preparation_binding)):
            if key in row and row[key] != expected:
                raise HarnessError('Baseline passage host scope changed')
    expected = select_baseline_shortlist(baseline.ranked_passages, review_limit=review_limit)
    if baseline != expected or fingerprint(asdict(baseline)) != fingerprint(asdict(expected)):
        raise HarnessError('Baseline shortlist is inconsistent')


def _baseline_binding(baseline, scope, review_limit):
    try:
        return fingerprint({'scope': asdict(scope), 'review_limit': review_limit,
                            'baseline': asdict(baseline)})
    except (TypeError, ValueError):
        raise HarnessError('Invalid baseline shortlist binding data') from None


def bind_baseline_shortlist(baseline, *, scope, review_limit):
    """Validate and copy a B0 result under an explicit host-attested scope.

    R1 rows do not carry search query identity. The host must attest their origin
    at this boundary; this digest detects subsequent mutation or scope mixing,
    not dishonest pre-binding attribution. Raw source bytes are unavailable here,
    so spans and source hashes are checked structurally, not against source text.
    """
    _validate_scope(scope)
    _validate_baseline(baseline, scope, review_limit)
    baseline = deepcopy(baseline)
    return BoundBaselineShortlist(baseline, scope, review_limit,
                                  _baseline_binding(baseline, scope, review_limit))


def select_p1_evidence(bound_baseline, retained_candidate_case_ids, *, scope):
    """Keep every B0 hit of retained candidate cases, with original ranks.

    Retained IDs specify membership only: output always follows B0 order. The
    complete ranking remains host diagnostics; no below-cutoff passage is added
    to hits. Keeping every candidate case reproduces the complete B0 result.
    """
    _validate_scope(scope)
    if (type(bound_baseline) is not BoundBaselineShortlist or bound_baseline.scope != scope
            or bound_baseline.binding != _baseline_binding(
                bound_baseline.baseline, bound_baseline.scope, bound_baseline.review_limit)):
        raise HarnessError('Baseline shortlist binding changed')
    baseline = bound_baseline.baseline
    _validate_baseline(baseline, scope, bound_baseline.review_limit)
    if (type(retained_candidate_case_ids) not in (list, tuple)
            or any(type(case) is not str for case in retained_candidate_case_ids)
            or len(set(retained_candidate_case_ids)) != len(retained_candidate_case_ids)
            or any(case not in baseline.candidate_case_ids for case in retained_candidate_case_ids)):
        raise HarnessError('Invalid retained candidate cases')
    retained = set(retained_candidate_case_ids)
    hits = deepcopy([hit for hit in baseline.hits if hit['case_id'] in retained])
    evidence = {}
    for hit in hits:
        evidence.setdefault(hit['case_id'], []).append(hit['hit_ref'])
    return BaselineShortlist(deepcopy(baseline.ranked_passages), hits, tuple(evidence),
                             {case: tuple(refs) for case, refs in evidence.items()})


def select_offline_shortlist(bound_baseline, *, scope, policy='b0'):
    """Select B0, or explicitly opt into B4a + P1 for offline experiments.

    B4a considers only the B0 Top 10 passages: keep the first three when
    available, then stop at the first score below 0.985. Candidate selection is
    followed by P1 against the original B0, preserving every B0 hit of retained
    candidate cases. Custom limits and equal-score distributions keep B0.
    Validation always precedes fallback; no invalid score is silently dropped.
    This API is not connected to campaign configuration or model payloads.
    """
    if (type(bound_baseline) is not BoundBaselineShortlist
            or type(bound_baseline.baseline) is not BaselineShortlist):
        raise HarnessError('Invalid offline baseline shortlist')
    baseline = select_p1_evidence(
        bound_baseline, bound_baseline.baseline.candidate_case_ids, scope=scope)
    if type(policy) is not str or policy not in ('b0', 'b4a_p1'):
        raise HarnessError('Invalid offline shortlist policy')
    if policy == 'b0' or bound_baseline.review_limit != 10:
        return baseline
    scores = [row['score'] for row in baseline.ranked_passages]
    if not scores or all(score == scores[0] for score in scores):
        return baseline
    selected = []
    for index, hit in enumerate(baseline.hits[:10]):
        if index >= 3 and hit['score'] < 0.985:
            break
        selected.append(hit)
    retained = tuple(dict.fromkeys(hit['case_id'] for hit in selected))
    return select_p1_evidence(bound_baseline, retained, scope=scope)
