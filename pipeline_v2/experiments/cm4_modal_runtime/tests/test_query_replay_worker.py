"""Actual fixed-source replay through worker, without any paid inference."""
import shutil,socket
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch
from pipeline_v2.agent_harness.ledger import Ledger
from pipeline_v2.experiments.cm4_modal_runtime import query_replay as core,worker
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once,read_json
from pipeline_v2.experiments.context_manager_v2 import live
from .test_fresh_case_worker import current_manifest
from .test_recovery_worker import frozen_local_plan
from .test_query_replay_generation import FakeProvider,part,ROOT


class QueryReplayWorkerTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temp=TemporaryDirectory(prefix='qreplay-worker-',dir=ROOT/'cache')
        cls.addClassCleanup(cls.temp.cleanup)
        cls.base=Path(cls.temp.name);cls.manifest=current_manifest()
        cls.mp=cls.base/'manifest.json';write_once(cls.mp,cls.manifest)
        cls.part=part();cls.generated=cls.base/'generated';cls.generated.mkdir()
        plan=core.prepare(ROOT,cls.manifest,cls.generated,cls.part)
        provider=FakeProvider(plan)
        with patch.object(socket.socket,'connect',side_effect=AssertionError('No network/provider')):
            cls.generation=core.run_generations(ROOT,cls.manifest,cls.generated,cls.part,lambda _:None,
                method=provider,resolve=provider.resolve,wait=provider.wait)
        assert len(provider.calls)==21 # Synthetic fixtures, no actual model calls.
        cls.original=core.inspect_source(ROOT,cls.part['source_work'],cls.part['source_manifest_path'],cls.part['contract'])

    def execute(self,work,*,loop=None,restart=False,checkpoint=None,prepare=False):
        spec=core.make_spec(ROOT,self.mp,work,self.part,authorized=not prepare)
        with (patch.object(socket.socket,'connect',side_effect=AssertionError('No network/provider')),
              patch.object(socket.socket,'connect_ex',side_effect=AssertionError('No network/provider')),
              patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan),
              patch.object(live,'run_loop',side_effect=loop or AssertionError('Prepare cannot run model'))):
            result=worker.execute(spec,ROOT,work,checkpoint or(lambda _:None),manifest=self.manifest,
                mode='prepare'if prepare else'run',max_new_controller_calls=1059,
                allow_materialization=not prepare,restart_worker=restart)
        return result

    def copy_generation(self,d):
        work=Path(d)/'work';shutil.copytree(self.generated,work);return work

    def test_actual_prepare_imports_frozen_sources_and_new_queries_but_no_old_cache(self):
        with TemporaryDirectory(dir=self.base)as d:
            work=self.copy_generation(d);result=self.execute(work,prepare=True)
            self.assertEqual(result['status'],'PASS_QUERY_REPLAY_ACTUAL_PREFIX')
            self.assertEqual(result['usage']['requests'],29)
            self.assertEqual(result['query_generation']['physical_requests'],21)
            self.assertEqual(result['cache']['ready_items'],0)
            self.assertFalse(result['old_cache_live_consumer_enabled'])
            self.assertFalse(list((work/'waves').glob('*/plan.json')))
            self.assertFalse(list((work/'effects').glob('*/attempt.json')))
            rows=Ledger(work/'native/session').read()
            self.assertEqual(rows[1:117],self.original['events'][1:])
            self.assertEqual(len(rows),118)
            self.assertEqual(rows[-1]['kind'],core.EVENT)
            for key,before in self.original['context']['source_gate'].items():
                after=rows[-1]['cm_context']['source_gate'][key]
                self.assertEqual(core.source_choice(after),core.source_choice(before))
                self.assertEqual(after['requested_args'],before['requested_args'])
            self.assertEqual(len(rows[-1]['cm_context']['survey']['closures']),1)

    def test_actual_worker_reentry_has_zero_duplicate_import_generation_or_old_cost(self):
        def crash(label):
            if label=='query_replay_seed_and_baseline_before_review':raise RuntimeError('fixture interruption before review')
        def loop(engine,*args,**kwargs):
            self.assertEqual(engine.state().usage()['requests'],29)
            self.assertEqual(engine.context()['survey']['phase'],'retrieval')
            self.assertNotIn('resume_source_survey',str(engine.prepare(admit=False)['payload']))
            engine.stop('offline query replay accounting fixture',status='budget')
        with TemporaryDirectory(dir=self.base)as d:
            work=self.copy_generation(d)
            with self.assertRaisesRegex(RuntimeError,'fixture interruption'):
                self.execute(work,checkpoint=crash)
            result=self.execute(work,loop=loop,restart=True)
            self.assertIsNone(result['error'])
            self.assertEqual(result['new_delta']['requests'],0)
            self.assertEqual(result['components']['query_generation']['physical_requests'],21)
            for key,usagekey in [('input_tokens','known_input_tokens'),('output_tokens','known_output_tokens')]:
                generated=self.generation['usage'][usagekey]
                self.assertEqual(result['new_known_cost_floor'][key],generated)
                self.assertEqual(result['campaign_known_cost_floor'][key],core.HISTORICAL_COST[key]+generated)
            rows=Ledger(work/'native/session').read()
            self.assertEqual(sum(r['kind']==core.EVENT for r in rows),1)
            self.assertEqual(rows[1:117],self.original['events'][1:])
            self.assertFalse(list((work/'effects').glob('*/attempt.json')))
            review=read_json(work/'terminal-review.json')
            self.assertEqual(review['query_contract']['source_run_id'],core.SOURCE_RUN)
            self.assertFalse(review['gold_included'])
