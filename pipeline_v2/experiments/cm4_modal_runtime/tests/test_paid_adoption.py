"""Offline paid-run adoption boundaries; no Modal calls or model execution."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import shutil
from contextlib import ExitStack,contextmanager,nullcontext
from types import SimpleNamespace
from unittest.mock import patch
import unittest
from pipeline_v2.experiments.cm4_modal_runtime import paid_adoption as core
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from pipeline_v2.deployments.modal_cm4_runtime import paid_adoption_service as service

ROOT=Path(__file__).resolve().parents[4]


class Owners(dict):
    def put(self,key,value,skip_if_exists=False):
        if skip_if_exists and key in self:return False
        self[key]=deepcopy(value);return True


class AdoptionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path=ROOT/'cache/r142/adoption-snapshot.json'
        if not path.exists():raise unittest.SkipTest('Actual gen142 snapshot unavailable')
        cls.snapshot=read_json(path);cls.execution=read_json(ROOT/'cache/r142/source-config.json')
        cls.raw=read_json(ROOT/'cache/r142/paid-provider-result.json')

    def setUp(self):
        self.contract=core.build_contract(self.snapshot,self.execution)
        self.config=service.launch('a'*64,self.contract)
        self.owners=Owners(deepcopy(self.snapshot['owners']))

    def inspect(self,config,owners,state_root=None,*,initial):
        return service.inspect_predecessor(config,owners,initial=initial,
            inspect_task=lambda task:self.snapshot['tasks'][task],
            load_graph=lambda:self.snapshot['call_graph'],load_failure=lambda:self.snapshot['failure'],
            load_tip=lambda:core.TIP if initial else{'ordinal':143,'sha256':'c'*64},paid_call_get=lambda call:self.raw)

    def test_contract_and_scope_keep_old_execution(self):
        core.validate_config(self.config,'a'*64,core.RUN)
        self.assertEqual(self.config['max_new_controller_calls'],968)
        self.assertEqual(self.config['execution_scope_controller_calls'],1014)
        self.assertFalse(self.config['allowance_reset'])
        self.assertEqual(self.contract['execution_launch'],self.execution)
        self.assertIsNone(self.snapshot['paid_request']['returned_sha256'])
        self.inspect(self.config,self.owners,initial=True)

    def test_mutated_proof_config_or_paid_identity_rejected(self):
        for key in ('source_tip','source_usage','paid_request','owners','saved_paths'):
            changed=deepcopy(self.snapshot);changed[key]={}
            with self.subTest(key=key),self.assertRaises(RuntimeError):core.build_contract(changed,self.execution)
        for field,value in (('target_run_id','another'),('max_new_controller_calls',1014),
                            ('execution_scope_controller_calls',968),('allowance_reset',True)):
            changed=deepcopy(self.config);changed[field]=value
            with self.subTest(field=field),self.assertRaises(RuntimeError):core.validate_config(changed,'a'*64,core.RUN)

    def test_live_old_writer_mutated_owner_or_tip_rejected(self):
        kwargs={'load_graph':lambda:self.snapshot['call_graph'],'load_failure':lambda:self.snapshot['failure'],
            'load_tip':lambda:core.TIP,'inspect_task':lambda task:self.snapshot['tasks'][task],
            'paid_call_get':lambda call:self.raw}
        task=next(iter(self.snapshot['tasks']))
        with self.assertRaisesRegex(RuntimeError,'task proof changed'):
            service.inspect_predecessor(self.config,self.owners,**{**kwargs,'inspect_task':lambda tid:
                {**self.snapshot['tasks'][tid],'finished_at':0}if tid==task else self.snapshot['tasks'][tid]})
        with self.assertRaisesRegex(RuntimeError,'tip differs'):
            service.inspect_predecessor(self.config,self.owners,**{**kwargs,'load_tip':lambda:{'ordinal':143,'sha256':'c'*64}})
        self.owners['global-cpu-owner']={}
        with self.assertRaisesRegex(RuntimeError,'owner/grant changed'):
            service.inspect_predecessor(self.config,self.owners,**kwargs)

    def test_claim_reentry_only_same_base_call_and_config(self):
        first={'input_id':'in-adopt:1-0','function_call_id':'fc-adopt','task_id':'ta-adopt-one'}
        second={**first,'input_id':'in-adopt:2-1','task_id':'ta-adopt-two'}
        grant,restarting=service.claim(self.owners,self.config,invocation=first,predecessor_inspector=self.inspect)
        self.assertFalse(restarting)
        def task_info(task):return {'task_id':task,'app_id':'ap-adopt','finished_at':3 if task==first['task_id']else 0,
            'status':'GENERIC_STATUS_TERMINATED'if task==first['task_id']else'GENERIC_STATUS_UNSPECIFIED'}
        actual,again=service.claim(self.owners,self.config,invocation=second,
            predecessor_inspector=self.inspect,inspect_task=task_info)
        self.assertTrue(again);self.assertEqual(actual,grant)
        for key,value in self.snapshot['owners'].items():self.assertEqual(self.owners[key],value)
        with self.assertRaises(RuntimeError):
            service.claim(self.owners,self.config,invocation={**second,'function_call_id':'fc-foreign'},
                predecessor_inspector=self.inspect,inspect_task=task_info)
        changed=deepcopy(self.config);changed['manifest_sha256']='b'*64
        with self.assertRaises(RuntimeError):
            service.claim(self.owners,changed,invocation=second,predecessor_inspector=self.inspect,inspect_task=task_info)

    def test_paid_result_hash_is_verified_before_claim(self):
        self.assertEqual(core.raw_file_sha(self.raw),self.snapshot['paid_request']['raw_sha256'])
        changed={**self.raw,'text':self.raw['text']+' altered'}
        self.assertEqual(changed['input_tokens'],6778);self.assertEqual(changed['output_tokens'],116)
        def inspect(config,owners,state_root=None,*,initial):
            return service.inspect_predecessor(config,owners,initial=initial,
                inspect_task=lambda task:self.snapshot['tasks'][task],load_graph=lambda:self.snapshot['call_graph'],
                load_failure=lambda:self.snapshot['failure'],load_tip=lambda:core.TIP,
                paid_call_get=lambda call:changed)
        with self.assertRaisesRegex(RuntimeError,'same-call result differs'):
            service.claim(self.owners,self.config,invocation={'input_id':'in-adopt:1-0',
                'function_call_id':'fc-adopt','task_id':'ta-adopt'},predecessor_inspector=inspect)
        self.assertNotIn(service.FENCE,self.owners)

    def test_paid_raw_validation_preserves_lf_and_crlf_evidence(self):
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            text=json.dumps(self.raw,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)+'\n'
            paths=[]
            for newline in ('\n','\r\n'):
                path=Path(directory)/('lf.json'if newline=='\n'else'crlf.json')
                path.write_bytes(text.replace('\n',newline).encode('utf-8'));paths.append(path)
                before=path.read_bytes()
                core.validate_paid_raw(read_json(path),self.snapshot['paid_request'])
                self.assertEqual(path.read_bytes(),before)
            self.assertNotEqual(paths[0].read_bytes(),paths[1].read_bytes())

    def test_initial_restored_paid_state_is_exact_and_not_rewritten(self):
        work=ROOT/'cache/r142/restored/work';m3=ROOT/'cache/r142/restored/m3'
        if not work.exists():self.skipTest('Actual restored gen142 unavailable')
        before={name:(work/name).read_bytes()for name in('cloud-spec.json','live-checkpoint-ready.json',
            'worker-invocation-baseline.json')}
        core.audit_restored(work,m3,self.contract,initial=True)
        for name,raw in before.items():self.assertEqual((work/name).read_bytes(),raw)

    def test_accounting_counts_paid_receipt_without_new_admission(self):
        old=self.snapshot['source_usage'];helpers=self.snapshot['source_helper_usage']
        result={'components':{'controller':{**old,'actions':140,'reported_input_tokens':old['reported_input_tokens']+6778,
            'reported_output_tokens':old['reported_output_tokens']+116}},'campaign_known_cost_floor':{
            'input_tokens':old['reported_input_tokens']+6778+sum(x['known_input_tokens']for x in helpers.values()),
            'output_tokens':old['reported_output_tokens']+116}}
        value=service.accounting(result,self.config,{'input_tokens':6778,'output_tokens':116})
        self.assertEqual(value['new_provider_admissions_delta'],0)
        self.assertEqual(value['adoption_delta']['known_input_tokens'],6778)
        self.assertEqual(value['adoption_delta']['known_output_tokens'],116)
        self.assertIsNone(service.accounting(result,self.config)['recovered_paid_receipt_known_usage'])

    def test_host_service_real_delta_restore_and_saved_result_same_input_reentry(self):
        """Host lifecycle fixture; old Linux model/profile is gated separately."""
        import modal
        from pipeline_v2.experiments.cm4_modal_runtime import runtime
        from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once,digest
        from pipeline_v2.deployments.modal_cm4_runtime import app,qdrant_service
        from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
        from pipeline_v2.experiments.cm4_modal_runtime import bundle,archive_reference,snapshots,worker_restart
        from pipeline_v2.agent_harness import ledger
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            base=Path(directory);inputs=base/'inputs';state=base/'state';scratch=base/'scratch'
            em=base/'execution-manifest.json';write_once(em,{'retrieval':{'collection':'fixture'}})
            execution_sha=digest(em)
            destination=inputs/'bundles'/execution_sha[:24];destination.mkdir(parents=True)
            shutil.copyfile(em,destination/'manifest.json')
            control=base/'control.json';write_once(control,{'fixture':'control'})
            config=deepcopy(self.config);config['manifest_sha256']=digest(control)
            paths=config['adoption_contract']['snapshot']['saved_paths']
            paths.update(data_root=str((scratch/'root').resolve()),workdir=str((scratch/'work').resolve()),
                job_dir=str((scratch/'work/native').resolve()),source_work=str((scratch/'source/work').resolve()),
                source_m3=str((scratch/'source/m3_runtime').resolve()))
            source_manifest=inputs/'bundles'/core.source.SOURCE_BUNDLE[:24]/'manifest.json'
            source_manifest.parent.mkdir(parents=True);write_once(source_manifest,{})
            paths['source_manifest_path']=str(source_manifest.resolve())
            (inputs/'specs').mkdir();write_once(inputs/'specs/launch.json',config)
            spec={'live_checkpoint':{'contract':self.execution['source_contract']}}
            seed=base/'seed';seed.mkdir();write_once(seed/'cloud-spec.json',spec)
            original_bytes=(seed/'cloud-spec.json').read_bytes()
            cp=DeltaCheckpoints(state/'runs'/core.RUN,{'work':seed,'m3_runtime':base/'seed-m3'},lambda:None,
                {'bundle_sha256':execution_sha,'run_id':core.RUN})
            (base/'seed-m3').mkdir();tip=cp.write('fixture_original_paid_checkpoint')
            fixed_tip={k:tip[k]for k in('ordinal','sha256')}
            identities=[{'input_id':'in-adopt:1-0','function_call_id':'fc-adopt','task_id':'ta-first'},
                {'input_id':'in-adopt:2-1','function_call_id':'fc-adopt','task_id':'ta-second'}]
            modes=[];calls=[];audits=[]
            @contextmanager
            def scratch_factory(run):
                scratch.mkdir()
                try:yield scratch
                finally:shutil.rmtree(scratch)
            def extract(*args):
                root=scratch/'root';root.mkdir();return root
            def inspect(config,owners,state_root,*,initial):
                modes.append(initial)
                if initial:
                    current=DeltaCheckpoints(state/'runs'/core.RUN,{'work':seed,'m3_runtime':base/'seed-m3'},
                        lambda:None,cp.binding).latest()
                    self.assertEqual({k:current[k]for k in('ordinal','sha256')},fixed_tip)
            def audit(work,m3,contract,*,initial):
                audits.append(initial);self.assertEqual((work/'cloud-spec.json').read_bytes(),original_bytes)
                return spec
            old=self.snapshot['source_usage'];helpers=self.snapshot['source_helper_usage']
            result={'components':{'controller':{**old,'actions':140,'reported_input_tokens':old['reported_input_tokens']+6778,
                'reported_output_tokens':old['reported_output_tokens']+116}},'campaign_known_cost_floor':{
                'input_tokens':old['reported_input_tokens']+6778+sum(x['known_input_tokens']for x in helpers.values()),
                'output_tokens':old['reported_output_tokens']+116}}
            def run(*args,**kwargs):
                calls.append(kwargs)
                write_once(scratch/'work/runtime-progress.json',{'paid_reply_recovered':True})
                args[4]('fixture_progress_after_paid_tip',changes={'files':['work/runtime-progress.json'],
                    'databases':[],'stores':[],'writer_quiescent':True})
                return deepcopy(result)
            fake_state=SimpleNamespace(receipts={self.snapshot['paid_request']['request_id']:
                {'status':'success','input_tokens':6778,'output_tokens':116}})
            with ExitStack()as stack:
                for target,attribute,value in ((core,'EXECUTION_MANIFEST',execution_sha),(core,'TIP',fixed_tip),
                    (core,'validate_contract',lambda *a:None),(core,'validate_config',lambda value,*a:value),
                    (service,'validate_config',lambda value,*a:value),(service,'inspect_predecessor',inspect),
                    (core,'audit_restored',audit),(service,'verify_owner',lambda *a:None),
                    (app,'check_scratch_space',lambda *a:None),(bundle,'extract_bundle',extract),
                    (archive_reference,'resolve_archive',lambda *a:None),
                    (service.original,'restore_source',lambda *a:None),
                    (snapshots,'find_verified_snapshot',lambda *a,**k:{'path':'fixture.snapshot'}),
                    (qdrant_service,'sidecar',lambda *a,**k:nullcontext()),
                    (qdrant_service,'verify_snapshot_database',lambda *a:None),(runtime,'run_native',run),
                    (ledger,'Ledger',lambda *a:SimpleNamespace(read=lambda:[])),(ledger,'RunState',lambda *a:fake_state)):
                    stack.enter_context(patch.object(target,attribute,value))
                stack.enter_context(patch.object(worker_restart,'runtime_identity',side_effect=identities))
                stack.enter_context(patch.object(worker_restart,'task_info',side_effect=lambda task:{'task_id':task,
                    'app_id':'ap-fixture','finished_at':3 if task=='ta-first'else 0,
                    'status':'GENERIC_STATUS_TERMINATED'if task=='ta-first'else'GENERIC_STATUS_UNSPECIFIED'}))
                stack.enter_context(patch.object(modal.Workspace,'from_context',return_value=SimpleNamespace(
                    hydrate=lambda:SimpleNamespace(name='vanmmm400'))))
                stack.enter_context(patch.object(modal.Function,'from_name',return_value=SimpleNamespace(
                    hydrate=lambda:SimpleNamespace(object_id=core.source.fresh_case.FUNCTION_IDS['cpu']))))
                kwargs={'manifest_path':control,'manifest':{},'owners':self.owners,'commit':lambda:None,
                    'scratch_factory':scratch_factory,'failure_factory':lambda *a:nullcontext(),
                    'inputs_root':inputs,'state_root':state}
                first=service.execute_adoption(digest(control)[:24],core.RUN,'launch.json',**kwargs)
                second=service.execute_adoption(digest(control)[:24],core.RUN,'launch.json',**kwargs)
            self.assertEqual(len(calls),1)
            self.assertTrue(calls[0]['restart_worker']);self.assertEqual(calls[0]['max_new_controller_calls'],1014)
            self.assertEqual(first['result'],second['result']);self.assertEqual(modes,[True,True,False,False])
            self.assertEqual(audits,[True,False]);self.assertEqual(second['new_provider_admissions_delta'],0)
            for key,value in self.snapshot['owners'].items():self.assertEqual(self.owners[key],value)


if __name__=='__main__':unittest.main()
