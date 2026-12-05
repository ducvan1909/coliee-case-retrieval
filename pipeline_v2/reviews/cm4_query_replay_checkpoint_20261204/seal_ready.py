"""Final local seal for exactly one fixed-survey replay package."""
import json
from pathlib import Path
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest,read_json,write_once,verified_source_digest
from pipeline_v2.experiments.cm4_modal_runtime.handoff_prepare import inspect_package
from pipeline_v2.experiments.cm4_modal_runtime.source_closure import source_closure

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    validation=read_json(OUT/'validation.json')
    if validation['status']!='PASS_LOCAL_ACCEPTANCE' or validation['paid_provider_calls']!=0:
        raise ValueError('Local acceptance required')
    actual=read_json(OUT/'package-preflight.json')
    decoder=read_json(OUT/'decoder-validation.json')
    if actual['status']!='PASS_QUERY_REPLAY_ACTUAL_PREFIX' or decoder['status']!='PASS_REPLAY_GENERATION_XGRAMMAR_CPU':
        raise ValueError('Actual worker and decoder acceptance required')
    protected=read_json(OUT/'protected-old-files.json')
    if any(digest(ROOT/n)!=pin for n,pin in protected.items()):raise ValueError('Old artifacts changed')
    package=Path(read_json(OUT/'prepared.json')['package'])
    plan=inspect_package(package,ROOT,require_worktree=False)
    if(plan['stage']!='query-replay-retry' or plan['provider_request_caps']!={'controller':1080,'embedding':46,'reranker':24}
        or plan['max_new_controller_calls']!=1059 or plan['model_calls_authorized']!=1150
        or actual['exact_manifest_sha256']!=plan['manifest_sha256']):raise ValueError('Exact replay package scope changed')
    sources=read_json(package/'metadata.json')['source_files']
    if not source_closure(ROOT)<=sources.keys():raise ValueError('Active import missing from package')
    for name,row in sources.items():
        if digest(ROOT/name)!=row['sha256'] or (ROOT/name).stat().st_size!=row['bytes']:
            raise ValueError('Active code/config changed: '+name)
    manifest=read_json(package/'bundle/manifest.json')
    for name,pin in manifest['code'].items():
        if verified_source_digest(ROOT,name,pin,manifest)!=pin:raise ValueError('Pinned source changed: '+name)
    pins={n:r['sha256']for n,r in sources.items()}
    for name in ('prepare.py','package_preflight.py','probe_decoder.py','seal_ready.py','run_ag.py','predecessor-proof.json'):
        p=OUT/name;pins[p.relative_to(ROOT).as_posix()]=digest(p)
    ready={'status':'PASS_LOCAL_READY_FOR_AG','package':package.relative_to(ROOT).as_posix(),
        'bundle_id':plan['bundle_id'],'plan_sha256':digest(package/'plan.json'),'source_pins':pins,
        'validation_sha256':digest(OUT/'validation.json'),'protected_old_files_sha256':digest(OUT/'protected-old-files.json'),
        'paid_provider_calls':0,'deploys':0,'max_generation_calls':21,'max_review_calls':1059,
        'import_old_cache':False,'import_old_review_decisions':False,
        'limits':['Local scripted query-generation receipts validate mechanics only; actual query/retrieval quality needs AG run.']}
    write_once(OUT/'READY.json',ready)
    print(json.dumps({'status':ready['status'],'package':ready['package'],'bundle_id':ready['bundle_id'],
        'active_source_pins':len(sources),'protected_old_files':len(protected)},indent=2))


if __name__=='__main__':main()
