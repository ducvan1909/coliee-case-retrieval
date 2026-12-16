"""Label-free, host-only passage budget simulations; no runtime integration."""
from copy import deepcopy
from dataclasses import asdict, dataclass
from math import floor

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.context_manager_v2.shortlist_policy import (
    BaselineShortlist, select_offline_shortlist)
from pipeline_v2.reviews.cm4_quality_r2_3.expansion_policy import (
    bind_scored_pool, select_expansion)

CONFIG = {'experimental_hit_cap': 20, 'demand_group_cap': 20, 'epsilon': 1e-12,
          'threshold': .985, 'variants': ['r24a', 'r24b', 'r24c'],
          'normalization': 'within_search_query_minmax',
          'proximity': '1/(1+abs(z-t))', 'demand': 'sum(first20groups proximity/cost)',
          'concentration': 'sum(((z+epsilon)/sum(z+epsilon))**2)',
          'weight_ab': 'D', 'weight_c': 'D*(1-C)',
          'sequential_quota': 'floor(available_surplus*W/(1+W))',
          'foresight_priority': 'W/(1+added_hit_cost)',
          'tradeoff': 'saturated_seed_remove_worst_best_rank_group_add_best_nonB0_once'}

POST_REVIEW_KEYS = frozenset({'gold', 'prediction', 'verdict', 'citation_relation',
    'citation_edges', 'pair_traces', 'tp', 'fp', 'fn', 'usage', 'cost_usd'})


def validate_pre_review_input(value):
    """Reject post-Review dictionary keys, preserving literal source strings."""
    if isinstance(value, dict):
        if any(isinstance(key, str) and key.lower() in POST_REVIEW_KEYS for key in value):
            raise HarnessError('Post-Review data is not a valid budget input')
        for item in value.values():
            validate_pre_review_input(item)
    elif isinstance(value, (list, tuple)):
        for item in value:
            validate_pre_review_input(item)


@dataclass(frozen=True)
class QueryInput:
    bound_baseline: object
    pool: object
    event_seq: int
    binding: str


@dataclass(frozen=True)
class BudgetSelection:
    seed: BaselineShortlist
    added_groups: list
    trace: dict
    status: str


def _hash(value):
    try:
        return fingerprint(value)
    except (TypeError, ValueError):
        raise HarnessError('Invalid budget binding data') from None


def build_query_input(bound_baseline, pool, *, scope, event_seq):
    validate_pre_review_input(asdict(bound_baseline))
    validate_pre_review_input(asdict(pool))
    # select_expansion validates the explicit pool envelope before any fallback.
    select_expansion(bound_baseline, pool, scope=scope)
    if type(event_seq) is not int or event_seq < 1:
        raise HarnessError('Invalid search query sequence')
    value = {'baseline': asdict(bound_baseline), 'pool': asdict(pool), 'event_seq': event_seq}
    return QueryInput(deepcopy(bound_baseline), deepcopy(pool), event_seq, _hash(value))


def _validate(query):
    if type(query) is not QueryInput:
        raise HarnessError('Invalid budget search query input')
    expected = build_query_input(query.bound_baseline, query.pool,
                                 scope=query.bound_baseline.scope, event_seq=query.event_seq)
    if query.binding != expected.binding:
        raise HarnessError('Budget search query binding changed')


def _variant(variant):
    if type(variant) is not str or variant not in CONFIG['variants']:
        raise HarnessError('Invalid budget variant')


