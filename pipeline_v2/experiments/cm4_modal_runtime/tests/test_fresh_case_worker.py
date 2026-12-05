"""Actual fresh case/Engine/tokenizer/cache and delta, with all network forbidden."""
from pathlib import Path
import socket
from tempfile import TemporaryDirectory
from unittest import TestCase,main
from unittest.mock import patch

from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.checkpoint_tracking import Registry,activate
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
from pipeline_v2.experiments.cm4_modal_runtime import fresh_case as f,worker
from pipeline_v2.experiments.cm4_modal_runtime.native import validate_native_spec
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,read_json,write_once
from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import CloudCacheManager
from pipeline_v2.experiments.context_manager_v2 import live
from .test_recovery_worker import frozen_local_plan

ROOT=Path(__file__).resolve().parents[4]


def current_manifest():
    value=read_json(ROOT/'cache/g272co/manifest.json')
    from pipeline_v2.experiments.cm4_modal_runtime.source_closure import source_closure
    names=source_closure(ROOT)
    compatibility=sorted(set(value['code'])-names)
    value.setdefault('layer',{})['historical_compatibility_files']=compatibility
    for name in names:
        value['code'][name]=digest(ROOT/name)
        value['files'][name]={'sha256':value['code'][name],'bytes':(ROOT/name).stat().st_size}
    return value


class FreshWorkerTests(TestCase):
    def test_fresh_helper_known_cost_and_unknown_are_not_lost_from_final_accounting(self):
        # Simulate a helper journal with known usage plus an uncertain attempt;
        # this is an accounting fixture, never an actual provider response.
        with TemporaryDirectory(prefix='f5',dir=ROOT/'cache')as d:
            work=Path(d)/'w';work.mkdir();manifest=current_manifest();mp=Path(d)/'m.json';write_once(mp,manifest)
            spec=f.make_spec(ROOT,mp,work,authorized=True);after=[False];original=CloudCacheManager.usage
            def usage(manager):
                value=original(manager)
                if after[0]:
                    value['known_input_tokens']=600;value['unknown']['input']=True
                    value['components']['embedding']['known_input_tokens']=600
                    value['components']['embedding']['unknown_calls']=1
                return value
            def no_provider(engine,*args,**kwargs):
                after[0]=True;engine.stop('offline_accounting_fixture',status='budget')
            with (patch.object(socket.socket,'connect',side_effect=AssertionError('No provider')),
                    patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan),
                    patch.object(CloudCacheManager,'usage',usage),
                    patch.object(live,'run_loop',side_effect=no_provider)):
                result=worker.execute(spec,ROOT,work,lambda reason:None,manifest=manifest,
                    max_new_controller_calls=1109,allow_materialization=True)
            self.assertIsNone(result['error']);self.assertEqual(result['status'],'unknown')
            self.assertEqual(result['fresh_case']['helper_baseline']['known_input_tokens'],0)
            self.assertEqual(result['campaign_known_cost_floor'],{'input_tokens':600,'output_tokens':0})
            self.assertIsNone(result['cost']['input_tokens']);self.assertTrue(result['unknown_cost']['input_tokens'])
            self.assertFalse(list((work/'effects').glob('*/attempt.json')))

    def test_actual_fresh_worker_admits_new_request_without_old_state_and_restores_delta(self):
        with TemporaryDirectory(prefix='f5',dir=ROOT/'cache')as directory:
            base=Path(directory);work=base/'w';work.mkdir();manifest=current_manifest();mp=base/'m.json';write_once(mp,manifest)
            spec=f.make_spec(ROOT,mp,work,authorized=True)
            validate_native_spec(spec,manifest,ROOT,work,allow_execution=True)
            cp=DeltaCheckpoints(base/'s',{'work':work},lambda:None,{'run':'fresh-offline'});cp.write('initial')
            registry=Registry({'work':work});checks=[]
            def checkpoint(reason):
                with registry.barrier()as changes:cp.write(reason,changes)
            def no_provider(engine,transport,trace,**kwargs):
                self.assertEqual(engine.input_policy.catalog_profile,'compact_catalog_v2')
                self.assertTrue(engine.input_policy.compact_v2)
                self.assertEqual(engine.input_policy.source_query_contract,'cm4-source-bound-v5')
                self.assertEqual(engine.source_query_contract,'cm4-source-bound-v5')
                self.assertEqual(engine.input_policy.citation_prompt_version,'citation_v2')
                state=engine.state();self.assertEqual(state.usage()['requests'],0);self.assertEqual(state.usage()['actions'],0)
                self.assertEqual(engine.harness.identity.query_id,f.QUERY)
                self.assertFalse(state.in_flight or state.pending_action or state.active_action or state.final)
                callback=kwargs.get('boundary_complete');self.assertTrue(callable(callback));self.assertFalse(callback(engine))
                self.assertFalse(list((work/'waves').glob('*/plan.json')))
                self.assertFalse(list((work/'helper-rpc').glob('calls/*/admission.json')))
                preview=engine.prepare(admit=False);self.assertEqual(preview['status'],'ready')
                from pipeline_v2.agent_harness.contracts import encode
                frozen=preview['manifest']['cm_prompt_spec']
                _,tokens=transport.verify_frozen_request(encode(preview['payload']),preview['manifest']['schema'],frozen)
                self.assertEqual(tokens,preview['input_tokens'])
                self.assertEqual(engine.state().usage()['requests'],0)
                admitted=engine.prepare(admit=True);self.assertIsNone(engine.state().in_flight['retry_of'])
                checks.append(admitted['request_id'])
            with activate(registry),patch.object(socket.socket,'connect',side_effect=AssertionError('No network/provider')),\
                    patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan),\
                    patch.object(live,'run_loop',side_effect=no_provider):
                result=worker.execute(spec,ROOT,work,checkpoint,manifest=manifest,max_new_controller_calls=1109,allow_materialization=True)
                write_once(work/'native-result.json',result);checkpoint('terminal')
            self.assertIsNone(result['error']);self.assertEqual(len(checks),1)
            self.assertFalse(result['old_cache_live_consumer_enabled']);self.assertFalse(result['inherited_parent_state'])
            self.assertEqual(result['cache']['ready_items'],0);self.assertEqual(result['cache']['blocked_refs'],[])
            self.assertEqual(result['cache']['known_input_tokens'],0)
            self.assertEqual(result['campaign_known_cost_floor'],{'input_tokens':0,'output_tokens':0})
            self.assertEqual(result['fresh_case']['imported_event_count'],0)
            self.assertFalse(list((work/'effects').glob('*/attempt.json')))
            restored=base/'r';DeltaCheckpoints(base/'s',{'work':restored},lambda:None,cp.binding).restore()
            rows=Ledger(restored/'native/session').read();state=RunState(rows)
            self.assertEqual((state.usage()['requests'],state.usage()['actions']),(1,0))
            self.assertEqual(state.usage()['unknown_receipts'],0);self.assertEqual(len(state.verified_pre_provider_aborts),0)
            self.assertEqual(state.in_flight['request_id'],checks[0]);self.assertIsNone(state.in_flight['retry_of'])
            review=read_json(restored/'terminal-review.json');self.assertFalse(review['gold_included'])
            self.assertEqual(review['query_id'],f.QUERY)


if __name__=='__main__':main()
