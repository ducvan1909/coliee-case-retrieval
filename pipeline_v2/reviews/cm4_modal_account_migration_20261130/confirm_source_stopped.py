"""AG-only terminal-input proof; cancellation ACK alone never enables inference."""
import argparse
import json
from pathlib import Path

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest,write_once
from .export_checkpoint import SOURCE,_source_metadata,require_source_profile
from .fence_source import EXPECTED_OWNER

ROOT=Path(__file__).resolve().parents[3]


def terminal_proof(graph):
    flat=[]
    def walk(nodes):
        for node in nodes:
            status=getattr(node.status,'name',str(node.status))
            flat.append({'input_id':node.input_id,'function_call_id':node.function_call_id,'status':status})
            walk(node.children)
    walk(graph)
    roots=[n for n in graph if n.function_call_id==SOURCE.cpu_call_id]
    terminal={'SUCCESS','FAILURE','INIT_FAILURE','TERMINATED','TIMEOUT'}
    if not roots or any(n['status']not in terminal for n in flat):
        raise RuntimeError('Old input terminal status not established; no target inference')
    return flat


def confirm(output,volume,owners,call,*,quiescent=False):
    if not quiescent:raise ValueError('Operator must confirm no active source worker')
    output=Path(output)
    if output.exists():raise ValueError('Terminal proof exists; inspect rather than overwrite')
    fence_path=ROOT/'cache/cm4-account-old-fence-20261130/result.json'
    fence=read_json(fence_path)
    if (fence.get('status')!='SOURCE_CANCEL_ACKNOWLEDGED_LATEST_STILL_PINNED'
            or fence.get('source_call_id')!=SOURCE.cpu_call_id or fence.get('generation_sha256')!=SOURCE.generation_sha256):
        raise ValueError('Original cancellation receipt differs')
    _source_metadata(volume,SOURCE)
    if owners.get('global-cpu-owner')!=EXPECTED_OWNER:raise RuntimeError('Source owner changed')
    graph=terminal_proof(call.get_call_graph())
    _source_metadata(volume,SOURCE)
    result={'version':'cm4-source-terminal-proof-v1','status':'SOURCE_INPUT_TERMINAL_AND_CHECKPOINT_PINNED',
        'source_workspace':fence['source_workspace'],'source_profile':SOURCE.profile,
        'source_call_id':SOURCE.cpu_call_id,'generation_sha256':SOURCE.generation_sha256,
        'fence_receipt_sha256':digest(fence_path),'input_statuses':graph,'operator_confirmed_quiescence':True,
        'old_owner_and_grants_retained':True,'new_inference_calls':0,'billing_known':False}
    write_once(output,result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=Path('cache/cm4-account-source-terminal-20261130.json'))
    parser.add_argument('--confirmed-no-active-workers',action='store_true')
    args=parser.parse_args();require_source_profile()
    import modal
    result=confirm(args.output,modal.Volume.from_name('coliee-cm4-runtime-state-v1'),
        modal.Dict.from_name('coliee-cm4-runtime-owners-v1'),modal.FunctionCall.from_id(SOURCE.cpu_call_id),
        quiescent=args.confirmed_no_active_workers)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
