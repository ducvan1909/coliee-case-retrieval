"""Audit final frozen output, source permissions and scoped regression tests."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_q312_review.__main__ import load_sources


def dump(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--report-dir',type=Path,default=HERE)
    args=parser.parse_args()
    destination=args.report_dir;destination.mkdir(parents=True,exist_ok=True)
    episodes=json.loads((args.data/'EPISODES.json').read_bytes())['episodes']
    outputs=json.loads((args.data/'QUALITY_RESULTS.json').read_bytes())
    sources=load_sources(args.data/'SOURCES.json')
    byrequest={r['request_id']:r for r in episodes}
    assert len(episodes)==len(outputs)==len(byrequest)==473
    reads_checked=features_checked=0
    for output in outputs:
        episode=byrequest[output['request_id']]
        assert all(output[k]==episode[k] for k in ('episode_id','query_case_id','candidate_case_id','need_id','cutoff_seq'))
        assert output['mode']=='ADVISORY_ONLY' and output['runtime_authority'] is False
        assert output['semantic_identity']=='UNKNOWN' and output['historical_tp_effect']=='UNKNOWN'
        assert output['advisory']['verdict']=='NOT_PRODUCED'
        grants={r['id']:r for r in episode['grants']+episode['extra_grants']}
        for feature in output['visible_features']:
            evidence=next(r for r in episode['evidence'] if r['ref']==feature['ref'])
            assert all(feature[k]==evidence[k] for k in ('role','case_id','source_hash'))
            assert evidence['span_bytes'][0]<=feature['span_bytes'][0]<feature['span_bytes'][1]<=evidence['span_bytes'][1]
            features_checked+=1
        for read in output['advisory']['suggested_reads']:
            grant=grants[read['permission_id']];left,right=read['expected_new_span']
            assert read['case_id']==grant['case_id'] and read['role']==grant['role']
            assert grant['episode_id']==episode['episode_id'] and grant['need_id']==episode['need_id']
            assert grant['valid_from_seq']<=episode['cutoff_seq']<=grant['valid_through_seq']
            assert 'read_source' in grant['actions'] and grant['span_bytes'][0]<=left<right<=grant['span_bytes'][1]
            raw=sources[grant['case_id']]
            assert sha256(raw).hexdigest()==grant['source_hash']
            raw[:left].decode('utf-8');raw[:right].decode('utf-8')
            assert not any(max(left,r['span_bytes'][0])<min(right,r['span_bytes'][1]) for r in episode['evidence']
                if r['case_id']==grant['case_id'] and r['source_hash']==grant['source_hash'])
            reads_checked+=1
        for stage in output['stages']:
            assert stage['unpermitted_content_returned'] is False
            assert stage['resolution']['content_returned'] is False
    changed=subprocess.check_output(['git','diff','4db58d3','--name-only'],cwd=ROOT,text=True).splitlines()
    allowed=('pipeline_v2/experiments/cm4_q312_review/','pipeline_v2/reviews/cm4_quality_q3_1_2/')
    assert all(path=='pipeline_v2/docs/CM4_CURRENT.md' or path.startswith(allowed) for path in changed),changed
    commands=[
        [sys.executable,'-B','-m','unittest','discover','-s','pipeline_v2/experiments/cm4_q312_review/tests','-v'],
        [sys.executable,'-B','-m','unittest',
         'pipeline_v2.experiments.cm4_q311_history.tests.test_offline_history',
         'pipeline_v2.experiments.cm4_q31_review.tests.test_offline_review',
         'pipeline_v2.experiments.context_manager_v2.tests.test_whole_case_source_index'],
    ]
    results=[]
    for command in commands:
        run=subprocess.run(command,cwd=ROOT,text=True,capture_output=True)
        results.append(dict(command=command,returncode=run.returncode,stdout=run.stdout,stderr=run.stderr))
    hashes={path.relative_to(ROOT).as_posix():sha256(path.read_bytes()).hexdigest()
        for path in sorted((ROOT/'pipeline_v2/experiments/cm4_q312_review').rglob('*'))
        if path.is_file() and '__pycache__' not in path.parts}
    dump(destination/'TEST_RESULTS.json',dict(runs=results,code_sha256=hashes))
    assert all(r['returncode']==0 for r in results),results
    dump(destination/'INVARIANTS.json',dict(episodes=473,source_files=len(sources),
        reads_bound_to_source_grant_and_cutoff=reads_checked,features_bound_to_visible_slices=features_checked,
        no_unpermitted_text=True,no_runtime_changes=True,ADVISORY_ONLY=True,gold_features=False,labels_joined=False,
        output_sha256=sha256((args.data/'QUALITY_RESULTS.json').read_bytes()).hexdigest(),
        direct_removal_12='CLOSED',contract_60='DEFERRED',redesign_303='DEFERRED',provider_calls=0))
    print(json.dumps(dict(reads_checked=reads_checked,features_checked=features_checked,test_runs=[r['returncode'] for r in results])))


if __name__=='__main__':main()
