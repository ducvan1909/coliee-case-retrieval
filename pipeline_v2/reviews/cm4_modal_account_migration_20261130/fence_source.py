"""AG-only cancellation of the exact old CPU input after a sealed local backup.

This leaves every Volume/owner/grant intact. Cancellation acknowledgment is not
reported as a terminal receipt or evidence of zero billing.
"""
import argparse
import json
from pathlib import Path

from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,read_json,write_once
from .export_checkpoint import SOURCE,DEFAULT_OUTPUT,_source_metadata,require_source_profile

EXPECTED_OWNER={'run_id':SOURCE.run_id,'bundle_id':SOURCE.bundle_sha256[:24],
    'stage':'recover-native','nonce':'f7abb8d2ded84447bf24ca4661a1a593'}


def verify_backup(folder):
    folder=Path(folder)
    if digest(folder/'generation.json')!=SOURCE.generation_sha256 or (folder/'generation.sha256').read_text().strip()!=SOURCE.generation_sha256:
        raise ValueError('Local backup generation differs')
    results=[p for p in [folder/'result.json',*sorted(folder.glob('resume-result-*.json'))] if p.is_file()]
    if not any(read_json(p).get('status')=='EXPORTED_SEALED_GEN300_ALL_FILES' and read_json(p).get('generation_sha256')==SOURCE.generation_sha256 for p in results):
        raise ValueError('Completed local backup receipt required before cancellation')
    meta=read_json(folder/'generation.json')
    for name in ['work/native/session/events.sqlite3','work/stage-failure-0001.json']:
        path=folder/'restored'/name
        if digest(path)!=meta['files'][name]['sha256']:
            raise ValueError('Critical backed-up source file differs')


def fence(folder,output,volume,owners,call,*,confirmed=False,source_workspace=None):
    if not confirmed:raise ValueError('Explicit no-active-workers/operator confirmation required')
    if not isinstance(source_workspace,str) or not source_workspace.strip():
        raise ValueError('Authenticated source workspace must be recorded before account switch')
    folder,output=Path(folder),Path(output)
    if output.exists():raise ValueError('Fence already attempted; inspect its audit, never repeat blindly')
    verify_backup(folder)
    _source_metadata(volume,SOURCE)
    if owners.get('global-cpu-owner')!=EXPECTED_OWNER:
        raise RuntimeError('Original owner differs; do not cancel another run')
    write_once(output/'admission.json',{'source_call_id':SOURCE.cpu_call_id,'source_generation_sha256':SOURCE.generation_sha256,
        'source_profile':SOURCE.profile,'source_workspace':source_workspace,
        'owner':EXPECTED_OWNER,'operation':'cancel_exact_input_without_container_termination',
        'operator_confirmed_quiescence':True,'owner_or_grant_mutation_authorized':False})
    try:
        # SDK docs: cancel the input without retrying. False avoids terminating
        # other concurrent inputs in a shared container.
        call.cancel(terminate_containers=False)
        _source_metadata(volume,SOURCE)
        if owners.get('global-cpu-owner')!=EXPECTED_OWNER:
            raise RuntimeError('Owner changed during fence; inspect before cutover')
    except BaseException as exc:
        write_once(output/'failure.json',{'status':'FENCE_OUTCOME_REQUIRES_INSPECTION',
            'error_type':type(exc).__name__,'message':str(exc),'cancellation_may_have_been_sent':True,
            'cutover_authorized':False,'new_inference_calls':0,'model_usage':None})
        raise
    result={'status':'SOURCE_CANCEL_ACKNOWLEDGED_LATEST_STILL_PINNED','source_call_id':SOURCE.cpu_call_id,
        'source_profile':SOURCE.profile,'source_workspace':source_workspace,
        'generation_sha256':SOURCE.generation_sha256,'terminal_receipt_observed':False,
        'operator_confirmed_quiescence':True,'owner_and_grants_retained':True,'new_inference_calls':0,
        'source_volume_writes':0,'actual_account_cutover_executed':False,'model_usage':None}
    write_once(output/'result.json',result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--backup',type=Path,default=DEFAULT_OUTPUT)
    parser.add_argument('--output',type=Path,default=Path('cache/cm4-account-old-fence-20261130'))
    parser.add_argument('--confirmed-no-active-workers',action='store_true')
    args=parser.parse_args()
    require_source_profile()
    import modal
    source_workspace=modal.Workspace.from_context().hydrate().name
    result=fence(args.backup,args.output,modal.Volume.from_name('coliee-cm4-runtime-state-v1'),
        modal.Dict.from_name('coliee-cm4-runtime-owners-v1'),modal.FunctionCall.from_id(SOURCE.cpu_call_id),
        confirmed=args.confirmed_no_active_workers,source_workspace=source_workspace)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
