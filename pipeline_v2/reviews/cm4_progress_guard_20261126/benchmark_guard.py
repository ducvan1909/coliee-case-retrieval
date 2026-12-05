"""Offline host benchmark; no Engine, transport, tokenizer or provider calls.

Streaming replay keeps RunState and the query index, discarding unrelated
history indexes. Timed samples start after replay and keep the old guard code.
"""
import argparse
from collections import Counter, defaultdict
from copy import deepcopy
import importlib.util
import json
import pickle
from pathlib import Path
import sqlite3
import sys
from time import perf_counter
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
OUT = Path(__file__).resolve().parent
RUN = ROOT / 'cache/cm4-dual-review-replay-021095-final-20261125'
PACKAGE = 'pipeline_v2.experiments.context_manager_v2'


def old_module(name):
    spec = importlib.util.spec_from_file_location(
        PACKAGE + '._guard_benchmark_old_' + name,
        OUT / 'baseline_source' / (name + '.py'))
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def save_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n',
                    encoding='utf-8')


def prepare():
    from pipeline_v2.agent_harness.ledger import RunState
    baseline = old_module('live')
    runtime_mod = old_module('runtime_snapshot')
    runtime = runtime_mod.RuntimeSnapshot(None)
    runtime.valid = True
    guard = baseline.LoopGuard()
    state = runtime.state
    context = {'mode': 'query', 'stage': 'ready', 'candidate_id': None, 'offset': 0}
    guard.observe(state, context)
    db = sqlite3.connect(f'file:{(RUN / "session/events.sqlite3").as_posix()}?mode=ro', uri=True)
    targets = [(345, 'early'), (1725, 'middle'), (3447, 'late')]
    boundary_outcomes = []
    captured = set()
    started = perf_counter()
    for seq, record in db.execute('SELECT seq,record FROM events ORDER BY seq'):
        event = json.loads(record)
        event['seq'] = seq  # Ledger.read() supplies the SQLite row key.
        state.apply(deepcopy(event))
        runtime._index(event)
        runtime.outcomes.clear()  # only benchmark progress/queries, not the full audit API
        if event.get('cm_context'):
            context = event['cm_context']
        boundary = (event['kind'] == 'action_result' or
                    event['kind'] == 'request_result' and event.get('cm_tool_repair'))
        if boundary:
            outcome = guard.observe(state, context)
            boundary_outcomes.append({'seq': seq, 'outcome': outcome})
            for threshold, label in targets:
                if seq >= threshold and label not in captured:
                    data = {'seq': seq, 'label': label, 'state': state,
                            'context': context, 'queries': runtime.queries,
                            'guard_state_after_boundary': guard.__dict__,
                            'request_id': event.get('request_id'),
                            'action_id': event.get('action_id')}
                    with (OUT / (label + '.pickle')).open('wb') as stream:
                        pickle.dump(data, stream, protocol=pickle.HIGHEST_PROTOCOL)
                    print('captured', label, seq, len(state.catalog), flush=True)
                    captured.add(label)
        if seq % 500 == 0:
            print('replayed', seq, flush=True)
    db.close()
    assert len(captured) == 3
    save_json(OUT / 'baseline_replay_outcomes.json', {
        'events': seq, 'boundaries': boundary_outcomes,
        'final_prediction': (state.final or {}).get('prediction'),
        'final_state': state.snapshot(),
        'replay_elapsed_seconds': perf_counter() - started,
        'limits': 'Streaming RunState/index replay, not provider/Engine execution. '
                  'Baseline guard observes direct RunState here; timed samples use StateView.'})


