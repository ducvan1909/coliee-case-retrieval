"""Verify label-free lock preservation and run final scoped regression tests."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_q313_review.adapter import digest


def dump(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--locked',type=Path,required=True)
    parser.add_argument('--final-locked',type=Path,required=True)
    parser.add_argument('--report-dir',type=Path,default=HERE)
    args=parser.parse_args()
    destination=args.report_dir;destination.mkdir(parents=True,exist_ok=True)
    original=json.loads(args.locked.read_bytes());final=json.loads(args.final_locked.read_bytes())
    assert digest(original['analysis'])==original['analysis_sha256']
    assert digest(final['analysis'])==final['analysis_sha256']
    assert original==final,'Post-lock code changed historical diagnostic output'
    assert original['analysis']['summary']['episodes']==473
    assert original['analysis']['summary']['suggestions']==149
    assert original['analysis']['runtime_authority'] is False
    package=ROOT/'pipeline_v2/experiments/cm4_q313_review'
    hashes={p.relative_to(ROOT).as_posix():sha256(p.read_bytes()).hexdigest() for p in sorted(package.rglob('*'))
        if p.is_file() and '__pycache__' not in p.parts}
    old=subprocess.check_output(['git','diff','a6235f4','--name-only'],cwd=ROOT,text=True).splitlines()
    allowed=('pipeline_v2/experiments/cm4_q313_review/','pipeline_v2/reviews/cm4_quality_q3_1_3/')
    assert all(p=='pipeline_v2/docs/CM4_CURRENT.md' or p.startswith(allowed) for p in old),old
    commands=[
        [sys.executable,'-B','-m','unittest','discover','-s','pipeline_v2/experiments/cm4_q313_review/tests','-v'],
        [sys.executable,'-B','-m','unittest','discover','-s','pipeline_v2/experiments/cm4_q312_review/tests'],
        [sys.executable,'-B','-m','unittest','pipeline_v2.experiments.cm4_q311_history.tests.test_offline_history',
         'pipeline_v2.experiments.cm4_q31_review.tests.test_offline_review',
         'pipeline_v2.experiments.context_manager_v2.tests.test_whole_case_source_index'],
    ]
    results=[]
    for command in commands:
        run=subprocess.run(command,cwd=ROOT,text=True,capture_output=True)
        results.append(dict(command=command,returncode=run.returncode,stdout=run.stdout,stderr=run.stderr))
    dump(destination/'TEST_RESULTS.json',dict(runs=results,code_sha256=hashes))
    assert all(r['returncode']==0 for r in results),results
    dump(destination/'FINAL_VERIFICATION.json',dict(analysis_sha256=final['analysis_sha256'],
        historical_analysis_identical_before_and_after_test_bugfix=True,
        pre_label_lock_sha256=sha256(args.locked.read_bytes()).hexdigest(),
        final_lock_sha256=sha256(args.final_locked.read_bytes()).hexdigest(),
        final_code_sha256=hashes,post_lock_code_change='CONFIRMED_FIXTURE_FIRST_STOP_PRECEDENCE_BUG_ONLY',
        semantic_usefulness='UNKNOWN_WITHOUT_INDEPENDENT_NEEDED_PASSAGE_ANNOTATIONS',
        Q312_unchanged=True,runtime_unchanged=True,provider_calls=0,tokenize_calls=0,
        direct_removal_12='CLOSED',contract_60='DEFERRED',redesign_303='DEFERRED'))
    print(json.dumps(dict(final_matches_prelabel_lock=True,test_run_exitcodes=[r['returncode'] for r in results])))


if __name__=='__main__':main()
