"""Runtime lifecycle fixtures exercise host mechanics, never model quality."""
from copy import deepcopy
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.cm4_citation_p3 import core, execution, runner, worker


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        cache=Path(__file__).resolve().parents[4]/'cache'
        self.temp=TemporaryDirectory(prefix='p3t-',dir=cache);self.root=Path(self.temp.name).resolve()
        assert self.root.is_relative_to(cache.resolve())
        self.addCleanup(self.temp.cleanup)
        sources=self.root/'data/task1_train_files_2026/cases';sources.mkdir(parents=True)
        for name,text in [('a.txt','first source'),('b.txt','second source')]: (sources/name).write_text(text)
        package=self.root/'pipeline_v2';package.mkdir()
        (package/'__init__.py').write_text('')
        (package/'native.py').write_text("value='baseline'\n")
        (package/'configs').mkdir();(package/'configs/fixture.json').write_text('{}')
        (self.root/'tokenizer').mkdir();(self.root/'tokenizer/pin.json').write_text('{}')
        settings={'model_pin':{'model':core.MODEL,'revision':core.MODEL_REVISION,'vllm_version':core.VLLM_VERSION},
            'budget_policy':None,'retrieval_pin':{'expected_snapshot':{},'reranker':{'function_id':'fixture'}},
            'generation_proposal':{'controller':{'function_id':'fixture'}},
            'native_settings_template':{'tokenizer_dir':'tokenizer'}}
        self.origin=self.root/'draft';core.draft_manifest(self.root,self.origin,['a','b'],1,7,settings)
        (package/'native.py').write_text("value='treatment'\n")

    def prepare(self,approved=False,*,arms=None,**caps):
        config=execution.preflight_config()
        if approved: config['approvals']={key:True for key in execution.APPROVALS}
        config['global_budget'].update(caps)
        def local(spec,mode):
            s=core.read(spec)
            self.assertEqual(mode,'prepare')
            return {'query_id':s['query_id'],'arm':s['arm'],'status':'prepared','error':None,
                    'components':{'controller':{'requests':0},'embedding':{'embedding_reservations':0},
                                  'reranker':{'admitted':0}},
                    'preflight':{'status':'ready','admitted':False,'input_tokens':500}}
        directory=self.root/'runtime'
        with patch('pipeline_v2.experiments.cm4_citation_p3.native_adapter.execute_spec',side_effect=local):
            manifest=execution.stage_runtime(self.root,self.origin,directory,config,arms=arms)
        return directory,manifest

    def test_single_citation_arm_is_sealed_before_prepare_and_only_that_job_runs(self):
        directory,m=self.prepare(True,arms=['citation_native_v2'])
        self.assertEqual(m['arms'],['citation_native_v2']);self.assertEqual(len(m['jobs']),1)
        self.assertTrue(m['execution_ready']);self.assertFalse(m['paired_comparison_confirmed'])
        self.assertEqual(m['jobs'][0]['arm'],'citation_native_v2')
        self.assertEqual(len(list((directory/'jobs').glob('*/spec.json'))),1)
        self.assertTrue((directory/'baseline_snapshot/pipeline_v2/native.py').exists())
        with patch('pipeline_v2.experiments.cm4_citation_p3.native_adapter.execute_spec',side_effect=self.result) as adapter:
            state=runner.run(directory,limit=1)
            self.assertEqual(adapter.call_count,1)
            spec=core.read(adapter.call_args.args[0]);self.assertEqual(spec['arm'],'citation_native_v2')
        self.assertEqual(state['accounting']['submitted_jobs'],1)

    def test_invalid_arm_selection_fails_before_creating_namespace(self):
        for arms in ([],['unknown'],['citation_native_v2','citation_native_v2']):
            with self.subTest(arms=arms):
                with self.assertRaises(HarnessError):
                    execution.stage_runtime(self.root,self.origin,self.root/'invalid-runtime',arms=arms)
                self.assertFalse((self.root/'invalid-runtime').exists())

    def add_embedding_fixture(self):
        vendor=self.root/'pipeline_v2/vendor/fixture_tokenizer/revision';vendor.mkdir(parents=True)
        contents={'tokenizer.json':b'{"fixture":true}','README.md':b'Nonlegal tokenizer dependency fixture'}
        for name,raw in contents.items():(vendor/name).write_bytes(raw)
        lock={'schema_version':'pipeline-v2-tokenizer-lock-1','model_id':'Qwen/Qwen3-Embedding-4B',
              'assets_dir':vendor.relative_to(self.root).as_posix(),
              'files':{name:{'sha256':core.digest(raw),'byte_length':len(raw)} for name,raw in contents.items()}}
        (self.root/'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json').write_text(json.dumps(lock))
        (self.root/'pipeline_v2/configs/m3_full.json').write_text('{}')
        return vendor,lock

    def test_embedding_assets_are_pinned_in_data_and_both_frozen_roots(self):
        vendor,lock=self.add_embedding_fixture();directory,m=self.prepare()
        for name,expected in lock['files'].items():
            relative=(vendor/name).relative_to(self.root).as_posix()
            self.assertEqual(m['data_dependencies'][relative],expected['sha256'])
            self.assertEqual(m['solver_snapshot'][relative],expected['sha256'])
            self.assertEqual(m['baseline_snapshot_ref']['files'][relative],expected['sha256'])
            for subdir in ('solver_snapshot','baseline_snapshot'):
                self.assertEqual((directory/subdir/relative).read_bytes(),(vendor/name).read_bytes())
        self.assertEqual((directory/'baseline_snapshot/pipeline_v2/native.py').read_text(),"value='baseline'\n")

    def test_missing_or_changed_embedding_asset_blocks_before_namespace_creation(self):
        vendor,_=self.add_embedding_fixture();(vendor/'tokenizer.json').write_bytes(b'changed')
        with self.assertRaisesRegex(HarnessError,'tokenizer asset changed'):self.prepare()
        self.assertFalse((self.root/'runtime').exists())
        (vendor/'tokenizer.json').unlink()
        with self.assertRaises(FileNotFoundError):self.prepare()
        self.assertFalse((self.root/'runtime').exists())

    def test_full_search_config_without_embedding_lock_is_rejected(self):
        (self.root/'pipeline_v2/configs/m3_full.json').write_text('{}')
        with self.assertRaisesRegex(HarnessError,'embedding tokenizer lock'):self.prepare()
        self.assertFalse((self.root/'runtime').exists())

    def result(self,spec,mode='run',*,status='complete',safe=False):
        s=core.read(spec)
        return {'query_id':s['query_id'],'arm':s['arm'],'status':status,'prediction':[],
            'cost':{'input_tokens':9,'output_tokens':2,'latency_ms':1.5},
            'coverage':{'whole_case_complete':status=='complete'},'safe_to_resume':safe}

    def test_preflight_copies_baseline_bytes_and_does_not_authorize_run(self):
        directory,m=self.prepare()
        self.assertEqual((directory/'baseline_snapshot/pipeline_v2/native.py').read_text(),"value='baseline'\n")
        self.assertEqual((directory/'solver_snapshot/pipeline_v2/native.py').read_text(),"value='treatment'\n")
        self.assertEqual(core.load_manifest(directory),m)
        with patch('pipeline_v2.experiments.cm4_citation_p3.native_adapter.execute_spec') as adapter:
            with self.assertRaisesRegex(HarnessError,'P3 BLOCKED'): runner.run(directory)
            adapter.assert_not_called()
        self.assertFalse(list(directory.rglob('admission.json')))
        self.assertEqual(m['gates']['p2_acceptance'],'NOT_PASSED_CLOSED')

    def test_global_reservation_blocks_next_arm_even_after_cheap_completion(self):
        directory,m=self.prepare(True,max_jobs=1)
        with patch('pipeline_v2.experiments.cm4_citation_p3.native_adapter.execute_spec',side_effect=self.result) as adapter:
            with self.assertRaisesRegex(HarnessError,'shared conservative budget'): runner.run(directory)
            self.assertEqual(adapter.call_count,1)
        self.assertEqual([r['status'] for r in runner.records(directory)],['complete','prepared'])
        self.assertEqual(len(list(directory.rglob('admission.json'))),1)

    def test_completed_jobs_skip_and_cost_is_not_counted_twice(self):
        directory,m=self.prepare(True)
        with patch('pipeline_v2.experiments.cm4_citation_p3.native_adapter.execute_spec',side_effect=self.result) as adapter:
            runner.run(directory,limit=1);summary=runner.run(directory)
            self.assertEqual(adapter.call_count,2)
            runner.run(directory)
            self.assertEqual(adapter.call_count,2)
        self.assertEqual(summary['accounting']['known_cost']['input_tokens'],18)

    def test_crash_after_admission_is_unknown_and_never_resent(self):
        directory,m=self.prepare(True)
        with patch('pipeline_v2.experiments.cm4_citation_p3.native_adapter.execute_spec',side_effect=RuntimeError('crashed')) as adapter:
            runner.run(directory)
            with self.assertRaisesRegex(HarnessError,'no automatic resend'): runner.run(directory)
            self.assertEqual(adapter.call_count,1)
        rows=runner.records(directory)
        self.assertEqual(rows[0]['status'],'unknown')
        self.assertIsNone(rows[0]['cost']['input_tokens'])

    def test_unknown_or_invalid_output_keeps_individually_known_costs(self):
        directory,m=self.prepare(True)
        def malformed(spec,mode):
            value=self.result(spec,mode);value['cost']['output_tokens']=None
            value['coverage']=[]
            return value
        with patch('pipeline_v2.experiments.cm4_citation_p3.native_adapter.execute_spec',side_effect=malformed):
            result=runner.run(directory)
        row=result['records'][0]
        self.assertEqual(row['status'],'unknown');self.assertIsNone(row['cost']['output_tokens'])
        self.assertEqual(row['cost']['input_tokens'],9);self.assertEqual(row['cost']['latency_ms'],1.5)
        self.assertEqual(result['accounting']['known_cost']['input_tokens'],9)

    def test_unknown_component_totals_keep_known_component_floor(self):
        directory,m=self.prepare(True)
        def uncertain(spec,mode):
            value=self.result(spec,mode,status='unknown')
            value['cost']={key:None for key in execution.COST_KEYS}
            value['components']={'controller':{'reported_input_tokens':9,'reported_output_tokens':2,
                                               'reported_provider_latency_ms':3},
                                 'embedding':{'known_input_tokens':5},
                                 'reranker':{'known_input_tokens':7,'known_output_tokens':0,'observed_elapsed_seconds':.01}}
            return value
        with patch('pipeline_v2.experiments.cm4_citation_p3.native_adapter.execute_spec',side_effect=uncertain):
            result=runner.run(directory)
        self.assertEqual(result['accounting']['known_cost'],{'input_tokens':21,'output_tokens':2,'latency_ms':13})
        self.assertEqual(result['accounting']['unknown_cost_jobs']['input_tokens'],1)

    def test_safe_checkpoint_requires_explicit_inspect_then_same_job_resume(self):
        directory,m=self.prepare(True)
        checkpoint=lambda spec,mode:self.result(spec,mode,status='partial',safe=True)
        with patch('pipeline_v2.experiments.cm4_citation_p3.native_adapter.execute_spec',side_effect=checkpoint):
            runner.run(directory,limit=1)
        job=m['jobs'][0];folder=directory/'jobs'/job['job_id'];admission=(folder/'admission.json').read_bytes()
        seen=[]
        def recover(spec,mode):
            seen.append(mode)
            return self.result(spec,mode,status='partial',safe=True) if mode=='inspect' else self.result(spec,mode)
        with patch('pipeline_v2.experiments.cm4_citation_p3.native_adapter.execute_spec',side_effect=recover):
            execution.run_runtime(directory,recover_job=job['job_id'])
        self.assertEqual(seen,['inspect','run'])
        self.assertEqual((folder/'admission.json').read_bytes(),admission)
        self.assertEqual(len(list(directory.rglob('admission.json'))),1)
        self.assertEqual(runner.records(directory)[0]['status'],'complete')

    def test_uncertain_recovery_does_not_call_run(self):
        directory,m=self.prepare(True)
        checkpoint=lambda spec,mode:self.result(spec,mode,status='partial',safe=True)
        with patch('pipeline_v2.experiments.cm4_citation_p3.native_adapter.execute_spec',side_effect=checkpoint): runner.run(directory,limit=1)
        with patch('pipeline_v2.experiments.cm4_citation_p3.native_adapter.execute_spec',return_value={'status':'unknown','safe_to_resume':False}) as adapter:
            with self.assertRaisesRegex(HarnessError,'no resend'):
                execution.run_runtime(directory,recover_job=m['jobs'][0]['job_id'])
            self.assertEqual(adapter.call_count,1)

    def test_recover_seals_all_native_terminal_states_without_resend_or_second_inspect(self):
        for index,status in enumerate(('complete','partial','failure','unknown')):
            with self.subTest(status=status):
                # Each case needs its own immutable namespace.
                if index: self.setUp()
                directory,m=self.prepare(True)
                checkpoint=lambda spec,mode:self.result(spec,mode,status='partial',safe=True)
                with patch('pipeline_v2.experiments.cm4_citation_p3.native_adapter.execute_spec',side_effect=checkpoint):
                    runner.run(directory,limit=1)
                job=m['jobs'][0];folder=directory/'jobs'/job['job_id'];admission=(folder/'admission.json').read_bytes()
                def terminal(spec,mode):
                    self.assertEqual(mode,'inspect')
                    value=self.result(spec,mode,status=status)
                    value['coverage']['native_final']=True
                    if status=='unknown': value['cost']['output_tokens']=None
                    return value
                with patch('pipeline_v2.experiments.cm4_citation_p3.native_adapter.execute_spec',side_effect=terminal) as adapter:
                    result=execution.run_runtime(directory,recover_job=job['job_id'])
                    self.assertEqual(adapter.call_count,1)
                self.assertEqual(result['records'][0]['status'],status)
                self.assertEqual(result['records'][0]['cost']['input_tokens'],9)
                self.assertEqual((folder/'admission.json').read_bytes(),admission)
                self.assertTrue((folder/'result.json').exists())

    def test_recover_does_not_seal_a_live_workers_terminal_ledger_early(self):
        directory,m=self.prepare(True)
        checkpoint=lambda spec,mode:self.result(spec,mode,status='partial',safe=True)
        with patch('pipeline_v2.experiments.cm4_citation_p3.native_adapter.execute_spec',side_effect=checkpoint):
            runner.run(directory,limit=1)
        job=m['jobs'][0]
        value={'status':'unknown','safe_to_resume':False,'coverage':{'native_final':True,'worker_running':True}}
        with patch('pipeline_v2.experiments.cm4_citation_p3.native_adapter.execute_spec',return_value=value) as adapter:
            with self.assertRaisesRegex(HarnessError,'no resend'): execution.run_runtime(directory,recover_job=job['job_id'])
            self.assertEqual(adapter.call_count,1)
        self.assertFalse((directory/'jobs'/job['job_id']/'result.json').exists())

    def test_tokenizer_and_spec_drift_fail_before_admission(self):
        directory,m=self.prepare(True)
        (self.root/'tokenizer/pin.json').write_text('{"changed":true}')
        with self.assertRaisesRegex(HarnessError,'dependency changed'): runner.run(directory)
        self.assertFalse(list(directory.rglob('admission.json')))

    def test_budget_configuration_rejects_unbounded_and_partial_confirmation(self):
        config=execution.preflight_config();config['controller_budget']['max_total_tokens']=None
        with self.assertRaises(HarnessError): execution.validate_config(config)

    def test_every_shared_axis_reserves_all_provider_envelopes(self):
        config=execution.preflight_config();expected=execution.envelope(config)
        self.assertEqual(expected,{'max_jobs':1,'max_requests':3,'max_input_tokens':426292,'max_output_tokens':1024})
        for axis in expected:
            with self.subTest(axis=axis):
                limited=deepcopy(config);limited['global_budget'][axis]=expected[axis]-1
                with self.assertRaisesRegex(HarnessError,axis): execution._reserve_check([],limited)
        # Existing admitted job keeps its entire envelope, even with missing cost.
        config['global_budget']=dict(expected)
        with self.assertRaises(HarnessError): execution._reserve_check([{'status':'admitted'}],config)
        config=execution.preflight_config();config['approvals'].pop('budget')
        with self.assertRaises(HarnessError): execution.validate_config(config)