def baseline(repeats, labels=('early', 'middle', 'late')):
    baseline = old_module('live')
    query_review = old_module('query_review')
    runtime_mod = old_module('runtime_snapshot')
    path = OUT / 'baseline_benchmark.json'
    results = ([row for row in json.loads(path.read_text(encoding='utf8')) if row['label'] not in labels]
               if path.exists() else [])
    for label in labels:
        with (OUT / (label + '.pickle')).open('rb') as stream:
            sample = pickle.load(stream)
        state = sample['state']
        for repetition in range(repeats):
            counts, times = Counter(), defaultdict(float)
            rt = SimpleNamespace(state=state, generation=1, valid=True,
                                 queries=sample['queries'])

            class MeasuredView(runtime_mod.StateView):
                def __getattr__(self, name):
                    started = perf_counter()
                    result = super().__getattr__(name)
                    times[name] += (perf_counter() - started) * 1000
                    counts[name] += 1
                    return result

            started = perf_counter()
            view = MeasuredView(rt)
            context = deepcopy(sample['context'])
            acquisition_ms = (perf_counter() - started) * 1000
            guard = baseline.LoopGuard()
            guard.__dict__.update(deepcopy(sample['guard_state_after_boundary']))
            started = perf_counter()
            outcome = guard.observe(view, context)
            observe_ms = (perf_counter() - started) * 1000
            started = perf_counter()
            log = runtime_mod.EventLog(rt)
            queries = query_review.queries(log, context)
            queries_ms = (perf_counter() - started) * 1000
            started = perf_counter()
            usage = view.usage()
            usage_ms = (perf_counter() - started) * 1000
            row = {'event': 'progress_guard', 'query_review': queries, 'usage': usage,
                   'context': {k: context.get(k) for k in
                               ('need_id', 'candidate_id', 'stage', 'mode', 'offset')},
                   **outcome}
            from pipeline_v2.agent_harness.contracts import encode
            started = perf_counter()
            encoded = encode(row) + b'\n'
            console = json.dumps(row, ensure_ascii=False)
            serialize_ms = (perf_counter() - started) * 1000
            started = perf_counter()
            with (OUT / 'baseline_trace_sample.jsonl').open('ab') as stream:
                stream.write(encoded)
                stream.flush()
            write_ms = (perf_counter() - started) * 1000
            phases = {'state_and_context_ms': acquisition_ms,
                      'state_collection_copy_ms': sum(times.values()),
                      'progress_compute_excluding_copy_ms': observe_ms - sum(
                          v for k, v in times.items() if k != 'usage'),
                      'guard_observe_including_copy_ms': observe_ms,
                      'queries_and_conclusions_ms': queries_ms,
                      'usage_ms': usage_ms, 'trace_serialize_ms': serialize_ms,
                      'trace_write_ms': write_ms}
            results.append({'label': label, 'seq': sample['seq'], 'repetition': repetition,
                            'catalog_records': len(state.catalog),
                            'delivered_refs': len(state.delivered),
                            'assessments': len(state.assessments),
                            'queries': len(sample['queries']), 'phases': phases,
                            'collection_getter_calls': dict(counts),
                            'collection_copy_ms': dict(times),
                            'trace_bytes': len(encoded),
                            'total_ms': acquisition_ms + observe_ms + queries_ms + usage_ms + serialize_ms + write_ms,
                            'limits': 'Trace console serialization included; interactive console output time excluded. '
                                      'Input already replayed in RAM; no DB read/compile/provider work in timed region.'})
            save_json(OUT / 'baseline_benchmark.json', results)
            print(label, repetition, round(results[-1]['total_ms'], 3),
                  'catalog copies', counts['catalog'], flush=True)


def historical():
    costs, parts = defaultdict(list), defaultdict(float)
    progress_bytes = 0
    with (RUN / 'trace.jsonl').open('rb') as stream:
        for line in stream:
            row = json.loads(line)
            if row.get('event') == 'progress_guard':
                progress_bytes += len(line)
            if row.get('event') == 'timing_breakdown':
                scope = row['scope']
                costs[scope].append(row['elapsed_ms'])
                if scope == 'progress_guard':
                    for key, value in row['parts'].items():
                        parts[key] += value['exclusive_ms']
    save_json(OUT / 'historical_timings.json', {
        'scopes': {key: {'samples': len(v), 'total_ms': sum(v),
                         'first_ms': v[0], 'last_ms': v[-1]}
                   for key, v in costs.items()},
        'guard_exclusive_parts_ms': parts, 'progress_guard_trace_bytes': progress_bytes,
        'limitations': 'Historical profile cannot retrospectively separate its unmeasured copy/compute/serialization costs.'})
    print('historical guard', len(costs['progress_guard']), sum(costs['progress_guard']), flush=True)


