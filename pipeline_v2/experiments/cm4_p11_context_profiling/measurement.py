"""Independent paired replay, narrow semantic comparison and aggregate outputs."""
from collections import defaultdict
from contextlib import nullcontext
from hashlib import sha256
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
import csv
import json
import os
import sys
import tracemalloc

from pipeline_v2.agent_harness.contracts import encode, fingerprint
from . import SCHEMA_VERSION
from .isolation import offline_guard
from .profiler import CallProfiler, event_counters, UNKNOWN
from .replay import inspect, materialize, build_engine, setup_counter, digest, write_json, ReplayError

MODES = ('cold', 'resume', 'sync', 'steady')
MODE_DEFINITIONS = {
    'cold': 'initial header-only boundary; fresh Engine and tokenizer objects; no prior request state; interpreter/OS cache coldness UNKNOWN',
    'resume': 'fresh Engine reopening durable prefix; constructor replay separately timed; prepare after reopen',
    'sync': 'fresh Engine, invalidate runtime then explicitly sync; sync separately timed; prepare after sync',
    'steady': 'fresh Engine and one non-admitting prepare warmup; measure next prepare without durable suffix; compile memo remains per-operation',
}

def rss():
    try:
        import psutil
        return psutil.Process().memory_info().rss
    except (ImportError, OSError):
        return UNKNOWN

def timed(call):
    wall, cpu = perf_counter_ns(), process_time_ns()
    value = call()
    return value, {'wall_ns': perf_counter_ns() - wall, 'cpu_ns': process_time_ns() - cpu}

def normalized_events(events):
    # Only top-level event append timestamps vary between independent admission copies.
    # Original prefix values and all nested/source/provenance timestamps are retained elsewhere.
    return [{k: v for k, v in event.items() if k != 'at_utc'} for event in events]

def semantic(engine, result, error, tokenize_calls, prefix, native_calls=()):
    events = engine.events()
    manifest = (result or {}).get('manifest', {})
    payload = (result or {}).get('payload')
    return {'result': fingerprint(result), 'payload': fingerprint(payload), 'manifest': fingerprint(manifest),
            'refs_spans_permissions': fingerprint({k: manifest.get(k) for k in ('excerpts', 'coverage', 'handles', 'dispatch_m6', 'wire_aliases')}),
            'action_menu': fingerprint(manifest.get('schema')),
            'state': fingerprint(engine._state().snapshot()), 'context': fingerprint(engine.context()),
            'admission': fingerprint(normalized_events(events[prefix:])),
            'errors': fingerprint(error), 'tokenize_calls': fingerprint(tokenize_calls),
            'tokenize_call_count': len(tokenize_calls), 'native_tokenizations': fingerprint(native_calls), 'native_tokenization_count': len(native_calls), 'event_count_after': len(events)}

def memory_delta(after, before):
    return after - before if isinstance(after, int) and isinstance(before, int) else UNKNOWN

