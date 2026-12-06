from collections import Counter
from hashlib import sha256
from pathlib import Path
import unittest
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent


class SemanticPacketTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.plan=read_json(OUT/'PLAN.json');cls.packets=read_json(OUT/'packets.json')
        cls.audit=read_json(ROOT/'pipeline_v2/reviews/cm4_survey_semantic_20261125/decisions.json')

    def test_real_selected_source_and_historical_decision_match(self):
        for p in self.packets:
            raw=(ROOT/p['source_path']).read_bytes()
            self.assertEqual(sha256(raw).hexdigest(),p['source_sha256'])
            ref=p['reference']
            row=next(r for r in self.audit if r['source_need_ref']==ref['historical_gate_ref'])
            self.assertEqual(row['decision']['proposition']['span_bytes'],p['focal_span'])
            self.assertEqual(raw[slice(*p['focal_span'])].decode(),row['decision']['proposition']['text'])
            self.assertEqual(row['decision']['decision'],ref['historical_decision'])

    def test_twelve_probes_are_six_correlated_spans(self):
        counts=Counter(p['reference']['failure_unit']for p in self.packets)
        self.assertEqual(len(counts),6);self.assertEqual(set(counts.values()),{2})
        self.assertTrue(all(p['reference']['not_independent_samples']for p in self.packets))

    def test_frozen_model_visible_windows_and_no_historical_label_leaks(self):
        for entry in self.plan['native_packets']:
            p=next(p for p in self.packets if p['id']==entry['packet_id'])
            self.assertEqual([list(r['span_bytes'])for r in entry['payload']['excerpts']],p['visible_spans'])
            probe=next(r for r in self.plan['execution']['probes']if r['id']==entry['id'])
            for forbidden in (p['reference']['historical_gate_ref'],p['reference']['historical_reason'],
                              'historical_requested_args','allowed_decisions','historical_false_search','historical_false_no_search'):
                self.assertNotIn(forbidden,probe['rendered_prompt'])

    def test_frozen_arms_have_same_schema_and_finite_scope(self):
        entries=self.plan['native_packets']
        for p in self.packets:
            pair=[e for e in entries if e['packet_id']==p['id']]
            self.assertEqual(len(pair),2);self.assertEqual(pair[0]['manifest']['schema'],pair[1]['manifest']['schema'])
        self.assertEqual(self.plan['controller_calls'],24)
        self.assertEqual(self.plan['stage2']['authorized_calls'],0)
        self.assertEqual(self.plan['embedding_calls'],0)


if __name__=='__main__':unittest.main()
