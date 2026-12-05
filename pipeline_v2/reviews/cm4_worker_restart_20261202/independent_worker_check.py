"""Real worker/Engine/tokenizer/cache wiring across a local checkpoint cut.

Controller and helper responses are test fixtures; no provider is called.
"""
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest.mock import patch
import json
import shutil
import socket
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import ModelReply,encode,fingerprint
from pipeline_v2.checkpoint_tracking import Registry,activate
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
from pipeline_v2.experiments.cm4_modal_runtime import fresh_case,worker
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once
from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import CloudCacheManager
from pipeline_v2.experiments.cm4_modal_runtime.tests.test_fresh_case_worker import current_manifest
from pipeline_v2.experiments.cm4_modal_runtime.tests.test_recovery_worker import frozen_local_plan
from pipeline_v2.experiments.context_manager_v2 import live
from pipeline_v2.experiments.context_manager_v2.tests.test_survey_streaming import negative


def main():
    blocked=[]
    def no_network(*a,**kw):
        blocked.append(True)
        raise AssertionError('No provider/network')
    with TemporaryDirectory(prefix='restart-worker-check-',dir=ROOT/'cache')as td:
        base=Path(td);work=base/'work';work.mkdir()
        manifest=current_manifest();mp=base/'manifest.json';write_once(mp,manifest)
        spec=fresh_case.make_spec(ROOT,mp,work,authorized=True)
        cp=DeltaCheckpoints(base/'checkpoint',{'work':work},lambda:None,{'run':'local-worker-check'})
        cp.write('initial');registry=Registry({'work':work});cut=[False]
        managers=[];loops=[];before={};original_install=CloudCacheManager.install
        def install(manager,*args,**kwargs):
            value=original_install(manager,*args,**kwargs);managers.append(manager)
            return value
        def checkpoint(reason):
            if cut[0]:return None  # simulate discarding container writes after this durable cut
            with registry.barrier()as changes:value=cp.write(reason,changes)
            if reason=='accepted_action_and_helper_cut':cut[0]=True
            return value
        helper_payload={'texts':['offline journal fixture']}
        helper_key=fingerprint(helper_payload)
        def first_loop(engine,transport,trace,**kwargs):
            loops.append('first')
            prepared=engine.prepare();action=negative(prepared)
            telemetry=ModelReply(action=encode(action).decode(),input_tokens=prepared['input_tokens'],
                                 output_tokens=20,latency_ms=1)
            engine.reply(prepared['request_id'],action=telemetry.action,telemetry=telemetry)
            engine.execute_pending()
            before['controller']=engine.state().usage()
            assert before['controller']['requests']==before['controller']['actions']==1
            manager=managers[-1]
            manager.journal.submit(helper_key,'embedding',helper_payload,
                {'input_tokens':3,'logical_items':1},lambda value:SimpleNamespace(object_id='fc-local-helper-fixture'))
            raw={'input_tokens':3,'vectors':[[1]],'remote_elapsed_seconds':0.1}
            manager.journal.collect(helper_key,lambda call:call,lambda value:None,lambda call,receipt:raw)
            before['helpers']=manager.usage()
            assert before['helpers']['components']['embedding']['physical_requests']==1
            assert before['helpers']['known_input_tokens']==3
            checkpoint('accepted_action_and_helper_cut')
        with (patch.object(socket.socket,'connect',no_network),patch.object(socket.socket,'connect_ex',no_network),
              patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan),
              patch.object(CloudCacheManager,'install',install),
              patch.object(live,'run_loop',side_effect=first_loop),activate(registry)):
            first=worker.execute(spec,ROOT,work,checkpoint,manifest=manifest,
                max_new_controller_calls=1109,allow_materialization=True)
        assert first['error']is None
        # Simulate loss of disposable scratch after the saved cut. The exact
        # absolute work path is recreated, preserving frozen spec identity.
        assert work.resolve().is_relative_to(base.resolve())and base.resolve().is_relative_to((ROOT/'cache').resolve())
        shutil.rmtree(work)
        cp2=DeltaCheckpoints(base/'checkpoint',{'work':work},lambda:None,cp.binding);cp2.restore()
        assert not(work/'worker-terminal-result.json').exists()
        registry2=Registry({'work':work})
        def checkpoint2(reason):
            with registry2.barrier()as changes:return cp2.write(reason,changes)
        def second_loop(engine,transport,trace,**kwargs):
            loops.append('restart')
            assert engine.state().usage()==before['controller']
            manager=managers[-1];helpers=manager.usage()
            assert helpers['components']['embedding']['physical_requests']==1
            assert helpers['known_input_tokens']==3
            assert helpers['components']['embedding']['reserved_input_tokens']==3
            def forbidden(value):raise AssertionError('Must reuse helper admission, not submit again')
            manager.journal.submit(helper_key,'embedding',helper_payload,
                {'input_tokens':3,'logical_items':1},forbidden)
            assert helpers['components']['embedding']['physical_requests']==manager.usage()['components']['embedding']['physical_requests']
            engine.stop('offline_restart_acceptance',status='budget')
        with (patch.object(socket.socket,'connect',no_network),patch.object(socket.socket,'connect_ex',no_network),
              patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan),
              patch.object(CloudCacheManager,'install',install),
              patch.object(live,'run_loop',side_effect=second_loop),activate(registry2)):
            second=worker.execute(spec,ROOT,work,checkpoint2,manifest=manifest,
                max_new_controller_calls=1109,allow_materialization=True,restart_worker=True)
        assert loops==['first','restart']and second['error']is None
        assert second['components']['controller']['requests']==second['components']['controller']['actions']==1
        assert second['fresh_case']['helper_baseline']['known_input_tokens']==0
        assert second['campaign_known_cost_floor']==first['campaign_known_cost_floor']
        assert second['cost']['input_tokens']==before['controller']['reported_input_tokens']+3
        assert not blocked
        result={'status':'PASS_REAL_WORKER_CHECKPOINT_RESTART','controller_requests':1,'controller_actions':1,
            'helper_requests':1,'helper_known_input_tokens':3,'helper_reserved_input_tokens':3,
            'original_helper_baseline_input':0,'known_cost_floor':second['campaign_known_cost_floor'],
            'network_connect_attempts':len(blocked),'new_provider_calls':0,
            'restored_same_absolute_work_path':True,'actual_gen412_recovered':False,
            'fixture':'Real 053591 source/Engine/tokenizer/worker; synthetic controller/helper receipts, no semantic evaluation'}
    output=Path(__file__).with_name('independent_worker_check.json')
    output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