def _parts(query):
    _validate(query)
    bound = query.bound_baseline
    scope = bound.scope
    baseline = select_offline_shortlist(bound, scope=scope)
    seed = select_offline_shortlist(bound, scope=scope, policy='b4a_p1')
    rows = query.pool.passages
    scores = [row['score'] for row in rows]
    if (bound.review_limit != 10 or not scores or min(scores) == max(scores)):
        return baseline, seed, [], 0., 0.
    # Scaling first avoids overflow in max-min for finite extreme scores.
    scale = max(1., max(abs(score) for score in scores))
    scaled = [score/scale for score in scores]
    low, high = min(scaled), max(scaled)
    normalized = [(score-low)/(high-low) for score in scaled]
    threshold = min(1., max(0., (CONFIG['threshold']/scale-low)/(high-low)))
    weights = [z+CONFIG['epsilon'] for z in normalized]
    total = sum(weights)
    concentration = sum((weight/total)**2 for weight in weights)
    seed_cases = set(seed.candidate_case_ids)
    b0_cases = set(baseline.candidate_case_ids)
    ranks = {row['hit_ref']: rank for rank, row in enumerate(rows, 1)}
    groups, handled = [], set()
    for rank, row in enumerate(rows, 1):
        case = row['case_id']
        if case in seed_cases or case in handled:
            continue
        handled.add(case)
        restored = case in b0_cases
        hits = ([hit for hit in baseline.hits if hit['case_id'] == case] if restored else [row])
        group = {'kind': 'RESTORED_B0' if restored else 'NEW_CANDIDATE',
                 'candidate_case': case, 'hits': deepcopy(hits),
                 'source_ranks': [ranks[hit['hit_ref']] for hit in hits], 'cost': len(hits),
                 'proximity': 1/(1+abs(normalized[rank-1]-threshold)),
                 'read_permission': 'HISTORICAL_B0' if restored else 'UNKNOWN'}
        group['binding'] = _hash({'scope': asdict(scope), 'pool_binding': query.pool.binding, 'group': group})
        groups.append(group)
    demand = sum(group['proximity']/group['cost'] for group in groups[:CONFIG['demand_group_cap']])
    return baseline, seed, groups, demand, concentration


def _group_key(group, seen, variant):
    rank = min(group['source_ranks'])
    tail = (rank, group['hits'][0]['hit_ref'], group['candidate_case'])
    if variant == 'r24a':
        return tail
    if variant == 'r24b':
        return (group['candidate_case'] in seen, *tail)
    return (group['candidate_case'] in seen, -group['proximity'], *tail)


def _weight(demand, concentration, variant):
    return demand*(1-concentration) if variant == 'r24c' else demand


def _state_binding(state):
    return _hash({'config': CONFIG, 'state': {key: value for key, value in state.items() if key != 'binding'}})


def sequential_step(query_input, checkpoint=None, *, variant='r24a'):
    """Decide only the current search query using current B0 plus past bank.

    Checkpoints are host snapshots, not writer locks: rollback prevention beyond
    a supplied prefix requires the caller to retain the latest checkpoint hash.
    """
    _variant(variant)
    baseline, seed, groups, demand, concentration = _parts(query_input)
    scope = query_input.bound_baseline.scope
    if checkpoint is None:
        state = {'run_id': scope.run_id, 'query_case_id': scope.query_case_id, 'variant': variant,
                 'processed': [], 'cumulative_b0': 0, 'spent': 0, 'bank': 0,
                 'seen_candidate_cases': [], 'prefix_hash': _hash([])}
    else:
        state = deepcopy(checkpoint)
        if (type(state) is not dict or state.get('binding') != _state_binding(state)
                or state.get('run_id') != scope.run_id or state.get('query_case_id') != scope.query_case_id
                or state.get('variant') != variant):
            raise HarnessError('Budget checkpoint binding changed')
        if (any(type(state.get(key)) is not int or state[key] < 0
                for key in ('cumulative_b0', 'spent', 'bank'))
                or state['cumulative_b0']-state['spent'] != state['bank']):
            raise HarnessError('Invalid budget checkpoint balance')
    processed = state['processed']
    if (any(entry['search_query_id'] == scope.search_query_id for entry in processed)
            or processed and query_input.event_seq <= processed[-1]['event_seq']):
        raise HarnessError('Search query is not a new ordered prefix')
    seen = set(state['seen_candidate_cases']) | set(seed.candidate_case_ids)
    bank_before = state['bank']
    available = bank_before + len(baseline.hits) - len(seed.hits)
    weight = _weight(demand, concentration, variant)
    quota = min(CONFIG['experimental_hit_cap']-len(seed.hits), floor(available*weight/(1+weight)))
    added, cost = [], 0
    for group in sorted(groups, key=lambda group: _group_key(group, seen, variant)):
        if group['cost'] <= quota-cost:
            added.append(deepcopy(group)); cost += group['cost']; seen.add(group['candidate_case'])
    consumed = len(seed.hits)+cost
    state['cumulative_b0'] += len(baseline.hits)
    state['spent'] += consumed
    state['bank'] = state['cumulative_b0']-state['spent']
    state['seen_candidate_cases'] = sorted(seen)
    entry = {'search_query_id': scope.search_query_id, 'event_seq': query_input.event_seq,
             'input_binding': query_input.binding}
    state['processed'].append(entry)
    state['prefix_hash'] = _hash([state['prefix_hash'], entry])
    state['binding'] = _state_binding(state)
    trace = {'bank_before': bank_before, 'b0_hits': len(baseline.hits), 'seed_hits': len(seed.hits),
             'available_surplus': available, 'quota': quota, 'demand': demand, 'concentration': concentration,
             'weight': weight, 'added_hit_cost': cost, 'selected_hits': consumed,
             'cumulative_b0': state['cumulative_b0'], 'cumulative_spent': state['spent'], 'bank_after': state['bank']}
    return BudgetSelection(seed, added, trace, 'SIMULATED_SEQUENTIAL'), state