class WorkerIsolationTests(unittest.TestCase):
    def test_orphan_worker_lease_blocks_second_owner_and_inspection_resume(self):
        with TemporaryDirectory() as directory:
            spec={'query_id':'a.txt','arm':core.ARMS[0],'job_dir':directory,'data_root':directory,
                  'settings':{'embedding_budget':{'max_requests':1,'max_input_tokens':1}},
                  'options':{'reranker_function_id':'fixture'}}
            self.assertFalse(worker.worker_is_running(directory))
            with worker.worker_lock(directory):
                self.assertTrue(worker.worker_is_running(directory))
                with self.assertRaises(worker.WorkerBusyError):
                    with worker.worker_lock(directory): self.fail('Second worker entered')
                value=worker._ledger_inspect(spec)
                self.assertEqual(value['status'],'unknown');self.assertFalse(value['safe_to_resume'])
                self.assertTrue(value['coverage']['worker_running'])
            self.assertFalse(worker.worker_is_running(directory))

    def test_source_only_snapshot_rejects_extra_module_and_bytecode(self):
        with TemporaryDirectory() as name:
            root=Path(name);package=root/'pipeline_v2';package.mkdir();(package/'__init__.py').write_bytes(b'')
            spec={'snapshot_root':name,'snapshot_files':{'pipeline_v2/__init__.py':core.digest(b'')}}
            (package/'poison.pyc').write_bytes(b'poison')
            with self.assertRaisesRegex(RuntimeError,'cached bytecode'): worker._bootstrap(spec)
            (package/'poison.pyc').unlink();(package/'extra.py').write_bytes(b'')
            with self.assertRaisesRegex(RuntimeError,'unpinned Python'): worker._bootstrap(spec)

    def test_isolated_bootstrap_imports_each_frozen_sentinel(self):
        with TemporaryDirectory() as name:
            root=Path(name)
            for arm in ('baseline','treatment'):
                snapshot=root/arm;package=snapshot/'pipeline_v2';package.mkdir(parents=True)
                (package/'__init__.py').write_bytes(b'');(package/'sentinel.py').write_text('VALUE='+repr(arm))
                spec={'snapshot_root':str(snapshot),'snapshot_files':{
                    p.relative_to(snapshot).as_posix():core.digest(p.read_bytes()) for p in package.glob('*.py')}}
                code="import importlib.util,json; s=importlib.util.spec_from_file_location('worker',"+repr(worker.__file__)+"); m=importlib.util.module_from_spec(s); s.loader.exec_module(m); root=m._bootstrap(json.loads("+repr(json.dumps(spec))+")); from pipeline_v2.sentinel import VALUE; print(VALUE); m._origins(root)"
                result=subprocess.run([sys.executable,'-I','-B','-c',code],capture_output=True,text=True,check=True)
                self.assertEqual(result.stdout.strip(),arm)
                self.assertFalse(list(snapshot.rglob('*.pyc')))

    def test_missing_controller_telemetry_is_null_per_field(self):
        with TemporaryDirectory() as directory:
            usage={'reported_input_tokens':5,'reported_output_tokens':7,'reported_provider_latency_ms':9,
                   'unknown_input_token_requests':1}
            cost,flags=worker._cost(usage,{'known_input_tokens':0,'reported_client_rpc_seconds':0},
                                   {'known_input_tokens':0},directory,False)
            self.assertIsNone(cost['input_tokens']);self.assertEqual(cost['output_tokens'],7)
            self.assertEqual(cost['latency_ms'],9);self.assertTrue(flags['input_tokens'])

    def test_missing_rerank_output_is_not_zero(self):
        with TemporaryDirectory() as directory:
            folder=Path(directory)/'reranker/request';folder.mkdir(parents=True)
            (folder/'result.json').write_text('{"elapsed_seconds":0.01}')
            cost,_=worker._cost({}, {'reported_client_rpc_seconds':0}, {}, directory,False)
            self.assertIsNone(cost['output_tokens']);self.assertEqual(cost['latency_ms'],10)

    def test_started_unfinished_action_blocks_resume_but_pending_action_does_not(self):
        from pipeline_v2.agent_harness.ledger import Ledger
        with TemporaryDirectory() as directory:
            spec={'query_id':'a.txt','arm':core.ARMS[0],'job_dir':directory,'data_root':directory,
                  'settings':{'embedding_budget':{'max_requests':1,'max_input_tokens':1}},
                  'options':{'reranker_function_id':'fixture'}}
            active={'kind':'action_started','seq':1,'action_id':'interrupted',
                    'executes_tool':False,'action_fingerprint':'fixture'}
            with patch.object(Ledger,'read',return_value=[active]):
                value=worker._ledger_inspect(spec)
            self.assertEqual(value['status'],'unknown');self.assertFalse(value['safe_to_resume'])
            self.assertTrue(value['coverage']['active_action'])
            with patch.object(Ledger,'read',return_value=[]):
                value=worker._ledger_inspect(spec)
            self.assertTrue(value['safe_to_resume'])


if __name__=='__main__': unittest.main()
