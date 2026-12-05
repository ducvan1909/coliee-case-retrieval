"""AG-only deployment bootstrap. Default prints commands; never runs inference."""
import argparse,json,os,subprocess,sys
from pathlib import Path
from pipeline_v2.configuration import load_configuration
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def commands(plan):
    snapshot=ROOT/plan['deployment_snapshot']
    if digest(snapshot)!=plan['deployment_snapshot_file_sha256']:
        raise RuntimeError('Frozen deployment snapshot changed')
    for name,row in plan['source_files'].items():
        if digest(ROOT/name)!=row['sha256']or(ROOT/name).stat().st_size!=row['bytes']:
            raise RuntimeError('Frozen source changed; prepare a successor: '+name)
    return [(role,[sys.executable,'-B','-m','modal','deploy','-m',module])for role,module in(
        ('controller',plan['gpu_deploy_module']),
        ('reranker','pipeline_v2.deployments.configured_reranker.app'),
        ('cpu',plan['cpu_deploy_module']))]


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--preparation',type=Path,required=True)
    parser.add_argument('--execute',action='store_true',help='AG explicitly deploys only; no smoke/model calls')
    args=parser.parse_args(argv)
    ready=read_json(OUT/'READY.json')
    if(ready.get('status')!='LOCAL_CONFIG_READY_REMOTE_SMOKE_REQUIRED'
            or digest(args.preparation)!=ready['preparation_sha256']):
        raise RuntimeError('Expected locally accepted frozen preparation')
    plan=read_json(args.preparation)
    if(plan['version']!='cm4-qwen38-local-migration-preparation-v1'
            or plan['profile']!='ducvan122006'or plan['workspace']!='ducvan122006'
            or plan['allow_provider_execution']is not False):
        raise RuntimeError('Expected explicit local migration preparation')
    steps=commands(plan)
    cfg=load_configuration(ROOT,env_file=ROOT/'pipeline_v2/.env')
    if cfg.fingerprint!=plan['configuration_sha256']or cfg.environment({}).get('MODAL_PROFILE')!=plan['profile']:
        raise RuntimeError('Selected auth/config differs from frozen preparation')
    env=cfg.environment(os.environ)
    env.update(COLIEE_DEPLOYMENT_SNAPSHOT=str(ROOT/plan['deployment_snapshot']),
        COLIEE_DEPLOYMENT_SNAPSHOT_SHA256=plan['deployment_snapshot_file_sha256'])
    if args.execute:
        # Auth is imported only after the explicit deploy flag. No owner/grant mutation.
        check=[sys.executable,'-B','-c',
            "import modal; assert modal.Workspace.from_context().hydrate().name == 'ducvan122006'"]
        subprocess.run(check,cwd=ROOT,env=env,check=True)
    for role,command in steps:
        print(json.dumps({'role':role,'argv':command,'profile':plan['profile'],
            'environment':plan['environment'],'mode':'DEPLOY_ONLY'if args.execute else'DRY_RUN'}),flush=True)
        if args.execute:subprocess.run(command,cwd=ROOT,env=env,check=True)
    print(json.dumps({'model_calls':0,'provider_execution_authorized':False,
        'next':'AG bounded GPU/schema smoke and actual source/target receipts; no case submission yet'}))


if __name__=='__main__':main()
