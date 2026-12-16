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
