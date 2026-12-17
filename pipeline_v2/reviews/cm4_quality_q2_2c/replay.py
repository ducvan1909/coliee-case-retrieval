"""Q2.2c CPU replay with unchanged scorers for both authorized 120-case sets."""
import argparse
import csv
from hashlib import sha256
import importlib.util
import json
from pathlib import Path
import shutil
import sys
from check_inputs import HERE, verify

ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
PACKAGE='pipeline_v2.experiments.context_manager_v2'

def load(name,path):
    spec=importlib.util.spec_from_file_location(name,path)
    mod=importlib.util.module_from_spec(spec);sys.modules[name]=mod;spec.loader.exec_module(mod)
    return mod

def rows(path):
    with path.open(encoding='utf-8',newline='') as f:return list(csv.DictReader(f))

def jsonl(path):
    return [json.loads(x) for x in path.read_text(encoding='utf-8').splitlines() if x.strip()]

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--main-root',type=Path,required=True)
    ap.add_argument('--stage',required=True)
    ap.add_argument('--snapshot',action='store_true')
    args=ap.parse_args()
    if not args.stage.replace('_','').isalnum():ap.error('Invalid stage')
    checks=verify(args.main_root)
    frozen=json.loads((HERE/'INPUT_CHECKSUMS.json').read_text(encoding='utf-8'))
    if [(r['bundle'],r['manifest_sha256']) for r in checks]!=[(r['bundle'],r['manifest_sha256']) for r in frozen]:
        raise ValueError('Authorized input manifests changed')
    stage=HERE/'stages'/args.stage;stage.mkdir(parents=True,exist_ok=True)
    source=ROOT/'pipeline_v2/experiments/context_manager_v2'
    if args.snapshot:
        for name in ('case_identity_profile.py','case_identity_rules.py'):
            target=stage/name
            if target.exists():raise ValueError('Do not overwrite snapshots')
            shutil.copyfile(source/name,target)
    load(PACKAGE+'.case_identity_rules',stage/'case_identity_rules.py')
    cip=load(PACKAGE+'._q22c_stage_profile',stage/'case_identity_profile.py')
    from pipeline_v2.experiments.context_manager_v2 import whole_case_source_index as idx
    digests={p.name:sha256(p.read_bytes()).hexdigest() for p in (stage/'case_identity_profile.py',stage/'case_identity_rules.py',Path(idx.__file__))}
    if digests['whole_case_source_index.py']!='1a10dca35d72f85f77863afb89d97f06da85989c55830b55a25bfb7d4079f068':
        raise ValueError('Source index changed')
    main_reviews=args.main_root/'pipeline_v2/reviews'
    corpus=args.main_root/'data/task1_train_files_2026/cases'
    oldref=main_reviews/'cm4_profile_reference_offline_20261216'
    oldeval=main_reviews/'cm4_profile_eval_f03d4a1'
    oldout=stage/'old120';oldout.mkdir(exist_ok=True)
    predictor=load('_q22c_old_predictor',oldeval/'predict_profiles.py')
    predictor.load_isolated_modules=lambda root,config:(cip,idx,digests)
    sys.argv=['predict_profiles','--inventory',str(oldref/'SAMPLE_INVENTORY.csv'),'--corpus-dir',str(corpus),
              '--config',str(oldeval/'eval_config.json'),'--code-root',str(ROOT),'--output-dir',str(oldout)]
    predictor.main()
    oldscore=load('_q22c_old_score',oldeval/'score_profiles.py')
    summary={'old120':oldscore.run_scoring(oldout/'PREDICTIONS.jsonl',oldref/'LABELS.jsonl',oldref/'EVIDENCE.jsonl',
        oldref/'HARD_NEGATIVES.csv',oldeval/'eval_config.json',oldout)}
    newref=main_reviews/'cm4_profile_reference_q22b_20261217'
    neweval=main_reviews/'cm4_profile_eval_q22b_20261217'
    newout=stage/'new120';newout.mkdir(exist_ok=True)
    paired=load('_q22c_new_predictor',neweval/'predict_paired.py')
    paired.load_isolated_modules=lambda key,root,config:(cip,idx,digests)
    paired.run_worker('q22b',ROOT,newref/'SAMPLE_INVENTORY.csv',corpus,neweval/'eval_config.json',
        newout/'PREDICTIONS.jsonl',newout/'PREDICTIONS_META.json')
    newscore=load('_q22c_new_score',neweval/'score_paired.py')
    summary['new120']=newscore.run_paired_scoring(neweval/'PREDICTIONS_Q22.jsonl',newout/'PREDICTIONS.jsonl',
        newref/'LABELS.jsonl',newref/'EVIDENCE.jsonl',newref/'HARD_NEGATIVES.csv',neweval/'eval_config.json',newout)
    if args.stage=='baseline':
        summary['baseline_new_predictions_equal']=jsonl(newout/'PREDICTIONS.jsonl')==jsonl(neweval/'PREDICTIONS_Q22B.jsonl')
        summary['baseline_new_tables_equal']={name:rows(newout/name)==rows(neweval/name) for name in (
            'FIELD_METRICS.csv','PAIRED_FIELD_DELTA.csv','ERROR_TRANSITIONS.csv','REGRESSIONS.csv','HARD_NEGATIVE_RESULTS.csv','P1_STATUS.csv')}
        prior=ROOT/'pipeline_v2/reviews/cm4_quality_q2_2b/stages/final/PREDICTIONS_META.json'
        expected=json.loads(prior.read_text(encoding='utf-8'))['artifacts_sha256']['PREDICTIONS.jsonl']
        summary['baseline_old_prediction_sha_equal']=sha256((oldout/'PREDICTIONS.jsonl').read_bytes()).hexdigest()==expected
        reg=rows(newout/'REGRESSIONS.csv')
        summary['regression_24']={'count':len(reg),'fields':sorted({r['field_name'] for r in reg}),
            'date_marker_claims':sum('[date_suppressed]' in r['q22b_values'] for r in reg),
            'suppressed_hallucinations':sum(r['gold_status']=='suppressed' and r['q22b_state']=='FALSE_CLAIM' for r in reg),
            'missing_to_incorrect':sum(r['transition']=='Missing -> Incorrect' for r in reg),
            'over_suppressed':sum(r['q22b_over_suppressed']=='1' for r in reg)}
    for cohort in ('old120','new120'):
        path=stage/cohort/'PREDICTIONS_META.json'
        meta=json.loads(path.read_text(encoding='utf-8'))
        meta['reference_evaluation_commit']=meta.pop('target_commit',None)
        meta['stage']=args.stage;meta['actual_extractor_version']=cip.EXTRACTOR_VERSION;meta['snapshot_sha256']=digests
        path.write_text(json.dumps(meta,indent=2)+'\n',encoding='utf-8')
    (stage/'SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary))

if __name__=='__main__':main()
