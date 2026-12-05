"""Actual paid prefix through real worker/Engine/tokenizer/cache, no provider.

Only the sparse reader's costly full-inventory loader is replaced by the
existing local reader fixture. No retrieval query, deployment or inference runs.
"""
from argparse import ArgumentParser
from contextlib import ExitStack
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch
import json
import socket
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.checkpoint_tracking import Registry,activate
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
from pipeline_v2.experiments.cm4_modal_runtime import live_checkpoint as core,worker
from pipeline_v2.experiments.cm4_modal_runtime.abandoned_generation import REQUEST
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once,digest
from pipeline_v2.experiments.cm4_modal_runtime.handoff_prepare import _inventory
from pipeline_v2.experiments.cm4_modal_runtime.tests.test_recovery_worker import frozen_local_plan
from pipeline_v2.experiments.context_manager_v2 import live

HERE=Path(__file__).resolve().parent
SOURCE=ROOT/'cache/b412'


def current_manifest():
    value=read_json(SOURCE/'source-manifest.json')
    for name,row in _inventory(ROOT).items():
        value['files'][name]=row
        if name.endswith('.py'):value['code'][name]=row['sha256']
    value.update(file_count=len(value['files']),total_bytes=sum(x['bytes']for x in value['files'].values()))
    return value


