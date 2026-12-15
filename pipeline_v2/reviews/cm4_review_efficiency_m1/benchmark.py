"""Offline M1 controller boundary benchmark; no provider/helper or operational run.

Run from the isolated checkout with its path on sys.path. History is a synthetic
RunState, not a live ledger. Actual installed budget wrappers run around tiny
host callbacks; these stage timings must not be called full Engine timings.
"""
import argparse
import gc
import json
from pathlib import Path
import statistics
import subprocess
import sys
import time
import tracemalloc
from types import SimpleNamespace
from unittest.mock import patch


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--checkout', required=True)
    parser.add_argument('--output', required=True)
    parser.add_argument('--mode', choices=['before', 'after'], required=True)
    args = parser.parse_args()
    sys.path.insert(0, args.checkout)
    from pipeline_v2.agent_harness.ledger import RunState
    from pipeline_v2.experiments.context_manager_v2 import runtime_snapshot as rs
    from pipeline_v2.experiments.cm4_modal_runtime import controller_budget as cb
    base = '34dd508f153c151bedb45d2ccb39dc96bc509b4e'
    old_source = subprocess.check_output(['git', '-C', args.checkout, 'show',
        base + ':pipeline_v2/experiments/cm4_modal_runtime/controller_budget.py'], text=True)
    namespace = {}
    exec(compile(old_source, 'base_controller_budget.py', 'exec'), namespace)
    reason = namespace['_usage_reason'] if args.mode == 'before' else cb._usage_reason
    budget = SimpleNamespace(max_payload_tokens=8500, max_output_tokens=1024,
        max_input_tokens=None, max_total_tokens=None, max_requests=None, max_actions=None)

    def fixture(n, width):
        state = RunState()
        for i in range(n):
            key = str(i)
            state.requests[key] = {'admitted_input_tokens': 100, 'output_token_cap': 10,
                'current_payload_source_refs': [],
                'payload': {'excerpts': [{'text': 'x' * 128, 'span_bytes': [j, j + 128]}
                                         for j in range(width)]}}
            state.receipts[key] = {'request_id': key, 'input_tokens': 100,
                'output_tokens': 5, 'status': 'success', 'received_response': True,
                'transport_elapsed_ms': 2, 'provider_latency_ms': 1}
        runtime = SimpleNamespace(state=state, valid=True, generation=1)
        engine = SimpleNamespace(state=lambda: rs.StateView(runtime),
            harness=SimpleNamespace(budget=budget, _write=lambda *a, **k: None))
        engine.prepare = lambda: engine.harness._write(None, rs.StateView(runtime),
            'request_admitted', admitted_input_tokens=100, output_token_cap=10)
        engine.reply = lambda: None
        engine.execute_pending = lambda: None
        cb.install_controller_budget(engine)
        return engine, runtime

    rows = []
    for n in (1, 50, 250, 535):
        for label, width in [('small', 1), ('large', 128)]:
            for temperature in ('cold', 'warm'):
                for repeat in range(3):
                    gc.collect()
                    setup_start = time.perf_counter()
                    engine, runtime = fixture(n, width)
                    setup_wall = time.perf_counter() - setup_start
                    with patch.object(cb, '_usage_reason', reason):
                        if temperature == 'warm':
                            engine.prepare(); engine.reply()
                            reason(engine.state(), budget)
                        copied = []
                        original_copy = rs.deepcopy
                        def counted(value, *a, **kw):
                            if value is runtime.state.requests:
                                copied.append(len(value))
                            return original_copy(value, *a, **kw)
                        stages = {}
                        tracemalloc.start()
                        whole_wall, whole_cpu = time.perf_counter(), time.process_time()
                        with patch.object(rs, 'deepcopy', counted):
                            for stage, callback in [('prepare_admission_boundary', engine.prepare),
                                    ('reply_boundary', engine.reply),
                                    ('usage_check', lambda: reason(engine.state(), budget))]:
                                tracemalloc.reset_peak()
                                start_mem = tracemalloc.get_traced_memory()[0]
                                start_wall, start_cpu = time.perf_counter(), time.process_time()
                                before_copies = len(copied)
                                result = callback()
                                wall, cpu = time.perf_counter()-start_wall, time.process_time()-start_cpu
                                peak = tracemalloc.get_traced_memory()[1]-start_mem
                                assert result is None
                                stages[stage] = dict(wall_s=wall, cpu_s=cpu,
                                    peak_python_alloc_bytes=peak,
                                    full_history_payload_copies=len(copied)-before_copies)
                        whole_wall, whole_cpu = time.perf_counter()-whole_wall, time.process_time()-whole_cpu
                        tracemalloc.stop()
                        rows.append(dict(n=n, payload=label, temperature=temperature,
                            repeat=repeat, setup_wall_s=setup_wall, stages=stages,
                            outside_stages_wall_s=whole_wall-sum(s['wall_s'] for s in stages.values()),
                            outside_stages_cpu_s=whole_cpu-sum(s['cpu_s'] for s in stages.values())))
                    del engine, runtime
                    print(args.mode, n, label, temperature, repeat, flush=True)
    summary=[]
    for n in (1, 50, 250, 535):
        for label in ('small', 'large'):
            for temp in ('cold', 'warm'):
                group=[r for r in rows if (r['n'],r['payload'],r['temperature'])==(n,label,temp)]
                summary.append(dict(n=n,payload=label,temperature=temp,stages={s:{k:
                    statistics.median(r['stages'][s][k] for r in group)
                    for k in group[0]['stages'][s]} for s in group[0]['stages']},
                    outside_stages_wall_s=statistics.median(r['outside_stages_wall_s'] for r in group),
                    outside_stages_cpu_s=statistics.median(r['outside_stages_cpu_s'] for r in group)))
    Path(args.output).write_text(json.dumps(dict(base=base,mode=args.mode,
        imported_snapshot=rs.__file__, imported_budget=cb.__file__, provider_calls=0,
        helper_calls=0, cold_definition='fresh in-memory fixture; excludes setup, no OS cache flush',
        warm_definition='same fixture after one prepare/reply/usage cycle',
        scope='installed budget boundary wrappers on synthetic RunState, not full Engine or live run',
        rows=rows,summary=summary), indent=2), encoding='utf-8')


if __name__ == '__main__':
    main()