def allocate_foresight(query_inputs, *, variant='r24a'):
    """Reserve all seeds then allocate one query case's global B0 budget."""
    _variant(variant)
    if not query_inputs:
        return []
    parts = [_parts(query) for query in query_inputs]
    scopes = [query.bound_baseline.scope for query in query_inputs]
    if (len({(scope.run_id, scope.query_case_id) for scope in scopes}) != 1
            or len({scope.search_query_id for scope in scopes}) != len(scopes)
            or any(a.event_seq >= b.event_seq for a, b in zip(query_inputs, query_inputs[1:]))):
        raise HarnessError('Invalid foresight query case scope or order')
    budget = sum(len(part[0].hits) for part in parts)
    reserved = sum(len(part[1].hits) for part in parts)
    remaining = budget-reserved
    seen = {case for part in parts for case in part[1].candidate_case_ids}
    added = [[] for _ in parts]; costs = [0 for _ in parts]
    pending = [deepcopy(part[2]) for part in parts]
    while remaining:
        choices = []
        for index, (_, seed, _, demand, concentration) in enumerate(parts):
            limit = min(remaining, CONFIG['experimental_hit_cap']-len(seed.hits)-costs[index])
            fitting = [group for group in pending[index] if group['cost'] <= limit]
            if fitting:
                group = min(fitting, key=lambda group: _group_key(group, seen, variant))
                choices.append((-_weight(demand, concentration, variant)/(1+costs[index]), index, group))
        if not choices:
            break
        _, index, group = min(choices, key=lambda choice: (choice[0], choice[1]))
        pending[index].remove(group); added[index].append(group)
        costs[index] += group['cost']; remaining -= group['cost']; seen.add(group['candidate_case'])
    return [BudgetSelection(part[1], added[index],
            {'b0_hits': len(part[0].hits), 'seed_hits': len(part[1].hits), 'added_hit_cost': costs[index],
             'selected_hits': len(part[1].hits)+costs[index], 'query_case_budget': budget,
             'reserved_seed_hits': reserved, 'query_case_spent': budget-remaining,
             'query_case_remaining': remaining, 'demand': part[3], 'concentration': part[4],
             'weight': _weight(part[3], part[4], variant)}, 'SIMULATED_FORESIGHT')
            for index, part in enumerate(parts)]


def measure_tradeoff(query_input):
    """Separate pre-delivery replacement measurement, never a sequential step."""
    baseline, seed, groups, _, _ = _parts(query_input)
    result = {'status': 'NOT_SATURATED', 'removed_refs': [], 'removed_hits': [], 'added_groups': [],
              'retained_hits': deepcopy(seed.hits), 'eligible_positive_gate': False}
    if len(seed.hits) != 10 or len(baseline.hits) != 10:
        return result
    candidates = [group for group in groups if group['kind'] == 'NEW_CANDIDATE']
    if not candidates:
        result['status'] = 'NO_NEW_CANDIDATE'
        return result
    grouped = {case: [hit for hit in seed.hits if hit['case_id'] == case] for case in seed.candidate_case_ids}
    removed_case = max(grouped, key=lambda case: (min(hit['rank'] for hit in grouped[case]), case))
    group = min(candidates, key=lambda group: _group_key(group, set(), 'r24a'))
    removed = grouped[removed_case]
    if group['cost'] > len(removed):
        result['status'] = 'GROUP_DOES_NOT_FIT'
        return result
    result.update(status='SIMULATED_TRADEOFF', removed_refs=[hit['hit_ref'] for hit in removed],
                  removed_hits=deepcopy(removed), added_groups=[deepcopy(group)],
                  retained_hits=deepcopy([hit for hit in seed.hits if hit['case_id'] != removed_case]))
    return result
