"""Freeze deployment inputs and code/tokenizer overlay; never deploy or infer."""
from copy import deepcopy
from pathlib import Path
from hashlib import sha256
import json
from pipeline_v2.configuration import load_configuration
from pipeline_v2.configuration.deployment import freeze_deployment_snapshot
from pipeline_v2.experiments.cm4_modal_runtime.bundle import prepare_update,read_json,digest,write_once

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    cfg=load_configuration(ROOT,env_file=ROOT/'pipeline_v2/.env')
    if cfg.environment({}).get('MODAL_PROFILE')!='ducvan122006':
        raise RuntimeError('Expected requested SDK profile; process env overrides local env file')
    snapshot=cfg.snapshot()
    if(snapshot['target']['workspace']!='ducvan122006'
            or snapshot['models']['controller']['model']!='Qwen/Qwen3.8-27B-FP8'):
        raise RuntimeError('Expected requested account/model configuration')
    dep=freeze_deployment_snapshot(snapshot,OUT/'deployment-snapshots')
    control=load_configuration(ROOT,config='pipeline_v2/configs/runtime/qwen36-control.json',
        env_file=ROOT/'pipeline_v2/.env')
    freeze_deployment_snapshot(control.snapshot(),OUT/'deployment-snapshots')
    from pipeline_v2.experiments.cm4_modal_runtime.handoff_prepare import _inventory,DEFAULT_BASE,DEFAULT_BASE_SHA
    sources=_inventory(ROOT)
    key=sha256(json.dumps({'source':sources,'configuration':snapshot},sort_keys=True).encode()).hexdigest()[:24]
    package=ROOT/'cache/cm4-qwen38-migration'/key
    if not(package/'bundle').exists():
        prepare_update(ROOT,ROOT/DEFAULT_BASE,package/'bundle',expected_base_sha256=DEFAULT_BASE_SHA)
    manifest=read_json(package/'bundle/manifest.json')
    for name,pin in sources.items():
        if manifest['files'].get(name)!=pin:raise RuntimeError('Package source differs: '+name)
    for name,pin in snapshot['models']['controller']['assets'].items():
        rel=snapshot['models']['controller']['tokenizer_dir']+'/'+name
        if manifest['files'].get(rel,{}).get('sha256')!=pin:
            raise RuntimeError('Package missing controller tokenizer asset')
    plan={'version':'cm4-qwen38-local-migration-preparation-v1','status':'LOCAL_PREPARATION_ONLY',
        'profile':'ducvan122006','workspace':'ducvan122006','environment':'main',
        'configuration_sha256':cfg.fingerprint,'deployment_snapshot':dep.relative_to(ROOT).as_posix(),
        'deployment_snapshot_file_sha256':digest(dep),'source_files':sources,
        'package':package.relative_to(ROOT).as_posix(),'manifest_sha256':digest(package/'bundle/manifest.json'),
        'gpu_deploy_module':'pipeline_v2.deployments.configured_controller.app',
        'cpu_deploy_module':'pipeline_v2.deployments.modal_cm4_runtime.app',
        'runtime_module':'pipeline_v2.experiments.cm4_modal_runtime.configured',
        'function_ids_bound':False,'allow_provider_execution':False,
        'model':deepcopy(snapshot['models']['controller']),
        'next_gates':['AG controller deploy and actual GPU/runtime/VRAM/schema smoke',
            'AG helpers/CPU deploy; export exact targets/source receipts; seal new execution',
            'E1 paired packets and E2 full-controller pilot with separate frozen allowances'],
        'provider_calls':0,'deploys':0,'legacy_paid_state_imported':False}
    write_once(package/'preparation.json',plan)
    path=OUT/('PREPARATION-'+key+'.json');write_once(path,plan)
    print(json.dumps({'preparation':path.relative_to(ROOT).as_posix(),'package':plan['package'],
        'manifest_sha256':plan['manifest_sha256'],'allow_provider_execution':False,'provider_calls':0}))


if __name__=='__main__':main()
