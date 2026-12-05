"""Seal a reviewable package only after local decoder and one-way acceptance."""
import json
from pathlib import Path
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,read_json,write_once,verified_source_digest
from pipeline_v2.experiments.cm4_modal_runtime.handoff_prepare import inspect_package
from pipeline_v2.experiments.cm4_modal_runtime.source_closure import source_closure
from pipeline_v2.experiments.cm4_modal_runtime import fresh_case,runtime_profile

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    validation=read_json(OUT/'validation.json')
    if validation['status']!='PASS_LOCAL_ACCEPTANCE' or validation['provider_calls']!=0:
        raise ValueError('Local acceptance required')
    decoder=read_json(OUT/'decoder-validation.json')
    if decoder['status']!='PASS_EXACT_XGRAMMAR_CPU' or not all(decoder['actual_engine_action_acceptance'].values()):
        raise ValueError('Real decoder acceptance required')
    actual=read_json(OUT/'package-preflight.json')
    protected=read_json(OUT/'protected-old-files.json')
    if any(digest(ROOT/n)!=pin for n,pin in protected.items()):raise ValueError('Historical artifact changed')
    package=Path(read_json(OUT/'prepared.json')['package'])
    plan=inspect_package(package,ROOT,require_worktree=False)
    if actual['exact_manifest_sha256']!=plan['manifest_sha256'] or actual['provider_calls']!=0:
        raise ValueError('Actual worker was not checked with this exact manifest')
    if plan['stage']!='fresh-case' or plan['runtime_profile']!=runtime_profile.fresh_descriptor():
        raise ValueError('Exact new one-way fresh profile required')
    if plan['provider_request_caps']!={'controller':1109,'embedding':46,'reranker':24}:
        raise ValueError('Unexpected fresh allowance')
    metadata=read_json(package/'metadata.json');sources=metadata['source_files']
    if not source_closure(ROOT)<=sources.keys():raise ValueError('Active import missing')
    for n,row in sources.items():
        if digest(ROOT/n)!=row['sha256'] or (ROOT/n).stat().st_size!=row['bytes']:
            raise ValueError('Active source/config changed: '+n)
    manifest=read_json(package/'bundle/manifest.json')
    for n,pin in manifest['code'].items():
        if verified_source_digest(ROOT,n,pin,manifest)!=pin:raise ValueError('Code pin differs: '+n)
    fresh_case.execution_target(ROOT)
    source_pins={n:row['sha256']for n,row in sources.items()}
    for name in ('prepare.py','probe_decoder.py','probe_flow.py','package_preflight.py','seal_ready.py','run_ag.py'):
        p=OUT/name;source_pins[p.relative_to(ROOT).as_posix()]=digest(p)
    ready={'status':'PASS_LOCAL_READY_FOR_AG','package':package.relative_to(ROOT).as_posix(),
        'bundle_id':plan['bundle_id'],'plan_sha256':digest(package/'plan.json'),
        'source_pins':source_pins,'validation_sha256':digest(OUT/'validation.json'),
        'protected_old_files_sha256':digest(OUT/'protected-old-files.json'),
        'provider_calls':0,'deploy_calls':0,'request_caps':plan['provider_request_caps'],
        'runtime_profile':plan['runtime_profile'],
        'limits':['CPU grammar and local protocol checks do not measure live model quality.']}
    write_once(OUT/'READY.json',ready)
    print(json.dumps({'status':ready['status'],'package':ready['package'],'bundle_id':ready['bundle_id'],
                     'active_source_pins':len(sources),'protected_old_files':len(protected)},indent=2))


if __name__=='__main__':main()
