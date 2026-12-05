"""Local final seal after successful paid-prefix and restart acceptance."""
import json
from pathlib import Path
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,read_json,write_once,verified_source_digest
from pipeline_v2.experiments.cm4_modal_runtime.handoff_prepare import inspect_package
from pipeline_v2.deployments.modal_cm4_runtime import catalog_recovery_service as service

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    receipt=read_json(OUT/'validation.json')
    if receipt['status']!='PASS_LOCAL_ACCEPTANCE' or receipt['provider_calls']!=0:
        raise ValueError('Successful local acceptance required before READY')
    contract=read_json(OUT/'source-contract.json')
    if fingerprint(contract)!=service.SOURCE_CONTRACT_SHA:raise ValueError('Source contract changed')
    package=Path(read_json(OUT/'prepared.json')['package'])
    plan=inspect_package(package,ROOT,require_worktree=False)
    manifest=read_json(package/'bundle/manifest.json')
    # Preparation already verified the full worktree inventory. At final seal,
    # verify every active source/config pin and current import closure directly.
    from pipeline_v2.experiments.cm4_modal_runtime.source_closure import source_closure
    sources=read_json(package/'metadata.json')['source_files']
    if not source_closure(ROOT)<=sources.keys():raise ValueError('Active import missing from sealed package')
    for name,row in sources.items():
        if digest(ROOT/name)!=row['sha256'] or (ROOT/name).stat().st_size!=row['bytes']:
            raise ValueError('Active source/config differs: '+name)
    if plan['provider_request_caps']!={'controller':1080,'embedding':15,'reranker':3}:
        raise ValueError('Only remaining allowance is authorized')
    for name,pin in manifest['code'].items():
        if verified_source_digest(ROOT,name,pin,manifest)!=pin:raise ValueError('Pinned code differs: '+name)
    protected={}
    for oldname in ('7b318672ed10f70aee3c0bb2-17921fefbacb','aaaa19f21739d97f77e3511c-0e894fff2ea9'):
        old=ROOT/'cache/cm4-prepared'/oldname
        inspect_package(old,ROOT,require_worktree=False)
        for file in sorted(old.rglob('*')):
            if file.is_file():protected[file.relative_to(ROOT).as_posix()]=digest(file)
    write_once(OUT/'protected-old-files.json',protected)
    pins={name:pin for name,pin in manifest['code'].items()
          if name not in manifest.get('layer',{}).get('historical_compatibility_files',[])}
    for name in ('run_ag.py','prepare.py','seal_ready.py'):
        path=OUT/name;pins[path.relative_to(ROOT).as_posix()]=digest(path)
    ready={'status':'PASS_LOCAL_READY_FOR_AG','package':package.relative_to(ROOT).as_posix(),
        'plan_sha256':digest(package/'plan.json'),'bundle_id':plan['bundle_id'],
        'source_contract_sha256':service.SOURCE_CONTRACT_SHA,
        'validation_sha256':digest(OUT/'validation.json'),
        'protected_old_files_sha256':digest(OUT/'protected-old-files.json'),
        'code_pins':pins,'provider_calls':0,'deploys':0,'remaining':contract['remaining'],
        'limitations':['Actual Linux/Modal continuation and model quality require AG execution.']}
    write_once(OUT/'READY.json',ready)
    print(json.dumps({'status':ready['status'],'package':ready['package'],
                     'bundle_id':ready['bundle_id'],'protected_old_files':len(protected),
                     'active_code_pins':len(pins)},indent=2))


if __name__=='__main__':main()
