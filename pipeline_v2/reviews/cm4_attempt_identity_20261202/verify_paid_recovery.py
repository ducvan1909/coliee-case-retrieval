"""Actual paid checkpoint -> real Engine/tokenizer -> same-call receipt recovery.

Writes only a disposable local clone. No transport send, model generation,
retrieval query, deployment or remote mutation is permitted.
"""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import shutil
import socket
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness import RunIdentity
from pipeline_v2.agent_harness.contracts import Budget,fingerprint
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.agent_harness.selection import select_supported_cases,selector_fingerprint
from pipeline_v2.checkpoint_tracking import Registry,activate
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
from pipeline_v2.experiments.cm4_modal_runtime import worker_restart,abandoned_generation
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once,digest
from pipeline_v2.experiments.cm4_modal_runtime.effects import EffectJournal
from pipeline_v2.experiments.cm4_modal_runtime.tests.test_recovery_worker import frozen_local_plan
from pipeline_v2.experiments.context_manager_v2 import engine as em,live,citation_contract
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy,citation_instructions
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch

HOME=ROOT/'cache/r142';HERE=Path(__file__).resolve().parent


def main():
    source=HOME/'restored/work';spec=read_json(source/'cloud-spec.json')
    original=Ledger(source/'native/session').read();before=RunState(original).usage()
    raw=read_json(HOME/'paid-provider-result.json');cfg,options=spec['settings'],spec['options']
    def no_network(*a,**k):raise AssertionError('No provider/network during paid recovery gate')
    with TemporaryDirectory(prefix='paid142-',dir=ROOT/'cache')as directory,ExitStack()as stack:
        base=Path(directory);work=base/'work';shutil.copytree(source,work)
        stack.enter_context(patch.object(socket.socket,'connect',no_network))
        stack.enter_context(patch.object(socket.socket,'connect_ex',no_network))
        stack.enter_context(patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan))
        lexical=live.SparseSession(ROOT);stack.callback(lexical.close)
        sources=live.SourceToolsSession(ROOT,snapshot=lexical);stack.callback(sources.close)
        transport=ModalQwenTransport(ROOT/cfg['tokenizer_dir'],instructions=citation_instructions('citation_v2'),wait_seconds=None)
        policy=InputPolicy(transport,catalog_profile=options.get('catalog_profile','compact_catalog_v1'),
            instruction_profile=options.get('instruction_profile','phase_instructions_v1'),
            survey_completion_policy=options.get('survey_completion_policy','model_controlled_v1'),
            decision_contract=citation_contract.VERSION,citation_prompt_version='citation_v2')
        tools=live.MapFirstQueryTools(sources,lexical,spec['query_id'],byte_budget=cfg['byte_budget'],
            map_limit=cfg['map_limit'],navigation_config=live.QueryNavigationConfig(**cfg['query_navigation']),
            count_tokens=transport.count_tokens)
        initial,whole=tools.query_start()
        hybrid=live.HybridSearch(ROOT,work/'native',live.EmbeddingBudget(**spec['embedding_budget']),
            expected_snapshot=spec['expected_snapshot']);stack.callback(hybrid.close)
        def raw_reader(case):return (ROOT/'data/task1_train_files_2026/cases'/case).read_bytes()
        def no_rank(*a,**k):raise AssertionError('No reranker query')
        dual=DualSearch(no_rank,fallback=lambda *a:[],pool_limit=cfg['adaptive_config']['search_limit'])
        survey_keys=('survey_read_order','survey_pack_mode','survey_boundary_policy',
            'survey_priority_group_size','survey_max_primary_windows')
        survey_options=live.survey_runtime_options({**options,'survey_completion_policy':options['survey_completion_policy']})
        with patch.object(em,'Budget',side_effect=lambda *a,**k:Budget(**spec['controller_budget'])):
            engine=em.Engine(work/'native/session',identity=RunIdentity(**original[0]['config']['identity']),
                tools=tools,count_tokens=transport.count_tokens,raw_reader=raw_reader,
                config=live.AdaptiveConfig(**cfg['adaptive_config']),initial_observation=initial,
                query_excerpt=whole,hybrid_search=hybrid,
                counter_binding=fingerprint([transport.tokenizer_fingerprint,transport.prompt_fingerprint]),
                execution_mode='live',run_binding=original[0]['config']['cm23']['run_binding'],gate_enabled=True,
                embedding_profile=lexical.manifest['profile'],input_policy=policy,
                survey_completion_policy=options['survey_completion_policy'],decision_contract=citation_contract.VERSION,
                loop_guard_mode=options.get('loop_guard_mode','warn'),selector=select_supported_cases,
                selector_fingerprint=selector_fingerprint(),dual_search=dual,**survey_options)
        engine.survey_first=True;engine.identity_check_enabled=True
        cp=DeltaCheckpoints(base/'state',{'work':work},lambda:None,{'run':'actual-paid-recovery-offline'})
        cp.write('before_paid_receipt');registry=Registry({'work':work});milestones=[]
        def checkpoint(reason):
            with registry.barrier()as changes:cp.write(reason,changes)
            milestones.append(reason)
        called=[]
        class PaidCall:
            object_id='fc-01M8TYQVXFN6WXT4GFC0TSMAD4'
            def get(self,**kwargs):called.append(self.object_id);return raw
        def resolve(call_id):
            if call_id!=PaidCall.object_id:raise AssertionError('Wrong same-call recovery')
            return PaidCall()
        # Only filesystem locations are supplied separately to the recovery
        # helper; the witness/profile/ledger spec remains the original value.
        recovery_paths={'job_dir':str(work/'native'),'workdir':str(work),
            'expected_structured_outputs_policy':spec['expected_structured_outputs_policy']}
        with activate(registry):
            journal=EffectJournal(work/'effects',checkpoint)
            abandoned_generation.restore_authorized_abandon(engine,journal,spec)
            worker_restart.recover_controller(engine,transport,journal,recovery_paths,checkpoint,resolve_call=resolve)
            recovered=engine.state().usage()
            if engine.state().pending_action is None or engine.state().in_flight:raise AssertionError('Paid receipt not accepted')
            engine.execute_pending();checkpoint('paid_action_executed_once')
            after=engine.state().usage();rows=Ledger(work/'native/session').read()
            if rows[:len(original)]!=original:raise AssertionError('Old ledger prefix changed')
            if after['requests']!=141 or after['actions']!=140:raise AssertionError('Paid counts changed')
            if after['reported_input_tokens']!=660577 or after['reported_output_tokens']!=13447:
                raise AssertionError('Paid provider usage not carried exactly')
            if after['charged_input_tokens']!=662481 or after['charged_output_tokens']!=14471:
                raise AssertionError('Historical reservation changed')
            if worker_restart.recover_controller(engine,transport,journal,recovery_paths,checkpoint,resolve_call=resolve):
                raise AssertionError('Duplicate receipt recovery')
        restored=base/'restored';DeltaCheckpoints(base/'state',{'work':restored},lambda:None,cp.binding).restore()
        if Ledger(restored/'native/session').read()!=rows:raise AssertionError('Delta paid recovery restore differs')
        value={'status':'PASS_ACTUAL_PAID_RECEIPT_REAL_ENGINE','source_tip':read_json(HOME/'export.json')['tip'],
            'source_events':len(original),'prefix_preserved':True,'usage_before':before,'usage_after':after,
            'same_call_id':PaidCall.object_id,'fixture_paid_result_reads':len(called),'new_model_calls':0,
            'remote_mutations':0,'delta_restore_verified':True,'historical_unknown95_preserved':True,
            'source_profile_and_spec_unchanged':True,'action_executed_once':True,
            'remaining_controller_admissions':1109-after['requests'],'helper_new_calls':0,'milestones':milestones}
        write_once(HERE/'actual_paid_recovery.json',value)
        print(json.dumps({k:value[k]for k in('status','source_events','same_call_id','new_model_calls',
            'delta_restore_verified','remaining_controller_admissions')},indent=2))


if __name__=='__main__':main()