def optimized(repeats):
    from pipeline_v2.experiments.context_manager_v2 import live, query_review
    from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot, StateView
    from pipeline_v2.agent_harness.contracts import encode
    results = []
    for label in ('early', 'middle', 'late'):
        with (OUT / (label + '.pickle')).open('rb') as stream:
            sample = pickle.load(stream)
        state = sample['state']
        runtime = RuntimeSnapshot(None)
        runtime.valid = True
        runtime.state, runtime.queries = state, sample['queries']
        runtime.requests = dict(state.requests)
        started = perf_counter()
        runtime._index_guard({'kind': 'run_created', 'initial_result': {'excerpts': list(state.catalog.values())}})
        runtime.requests['benchmark-delivery'] = {'excerpts': [], 'remaining_excerpts': [],
                                                  'current_payload_source_refs': list(state.delivered)}
        runtime._index_guard({'kind': 'request_result', 'request_id': 'benchmark-delivery', 'received_response': True})
        cache_init_ms = (perf_counter() - started) * 1000
        assert runtime.guard_observation() == old_module('live').substantive(state)
        for repetition in range(repeats):
            counts, times = Counter(), defaultdict(float)

            class MeasuredView(StateView):
                def __getattr__(self, name):
                    started = perf_counter()
                    result = super().__getattr__(name)
                    times[name] += (perf_counter() - started) * 1000
                    counts[name] += 1
                    return result

            guard = live.LoopGuard()
            guard.__dict__.update(deepcopy(sample['guard_state_after_boundary']))
            # A normal boundary has a prior trace checkpoint; measure delta and
            # checkpoint separately rather than charging startup to every action.
            cache = {}
            query_review.trace_queries(runtime.events, sample['context'], cache, checkpoint=True)
            affected = next((key for key, row in runtime.queries.items()
                             if row['need_id'] == sample['context'].get('need_id')),
                            next(iter(runtime.queries), None))
            if affected is not None:
                cache['signatures'].pop(affected, None)
            started = perf_counter()
            view = MeasuredView(runtime)
            context = deepcopy(sample['context'])
            observation = runtime.guard_observation()
            acquisition_ms = (perf_counter() - started) * 1000
            started = perf_counter()
            outcome = guard.observe(view, context, observation=observation)
            observe_ms = (perf_counter() - started) * 1000
            started = perf_counter()
            projection = query_review.trace_queries(runtime.events, context, cache)
            queries_ms = (perf_counter() - started) * 1000
            started = perf_counter()
            usage = view.usage()
            usage_ms = (perf_counter() - started) * 1000
            row = {'event': 'progress_guard', 'offline_benchmark': True,
                   'query_review': projection['queries'], 'query_review_kind': projection['kind'],
                   'query_review_counters': projection['counters'], 'usage': usage,
                   'context': {k: context.get(k) for k in
                               ('need_id', 'candidate_id', 'stage', 'mode', 'offset')}, **outcome}
            started = perf_counter()
            encoded = encode(row) + b'\n'
            console = json.dumps(row, ensure_ascii=False)
            serialize_ms = (perf_counter() - started) * 1000
            started = perf_counter()
            with (OUT / 'optimized_trace_sample.jsonl').open('ab') as stream:
                stream.write(encoded)
                stream.flush()
            write_ms = (perf_counter() - started) * 1000
            started = perf_counter()
            full = query_review.trace_queries(runtime.events, context, cache, checkpoint=True)
            full_encoded = encode({**row, 'query_review': full['queries'], 'query_review_kind': 'snapshot'})
            checkpoint_projection_and_serialize_ms = (perf_counter() - started) * 1000
            runtime._guard_assessments_dirty = True
            started = perf_counter()
            runtime.guard_observation()
            assessment_rebuild_and_copy_ms = (perf_counter() - started) * 1000
            phases = {'state_and_context_ms': acquisition_ms,
                      'state_collection_copy_ms': sum(times.values()),
                      'progress_compute_excluding_copy_ms': observe_ms - times.get('current_records', 0),
                      'guard_observe_including_copy_ms': observe_ms,
                      'queries_and_conclusions_ms': queries_ms,
                      'usage_ms': usage_ms, 'trace_serialize_ms': serialize_ms,
                      'trace_write_ms': write_ms}
            results.append({'label': label, 'seq': sample['seq'], 'repetition': repetition,
                            'catalog_records': len(state.catalog), 'delivered_refs': len(state.delivered),
                            'assessments': len(state.assessments), 'queries': len(sample['queries']),
                            'phases': phases, 'collection_getter_calls': dict(counts),
                            'collection_copy_ms': dict(times), 'trace_bytes': len(encoded),
                            'total_ms': acquisition_ms + observe_ms + queries_ms + usage_ms + serialize_ms + write_ms,
                            'cache_initialization_excluded_ms': cache_init_ms,
                            'checkpoint_projection_and_serialize_ms': checkpoint_projection_and_serialize_ms,
                            'assessment_rebuild_and_copy_ms': assessment_rebuild_and_copy_ms,
                            'checkpoint_trace_bytes': len(full_encoded),
                            'limits': 'Same frozen RunState/context/query-index as baseline. Warm progress projection and '
                                      'one affected query delta measured; full replay below measures dirty updates. '
                                      'Console output time excluded equally. Not a new model run.'})
            save_json(OUT / 'optimized_benchmark.json', results)
            print(label, repetition, round(results[-1]['total_ms'], 3), flush=True)


