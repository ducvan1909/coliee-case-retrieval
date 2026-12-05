"""Worker orchestration fixture: real compiler/cache wiring, mocked source gate.

This verifies sequencing and the closure boundary route, not actual B replay.
"""
from contextlib import ExitStack
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime import survey_b_resume as core,worker
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once
from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import CloudCacheManager
from pipeline_v2.experiments.context_manager_v2 import live
from .test_survey_b_resume import fixture,MANIFEST,ROOT
from .test_recovery_worker import frozen_local_plan
from .test_fresh_case_worker import current_manifest


class ResumeWorkerTests(TestCase):
    def test_post_action_checkpoint_precedes_cache_and_survey_closure_boundary(self):
        with TemporaryDirectory(prefix='sbrw',dir=ROOT/'cache')as d:
            base=Path(d);source,contract=fixture(base)
            manifest=current_manifest()
            mp=base/'manifest.json';write_once(mp,manifest)
            work=base/'work';work.mkdir()
            spec=core.make_spec(ROOT,mp,work,source,contract,authorized=True,source_manifest_path=MANIFEST)
            calls=[];phase=['survey'];done=[False]
            class State:
                def __init__(self,original):self.original=original
                def __getattr__(self,k):
                    if k=='pending_action':return None if done[0]else{'request_id':core.REQUEST_ID}
                    return getattr(self.original,k)
                def usage(self):
                    result=self.original.usage();result.update(contract['source_usage'])
                    result['actions']=13 if done[0] else 12
                    return result
            def seed(engine,*args,**kwargs):
                calls.append('seed');original_state=engine.state;original_context=engine.context
                engine.state=lambda:State(original_state())
                def context():
                    value=original_context();value['survey']['phase']=phase[0];return value
                engine.context=context
                def action():
                    self.assertIn('survey_b_resume_repair_committed_before_provider',calls)
                    calls.append('execute_pending');done[0]=True
                engine.execute_pending=action
                return {'controller_baseline':contract['source_usage'],'imported_event_count':50}
            def post(engine,proof):
                self.assertTrue(done[0]);calls.append('post_gate')
            original_install=CloudCacheManager.install
            def install(manager):
                self.assertIn('survey_b_resume_post_action13_durable_before_provider',calls)
                self.assertEqual(manager.fresh_query,'053591.txt');calls.append('cache_install')
                return original_install(manager)
            def boundary(manager,current):
                self.assertEqual(current.context()['survey']['phase'],'retrieval')
                self.assertEqual(manager.fresh_query,'053591.txt')
                calls.append('closure_helper_boundary');return False
            def loop(engine,transport,trace,**kwargs):
                calls.append('loop');self.assertIn('cache_install',calls)
                self.assertTrue(callable(kwargs.get('boundary_complete')))
                phase[0]='retrieval'
                self.assertFalse(kwargs['boundary_complete'](engine))
            with ExitStack()as stack:
                stack.enter_context(patch.object(socket.socket,'connect',side_effect=AssertionError('No provider')))
                stack.enter_context(patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan))
                stack.enter_context(patch.object(core,'seed_engine',side_effect=seed))
                stack.enter_context(patch.object(core,'validate_post_action',side_effect=post))
                stack.enter_context(patch.object(CloudCacheManager,'install',install))
                stack.enter_context(patch.object(CloudCacheManager,'boundary',boundary))
                stack.enter_context(patch.object(live,'run_loop',side_effect=loop))
                result=worker.execute(spec,ROOT,work,calls.append,manifest=manifest,
                    max_new_controller_calls=1096,allow_materialization=True)
            self.assertIsNone(result['error'])
            self.assertIn('closure_helper_boundary',calls)
            self.assertEqual(result['new_delta']['requests'],0)
            self.assertEqual(result['new_delta']['actions'],1)
            self.assertEqual(result['cost']['input_tokens'],79473)
            self.assertEqual(result['cost']['output_tokens'],2222)
            self.assertFalse(result['operational_state']['pending_action'])
            self.assertEqual(result['components']['controller']['actions'],13)


if __name__=='__main__':main()
