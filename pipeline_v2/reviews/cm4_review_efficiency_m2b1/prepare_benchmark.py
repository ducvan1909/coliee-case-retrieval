"""Actual offline Engine.prepare benchmark: frozen M2a fit versus M2b.1 fit."""
import inspect
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.context_manager_v2.tests import test_review_evidence_lifecycle as lifecycle
from pipeline_v2.experiments.context_manager_v2.tests.test_review_evidence_dedup import overlap_compiler


def benchmark():
    source = inspect.getsource(lifecycle.offline_prepare_benchmark)
    source = source.replace('53761fc5801dcd7b1dcf92b3a73ed31838c5e533', 'e6a5a15c8e056c8bda724ec6a8943580103db607')
    source = source.replace("n.name == 'prepare'", "n.name == '_fit_review_payload'")
    source = source.replace("namespace['prepare']", "namespace['_fit_review_payload']")
    source = source.replace('engine.prepare = old_prepare.__get__', 'engine._fit_review_payload = old_prepare.__get__')
    source = source.replace("'M1'", "'M2a'").replace("'M2a')", "'M2b1')")
    # The preceding replacement changes the mode tuple and leaves its baseline branch M2a.
    namespace = dict(vars(lifecycle))
    namespace['complete_compiler'] = overlap_compiler
    exec(compile(source, '<offline-M2b1-prepare-benchmark>', 'exec'), namespace)
    result = namespace['offline_prepare_benchmark'](repeats=3)
    result['method'] = ('Actual Engine.prepare; e6a5a15 frozen _fit_review_payload versus M2b.1, '
        'same candidate overlap compiler/window, tiny durable fixture plus synthetic in-memory history. '
        'Pinned Qwen tokenizer on JSON payload+schema; no production chat template/provider. '
        'Full and 535-history scenarios include shared candidate text; partial scenario has no added overlap. '
        'Measurements include instrumentation, tracemalloc, caches and Windows CPU timer granularity.')
    return result


if __name__ == '__main__':
    print(json.dumps(benchmark(), indent=2))
