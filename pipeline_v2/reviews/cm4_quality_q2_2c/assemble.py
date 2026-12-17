"""Assemble offline delivery tables from archived unchanged-scorer stage outputs."""
import argparse
from collections import Counter
import json
from pathlib import Path
from replay import HERE,rows,jsonl
from compare import writecsv


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--final-stage',default='finalfix')
    args=ap.parse_args()
    perf=[];coverage=[];summ=[];statuses=[];hard=[]
    for stage in ('baseline','g1fix','g2fix',args.final_stage):
        folder=HERE/'stages'/stage
        if (folder/'PERFORMANCE.csv').exists():
            perf+=rows(folder/'PERFORMANCE.csv');coverage+=rows(folder/'SOURCE_COVERAGE.csv')
        for cohort in ('old120','new120'):
            metrics=rows(folder/cohort/'FIELD_METRICS.csv')
            for r in metrics:
                if cohort=='new120' and r['version']!='Q2.2b':continue
                if r['group'] not in ('IND_REPRESENTATIVE','IND_CHALLENGE','REGRESSION_AUDIT_DEDUPED'):continue
                summ.append(dict(stage=stage,cohort=cohort,**r))
            counts=Counter((f['name'],f['status']) for p in jsonl(folder/cohort/'PREDICTIONS.jsonl') if not p['error'] for f in p['profile']['fields'])
            statuses.extend(dict(stage=stage,cohort=cohort,field=k[0],status=k[1],cases=n) for k,n in sorted(counts.items()))
            hn=rows(folder/cohort/'HARD_NEGATIVE_RESULTS.csv')
            verdict='verdict' if cohort=='old120' else 'q22b_verdict'
            counts=Counter((r['is_p0_supported'],r[verdict]) for r in hn)
            hard.extend(dict(stage=stage,cohort=cohort,p0_supported=k[0],raw_verdict=k[1],count=n) for k,n in sorted(counts.items()))
    writecsv(HERE/'PERFORMANCE.csv',perf);writecsv(HERE/'SOURCE_COVERAGE.csv',coverage)
    writecsv(HERE/'METRIC_SUMMARY.csv',summ);writecsv(HERE/'STATUS_COUNTS.csv',statuses)
    writecsv(HERE/'HARD_NEGATIVE_SUMMARY.csv',hard)
    final=[r for r in rows(HERE/'REGRESSION_24.csv') if r['stage']==args.final_stage]
    if len(final)!=24:raise ValueError('Missing per-case regression audit')
    writecsv(HERE/'REGRESSION_24_FINAL.csv',final)
    print(json.dumps(dict(final_stage=args.final_stage,regressions_24_resolved=sum(int(r['resolved_exact']) for r in final),performance_rows=len(perf),coverage_rows=len(coverage))))


if __name__=='__main__':main()
