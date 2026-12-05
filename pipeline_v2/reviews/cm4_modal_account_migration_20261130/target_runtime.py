"""Capture the four NEW target IDs after AG deploys; never call a model."""
import argparse
from importlib.metadata import version
import json
import os
from pathlib import Path

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest,write_once

ROOT=Path(__file__).resolve().parents[3]
OLD_IDS={'fu-sCh7xIUzGXV26SRHi0gRBi','fu-kux9tS4zahyx6OgQXrhfN5','fu-iyM7JdEhLXeZ7H2d7LqDN9','fu-O4N52KjXa9x8FWLc9H4EeP'}


def old_source_workspace():
    record=read_json(ROOT/'cache/cm4-account-old-fence-20261130/result.json')
    if (record.get('status')!='SOURCE_CANCEL_ACKNOWLEDGED_LATEST_STILL_PINNED'
            or record.get('source_profile')!='aitestvip1'
            or record.get('generation_sha256')!='b7db2c39817b0a20aed6b31fe720ac5af50b445061e600a2957cd0901dd52014'
            or not isinstance(record.get('source_workspace'),str) or not record['source_workspace']):
        raise ValueError('Authenticated source workspace record missing or invalid')
    return record['source_workspace']


def require_target(profile,workspace,environment,*,current_profile,environ=None):
    environ=os.environ if environ is None else environ
    if any(key in environ for key in ('MODAL_TOKEN_ID','MODAL_TOKEN_SECRET')):
        raise ValueError('Token environment overrides present; do not expose credentials')
    if not profile or not workspace or not environment or profile=='aitestvip1' or workspace=='aitestvip1':
        raise ValueError('A distinct target profile/workspace and explicit environment are required')
    if current_profile!=profile:raise ValueError('Effective Modal profile differs from requested target')
    if environ.get('MODAL_ENVIRONMENT') and environ['MODAL_ENVIRONMENT']!=environment:
        raise ValueError('Environment override differs from requested target')
    if workspace==old_source_workspace():
        raise ValueError('Target is the same authenticated workspace as the source')


def identify(output,profile,workspace,environment,*,identity_lookup,current_profile):
    require_target(profile,workspace,environment,current_profile=current_profile)
    if Path(output).exists():raise ValueError('Target identity already recorded; preserve it')
    if identity_lookup(environment)!={'workspace':workspace,'environment':environment}:
        raise ValueError('Authenticated workspace/environment differs')
    result={'version':'cm4-account-target-identity-v1','profile':profile,'workspace':workspace,
        'environment':environment,'new_model_requests':0,'new_cpu_function_spawns':0,
        'migration_execution_authorized':False}
    write_once(output,result)
    return result


def capture(output,profile,workspace,environment,*,identity_lookup,method_lookup,current_profile):
    require_target(profile,workspace,environment,current_profile=current_profile)
    output=Path(output)
    if output.exists():raise ValueError('Target capture exists; preserve it rather than rebinding')
    actual=identity_lookup(environment)
    if actual!={'workspace':workspace,'environment':environment}:
        raise ValueError('Authenticated workspace/environment differs')
    embedding=read_json(ROOT/'pipeline_v2/configs/m3_opt_v2.json')['embedding']
    endpoints={'controller':('coliee-qwen36-27b-fp8-l40s','Qwen','generate'),
        'embedding':(embedding['modal_app'],'Embedder','encode'),
        'reranker':('coliee-cm4-qwen3-reranker-l4','Reranker','score'),
        'cpu':('coliee-cm4-full-runtime-v1',None,'execute')}
    ids={name:method_lookup(app,cls,method,environment) for name,(app,cls,method) in endpoints.items()}
    if (len(set(ids.values()))!=4 or any(not isinstance(v,str) or not v.startswith('fu-') or len(v)<4 or v in OLD_IDS for v in ids.values())):
        raise ValueError('Target endpoints missing, duplicate or still use source-account IDs')
    result={'version':'cm4-account-execution-target-v1','profile':profile,'workspace':workspace,'environment':environment,
        'function_ids':ids,'model_configuration_changed':False,'modal_sdk_version':version('modal'),
        'deployment_source_hashes':{n:digest(ROOT/n) for n in [
            'pipeline_v2/deployments/modal_qwen36_27b/app.py','pipeline_v2/deployments/modal_opt_v2/qwen3_embed.py',
            'pipeline_v2/deployments/modal_opt_v2/engine.py','pipeline_v2/deployments/modal_cm4_reranker/app.py',
            'pipeline_v2/deployments/modal_cm4_runtime/app.py','pipeline_v2/configs/m3_opt_v2.json']},
        'new_model_requests':0,'new_cpu_function_spawns':0,'provider_semantic_readiness_assessed':False,
        'migration_execution_authorized':False}
    write_once(output,result)
    return result


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--profile',required=True)
    parser.add_argument('--workspace',required=True)
    parser.add_argument('--environment',required=True)
    parser.add_argument('--output',type=Path,default=Path('cache/cm4-account-target-20261130.json'))
    parser.add_argument('--identity-only',action='store_true',help='Verify authenticated target before any deployment; no endpoint lookup')
    args=parser.parse_args()
    from modal.config import _profile
    require_target(args.profile,args.workspace,args.environment,current_profile=_profile)
    import modal
    def identity(environment):
        return {'workspace':modal.Workspace.from_context().hydrate().name,
                'environment':modal.environments.Environment.from_name(environment).hydrate().name}
    def lookup(app,cls,method,environment):
        if cls is None:return modal.Function.from_name(app,method,environment_name=environment).hydrate().object_id
        instance=modal.Cls.from_name(app,cls,environment_name=environment)()
        return getattr(instance,method).hydrate().object_id
    if args.identity_only:
        result=identify(args.output,args.profile,args.workspace,args.environment,identity_lookup=identity,current_profile=_profile)
    else:
        result=capture(args.output,args.profile,args.workspace,args.environment,identity_lookup=identity,method_lookup=lookup,current_profile=_profile)
    print(json.dumps(result,ensure_ascii=False,indent=2))


if __name__=='__main__':main()