def run_sample(spec_path, spec, events, prefix, mode, instrumented=False, allocation=False, admit=False, expected_manifest=None, paired_capture=False):
    if allocation and tracemalloc.is_tracing():
        raise ReplayError('Existing allocation tracing; refuse to reset or stop caller tracing')
    with TemporaryDirectory(prefix='cm4-p11-replay-') as temp:
        scratch = Path(temp) / 'isolated'
        _, setup = timed(lambda: materialize(spec_path, spec, events, prefix, scratch))
        with offline_guard(scratch):
            counter, tokenizer_init = timed(lambda: setup_counter(spec, scratch))
            engine, initialization = timed(lambda: build_engine(spec, scratch, counter))
            restored_prefix = engine._runtime.prefix_sha256
            if restored_prefix != fingerprint(events[:prefix]):
                raise ReplayError('Constructor changed the captured prefix')
            sync = {'wall_ns': UNKNOWN, 'cpu_ns': UNKNOWN}
            warmup = {'wall_ns': UNKNOWN, 'cpu_ns': UNKNOWN}
            if mode == 'sync':
                engine._runtime.invalidate()
                _, sync = timed(engine._runtime.sync)
            elif mode == 'steady':
                try:
                    _, warmup = timed(lambda: engine.prepare(admit=False))
                except BaseException as exc:
                    if isinstance(exc, (KeyboardInterrupt, SystemExit)): raise
                    warmup['error'] = {'type': type(exc).__name__, 'message': str(exc)}
            setup_token_observations=list(counter.observations)
            setup_native_token_observations=list(counter.native_observations)
            warmup['prepare_calls']=1 if mode=='steady' else 0
            warmup['token_observations']=setup_token_observations
            warmup['native_token_observations']=setup_native_token_observations
            counter.calls.clear()
            counter.native_calls.clear()
            counter.observations.clear()
            counter.native_observations.clear()
            before_state = fingerprint(engine._state().snapshot())
            before_context = engine.context()
            actual_phase = ('review' if before_context.get('mode') == 'assessment' else 'retrieval' if before_context.get('mode') == 'results' else before_context.get('survey', {}).get('phase', 'query'))
            runtime_stats_before = dict(engine._runtime.stats)
            candidate_count = len(engine._state().candidates)
            old_reader, old_verify = engine.store.raw_reader, engine.store.verify
            profiler = CallProfiler() if instrumented else None
            before_rss = rss()
            allocation_data = UNKNOWN
            if allocation:
                tracemalloc.start()
                tracemalloc.reset_peak()
            result, error = None, None
            start_wall, start_cpu = perf_counter_ns(), process_time_ns()
            try:
                with (event_counters(profiler) if profiler else nullcontext()):
                    with (profiler if profiler else nullcontext()):
                        # Same exact call in baseline and instrumented passes; no extra tokenize.
                        result = engine.prepare(admit=admit)
            except BaseException as exc:
                if isinstance(exc, (KeyboardInterrupt, SystemExit)): raise
                error = {'type': type(exc).__name__, 'message': str(exc)}
            finally:
                wall, cpu = perf_counter_ns() - start_wall, process_time_ns() - start_cpu
                if allocation:
                    current, peak = tracemalloc.get_traced_memory()
                    allocation_data = {'python_traced_current_bytes': current, 'python_traced_peak_bytes': peak,
                                       'definition': 'tracemalloc Python allocations, not RSS or serialized bytes'}
                    tracemalloc.stop()
            after_rss = rss()
            store_restored = engine.store.raw_reader is old_reader and engine.store.verify == old_verify
            calls = list(counter.calls)
            comparison = semantic(engine, result, error, calls, prefix, list(counter.native_calls))
            counter.restore()
            profile = profiler.report(wall, cpu) if profiler else None
            cache = getattr(engine, 'last_compile_cache', UNKNOWN)
            actual_calls = profile['functions'] if profile else []
            fit_methods = defaultdict(int)
            for row in actual_calls:
                if row['category'] == 'fitting' or row['function'] == '_pack_payload':
                    fit_methods[row['file'] + ':' + str(row['line']) + ':' + row['function']] += row['calls']
            body = (result or {}).get('payload')
            historical = UNKNOWN
            if prefix < len(events) and events[prefix].get('kind') == 'request_admitted':
                admission = events[prefix]
                expected = json.loads((scratch / expected_manifest).read_bytes()) if expected_manifest else None
                historical = {'full_manifest_match': expected is not None and fingerprint((result or {}).get('manifest')) == fingerprint(expected),
                    'payload_hash_match': fingerprint(body) == sha256(admission.get('payload', '').encode('utf8')).hexdigest(),
                    'input_tokens_match': (result or {}).get('input_tokens') == admission.get('admitted_input_tokens'),
                    'request_id_match': (result or {}).get('request_id', (result or {}).get('manifest', {}).get('request_id')) == admission.get('request_id'),
                    'refs_spans_match': fingerprint((result or {}).get('manifest', {}).get('excerpts')) == fingerprint(admission.get('excerpts')),
                    'source_revision_match': (result or {}).get('manifest', {}).get('source_revision') == fingerprint(events[:prefix])}
            controlled_observed=None
            if spec.get('fixture',{}).get('scenario')=='controlled':
                from .controlled import metrics
                controlled_observed=metrics(engine,result)
            paired_evidence=None
            if paired_capture:
                paired_evidence={'result':result,'error':error,'state':engine._state().snapshot(),
                    'context':engine.context(),'events':engine.events(),
                    'manifests':{p.name:json.loads(p.read_bytes()) for folder in (scratch/'manifests',scratch/'session'/'manifests') for p in folder.glob('*.json')},
                    'tokenize_calls':calls,'native_calls':list(counter.native_calls),
                    'token_observations':list(counter.observations),'native_token_observations':list(counter.native_observations),
                    'usage':dict(engine._state().usage())}
            return {**({'paired_evidence':paired_evidence} if paired_capture else {}),'controlled_observed':controlled_observed,'token_observations':list(counter.observations),'native_token_observations':list(counter.native_observations), 'kind': 'allocation' if allocation else 'profiled' if instrumented else 'baseline',
                    'mode': mode, 'mode_definition': MODE_DEFINITIONS[mode],
                    'phase': actual_phase,
                    'context_mode': before_context.get('mode', 'UNKNOWN'), 'prefix': prefix,
                    'prefix_sha256': restored_prefix, 'state_before_sha256': before_state,
                    'setup_copy': setup, 'tokenizer_initialization': tokenizer_init,
                    'engine_initialization_resume': initialization, 'explicit_sync': sync, 'warmup_prepare': warmup,
                    'prepare': {'wall_ns': wall, 'cpu_ns': cpu, 'rss_before_bytes': before_rss,
                                'rss_after_bytes': after_rss, 'rss_delta_bytes': memory_delta(after_rss, before_rss),
                                'rss_peak_bytes': UNKNOWN},
                    'allocation': allocation_data, 'profile': profile,
                    'status': (result or {}).get('status', 'exception'), 'error': error,
                    'payload_serialized_bytes': len(encode(body)) if body is not None else UNKNOWN,
                    'candidate_case_count': candidate_count, 'event_count': prefix,
                    'cache': cache, 'fit_method_calls': fit_methods,
                    'token_counter_calls': len(calls), 'native_tokenization_calls': len(counter.native_calls), 'semantic': comparison,
                    'historical_output_comparison': historical,
                    'runtime_stats_delta': {k: engine._runtime.stats[k] - v for k, v in runtime_stats_before.items()},
                    'cleanup': {'store_restored': store_restored, 'profile_hook_restored': sys.getprofile() is None},
                    'usage': {'provider_requests': 0, 'helper_requests': 0, 'retries': 0, 'provider_input_tokens': 0,
                              'provider_output_tokens': 0, 'provider_latency_ns': 0, 'provider_cost': 0,
                              'offline_estimated_input_tokens': (result or {}).get('input_tokens', UNKNOWN)}}

