"""Actual exported B prefix -> real Engine local action -> durable delta restore.

No model generation. Retrieval endpoint declaration is rebound to the existing
local snapshot metadata as in the offline worker tests; no query is searched.
"""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
import json
import socket
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
HERE=Path(__file__).resolve().parent
from pipeline_v2.experiments.cm4_modal_runtime import survey_b_resume as core,worker
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once,digest
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
from pipeline_v2.checkpoint_tracking import Registry,activate
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.experiments.cm4_modal_runtime.tests.test_recovery_worker import frozen_local_plan
from . import run


def main():
    contract=read_json(run.HOME/'source-contract.json')
    source=run.EVIDENCE/'restored/work';source_manifest=run.EVIDENCE/'source-manifest.json'
    proof=core.inspect_source(ROOT,source,source_manifest,contract)
    manifest=read_json(run.BUNDLE/'manifest.json')
    with TemporaryDirectory(prefix='sbra',dir=ROOT/'cache')as directory:
        base=Path(directory);work=base/'w';work.mkdir()
        spec=core.make_spec(ROOT,run.BUNDLE/'manifest.json',work,source,contract,authorized=False,
            source_manifest_path=source_manifest)
        cp=DeltaCheckpoints(base/'state',{'work':work},lambda:None,{'run':'actual-B-local-preflight'})
        cp.write('before_actual_source_import')
        registry=Registry({'work':work});milestones=[]
        def checkpoint(reason):
            with registry.barrier()as changes:cp.write(reason,changes)
            milestones.append(reason)
        def prohibit(*args,**kwargs):raise AssertionError('No network/provider during actual B local preflight')
        with activate(registry),ExitStack()as stack:
            stack.enter_context(patch.object(socket.socket,'connect',prohibit))
            stack.enter_context(patch.object(socket.socket,'connect_ex',prohibit))
            stack.enter_context(patch('pipeline_v2.sparse_bm25.index.load_plan',side_effect=frozen_local_plan))
            value=worker.execute(spec,ROOT,work,checkpoint,mode='prepare',manifest=manifest,
                max_new_controller_calls=1096,allow_materialization=False)
            checkpoint('local_preflight_terminal')
        if value['status']!='PASS_SURVEY_B_RESUME_ACTUAL_PREFIX':raise AssertionError(value)
        restored=base/'restored'
        DeltaCheckpoints(base/'state',{'work':restored},lambda:None,cp.binding).restore()
        rows=Ledger(restored/'native/session').read();state=RunState(rows)
        if state.usage()['requests']!=13 or state.usage()['actions']!=13 or state.pending_action:
            raise AssertionError('Post-action13 checkpoint restore differs')
        imported=rows[1:len(proof['events'])]
        if imported!=proof['events'][1:]:raise AssertionError('Imported source prefix changed')
        manifests=0
        for name in contract['source_files']:
            if name.startswith('native/session/manifests/'):
                if digest(restored/name)!=contract['source_files'][name]['sha256']:
                    raise AssertionError('Imported frozen manifest lost from delta checkpoint')
                manifests+=1
        result={'status':value['status'],'source_tip':contract['source_tip'],
            'source_prefix_sha256':contract['source_prefix_sha256'],'source_events':len(proof['events']),
            'source_usage':proof['usage'],'post_action_usage':state.usage(),
            'input_tokens_next_preview':value['input_tokens'],'received_refs_unchanged':True,
            'imported_manifests_restored':manifests,'delta_restore_verified':True,
            'milestones':milestones,'raw_source_unchanged':core.inspect_source(ROOT,source,source_manifest,contract)['source_prefix_sha256']==proof['source_prefix_sha256'],
            'new_model_calls':0,'network_connections_prohibited':True,'new_remote_mutations':0,
            'retrieval_scope':'No retrieval; local endpoint declaration fixture only',
            'coverage_check':'core.validate_post_action checked exact frozen assessment union'}
        write_once(HERE/'actual_source_preflight_v2.json',result)
        print(json.dumps({k:v for k,v in result.items()if k not in ('source_usage','post_action_usage','milestones')},indent=2))


if __name__=='__main__':main()
