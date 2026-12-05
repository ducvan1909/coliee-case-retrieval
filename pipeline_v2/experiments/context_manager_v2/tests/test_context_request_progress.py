"""Scripted original-source T01–T04 regression; no new inference or gold labels."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import encode
from pipeline_v2.agent_harness.ledger import Ledger
from pipeline_v2.experiments.context_manager_v2 import source_gate, survey_policy
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.tests import test_survey_read_fit_acceptance as helpers

ROOT = Path(__file__).resolve().parents[4]
RUN = ROOT / 'cache/cm4-rendered-fit-pilot-20261124-191750'


class ContextRequestProgressTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        if not (RUN / 'session/events.sqlite3').exists() or not helpers.SOURCE.exists():
            raise unittest.SkipTest('Requires the original stopped rendered-fit pilot/source')
        cls.events = Ledger(RUN / 'session').read()
        cls.replies = [row for row in cls.events if row['kind'] == 'request_result'][:4]
        cls.admissions = [row for row in cls.events if row['kind'] == 'request_admitted'][:4]
        cls.raw = helpers.SOURCE.read_bytes()
        cls.paragraphs = helpers.query_paragraphs(cls.raw)
        # The exact original paragraph extents are recorded with the decisions.
        cls.post_t03 = next(row['cm_context'] for row in cls.events if row['seq'] == 13)
        originals = {row['paragraph_handle']: row['paragraph_span_bytes']
                     for row in cls.post_t03['source_gate'].values()}
        cls.paragraphs = tuple({**row, 'span_bytes': originals.get(row['handle'], row['span_bytes'])}
                               for row in cls.paragraphs)

    def make(self, directory):
        with patch.object(helpers, 'query_paragraphs', return_value=self.paragraphs):
            return helpers.SurveyReadFitAcceptanceTests().build_engine(Path(directory), self.raw)

    def old_action(self, turn, prepared):
        """Reuse recorded model decisions, remapping only refs by exact raw span."""
        reply = json.loads(self.replies[turn]['raw_model_reply'])
        old = json.loads(self.admissions[turn]['payload'])['m6']['source_gate_segments']
        current = prepared['payload']['m6']['source_gate_segments']
        action = deepcopy(reply)
        items = action['args'].get('items', [action['args']])
        for item in items:
            if 'proposition_ref' not in item:
                continue
            span = old[item['proposition_ref']]['span_bytes']
            candidates = [ref for ref, row in current.items() if row['span_bytes'] == span and (
                row.get('proposition_selectable', True)
                or item['decision'] == 'no_search_needed' and row.get('negative_only'))]
            self.assertTrue(candidates, {'turn': turn + 1, 'span': span,
                'current': {ref: row['span_bytes'] for ref, row in current.items()}})
            ref = candidates[0]
            item.update(proposition_ref=ref, paragraph_ref=current[ref]['paragraph_ref'])
        return action

    def replay_first_three(self, engine):
        for turn in range(3):
            engine.step(lambda packet, turn=turn: self.old_action(turn, packet))
            self.assertIsNone(engine.state().final)
        self.assertEqual(engine.inspect()['source_survey']['coverage']['assessed_bytes'], 1897)
        self.assertEqual(len(engine.context()['source_gate']), 7)

    def test_recorded_partial_decisions_refill_beyond_old_packet_end(self):
        with TemporaryDirectory() as directory:
            engine, _, transport = self.make(directory)
            self.replay_first_three(engine)
            before = engine.context()
            preview = engine.prepare(admit=False)
            spans = [row['span_bytes'] for row in preview['manifest']['excerpts']]
            self.assertTrue(any(left <= 1899 and right > 1953 for left, right in spans), spans)
            self.assertEqual(engine.context(), before)
            self.assertEqual(engine.inspect()['source_survey']['coverage']['assessed_bytes'], 1897)
            transport.verify_frozen_request(encode(preview['payload']), preview['manifest']['schema'],
                                             preview['manifest']['cm_prompt_spec'])
            self.assertEqual(engine.harness.hybrid_search.queries, [])

    def test_no_selector_context_request_expands_tiny_view_without_settling_it(self):
        with TemporaryDirectory() as directory:
            engine, _, _ = self.make(directory)
            self.replay_first_three(engine)
            context = engine.context()
            context.update(mode='query_span', stage='ready',
                query_span_record=survey_policy.record(engine, [1899, 1953]),
                survey_read_request=[1899, 1953], survey_read={})
            # Fault-inject the old 54-byte view into a disposable runtime only.
            engine._runtime.context = deepcopy(context)
            tiny = engine.prepare()
            self.assertEqual(tiny['payload']['excerpts'][0]['span_bytes'], [1899, 1953])
            action = json.loads(self.replies[3]['raw_model_reply'])
            action['args']['paragraph_ref'] = next(iter(tiny['payload']['m6']['a_paragraphs']))
            engine.reply(tiny['request_id'], action)
            engine.execute_pending()
            context = engine.context()
            unresolved = [row for row in context['source_gate'].values() if row['status'] == 'unresolved']
            self.assertEqual(len(unresolved), 1)
            self.assertNotIn('quote does not identify', unresolved[0].get('validation_message', ''))
            self.assertEqual(source_gate.progress(context, self.paragraphs)['unsearched_count'], 0)
            before = deepcopy(context)
            preview = engine.prepare(admit=False)
            spans = [row['span_bytes'] for row in preview['manifest']['excerpts']]
            self.assertTrue(any(left <= 1899 and right > 1953 for left, right in spans), spans)
            self.assertEqual(engine.context(), before)
            self.assertEqual(engine.inspect()['source_survey']['coverage']['assessed_bytes'], 1897)
            expanded = engine.prepare()
            self.assertEqual(expanded['payload'], preview['payload'])
            self.assertEqual(engine.inspect()['source_survey']['coverage']['assessed_bytes'], 1897)
            self.assertTrue(engine.context()['survey'].get('context_requests'))
            self.assertEqual(engine.harness.hybrid_search.queries, [])


if __name__ == '__main__':
    unittest.main()
