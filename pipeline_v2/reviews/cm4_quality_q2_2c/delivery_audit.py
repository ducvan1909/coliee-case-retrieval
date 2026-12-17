"""Check final raw source binding and protected-file scope against required Q2.2c base."""
import argparse
from hashlib import sha256
import json
import re
import subprocess
from replay import HERE,ROOT,jsonl
from check_inputs import verify

BASE='e21ea8456323bd8dbe1c411333e294f16491f829'
ALLOWED={'pipeline_v2/experiments/context_manager_v2/case_identity_profile.py',
 'pipeline_v2/experiments/context_manager_v2/case_identity_rules.py',
 'pipeline_v2/experiments/context_manager_v2/tests/test_case_identity_q22c.py',
 'pipeline_v2/docs/CM4_CURRENT.md'}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--main-root',required=True,type=__import__('pathlib').Path)
    ap.add_argument('--stage',default='final2')
    args=ap.parse_args()
    bundles=verify(args.main_root)
    tracked=subprocess.check_output(['git','ls-files','-z'],cwd=ROOT).decode().split('\0')
    changed=[];unexpected=[];protected_count=0
    protected_count=sum(bool(name) and name not in ALLOWED and not name.startswith('pipeline_v2/reviews/cm4_quality_q2_2c/') for name in tracked)
    differences=subprocess.check_output(['git','diff','--name-only',BASE,'--'],cwd=ROOT).decode().splitlines()
    unexpected=[name for name in differences if name not in ALLOWED and not name.startswith('pipeline_v2/reviews/cm4_quality_q2_2c/')]
    for name in sorted(ALLOWED):
        path=ROOT/name
        if path.exists():changed.append(dict(path=name,sha256=sha256(path.read_bytes()).hexdigest()))
    for name in ('case_identity_profile.py','case_identity_rules.py'):
        if (ROOT/'pipeline_v2/experiments/context_manager_v2'/name).read_bytes()!=(HERE/'stages'/args.stage/name).read_bytes():
            raise ValueError('Final production differs from tested archived snapshot: '+name)
    cohorts=[]
    for cohort in ('old120','new120'):
        values=markers=wrong_literals=0;source_bytes=0;source_errors=parity_errors=0
        for p in jsonl(HERE/'stages'/args.stage/cohort/'PREDICTIONS.jsonl'):
            raw=(args.main_root/'data/task1_train_files_2026/cases'/p['case_id']).read_bytes()
            source_bytes+=len(raw);source_errors+=int(sha256(raw).hexdigest()!=p['source_hash'] or bool(p['error']))
            parity_errors+=int(not p['role_parity_ok'] or not p['fresh_reuse_equal'])
            for f in p['profile']['fields']:
                for v in f['values']:
                    values+=1;a,b=v['span_bytes']
                    wrong_literals+=int(raw[a:b].decode('utf-8')!=v['raw_text'])
                    markers+=int(v['status']!='suppressed' and bool(re.search(r'<[A-Z_]*SUPPRESSED>|\[[A-Z_]*SUPPRESSED\]|\b[A-Z_]+_SUPPRESSED\b',v['raw_text'])))
        cohorts.append(dict(cohort=cohort,source_bytes=source_bytes,values=values,source_errors=source_errors,
            role_fresh_reuse_errors=parity_errors,wrong_literal_or_utf8_offsets=wrong_literals,unsuppressed_marker_claims=markers))
    result=dict(base=BASE,stage=args.stage,protected_tracked_files_compared=protected_count,unexpected_changes=unexpected,
        current_scoped_hashes=changed,authorized_input_checksum_matches=sum(len(b['files']) for b in bundles),cohorts=cohorts)
    (HERE/'DELIVERY_AUDIT.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result))
    if unexpected or any(any(c[k] for k in ('source_errors','role_fresh_reuse_errors','wrong_literal_or_utf8_offsets','unsuppressed_marker_claims')) for c in cohorts):raise SystemExit(1)


if __name__=='__main__':main()
