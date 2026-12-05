"""AG-only minimal evidence for effect28; no resubmission or action dispatch."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
from time import perf_counter

from pipeline_v2.experiments.cm4_modal_runtime.bundle import contained,digest,write_once
from .export_checkpoint import SOURCE,VOLUME,REPORTED_LAST_REQUEST,_source_metadata,require_source_profile,require_source_identity

DEFAULT_OUTPUT=Path('cache/cm4-account-unknown-quick-20261130')


def select_files(meta):
    prefix='work/native/raw_requests/'+REPORTED_LAST_REQUEST+'/'
    effect_prefix='work/effects/000028-'
    small={'work/cloud-spec.json','work/native-result.json','work/native.stdout.log','work/native.stderr.log',
        'work/native/trace.jsonl','work/account-migration-ready.json','work/stage-failure-0001.json'}
    selected=[]
    for name in meta['files']:
        if (name in small or name.startswith(prefix) or name.startswith(effect_prefix)
                or (name.startswith('work/native/session/manifests/') and REPORTED_LAST_REQUEST in Path(name).name)):
            selected.append(name)
    if not any(n.startswith(effect_prefix)and n.endswith('/attempt.json')for n in selected):
        raise ValueError('Expected effect28 attempt missing; inspect exact source rather than guessing')
    return sorted(selected)


def _persist_bytes(path,raw):
    path=Path(path)
    if path.exists():
        if path.is_symlink()or path.read_bytes()!=raw:raise ValueError('Existing diagnostic metadata differs')
        return
    path.parent.mkdir(parents=True,exist_ok=True)
    with path.open('xb')as stream:stream.write(raw)


def flatten_graph(graph):
    rows=[]
    def visit(nodes,parent=None):
        for node in nodes:
            rows.append({'input_id':node.input_id,'function_call_id':node.function_call_id,'parent_input_id':parent,
                'status':getattr(node.status,'name',str(node.status)),'function_name':node.function_name,
                'module_name':node.module_name,'task_id':node.task_id})
            visit(node.children,node.input_id)
    visit(graph)
    return rows


def collect(output,volume,call,*,resume=False):
    output=Path(output)
    if output.is_symlink()or (output.exists()and not resume):raise ValueError('Quick export exists; inspect or explicitly --resume')
    if resume and not output.is_dir():raise ValueError('Resume requires existing diagnostic directory')
    prefix,raw,seal,meta=_source_metadata(volume,SOURCE)
    output.mkdir(parents=True,exist_ok=True)
    if any(path.is_symlink()for path in output.rglob('*')):
        raise ValueError('Diagnostic directory contains a symlink; preserve and inspect')
    _persist_bytes(output/'generation.json',raw);_persist_bytes(output/'generation.sha256',seal.encode())
    selected=select_files(meta)
    # Resolve and prepare paths serially before any file transfer.
    paths={name:contained(output/'selected',name)for name in selected}
    for path in paths.values():path.parent.mkdir(parents=True,exist_ok=True)
    ordinal=max([int(p.stem.rsplit('-',1)[-1])for p in output.glob('admission-*.json')],default=0)+1
    write_once(output/f'admission-{ordinal:04d}.json',{'source_generation_sha256':SOURCE.generation_sha256,
        'selected_files':selected,'selected_expected_bytes':sum(meta['files'][n]['bytes']for n in selected),
        'new_provider_calls':0,'source_write_operations':0,'resend_authorized':False})
    start=perf_counter();downloaded=skipped=0
    try:
        for name,path in paths.items():
            info=meta['files'][name]
            if path.exists():
                if path.is_symlink()or path.stat().st_size!=info['bytes']or digest(path)!=info['sha256']:
                    raise ValueError('Existing diagnostic file differs; preserve it')
                skipped+=1;continue
            h=sha256();size=0
            with path.open('xb')as stream:
                for chunk in volume.read_file(prefix+'/blobs/'+info['sha256']):
                    stream.write(chunk);h.update(chunk);size+=len(chunk)
            if size!=info['bytes']or h.hexdigest()!=info['sha256']:raise ValueError('Diagnostic blob differs: '+name)
            downloaded+=1
        history=[]
        for generation in range(84,89):
            relative=prefix+f'/generations/{generation:020d}'
            prior_raw=b''.join(volume.read_file(relative+'.json'))
            prior_seal=b''.join(volume.read_file(relative+'.sha256')).decode().strip()
            if sha256(prior_raw).hexdigest()!=prior_seal:raise ValueError('Recent generation seal differs')
            value=json.loads(prior_raw)
            if value['ordinal']!=generation or value['binding']!=meta['binding']:raise ValueError('Recent generation lineage differs')
            _persist_bytes(output/'recent-generations'/f'{generation:020d}.json',prior_raw)
            _persist_bytes(output/'recent-generations'/f'{generation:020d}.sha256',prior_seal.encode())
            history.append({'ordinal':generation,'reason':value['reason'],'sha256':prior_seal})
        graph_status='CAPTURED'
        try:
            graph=flatten_graph(call.get_call_graph())
            graph_record={'status':'CAPTURED_CPU_CALL_GRAPH','source_call_id':SOURCE.cpu_call_id,'inputs':graph}
        except Exception as exc:
            graph_status='UNAVAILABLE'
            graph_record={'status':'CPU_CALL_GRAPH_UNAVAILABLE','source_call_id':SOURCE.cpu_call_id,
                'error_type':type(exc).__name__,'resend_authorized':False}
        write_once(output/f'call-graph-{ordinal:04d}.json',graph_record)
        if _source_metadata(volume,SOURCE)[1]!=raw:raise ValueError('Source latest changed during diagnostic collection')
    except BaseException as exc:
        write_once(output/f'failure-{ordinal:04d}.json',{'error_type':type(exc).__name__,'message':str(exc),
            'source_write_operations':0,'new_provider_calls':0,'resend_authorized':False,'elapsed_seconds':perf_counter()-start})
        raise
    submission_names=[n for n in selected if n.startswith('work/effects/000028-')and n.endswith('/submission.json')]
    result={'status':'CAPTURED_GEN88_MINIMAL_DIAGNOSTICS_NOT_RECONCILED','generation_sha256':SOURCE.generation_sha256,
        'selected_files':len(selected),'downloaded_files':downloaded,'verified_existing_files':skipped,
        'selected_bytes':sum(meta['files'][n]['bytes']for n in selected),'recent_generations':history,
        'effect28_submission_marker_paths':submission_names,'call_graph_status':graph_status,
        'request_id':REPORTED_LAST_REQUEST,'transport_reported_call_id':None,
        'provider_submission_outcome':'not_assessed_from_marker_presence_alone',
        'new_provider_calls':0,'cpu_function_spawns':0,'source_write_operations':0,'dispatch_performed':False,
        'resend_authorized':False,'elapsed_seconds':perf_counter()-start,
        'not_downloaded':'full1696-event DB and remaining5140-file checkpoint; this is a targeted export'}
    write_once(output/f'result-{ordinal:04d}.json',result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output',type=Path,default=DEFAULT_OUTPUT)
    parser.add_argument('--resume',action='store_true')
    args=parser.parse_args();profile=require_source_profile()
    import modal
    require_source_identity(profile,modal.Workspace.from_context().hydrate().name,
        modal.environments.Environment.from_name('main').hydrate().name)
    result=collect(args.output,modal.Volume.from_name(VOLUME,environment_name='main'),
        modal.FunctionCall.from_id(SOURCE.cpu_call_id),resume=args.resume)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
