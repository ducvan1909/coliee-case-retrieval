"""Evaluator preserves partial survey scope without equating closure with recall."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.agent_harness.ledger import RunState
from pipeline_v2.experiments.uncapped_probe import evaluator
from pipeline_v2.experiments.uncapped_probe.tests import test_policy_evaluator as fixtures


class SurveyEvaluatorTests(unittest.TestCase):
    def test_zero_need_partial_prediction_and_coverage_survive_freeze_and_score(self):
        with TemporaryDirectory() as directory:
            root, run = Path(directory), Path(directory) / 'run'
            harness = fixtures.PolicyEvaluatorTests().make_harness(run / 'session')
            summary = {'policy': 'model_controlled_v1', 'phase': 'retrieval',
                       'survey_completed_by_model': True, 'survey_scope': 'partial',
                       'coverage': {'assessed_bytes': 0, 'unassessed_bytes': 100,
                                    'unassessed_spans': [[0, 100]], 'scope': 'partial'}}
            with harness.ledger.writer() as db:
                state = RunState(harness.ledger.read(db))
                harness._start(db, state)
                final = harness._final('no_progress', 'fixture')
                final.update(stop_reason='partial', prediction=[], source_survey=summary)
                harness._write(db, state, 'run_stopped', final=final)
            frozen = evaluator.freeze(run)
            self.assertFalse(frozen['gold_read'])
            self.assertEqual(frozen['source_survey'], summary)
            labels = root / evaluator.LABELS
            labels.parent.mkdir(parents=True)
            labels.write_text(json.dumps({'A': ['B']}))
            report = evaluator.score(root, run, frozen)
            self.assertEqual(report['source_survey'], summary)
            self.assertFalse(report['source_survey_scope_is_model_recall_guarantee'])
            self.assertTrue(report['cm4_funnel']['prediction']['available'])
            self.assertEqual(report['cm4_funnel']['prediction']['recall'], 0.0)
            self.assertEqual(report['stop_reason'], 'partial')
            self.assertEqual(report['model_calls_this_tool'], 0)
            report['source_survey']['coverage']['unassessed_spans'].clear()
            self.assertEqual(evaluator.freeze(run), frozen)
