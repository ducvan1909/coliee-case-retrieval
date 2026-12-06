from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock,patch

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from pipeline_v2.experiments.cm4_source_need_decision import experiment as ex,native,policy
from pipeline_v2.experiments.cm4_need_diagnostic.tests.test_diagnostic import EffectTests

ROOT=Path(__file__).resolve().parents[4]


class NativeExperimentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.packets=read_json(ROOT/'pipeline_v2/reviews/cm4_source_need_decision_20261206/packets.json')
        cls.cfg=read_json(ROOT/'pipeline_v2/reviews/cm4_need_diagnostic_20261205/CONFIGURATION.json')

    def test_packet_source_hash_and_physical_map_required(self):
        for mutation in('hash','paragraphs','focal'):
            packets=deepcopy(self.packets)
            if mutation=='hash':packets[0]['source_sha256']='0'*64
            if mutation=='paragraphs':packets[0].pop('paragraph_spans')
            if mutation=='focal':packets[0]['focal_span']=[1,2]
            with self.assertRaises(RuntimeError):ex.validate_packets(packets,ROOT)

    def test_all_packets_remain_native_source_only(self):
        for packet in self.packets:
            with TemporaryDirectory()as tmp:
                engine,prepared=native.freeze(ROOT,packet,self.cfg,tmp,policy.VERSION)
                self.assertEqual(prepared['manifest']['cm_prompt_spec']['profile_id'],'source_survey')
                names={b['properties']['action']['const']for b in prepared['manifest']['schema']['anyOf']}
                self.assertIn('assess_source_need',names)
                self.assertIn('read_survey_region',names)
                self.assertNotIn('search_cases_by_issue',names)
                self.assertNotIn('conclude_candidate',names)
                for row in prepared['payload']['excerpts']:
                    self.assertEqual(row['case_id'],packet['query_case_id'])
                self.assertEqual(sorted([r['span_bytes']for r in prepared['payload']['excerpts']]),sorted(packet['visible_spans']))
                focal=prepared['payload']['source_need_diagnostic_focus']['span_bytes']
                self.assertTrue(any(r['span_bytes'][0]<=focal[0]<focal[1]<=r['span_bytes'][1]for r in prepared['payload']['excerpts']))

    def test_alternative_read_is_not_fabricated_host_execution(self):
        packet=self.packets[0]
        with TemporaryDirectory()as tmp:
            result=native.evaluate_action(ROOT,packet,self.cfg,tmp,{'action':'read_survey_region','args':{}},policy.VERSION)
            self.assertFalse(result['host_dispatch_performed'])
            self.assertEqual(result['alternative_action_execution'],'NOT_EXECUTED_STAGE2_GATED')
            self.assertEqual(result['context_before'],result['context_after'])

    def test_actual_tools_reject_unresolved_navigation_instead_of_faking_focal_read(self):
        tools=native.SourceTools(ROOT,self.packets[0])
        with self.assertRaisesRegex(RuntimeError,'explicit resolved'):
            tools.open_query({'region_ref':'unresolved'})
        with self.assertRaisesRegex(RuntimeError,'forbidden'):
            tools.search_corpus({})

    def test_active_owner_blocks_before_any_journal_write(self):
        with TemporaryDirectory()as tmp:
            path=Path(tmp)/'journal'
            with patch.object(ex,'validate_plan',lambda plan,root:plan),patch.object(ex,'effect')as effect:
                with self.assertRaisesRegex(RuntimeError,'global-cpu-owner'):
                    ex.run({'run_id':'source-need-test'},path,owners={'global-cpu-owner':{'run_id':'busy'}})
                effect.assert_not_called()
            self.assertFalse(path.exists())

    def test_collect_only_no_new_admission(self):
        with TemporaryDirectory()as tmp:
            path=Path(tmp)/'journal'
            with self.assertRaisesRegex(RuntimeError,'collect cannot'):
                ex.claim({'run_id':'source-need-test'},path,{},True)
            self.assertFalse(path.exists())

    def test_live_and_worker_route_explicit_option(self):
        import ast
        for name in('pipeline_v2/experiments/context_manager_v2/live.py','pipeline_v2/experiments/cm4_modal_runtime/worker.py'):
            tree=ast.parse((ROOT/name).read_text(encoding='utf-8'))
            calls=[n for n in ast.walk(tree)if isinstance(n,ast.Call)and isinstance(n.func,ast.Name)and n.func.id=='InputPolicy']
            self.assertTrue(calls)
            self.assertTrue(any(k.arg=='source_need_decision_policy'for c in calls for k in c.keywords))


if __name__=='__main__':unittest.main()
