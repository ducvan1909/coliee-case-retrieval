"""Pre-Review offline expansion; no model payloads or access receipts."""
from copy import deepcopy
from dataclasses import asdict, dataclass

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.context_manager_v2.shortlist_policy import (
    BaselineShortlist, ShortlistScope, select_offline_shortlist,
)


@dataclass(frozen=True)
class BoundScoredPool:
    scope: ShortlistScope
    passages: list
    binding: str


@dataclass(frozen=True)
class ExpansionSelection:
    seed: BaselineShortlist
    new_hits: list
    new_hit_source_ranks: tuple
    free_slots: int
    status: str


def _digest(scope, passages):
    try:
        return fingerprint({'scope': asdict(scope), 'passages': passages})
    except (TypeError, ValueError):
        raise HarnessError('Invalid scored pool binding data') from None


def bind_scored_pool(bound_baseline, passages, *, scope):
    """Bind explicit pre-cut scored rows under the same host-attested scope.

    Validation reuses R2.2 without weakening invalid-score rejection. The complete
    ranking and Top 10 must agree with B0. This is host provenance attestation,
    not verification of raw source bytes or permission to read new passages.
    """
    baseline = select_offline_shortlist(bound_baseline, scope=scope)
    if type(passages) is not list:
        raise HarnessError('Invalid scored pool')
    if (passages != baseline.ranked_passages
            or _digest(scope, passages) != _digest(scope, baseline.ranked_passages)):
        raise HarnessError('Scored pool differs from baseline ranking')
    if (len({row['case_id'] for row in passages}) > 50
            or any(row['case_rank'] > 50 for row in passages)):
        raise HarnessError('Scored pool exceeds candidate case limit')
    for rank, row in enumerate(passages, 1):
        if 'rank' in row and (type(row['rank']) is not int or row['rank'] != rank):
            raise HarnessError('Scored pool source rank changed')
    copied = deepcopy(passages)
    return BoundScoredPool(scope, copied, _digest(scope, copied))


def select_expansion(bound_baseline, pool, *, scope, variant='add_one'):
    """Preserve B4a + P1 and add best passages of cases absent from all B0.

    New hits remain separate, unchanged host rows. Their original full-pool
    ranks are reported separately; no preview, ref or receipt is invented.
    """
    baseline = select_offline_shortlist(bound_baseline, scope=scope)
    seed = select_offline_shortlist(bound_baseline, scope=scope, policy='b4a_p1')
    if (type(pool) is not BoundScoredPool or pool.scope != scope
            or pool.binding != _digest(pool.scope, pool.passages)):
        raise HarnessError('Scored pool binding changed')
    bind_scored_pool(bound_baseline, pool.passages, scope=scope)
    if type(variant) is not str or variant not in ('add_one', 'fill_slots'):
        raise HarnessError('Invalid expansion variant')
    free_slots = max(0, 10 - len(seed.hits))
    scores = [row['score'] for row in pool.passages]
    if (bound_baseline.review_limit != 10 or not scores
            or all(score == scores[0] for score in scores)):
        return ExpansionSelection(seed, [], (), free_slots, 'BASELINE_FALLBACK')
    if not free_slots:
        return ExpansionSelection(seed, [], (), 0, 'NO_FREE_SLOTS')
    capacity = min(free_slots, 1) if variant == 'add_one' else free_slots
    seen = set(baseline.candidate_case_ids)
    new_hits, source_ranks = [], []
    for rank, row in enumerate(pool.passages[10:], 11):
        case = row['case_id']
        if case in seen:
            continue
        seen.add(case)
        new_hits.append(deepcopy(row))
        source_ranks.append(rank)
        if len(new_hits) == capacity:
            break
    return ExpansionSelection(seed, new_hits, tuple(source_ranks), free_slots,
                              'SELECTED' if new_hits else 'NO_NEW_CANDIDATE')
