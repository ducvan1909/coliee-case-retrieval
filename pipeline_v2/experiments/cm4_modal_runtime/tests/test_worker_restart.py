"""Offline crash/re-entry and paid-call replay, no Modal provider requests."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase,main
from unittest.mock import patch
from contextlib import ExitStack,contextmanager,nullcontext
import shutil

from pipeline_v2.experiments.cm4_modal_runtime import worker_restart as restart
from pipeline_v2.experiments.cm4_modal_runtime.effects import EffectJournal,UnknownEffectError
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints,VERSION
from pipeline_v2.deployments.modal_cm4_runtime.restart_service import finish_fresh,terminal_marker
from pipeline_v2.agent_harness import modal_qwen
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.raw_capture import _sealed,VERSION as RAW_VERSION


class Owners:
    def __init__(self):self.data={}
    def get(self,key):return deepcopy(self.data.get(key))
    def put(self,key,value,skip_if_exists=False):
        if skip_if_exists and key in self.data:return False
        self.data[key]=deepcopy(value);return True
    def pop(self,key):return self.data.pop(key)


def identity(task):return {'input_id':'in-input','function_call_id':'fc-parent','task_id':task}
def info(task,finished=0,app='ap-test'):
    return {'task_id':task,'finished_at':finished,'app_id':app,
        'status':'GENERIC_STATUS_TERMINATED'if finished else'GENERIC_STATUS_UNSPECIFIED'}


class ClaimTests(TestCase):
    def test_input_parser_accepts_only_base_or_numeric_attempt_suffix(self):
        for raw in ('in-input','in-01ABC_xyz-9','in-input:1796193451510-0','in-input:1796193451511-3'):
            self.assertEqual(restart.stable_input_id(raw),raw.split(':')[0])
        for raw in (None,'','in-','fc-input','in-input:','in-input:0','in-input:0-',
                    'in-input:-0','in-input:a-0','in-input:1-0:2-0','in-input:1-0x',
                    'in-input:1-0\n',' in-input','in-input/other','in-input:１２-０'):
            with self.subTest(raw=raw),self.assertRaises(RuntimeError):restart.stable_input_id(raw)

    def test_attempt_suffix_changes_keep_raw_ids_and_takeover_once(self):
        owners=Owners();candidate={'run_id':'run'};config={'bundle':'a'*64}
        first={**identity('ta-one'),'input_id':'in-input:1796193451510-0'}
        second={**identity('ta-two'),'input_id':'in-input:1796193451999-1'}
        tasks={'ta-one':info('ta-one',3),'ta-two':info('ta-two')}
        grant,again=restart.admit(owners,'grant',candidate,first,config,inspect_task=tasks.__getitem__)
        self.assertFalse(again)
        restored,again=restart.admit(owners,'grant',candidate,second,config,inspect_task=tasks.__getitem__)
        self.assertTrue(again);self.assertEqual(restored,grant)
        self.assertEqual(owners.data['grant']['worker_restart']['input_id'],first['input_id'])
        edge=deepcopy(owners.data['grant:restart-after:ta-one'])
        self.assertEqual(edge['input_id'],second['input_id'])
        # An already authenticated attempt can be inspected idempotently,
        # without changing any original raw ID or adding another edge.
        self.assertEqual(restart.admit(owners,'grant',candidate,second,config,
            inspect_task=tasks.__getitem__),(grant,True))
        self.assertEqual(owners.data['grant:restart-after:ta-one'],edge)
        proof=restart.takeover_proof(owners,'grant',second,{'run_id':'run'})
        self.assertEqual(proof['identity'],second)
        third={**second,'task_id':'ta-three','input_id':'in-input:1796193452999-2'}
        tasks.update({'ta-two':info('ta-two',4),'ta-three':info('ta-three')})
        restart.admit(owners,'grant',candidate,third,config,inspect_task=tasks.__getitem__)
        with self.assertRaisesRegex(RuntimeError,'superseded'):
            restart.takeover_proof(owners,'grant',second,{'run_id':'run'})
        with self.assertRaises(RuntimeError):
            restart.admit(owners,'grant',candidate,second,config,inspect_task=tasks.__getitem__)

    def test_attempt_suffix_is_not_authorization_for_other_invocations(self):
        for mode in ('base','call','config','version','live','app','malformed','edge_base','edge_call','edge_config'):
            with self.subTest(mode=mode):
                owners=Owners();candidate={'run_id':'run'};config={'bundle':'a'*64}
                first={**identity('ta-one'),'input_id':'in-input:1-0'}
                second={**identity('ta-two'),'input_id':'in-input:2-1'}
                tasks={'ta-one':info('ta-one',3),'ta-two':info('ta-two')}
                restart.admit(owners,'grant',candidate,first,config,inspect_task=tasks.__getitem__)
                if mode=='base':second['input_id']='in-other:2-1'
                elif mode=='call':second['function_call_id']='fc-other'
                elif mode=='config':config={'bundle':'b'*64}
                elif mode=='version':owners.data['grant']['worker_restart']['version']='other'
                elif mode=='live':tasks['ta-one']=info('ta-one')
                elif mode=='app':tasks['ta-one']=info('ta-one',3,'ap-other')
                elif mode=='malformed':second['input_id']='in-input:2'
                else:
                    restart.admit(owners,'grant',candidate,second,config,inspect_task=tasks.__getitem__)
                    field,value={'edge_base':('input_id','in-other:2-1'),
                        'edge_call':('function_call_id','fc-other'),'edge_config':('config_sha256','b'*64)}[mode]
                    owners.data['grant:restart-after:ta-one'][field]=value
                with self.assertRaises(RuntimeError):
                    restart.admit(owners,'grant',candidate,second,config,inspect_task=tasks.__getitem__)

    def test_takeover_proof_checks_base_call_version_and_edge_config(self):
        o,c,cfg,tasks,_=self.setup_claim()
        tasks['ta-one']=info('ta-one',3);tasks['ta-two']=info('ta-two')
        current={**identity('ta-two'),'input_id':'in-input:2-1'}
        restart.admit(o,'grant',c,current,cfg,inspect_task=tasks.__getitem__)
        for changed in ({**current,'input_id':'in-other:2-1'},
                        {**current,'function_call_id':'fc-other'},
                        {**current,'input_id':'in-input:2'}):
            with self.assertRaises(RuntimeError):restart.takeover_proof(o,'grant',changed,{})
        original=deepcopy(o.data)
        for target,field,value in (('grant','version','other'),
                ('grant:restart-after:ta-one','config_sha256','b'*64),
                ('grant:restart-after:ta-one','input_id','in-other:2-1')):
            o.data=deepcopy(original)
            if target=='grant':o.data[target]['worker_restart'][field]=value
            else:o.data[target][field]=value
            with self.assertRaises(RuntimeError):restart.takeover_proof(o,'grant',current,{})

    def setup_claim(self):
        owners=Owners();candidate={'run_id':'run','owner':{'run_id':'run','nonce':'first'}}
        config={'bundle':'a'*64};tasks={'ta-one':info('ta-one')}
        grant,again=restart.admit(owners,'grant',candidate,identity('ta-one'),config,inspect_task=tasks.__getitem__)
        self.assertFalse(again)
        self.assertEqual(grant['worker_restart']['input_id'],'in-input')
        return owners,candidate,config,tasks,grant

    def test_multiple_preemptions_follow_the_latest_writer(self):
        o,c,cfg,tasks,grant=self.setup_claim()
        for old,new in (('ta-one','ta-two'),('ta-two','ta-three')):
            tasks[old]=info(old,3);tasks[new]=info(new)
            actual,again=restart.admit(o,'grant',{**c,'owner':{'run_id':'run','nonce':'new'}},
                identity(new),cfg,inspect_task=tasks.__getitem__)
            self.assertTrue(again);self.assertEqual(actual,grant)
            proof=restart.takeover_proof(o,'grant',identity(new),{'run_id':'run'})
            self.assertEqual(proof['previous_task']['task_id'],old)
        with self.assertRaises(RuntimeError):
            restart.admit(o,'grant',c,identity('ta-two'),cfg,inspect_task=tasks.__getitem__)

    def test_live_predecessor_or_other_app_or_other_invocation_is_blocked(self):
        o,c,cfg,tasks,_=self.setup_claim();tasks['ta-two']=info('ta-two')
        with self.assertRaises(RuntimeError):restart.admit(o,'grant',c,identity('ta-two'),cfg,inspect_task=tasks.__getitem__)
        tasks['ta-one']=info('ta-one',5,app='ap-other')
        with self.assertRaises(RuntimeError):restart.admit(o,'grant',c,identity('ta-two'),cfg,inspect_task=tasks.__getitem__)
        for changed in ({**identity('ta-two'),'input_id':'in-other'},identity('ta-two')):
            with self.assertRaises(RuntimeError):
                restart.admit(o,'grant',c,changed,{'bundle':'b'*64},inspect_task=tasks.__getitem__)
        self.assertNotIn('grant:restart-after:ta-one',o.data)

    def test_legacy_grant_cannot_be_adopted_and_original_task_cannot_reenter(self):
        o,c,cfg,tasks,_=self.setup_claim()
        with self.assertRaises(RuntimeError):restart.admit(o,'grant',c,identity('ta-one'),cfg,inspect_task=tasks.__getitem__)
        o.data['legacy']=c
        with self.assertRaises(RuntimeError):restart.admit(o,'legacy',c,identity('ta-one'),cfg,inspect_task=tasks.__getitem__)


class PublicationTests(TestCase):
    def fixture(self,base):
        work=base/'work';work.mkdir();write_once(work/'one.json',{'value':1})
        binding={'run_id':'run','bundle_sha256':'a'*64}
        cp=DeltaCheckpoints(base/'state',{'work':work},lambda:None,binding)
        head=cp.write('base')
        proof={'version':restart.VERSION,'identity':identity('ta-new'),'binding':binding,
            'previous_writer_terminal':True,'previous_task':info('ta-old',3)}
        return cp,head,proof

    def test_unsealed_tail_preserved_then_sealed_prefix_restored(self):
        with TemporaryDirectory(dir=Path.cwd()/'cache',prefix='wr-')as d:
            base=Path(d);cp,head,proof=self.fixture(base)
            tail=base/'state/generations/00000000000000000002.json'
            raw=json.dumps({'version':VERSION,'ordinal':2,'binding':cp.binding,
                'parent_sha256':head['sha256'],'kind':'delta'}).encode()
            tail.write_bytes(raw)
            with self.assertRaises(ValueError):cp.latest()
            self.assertEqual(cp.recover_interrupted_publication(proof)['sha256'],head['sha256'])
            self.assertFalse(tail.exists())
            copies=list((base/'state/interrupted-publications').glob('*/00000000000000000002.json'))
            self.assertEqual(len(copies),1);self.assertEqual(copies[0].read_bytes(),raw)
            out=base/'restored';reader=DeltaCheckpoints(base/'state',{'work':out},lambda:None,cp.binding)
            reader.restore();self.assertEqual(read_json(out/'one.json'),{'value':1})

    def test_sealed_corruption_seal_only_and_foreign_tail_not_quarantined(self):
        for mode in ('sealed','seal_only','foreign','live_writer'):
            with self.subTest(mode=mode),TemporaryDirectory(dir=Path.cwd()/'cache',prefix='wr-')as d:
                base=Path(d);cp,head,proof=self.fixture(base);folder=base/'state/generations'
                if mode=='sealed':(folder/'00000000000000000001.sha256').write_text('0'*64)
                elif mode=='seal_only':(folder/'00000000000000000002.sha256').write_text('0'*64)
                elif mode=='foreign':
                    (folder/'00000000000000000002.json').write_text(json.dumps({'binding':{},'ordinal':2,'parent_sha256':head['sha256']}))
                else:proof['previous_task']['finished_at']=0
                with self.assertRaises(ValueError):cp.recover_interrupted_publication(proof)
                self.assertFalse((base/'state/interrupted-publications').exists())


class ControllerRecoveryTests(TestCase):
    def fixture(self,base,*,returned=True,submitted=True,finish='stop',policy=True):
        job=base/'native';job.mkdir();events=[];caps={'policy':'expected'}
        body=b'{"max_output_tokens":20}';request='a'*64;schema={'type':'object'}
        admission={'request_id':request,'payload':body.decode(),'admitted_input_tokens':100,'output_token_cap':20}
        state=SimpleNamespace(in_flight=admission,active_action=None)
        transport=SimpleNamespace(verify_frozen_request=lambda *a:('PROMPT',100),receipts=[],last_call_id=None)
        class Engine:
            def state(self):return state
            def _manifest(self,record):return {'schema':schema,'cm_prompt_spec':{'output_token_cap':20}}
            def reply(self,*args,**kwargs):events.append((args,kwargs));state.in_flight=None
        capture=job/'raw_requests'/request;capture.mkdir(parents=True)
        _sealed(capture/'attempt.json',{'policy':RAW_VERSION,'request_id':request,
            'payload_sha256':sha256(body).hexdigest(),'schema_sha256':fingerprint(schema),
            'output_cap':20,'expected_structured_outputs_policy':caps})
        journal=EffectJournal(base/'effects',lambda why:None,controller_capture_root=job/'raw_requests')
        with journal.controller_request(request):
            folder=journal.begin('controller','spawn',['PROMPT',schema,20],{})
        if submitted:journal.submitted(folder,'fc-existing')
        raw={'text':'{"action":"finish_case_review","args":{}}','input_tokens':100,'output_tokens':9,
            'latency_seconds':1,'finish_reason':finish,'model':modal_qwen.MODEL,
            'revision':modal_qwen.MODEL_REVISION,'vllm_version':modal_qwen.VLLM_VERSION,'gpu':'NVIDIA L40S',
            'structured_outputs_policy':caps if policy else{'wrong':True}}
        if returned:journal.returned(folder,raw)
        spec={'job_dir':str(job),'workdir':str(base),'expected_structured_outputs_policy':caps}
        return Engine(),transport,journal,spec,events,raw

    def test_paid_raw_is_validated_and_used_once_without_provider(self):
        with TemporaryDirectory(dir=Path.cwd()/'cache',prefix='wr-')as d:
            e,t,j,s,events,_=self.fixture(Path(d))
            self.assertTrue(restart.recover_controller(e,t,j,s,lambda why:None,
                resolve_call=lambda _:self.fail('Paid raw must not poll or spawn')))
            self.assertEqual(len(events),1);self.assertEqual(events[0][1]['telemetry'].input_tokens,100)
            self.assertFalse(restart.recover_controller(e,t,j,s,lambda why:None))
            self.assertEqual(len(events),1)

    def test_saved_call_is_polled_without_spawning(self):
        with TemporaryDirectory(dir=Path.cwd()/'cache',prefix='wr-')as d:
            e,t,j,s,events,raw=self.fixture(Path(d),returned=False)
            calls=[]
            class Call:
                object_id='fc-existing'
                def get(self,**kw):calls.append(kw);return raw
            restart.recover_controller(e,t,j,s,lambda why:None,resolve_call=lambda key:Call())
            self.assertEqual(len(calls),1);self.assertEqual(len(events),1);self.assertFalse(j.unresolved())

    def test_no_call_id_never_resends_or_creates_receipt(self):
        with TemporaryDirectory(dir=Path.cwd()/'cache',prefix='wr-')as d:
            e,t,j,s,events,_=self.fixture(Path(d),returned=False,submitted=False)
            with self.assertRaises(UnknownEffectError):
                restart.recover_controller(e,t,j,s,lambda why:None,resolve_call=lambda _:self.fail('No RPC'))
            self.assertFalse(events);self.assertTrue(e.state().in_flight)

    def test_policy_or_length_errors_preserve_paid_usage_without_action(self):
        for policy,finish in ((False,'stop'),(True,'length')):
            with self.subTest(policy=policy,finish=finish),TemporaryDirectory(dir=Path.cwd()/'cache',prefix='wr-')as d:
                e,t,j,s,events,_=self.fixture(Path(d),policy=policy,finish=finish)
                restart.recover_controller(e,t,j,s,lambda why:None)
                self.assertEqual(len(events),1);value=events[0][1]
                self.assertEqual(value['status'],'error');self.assertNotIn('action',value)
                self.assertEqual(value['telemetry'].input_tokens,100)
                self.assertEqual(value['telemetry'].output_tokens,9)

    def test_tampered_raw_capture_or_provider_raw_is_blocked(self):
        for mode in ('capture','raw','active_action'):
            with self.subTest(mode=mode),TemporaryDirectory(dir=Path.cwd()/'cache',prefix='wr-')as d:
                base=Path(d);e,t,j,s,events,_=self.fixture(base)
                if mode=='capture':(base/'native/raw_requests'/('a'*64)/'attempt.json').write_text('{}')
                elif mode=='raw':next((base/'effects').glob('*/raw.json')).write_text('{}')
                else:e.state().active_action={'id':'unfinished'}
                with self.assertRaises(UnknownEffectError):restart.recover_controller(e,t,j,s,lambda why:None)
                self.assertFalse(events)


class BaselineAndTerminalTests(TestCase):
    def test_baseline_is_original_not_the_usage_at_restart(self):
        with TemporaryDirectory(dir=Path.cwd()/'cache',prefix='wr-')as d:
            base=Path(d);spec={'job':'unchanged'};baseline={'requests':13,'reported_input_tokens':79473}
            restart.save_baseline(base,spec,baseline,seed={'imported':True},helper_baseline={'input_tokens':0})
            self.assertEqual(restart.load_baseline(base,spec)['controller_baseline'],baseline)
            with self.assertRaises(RuntimeError):restart.save_baseline(base,spec,{'requests':95})
            with self.assertRaises(RuntimeError):restart.load_baseline(base,{'job':'changed'})

    def test_terminal_replay_after_release_never_pops_a_later_owner(self):
        o=Owners();owner={'run':'old'};o.put('global-cpu-owner',owner)
        cfg={'target_run_id':'run','manifest_sha256':'a'*64};grant={'value':{'owner':owner}}
        result={'status':'partial','error':None,'unknown_cost':{'input_tokens':False,'output_tokens':False},
            'terminal_review':{'sha256':'b'*64}}
        self.assertTrue(finish_fresh(o,cfg,grant,result));self.assertIsNone(o.get('global-cpu-owner'))
        foreign={'run':'next'};o.put('global-cpu-owner',foreign)
        self.assertTrue(finish_fresh(o,cfg,grant,result));self.assertEqual(o.get('global-cpu-owner'),foreign)
        self.assertEqual(terminal_marker(o,cfg,'fresh')['status'],'partial')
        o.data['independent-case-terminal:run']['manifest_sha256']='c'*64
        with self.assertRaises(RuntimeError):terminal_marker(o,cfg,'fresh')

    def test_crash_after_terminal_marker_before_release_is_idempotent(self):
        o=Owners();owner={'run':'old'};o.put('global-cpu-owner',owner)
        cfg={'target_run_id':'run','manifest_sha256':'a'*64};grant={'value':{'owner':owner}}
        result={'status':'partial','error':None,'unknown_cost':{'input_tokens':False,'output_tokens':False},
            'terminal_review':{'sha256':'b'*64}}
        with patch.object(o,'pop',side_effect=RuntimeError('simulated crash')):
            with self.assertRaises(RuntimeError):finish_fresh(o,cfg,grant,result)
        self.assertIsNotNone(o.get('independent-case-terminal:run'))
        self.assertEqual(o.get('global-cpu-owner'),owner)
        self.assertTrue(finish_fresh(o,cfg,grant,result));self.assertIsNone(o.get('global-cpu-owner'))

    def test_survey_successor_terminal_replay_keeps_parent_grants_and_foreign_owner(self):
        from pipeline_v2.deployments.modal_cm4_runtime import survey_b_resume_service as service
        from pipeline_v2.experiments.cm4_modal_runtime import survey_ab
        o=Owners();owner={'run':'B'}
        contract={'source_owner':owner,'source_grant':{'source':'original-B'},
            'source_tip':{'ordinal':44,'sha256':'b'*64}}
        cfg={'source_contract':contract,'target_run_id':'successor','manifest_sha256':'a'*64}
        grant={'bound':'grant'}
        o.put('global-cpu-owner',owner);o.put(survey_ab.grant_key('B'),contract['source_grant'])
        o.put(service.FENCE,grant);o.put(service.grant_key(contract),grant)
        result={'status':'partial','error':None,'unknown_cost':{'input_tokens':False,'output_tokens':False},
            'components':{'controller':{'requests':95,'actions':94}},'cost':{'input_tokens':463627,'output_tokens':9848},
            'survey_b_resume':{'contract':contract},'operational_state':{
                'in_flight':False,'active_action':False,'pending_action':False,'unknown_effects':0}}
        self.assertTrue(service.finish(o,cfg,grant,result));self.assertIsNone(o.get('global-cpu-owner'))
        foreign={'run':'next'};o.put('global-cpu-owner',foreign)
        self.assertTrue(service.finish(o,cfg,grant,result));self.assertEqual(o.get('global-cpu-owner'),foreign)
        self.assertEqual(o.get(survey_ab.grant_key('B')),contract['source_grant'])


class ServiceRestartTests(TestCase):
    def test_real_checkpoint_service_reentry_returns_saved_result_without_repeating_work(self):
        from pipeline_v2.deployments.modal_cm4_runtime import restart_service,fresh_case_service,qdrant_service
        from pipeline_v2.deployments.modal_cm4_runtime import app as deployment
        from pipeline_v2.experiments.cm4_modal_runtime import runtime,fresh_case,archive_reference,bundle,snapshots
        with TemporaryDirectory(dir=Path.cwd()/'cache',prefix='wrs-')as d:
            base=Path(d);inputs=base/'inputs';state=base/'state';scratch=base/'scratch'
            mp=inputs/'bundles/manifest.json';write_once(mp,{'small':'fixture'})
            h=sha256(mp.read_bytes()).hexdigest();run=fresh_case_service.RUN
            from pipeline_v2.experiments.cm4_modal_runtime.runtime_profile import descriptor
            cfg={'manifest_sha256':h,'target_run_id':run,'max_new_controller_calls':1109,
                 'runtime_profile':descriptor()}
            write_once(inputs/'specs/config.json',cfg)
            owners=Owners();calls=[];which=[identity('ta-one')]
            tasks={'ta-one':info('ta-one'),'ta-two':info('ta-two')}
            @contextmanager
            def local_scratch(_):
                scratch.mkdir()
                try:yield scratch
                finally:shutil.rmtree(scratch)
            def extract(_archive,target,_manifest):
                target.mkdir(parents=True);return target
            def spec(root,_manifest,work,**kwargs):
                return {'data_root':str(root),'workdir':str(work),'job_dir':str(work/'native')}
            result={'status':'partial','error':None,'unknown_cost':{'input_tokens':False,'output_tokens':False},
                'terminal_review':{'sha256':'b'*64}}
            def execute(root,manifest,specpath,work,checkpoint,**kwargs):
                calls.append('provider-work')
                write_once(work/'paid-cache.json',{'already_paid':True})
                checkpoint('paid_result',changes={'files':['work/paid-cache.json'],
                    'databases':[],'stores':[],'writer_quiescent':True})
                return deepcopy(result)
            method=SimpleNamespace(object_id=fresh_case.FUNCTION_IDS['cpu'])
            with ExitStack()as stack:
                stack.enter_context(patch('modal.Workspace.from_context',return_value=SimpleNamespace(
                    hydrate=lambda:SimpleNamespace(name='vanmmm400'))))
                stack.enter_context(patch('modal.Function.from_name',return_value=SimpleNamespace(hydrate=lambda:method)))
                stack.enter_context(patch.object(restart,'runtime_identity',side_effect=lambda:which[0]))
                stack.enter_context(patch.object(restart,'task_info',side_effect=tasks.__getitem__))
                stack.enter_context(patch.object(fresh_case_service,'validate_config',side_effect=lambda *a:cfg))
                stack.enter_context(patch.object(fresh_case,'make_spec',side_effect=spec))
                stack.enter_context(patch.object(fresh_case,'validate_spec'))
                stack.enter_context(patch.object(archive_reference,'resolve_archive',return_value=Path('/unused')))
                stack.enter_context(patch.object(bundle,'extract_bundle',side_effect=extract))
                stack.enter_context(patch.object(deployment,'check_scratch_space'))
                stack.enter_context(patch.object(snapshots,'find_verified_snapshot',return_value={'path':Path('/unused')}))
                stack.enter_context(patch.object(qdrant_service,'sidecar',side_effect=lambda *a,**k:nullcontext()))
                stack.enter_context(patch.object(qdrant_service,'verify_snapshot_database'))
                stack.enter_context(patch.object(runtime,'run_native',side_effect=execute))
                args={'manifest_path':mp,'manifest':{'retrieval':{'collection':'fixture'}},'owners':owners,'commit':lambda:None,
                    'scratch_factory':local_scratch,'failure_factory':lambda *a:nullcontext(),
                    'inputs_root':inputs,'state_root':state}
                first=restart_service.execute('fresh',h[:24],run,'config.json',**args)
                self.assertFalse(first['owner_retained_for_inspection'])
                self.assertEqual(calls,['provider-work'])
                tasks['ta-one']=info('ta-one',4);which[0]=identity('ta-two')
                foreign={'run_id':'later-campaign'};owners.put('global-cpu-owner',foreign)
                second=restart_service.execute('fresh',h[:24],run,'config.json',**args)
                self.assertEqual(first,second);self.assertEqual(calls,['provider-work'])
                self.assertEqual(owners.get('global-cpu-owner'),foreign)
                owners.data['independent-case-terminal:'+run]['manifest_sha256']='c'*64
                with self.assertRaises(RuntimeError):
                    restart_service.execute('fresh',h[:24],run,'config.json',**args)
                self.assertEqual(calls,['provider-work'])


class ActualWorkerInitializationTests(TestCase):
    def test_preinit_restart_without_ledger_and_final_checkpoint_restore_use_real_worker(self):
        import socket
        from pipeline_v2.checkpoint_tracking import Registry,activate
        from pipeline_v2.experiments.cm4_modal_runtime import fresh_case,worker
        from pipeline_v2.experiments.context_manager_v2 import live
        from .test_fresh_case_worker import ROOT,current_manifest
        from .test_recovery_worker import frozen_local_plan
        with TemporaryDirectory(dir=ROOT/'cache',prefix='wra-')as d:
            base=Path(d);work=base/'w';work.mkdir();manifest=current_manifest()
            for name in ('pipeline_v2/experiments/cm4_modal_runtime/worker_restart.py',
                         'pipeline_v2/deployments/modal_cm4_runtime/restart_service.py'):
                manifest['code'][name]=sha256((ROOT/name).read_bytes()).hexdigest()
                manifest['files'][name]={'sha256':manifest['code'][name],'bytes':(ROOT/name).stat().st_size}
            mp=base/'m.json';write_once(mp,manifest)
            spec=fresh_case.make_spec(ROOT,mp,work,authorized=True)
            cp=DeltaCheckpoints(base/'state',{'work':work},lambda:None,
                {'run_id':'offline-restart','bundle_sha256':sha256(mp.read_bytes()).hexdigest()})
            cp.write('service_initialized_before_worker')
            self.assertFalse((work/'native/session/events.sqlite3').exists())
            frozen=[False];phases=[];registry=Registry({'work':work})
            def checkpoint(reason):
                if frozen[0]:return
                with registry.barrier()as changes:cp.write(reason,changes)
                if reason=='helper_budget_stop':frozen[0]=True
            def loop(engine,*args,**kwargs):
                phases.append('initialized')
                self.assertEqual(engine.state().usage()['requests'],0)
                self.assertIsNone(engine.state().final)
                self.assertTrue(restart.baseline_path(work).exists())
                engine.stop('offline_budget_stop',status='budget')
                checkpoint('helper_budget_stop')
            with (activate(registry),patch.object(socket.socket,'connect',side_effect=AssertionError('No network')),
                    patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan),
                    patch.object(live,'run_loop',side_effect=loop)):
                first=worker.execute(spec,ROOT,work,checkpoint,manifest=manifest,
                    max_new_controller_calls=1109,allow_materialization=True,restart_worker=True)
            self.assertEqual(first['cost']['input_tokens'],0)
            self.assertTrue(work.resolve().is_relative_to(base.resolve()))
            shutil.rmtree(work)
            reader=DeltaCheckpoints(base/'state',{'work':work},lambda:None,cp.binding);reader.restore()
            self.assertFalse((work/'terminal-review.json').exists())
            self.assertFalse((work/'worker-terminal-result.json').exists())
            original=restart.load_baseline(work,spec)
            registry2=Registry({'work':work})
            def checkpoint2(reason):
                with registry2.barrier()as changes:reader.write(reason,changes)
            def final_loop(engine,*args,**kwargs):
                phases.append('restored-final')
                self.assertIsNotNone(engine.state().final)
                self.assertEqual(engine.state().usage()['requests'],0)
            with (activate(registry2),patch.object(socket.socket,'connect',side_effect=AssertionError('No network')),
                    patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan),
                    patch.object(live,'run_loop',side_effect=final_loop)):
                second=worker.execute(spec,ROOT,work,checkpoint2,manifest=manifest,
                    max_new_controller_calls=1109,allow_materialization=True,restart_worker=True)
            self.assertEqual(phases,['initialized','restored-final'])
            self.assertEqual(restart.load_baseline(work,spec),original)
            self.assertEqual(second['components']['controller']['requests'],0)
            self.assertEqual(second['cost']['input_tokens'],0)



if __name__=='__main__':main()