def differential():
    from pipeline_v2.experiments.context_manager_v2 import live, query_review
    from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot
    from pipeline_v2.agent_harness.contracts import encode
    from pipeline_v2.agent_harness.ledger import RunState
    old = old_module('live')
    oldq = old_module('query_review')
    runtime = RuntimeSnapshot(None)
    runtime.valid = True
    state = runtime.state
    legacy_guard, optimized_guard = old.LoopGuard(), live.LoopGuard()
    context = {'mode': 'query', 'stage': 'ready', 'candidate_id': None, 'offset': 0}
    legacy_guard.observe(state, context)
    optimized_guard.observe(state, context, observation=runtime.guard_observation())
    trace_cache, reconstructed = {}, {}
    bootstrap, observations, phases = [], [], defaultdict(float)
    model_started = False
    db = sqlite3.connect(f'file:{(RUN / "session/events.sqlite3").as_posix()}?mode=ro', uri=True)
    for seq, record in db.execute('SELECT seq,record FROM events ORDER BY seq'):
        event = json.loads(record)
        event['seq'] = seq
        state.apply(deepcopy(event))
        runtime._index(event)
        runtime.outcomes.clear()
        started = perf_counter()
        runtime._index_guard(event)
        phases['cache_maintenance_ms'] += (perf_counter() - started) * 1000
        if event.get('cm_context'):
            context = event['cm_context']
        for key in ('cm_auto_query_view', 'cm_auto_candidate_view'):
            context = {**context, **event.get(key, {})}
        # Exercise cache correctness even between action boundaries (admission,
        # failed receipts, received exposure and assessment invalidation).
        assert runtime.guard_observation() == old.substantive(state), ('cache', seq)
        boundary = (event['kind'] == 'action_result' or
                    event['kind'] == 'request_result' and event.get('cm_tool_repair'))
        if event['kind'] == 'request_admitted':
            model_started = True
        if boundary and state.final is None and (not event.get('external_import') or not model_started):
            expected = legacy_guard.observe(state, context)
            started = perf_counter()
            outcome = optimized_guard.observe(state, context, observation=runtime.guard_observation())
            phases['guard_compute_all_observations_ms'] += (perf_counter() - started) * 1000
            assert outcome == expected, ('guard', seq, expected, outcome)
            started = perf_counter()
            projection = query_review.trace_queries(runtime.events, context, trace_cache,
                checkpoint=not observations or len(observations) % 64 == 0)
            phases['query_projection_all_observations_ms'] += (perf_counter() - started) * 1000
            if projection['kind'] == 'snapshot':
                reconstructed.clear()
            for key in projection['removed_query_ids']:
                reconstructed.pop(key, None)
            reconstructed.update(deepcopy(projection['queries']))
            expected_queries = oldq.queries(runtime.events, context)
            assert reconstructed == expected_queries == query_review.queries(runtime.events, context), ('queries', seq)
            item = {'seq': seq, 'outcome': outcome, 'trace_kind': projection['kind'],
                    'trace_query_count': len(projection['queries']),
                    'full_query_count': len(expected_queries)}
            if event.get('external_import'):
                bootstrap.append(item)
            else:
                observations.append(item)
        if seq % 500 == 0:
            print('differential', seq, flush=True)
    db.close()
    original = json.loads((RUN / 'result.json').read_text(encoding='utf8'))
    assert state.snapshot() == original['state'], 'full persisted final state/prediction'
    assert query_review.queries(runtime.events, context) == original['search_queries'], 'all final search queries'
    save_json(OUT / 'full_event_differential.json', {
        'status': 'PASS', 'events': seq, 'cache_checks': seq,
        'native_guard_observations': len(observations), 'bootstrap_observations': bootstrap,
        'observations': observations, 'phases': phases,
        'final_state_prediction_and_usage_equal_original': True,
        'final_queries_equal_original': True, 'new_provider_calls': 0,
        'limits': 'Offline RunState/query-index/progress reducers, streamed from the sealed original ledger. '
                  'No compile/model/Engine action dispatch. Timed projection/compute excludes comparison oracle. '
                  'Cache check at every event materializes the lazy cache, so this is not a whole-host throughput benchmark.'})
    print('differential PASS', seq, len(observations), flush=True)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('command', choices=('prepare', 'baseline', 'historical', 'optimized', 'differential'))
    parser.add_argument('--repeats', type=int, default=2)
    parser.add_argument('--labels', nargs='+', choices=('early', 'middle', 'late'),
                        default=('early', 'middle', 'late'))
    args = parser.parse_args()
    if args.command == 'prepare':
        prepare()
    elif args.command == 'baseline':
        baseline(args.repeats, args.labels)
    elif args.command == 'optimized':
        optimized(args.repeats)
    elif args.command == 'differential':
        differential()
    else:
        historical()