def profile_spec(spec_path, output, prefixes=None, repeats=1, modes=('cold',), admit=False, allocation=False):
    output, source = Path(output).resolve(), Path(spec_path).resolve().parent
    if output.exists() or output == source or output.is_relative_to(source) or source.is_relative_to(output):
        raise ReplayError('Fresh output outside/away from source bundle required')
    if repeats < 1 or not modes or any(m not in MODES for m in modes): raise ReplayError('Invalid repeats/modes')
    inspection, spec, events = inspect(spec_path, prefixes)
    report = {'version': SCHEMA_VERSION, 'inspection': inspection, 'samples': [],
              'run_config': {'admit': admit, 'counter_mode': spec.get('counter', {}).get('mode', UNKNOWN), 'allocation': allocation},
              'query_case_id': events[0]['config']['identity']['query_id'] if events else UNKNOWN,
              'measurement_scope': 'actual Engine.prepare; live.py compile_context includes additional work and is not this metric',
              'cold_start_process_os_cache': UNKNOWN, 'mode_definitions': MODE_DEFINITIONS,
              'normalization': ['Only at_utc at top level of newly appended ledger events; full manifest/payload/state exact'],
              'timing_scope': 'Engine.prepare including runtime_operation sync; materialization, constructor, warmup and semantic checks separate',
              'tokenization_scope': 'No diagnostic tokenize calls added; exact recorded counter mode cannot measure native tokenizer cost',
              'profiler_accounting': 'Wall/CPU exclusive sum partitions; inclusive values overlap; overhead from independent paired samples',
              'status': 'BLOCKED' if inspection['status'] != 'READY' else 'PASS', 'blockers': []}
    before = {name: digest(source / name) for name in inspection['artifact_hashes']}
    before['__spec__'] = digest(spec_path)
    if inspection['status'] == 'READY':
        for boundary in inspection['boundaries']:
            for mode in modes:
                if mode == 'cold' and boundary['prefix'] != 1:
                    report['status'] = 'BLOCKED'
                    report['blockers'].append({'prefix': boundary['prefix'], 'mode': mode, 'message': 'cold-start initial header-only boundary required; use resume/sync/steady'})
                    continue
                for repeat in range(repeats):
                    failed_wall, failed_cpu = perf_counter_ns(), process_time_ns()
                    try:
                        # Alternate order across repeats to expose order/cache effects; both copies are fresh.
                        order = [False, True] if repeat % 2 == 0 else [True, False]
                        runs = {profiled: run_sample(spec_path, spec, events, boundary['prefix'], mode, profiled, admit=admit, expected_manifest=boundary.get('expected_manifest')) for profiled in order}
                        baseline, measured = runs[False], runs[True]
                        differences = [key for key in baseline['semantic'] if baseline['semantic'][key] != measured['semantic'][key]]
                        if baseline['state_before_sha256'] != measured['state_before_sha256']: differences.append('state_before')
                        if not all(all(r['cleanup'].values()) for r in runs.values()): differences.append('cleanup')
                        if boundary.get('phase') != baseline['phase']: differences.append('declared_phase_vs_runtime')
                        if boundary.get('mode') != baseline['context_mode']: differences.append('declared_mode_vs_runtime')
                        base_time = baseline['prepare']['wall_ns']
                        delta = measured['prepare']['wall_ns'] - base_time
                        sample = {'prefix': boundary['prefix'], 'phase': boundary.get('phase', UNKNOWN),
                            'context_mode': boundary.get('mode', UNKNOWN), 'mode': mode, 'repeat': repeat,
                            'execution_order': ['profiled' if x else 'baseline' for x in order],
                            'baseline': baseline, 'profiled': measured,
                            'parity': {'status': 'PASS' if not differences else 'FAIL', 'differences': differences},
                            'overhead': {'wall_delta_ns': delta, 'wall_ratio': measured['prepare']['wall_ns'] / base_time if base_time else UNKNOWN,
                                         'cpu_delta_ns': measured['prepare']['cpu_ns'] - baseline['prepare']['cpu_ns']},
                            'historical_equivalent': spec.get('purpose') != 'synthetic_fixture' and isinstance(baseline['historical_output_comparison'], dict)
                                and all(baseline['historical_output_comparison'].values()) and not differences}
                        if allocation:
                            sample['allocation_pass'] = run_sample(spec_path, spec, events, boundary['prefix'], mode, allocation=True, admit=admit, expected_manifest=boundary.get('expected_manifest'))
                            sample['allocation_parity'] = sample['allocation_pass']['semantic'] == baseline['semantic']
                            if not sample['allocation_parity']: differences.append('allocation_parity')
                        if baseline['error'] is not None and not (spec.get('purpose') == 'synthetic_fixture' and spec.get('fixture', {}).get('scenario') == 'exception' and baseline['error'].get('message') == 'synthetic tokenizer exception'):
                            report['status'] = 'BLOCKED'
                            sample['execution_status'] = 'BLOCKED_UNEXPECTED_EXCEPTION'
                        else:
                            sample['execution_status'] = 'EXPECTED_FIXTURE_EXCEPTION' if baseline['error'] else baseline['status']
                        sample['parity']['status'] = 'PASS' if not differences else 'FAIL'
                        if differences:
                            report['status'] = 'FAIL'
                            sample['historical_equivalent'] = False
                        report['samples'].append(sample)
                    except Exception as exc:
                        report['status'] = 'BLOCKED'
                        report['blockers'].append({'prefix': boundary['prefix'], 'mode': mode, 'repeat': repeat,
                                                   'type': type(exc).__name__, 'message': str(exc),
                                                   'wall_ns_including_setup': perf_counter_ns() - failed_wall,
                                                   'cpu_ns_including_setup': process_time_ns() - failed_cpu,
                                                   'provider_requests': 0, 'helper_requests': 0, 'provider_cost': 0,
                                                   'offline_token_counts': UNKNOWN})
    after = {name: digest(source / name) for name in before if name != '__spec__'}
    after['__spec__'] = digest(spec_path)
    report['source_unchanged'] = before == after
    if before != after: report['status'] = 'FAIL'
    output.mkdir(parents=True)
    write_json(output / 'report.json', report)
    write_csv(report, output / 'samples.csv')
    write_json(output / 'checksums.json', {name: digest(output / name) for name in ('report.json', 'samples.csv')})
    return report

