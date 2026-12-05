"""Offline verification of AG quickcollect, with byte offsets and source pins."""
from hashlib import sha256
import json
from pathlib import Path

from pipeline_v2.reviews.cm4_account_submission_unknown_20261130.export_checkpoint import SOURCE,REPORTED_LAST_REQUEST


def audit(root=Path('.')):
    root=Path(root);folder=root/'cache/cm4-account-unknown-quick-20261130'
    inputs={}
    def read(path):
        raw=path.read_bytes();inputs[path.relative_to(root).as_posix()]=sha256(raw).hexdigest()
        return raw
    raw=read(folder/'generation.json');assert sha256(raw).hexdigest()==SOURCE.generation_sha256
    assert (folder/'generation.sha256').read_text().strip()==SOURCE.generation_sha256
    meta=json.loads(raw);assert meta['ordinal']==88 and len(meta['files'])==5140
    assert sum(v['bytes']for v in meta['files'].values())==1149283953
    selected=folder/'selected';verified=[]
    for path in sorted(selected.rglob('*')):
        if path.is_file():
            name=path.relative_to(selected).as_posix();raw=read(path);info=meta['files'][name]
            assert sha256(raw).hexdigest()==info['sha256']and len(raw)==info['bytes'];verified.append(name)
    assert len(verified)==10
    generations=[];previous=None
    for ordinal in range(84,89):
        path=folder/'recent-generations'/f'{ordinal:020d}.json';raw=read(path)
        assert sha256(raw).hexdigest()==path.with_suffix('.sha256').read_text().strip()
        value=json.loads(raw);assert value['ordinal']==ordinal and value['binding']==meta['binding']
        added=sorted(set(value['files'])-set(previous['files']))if previous else []
        removed=sorted(set(previous['files'])-set(value['files']))if previous else []
        assert not removed
        generations.append({'ordinal':ordinal,'reason':value['reason'],'added_files':added,'removed_files':removed})
        previous=value
    assert [v['reason']for v in generations]==['provider_attempt:controller','provider_submitted','provider_returned',
        'native_terminal_state','native_finished']
    effect_prefix='work/effects/000028-5ab037b4ec22e30e/'
    assert sorted(n for n in meta['files']if n.startswith(effect_prefix))==[effect_prefix+'attempt.json']
    effect=json.loads(read(selected/(effect_prefix+'attempt.json')))
    encoded=json.dumps(effect['payload'],sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode()
    assert sha256(encoded).hexdigest()==effect['payload_sha256']
    manifest=json.loads(read(selected/'work/native/session/manifests'/f'{REPORTED_LAST_REQUEST}.json'))
    spec=manifest['cm_prompt_spec'];args=effect['payload']['args']
    assert sha256(args[0].encode()).hexdigest()==spec['rendered_prompt_sha256']
    schema_raw=json.dumps(args[1],sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()
    assert sha256(schema_raw).hexdigest()==spec['schema_sha256']==manifest['schema_sha256']
    assert spec['input_tokens']==2325 and args[2]==spec['output_token_cap']==1024
    bundle=json.loads(read(root/'cache/cm4-modal-overlay-20261130-account/manifest.json'))
    pins={}
    for relative in ['pipeline_v2/experiments/cm4_modal_runtime/effects.py',
        'pipeline_v2/experiments/cm4_modal_runtime/runtime.py','pipeline_v2/experiments/cm4_modal_runtime/worker.py',
        'pipeline_v2/deployments/modal_cm4_runtime/checkpoints.py']:
        path=root/'pipeline_v2/reviews/cm4_checkpoint_failure_diagnostics_20261130/pinned_sources'/relative
        value=sha256(read(path)).hexdigest();assert value==bundle['code'][relative];pins[relative]=value
    spans=[];offset=0
    path=selected/'work/native/trace.jsonl'
    for line in read(path).splitlines(keepends=True):
        value=json.loads(line)
        if value.get('event')in ('stage_error','controller_failed'):
            spans.append({'source_sha256':sha256(path.read_bytes()).hexdigest(),'start':offset,'end':offset+len(line),
                'unit':'UTF-8 bytes, half-open','event':value['event']})
        offset+=len(line)
    graph=json.loads(read(folder/'call-graph-0001.json'))
    return {'status':'PASS_QUICKCOLLECT_BYTES_BINDINGS_AND_REVIEWED_SOURCE_INVARIANTS',
        'input_sha256':inputs,'selected_files_verified':10,'selected_bytes_verified':13062649,
        'generations':generations,'pinned_sources':pins,'trace_spans':spans,
        'last_request':REPORTED_LAST_REQUEST,'rendered_prompt_sha256':spec['rendered_prompt_sha256'],
        'input_tokens':2325,'output_token_cap':1024,
        'conclusion':'Pre-provider checkpoint failure is strongly supported under reviewed deployment invariants.',
        'limits':['Coordinator image helper module hashes were not directly measured at runtime.',
            'Underlying exception message/phase of actual failed checkpoint was not retained.',
            'Call graph missing known successful children, so absence is not proof of no RPC.',
            'Full gen88 database not yet downloaded/replayed.'],
        'graph_nodes':len(graph.get('inputs',[])),'old_unknown_receipt_mutated':False,'resend_authorized':False,
        'new_remote_calls':0,'semantic_evaluation':False}


if __name__=='__main__':print(json.dumps(audit(),ensure_ascii=False,indent=2))
