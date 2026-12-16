"""Assemble small derived delivery tables; no predictor/scorer changes."""
import json
from collections import Counter
from compare import HERE, readcsv, writecsv, jsonl

STAGES = ('baseline','g1fix','g2','g3fix','g4','final')

def main():
    metrics, perf, statuses, summaries = [], [], [], []
    for stage in STAGES:
        path = HERE/'stages'/stage
        metrics.extend(dict(stage=stage, **r) for r in readcsv(path/'FIELD_METRICS.csv'))
        if (path/'PERF.csv').exists():
            for r in readcsv(path/'PERF.csv'):
                r.setdefault('peak_scope', 'ALL_120' if r['peak_python_alloc_bytes'] else 'NOT_MEASURED')
                perf.append(r)
        errors = readcsv(path/'ERRORS.csv')
        traps = readcsv(path/'HARD_NEGATIVE_RESULTS.csv')
        preds = jsonl(path/'PREDICTIONS.jsonl')
        label_split = {r['case_id']:r['eval_split'] for r in traps}
        # Primary split assignments come from scorer error rows where present;
        # use the already scored metric source inventory for complete coverage.
        inventory = readcsv(HERE/'SOURCE_COVERAGE.csv')
        label_split.update({r['case_id']:r['split'] for r in inventory})
        counter = Counter()
        for p in preds:
            if p['error']: continue
            for f in p['profile']['fields']:
                counter[label_split[p['case_id']],f['name'],f['status'],f['check_level']] += 1
        statuses.extend(dict(stage=stage, split=k[0], field=k[1], status=k[2], check_level=k[3], count=n)
                        for k,n in sorted(counter.items()))
        summaries.append(dict(stage=stage,
            errors_by_split=dict(Counter(r['eval_split'] for r in errors)),
            error_types=dict(Counter(r['error_type'] for r in errors)),
            trap_verdicts=dict(Counter(r['verdict'] for r in traps)),
            binding_errors=sum(bool(p['error']) for p in preds),
            parity_failures=sum(not p['role_parity_ok'] for p in preds),
            fresh_reuse_failures=sum(not p['fresh_reuse_equal'] for p in preds),
            unsupported_p1_all_unchecked=all(f['status']=='unknown' and f['check_level']=='unchecked' and not f['values']
                for p in preds if not p['error'] for f in p['profile']['fields'] if f['name'] in ('docket_number','parties','case_aliases','judgment_author','language','decision_type'))))
    writecsv(HERE/'FIELD_METRICS.csv', metrics)
    writecsv(HERE/'STATUS_COVERAGE.csv', statuses)
    if perf:
        # Preserve a consistent column order across baseline and later runs.
        keys = list(perf[-1])
        writecsv(HERE/'PERF.csv', [{k:r.get(k,'') for k in keys} for r in perf])
    (HERE/'QUALITY_SUMMARY.json').write_text(json.dumps(summaries, indent=2)+'\n', encoding='utf-8')
    print(json.dumps([s for s in summaries if s['stage'] in ('baseline','final')]))

if __name__ == '__main__':
    main()