def write_csv(report, path):
    fields = ['prefix', 'phase', 'context_mode', 'mode', 'repeat', 'parity', 'historical_equivalent',
              'baseline_wall_ns', 'profiled_wall_ns', 'baseline_cpu_ns', 'profiled_cpu_ns', 'overhead_ratio',
              'payload_serialized_bytes', 'candidate_case_count', 'event_rows_actually_yielded', 'deepcopy_top_level_calls',
              'cache_hits', 'cache_misses', 'token_counter_calls', 'native_tokenization_calls']
    with Path(path).open('w', newline='', encoding='utf8') as stream:
        writer = csv.DictWriter(stream, fields)
        writer.writeheader()
        for sample in report['samples']:
            base, prof = sample['baseline'], sample['profiled']
            cache = prof['cache'] if isinstance(prof['cache'], dict) else {}
            writer.writerow({'prefix': sample['prefix'], 'phase': sample['phase'], 'context_mode': sample['context_mode'],
                'mode': sample['mode'], 'repeat': sample['repeat'], 'parity': sample['parity']['status'],
                'historical_equivalent': sample['historical_equivalent'],
                'baseline_wall_ns': base['prepare']['wall_ns'], 'profiled_wall_ns': prof['prepare']['wall_ns'],
                'baseline_cpu_ns': base['prepare']['cpu_ns'], 'profiled_cpu_ns': prof['prepare']['cpu_ns'],
                'overhead_ratio': sample['overhead']['wall_ratio'], 'payload_serialized_bytes': prof['payload_serialized_bytes'],
                'candidate_case_count': prof['candidate_case_count'], 'event_rows_actually_yielded': prof['profile']['event_rows_actually_yielded'],
                'deepcopy_top_level_calls': prof['profile']['deepcopy_top_level_calls'],
                'cache_hits': cache.get('hits', UNKNOWN), 'cache_misses': cache.get('misses', UNKNOWN),
                'token_counter_calls': prof['token_counter_calls'], 'native_tokenization_calls': prof['native_tokenization_calls']})