def main():
    parser=ArgumentParser();parser.add_argument('--manifest',type=Path)
    args=parser.parse_args();contract=read_json(ROOT/'cache/lc412/source-contract.json')
    source_rows=Ledger(SOURCE/'restored/work/native/session').read()
    started=perf_counter()
    checkpoints=[];captured={}
    with TemporaryDirectory(prefix='lc412gate-',dir=ROOT/'cache')as directory:
        base=Path(directory);work=base/'w';work.mkdir()
        if args.manifest:manifest_path=args.manifest.resolve();manifest=read_json(manifest_path)
        else:
            manifest_path=base/'manifest.json';manifest=current_manifest();write_once(manifest_path,manifest)
        spec=core.make_spec(ROOT,manifest_path,work,SOURCE/'restored/work',SOURCE/'restored/m3',
            SOURCE/'source-manifest.json',contract,authorized=False)
        cp=DeltaCheckpoints(base/'state',{'work':work},lambda:None,
            {'run_id':'actual-source-local-gate','bundle_sha256':digest(manifest_path)})
        cp.write('local_gate_before_import')
        registry=Registry({'work':work})
        def checkpoint(reason):
            with registry.barrier()as changes:cp.write(reason,changes)
            checkpoints.append(reason)
            print(json.dumps({'checkpoint':reason,'elapsed_seconds':round(perf_counter()-started,2)}),flush=True)
        def prohibit(*a,**k):raise AssertionError('Provider/network prohibited during actual-source gate')
        with ExitStack()as stack:
            preview_scope=stack.enter_context(ExitStack())
            preview_scope.enter_context(activate(registry))
            stack.enter_context(patch.object(socket.socket,'connect',prohibit))
            stack.enter_context(patch.object(socket.socket,'connect_ex',prohibit))
            stack.enter_context(patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan))
            value=worker.execute(spec,ROOT,work,checkpoint,mode='prepare',manifest=manifest,
                max_new_controller_calls=1014,allow_materialization=False)
            rows=Ledger(work/'native/session').read();state=RunState(rows);usage=state.usage()
            if rows[1:379]!=source_rows[1:]or len(rows)!=382:raise AssertionError('Paid prefix/bootstrap differs')
            if (usage['requests'],usage['actions'],usage['charged_input_tokens'],usage['charged_output_tokens'])!=(95,94,465531,10872):
                raise AssertionError('Source charges/counters changed')
            if usage['unknown_receipts']!=1 or usage['unresolved_unknown_receipts']!=0:
                raise AssertionError('Historical/operational unknown conflated')
            if state.in_flight or state.final or state.pending_action or state.active_action:
                raise AssertionError('Bootstrap not ready')
            checkpoint('local_actual_bootstrap_verified')
            restored=base/'restored'
            DeltaCheckpoints(base/'state',{'work':restored},lambda:None,cp.binding).restore()
            restored_rows=Ledger(restored/'native/session').read()
            if restored_rows!=rows or RunState(restored_rows).usage()!=usage:
                raise AssertionError('Delta restore lost approved bootstrap')
            preview_scope.close()
            # An execution-authorized spec has a different profile identity.
            # Exercise it in a separate disposable child; never mutate the
            # preview child's header or authorization flag to make it executable.
            def loop(engine,*a,**k):
                captured['before']=engine.state().usage()
                prepared=engine.prepare(admit=True)
                if prepared['status']!='ready':raise AssertionError(prepared)
                captured['request_id']=prepared['request_id'];captured['input_tokens']=prepared['input_tokens']
                captured['usage']=engine.state().usage()
                if prepared['request_id']==REQUEST or captured['usage']['requests']!=96:
                    raise AssertionError('New generation reused request95')
                if REQUEST in engine.state().action_request_ids:raise AssertionError('Abandoned action executed')
                run_checkpoint('local_test_only_request96_admitted_no_provider')
            stack.enter_context(patch.object(live,'run_loop',side_effect=loop))
            run_work=base/'run-w';run_work.mkdir()
            run_spec=core.make_spec(ROOT,manifest_path,run_work,SOURCE/'restored/work',SOURCE/'restored/m3',
                SOURCE/'source-manifest.json',contract,authorized=True)
            run_cp=DeltaCheckpoints(base/'run-state',{'work':run_work},lambda:None,
                {'run_id':'actual-source-local-admission','bundle_sha256':digest(manifest_path)})
            run_cp.write('local_admission_gate_before_import')
            run_registry=Registry({'work':run_work})
            def run_checkpoint(reason):
                with run_registry.barrier()as changes:run_cp.write(reason,changes)
                checkpoints.append(reason)
                print(json.dumps({'checkpoint':reason,'elapsed_seconds':round(perf_counter()-started,2)}),flush=True)
            with activate(run_registry):
                result=worker.execute(run_spec,ROOT,run_work,run_checkpoint,mode='run',manifest=manifest,
                    max_new_controller_calls=1014,allow_materialization=True)
            if not captured:raise AssertionError('Real worker never reached normal run loop')
            if result.get('error'):raise AssertionError(result['error'])
            if result['cache']['components']['embedding']['physical_requests']!=18 or result['cache']['components']['reranker']['physical_requests']!=18:
                raise AssertionError('Paid helper calls not preserved')
            if (result['campaign_known_cost_floor']!={'input_tokens':826912,'output_tokens':9848}
                    or result['new_known_cost_floor']!={'input_tokens':0,'output_tokens':0}
                    or result['new_delta']['input_tokens']!=0 or result['new_delta']['output_tokens']!=0
                    or result['cost']['input_tokens']is not None or result['cost']['output_tokens']is not None):
                raise AssertionError('Historical unknown or incremental cost was changed')
        proof={'status':'PASS_APPROVED_ACTUAL_PREFIX_REAL_WORKER','manifest_sha256':digest(manifest_path),
            'source_tip':contract['source_tip'],'source_events_preserved':379,'bootstrap_events':len(rows),
            'bootstrap_usage':usage,'source_helper_usage':contract['source_helper_usage'],
            'next_request_id':captured['request_id'],'next_request_input_tokens':captured['input_tokens'],
            'local_admission_ordinal':captured['usage']['requests'],'local_admission_only_not_provider_usage':True,
            'source_request95_action_executed':False,'delta_restore_verified':True,
            'new_provider_calls':0,'network_connections_prohibited':True,'remote_mutations':0,
            'milestones':checkpoints,'source_prefix_sha256':fingerprint(source_rows),
            'limits':{'new_controller':1014,'new_embedding':5,'new_reranker':6},
            'retrieval_scope':'No query searched; local sparse reader fixture only',
            'unknown_original_generation_retained':True,'reservation_refunded':False}
        proof.update(campaign_known_cost_floor=result['campaign_known_cost_floor'],
            new_known_cost_floor=result['new_known_cost_floor'],unknown_cost=result['unknown_cost'])
        path=HERE/('actual_approved_prefix_'+digest(manifest_path)[:12]+'.json')
        if path.exists():
            if read_json(path)!=proof:raise AssertionError('Prior local gate differs; preserve it')
        else:write_once(path,proof)
        print(json.dumps({k:proof[k]for k in('status','manifest_sha256','next_request_id',
            'next_request_input_tokens','new_provider_calls','delta_restore_verified')},indent=2))


if __name__=='__main__':main()
