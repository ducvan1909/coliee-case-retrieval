"""Run regression against immutable baseline modules, never a moving checkout."""
import json
from pathlib import Path
import sys
import unittest

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
import pipeline_v2.experiments.context_manager_v2 as cm4
cm4.__path__.insert(0, str(OUT / 'baseline_sources/pipeline_v2/experiments/context_manager_v2'))
import pipeline_v2.experiments.cm4_review_replay as replay
replay.__path__.insert(0, str(OUT / 'baseline_sources/pipeline_v2/experiments/cm4_review_replay'))
from pipeline_v2.experiments.context_manager_v2 import source_gate
from pipeline_v2.passages import PinnedTokenizer

# Correct relocated resource roots while retaining baseline algorithm behavior.
tokenizer = PinnedTokenizer(ROOT, 'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json')
source_gate._embedding_tokenizer = lambda: tokenizer
original_budget = source_gate.embedding_query_budget
profile = json.loads((ROOT / 'pipeline_v2/configs/m3_full.json').read_text('utf-8'))
source_gate.embedding_query_budget = lambda text, supplied=None: original_budget(text, supplied or profile)
suite = unittest.defaultTestLoader.loadTestsFromNames([
    'pipeline_v2.experiments.context_manager_v2.tests.test_passage_review',
    'pipeline_v2.experiments.context_manager_v2.tests.test_payload_planning',
    'pipeline_v2.experiments.cm4_review_replay.tests.test_review_replay'])
with (OUT / 'baseline_tests.log').open('w', encoding='utf-8') as stream:
    result = unittest.TextTestRunner(stream=stream, verbosity=2).run(suite)
summary = {'tests': result.testsRun, 'failures': len(result.failures), 'errors': len(result.errors),
           'skipped': len(result.skipped), 'passed': result.wasSuccessful(), 'provider_calls': 0,
           'source': 'immutable captured baseline modules; original local asset roots'}
(OUT / 'baseline_tests.json').write_text(json.dumps(summary, indent=2) + '\n', encoding='utf-8')
print(json.dumps(summary))
sys.exit(not result.wasSuccessful())