def summarize(inputs, output):
    output = Path(output)
    if output.exists(): raise ReplayError('Summary output must be fresh')
    groups = defaultdict(list)
    excluded = []
    for path in inputs:
        report = json.loads(Path(path).read_bytes())
        if report.get('version') != SCHEMA_VERSION: raise ReplayError('Unsupported report schema')
        if not report['samples']:
            excluded.append({'input': str(path), 'reason': 'No eligible samples; report ' + report['status'], 'blockers': report.get('blockers', [])})
        for sample in report['samples']:
            if report['inspection']['purpose'] != 'synthetic_fixture' and not sample.get('historical_equivalent'):
                excluded.append({'input': str(path), 'prefix': sample['prefix'], 'reason': 'Historical output equivalence not established'})
                continue
            if report['status'] != 'PASS' or sample['parity']['status'] != 'PASS':
                excluded.append({'input': str(path), 'prefix': sample['prefix'], 'reason': 'report or parity not PASS'})
                continue
            key = (report['inspection']['source_revision'], report['inspection']['purpose'], sample['phase'], sample['context_mode'], sample['mode'], sample['prefix'],
                   report['inspection']['spec_sha256'], sample['baseline']['prefix_sha256'], report['run_config']['admit'],
                   report['run_config']['counter_mode'], report['query_case_id'])
            groups[key].append(sample)
    rows = []
    for key, samples in groups.items():
        values = sorted(s['baseline']['prepare']['wall_ns'] for s in samples)
        # Nearest-rank p95 only with at least 20 samples; no small-sample extrapolation.
        import math
        rows.append({'source_revision': key[0], 'purpose': key[1], 'phase': key[2], 'context_mode': key[3],
            'mode': key[4], 'prefix': key[5], 'spec_sha256': key[6], 'prefix_sha256': key[7], 'admit': key[8],
            'counter_mode': key[9], 'query_case_id': key[10], 'samples': len(samples), 'baseline_wall_median_ns': median(values),
            'baseline_wall_p95_ns': values[math.ceil(.95 * len(values)) - 1] if len(values) >= 20 else UNKNOWN,
            'baseline_wall_total_ns': sum(values), 'overhead_ratio_median': median(s['overhead']['wall_ratio'] for s in samples)})
    result = {'version': SCHEMA_VERSION, 'groups': rows, 'excluded': excluded,
              'interpretation': 'Compare within phase/mode/revision and inspect payload/candidate counts; no attribution or savings extrapolation'}
    output.mkdir(parents=True)
    write_json(output / 'summary.json', result)
    with (output / 'summary.csv').open('w', newline='', encoding='utf8') as stream:
        fields = list(rows[0]) if rows else ['source_revision', 'purpose', 'phase', 'context_mode', 'mode', 'prefix', 'samples']
        writer = csv.DictWriter(stream, fields); writer.writeheader(); writer.writerows(rows)
    return result
