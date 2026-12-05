"""Record final local package checks; preflight stdout is transcribed explicitly."""
from pathlib import Path
from hashlib import sha256
import json
import sys
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once,digest


def main():
    here=Path(__file__).resolve().parent
    package=ROOT/'cache/cm4-prepared/5f5cbbe52e01c1f669493605-a9c755ab5852'
    plan=read_json(package/'plan.json');manifest=read_json(package/'bundle/manifest.json')
    for name,row in read_json(package/'complete.json')['artifacts'].items():
        assert digest(package/name)==row['sha256'],name
    modified=['pipeline_v2/experiments/cm4_modal_runtime/'+n+'.py'for n in
        ('effects','worker_restart','runtime','paid_adoption','handoff_operator')]
    modified += ['pipeline_v2/deployments/modal_cm4_runtime/'+n+'.py'for n in
        ('paid_adoption_service','modal_call_bootstrap')]
    for name in modified:assert digest(ROOT/name)==manifest['code'][name],name
    gate=read_json(here/'actual_repair_recovery.json')
    assert gate['status']=='PASS_ACTUAL145_OLD_PROXY_LAZY_SDK_REAL_ENGINE'
    assert gate['new_model_calls']==0 and gate['action_executed_once'] and gate['lazy_sdk_gets']==1
    launch=read_json(package/'launch.json')
    assert launch['repair']['source_tip']==gate['source_tip']
    assert plan['provider_request_caps']==dict(controller=968,embedding=5,reranker=6)
    assert not(package/'execution/admission.json').exists()
    ready={'status':'READY_FOR_AG_SDK_REPAIR','package':str(package),
        'bundle_id':plan['bundle_id'],'manifest_sha256':plan['manifest_sha256'],
        'execution_bundle_id':'6920525583f690949cdc44a9','source_tip':gate['source_tip'],
        'provider_request_caps':plan['provider_request_caps'],'upload_bytes':plan['upload_bytes'],
        'archive_upload_bytes':plan['archive_upload_bytes'],'new_provider_calls':0,'remote_mutations':0,
        'codex_deployed_or_submitted':False,
        'focused_tests':{'run':34,'failures':0,'errors':0,'skips':0,'seconds':31.833,
            'evidence':'completed unittest tool stdout, Main transcription'},
        'exact_package_preflight':{'status':'PASS_REMOTE_PREFLIGHT','model_calls':0,'remote_mutations':0,
            'evidence':'completed handoff preflight tool stdout, Main transcription'},
        'production_hashes':{name:manifest['code'][name]for name in modified},
        'files':{str(p.relative_to(ROOT)):digest(p)for p in
            (package/'plan.json',package/'launch.json',here/'run_ag.py',here/'actual_repair_recovery.json')},
        'limitations':'Local replay/get mocked; full cloud continuation and semantic quality require AG run.'}
    path=here/'READY_SDK_REPAIR.json'
    if path.exists():assert read_json(path)==ready
    else:write_once(path,ready)
    print(json.dumps({k:ready[k]for k in('status','bundle_id','provider_request_caps',
        'new_provider_calls','remote_mutations')},indent=2))


if __name__=='__main__':main()
