"""Compare unchanged old scorer results and report per-field transitions."""
import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from replay import HERE, load

def readcsv(p):
    with p.open(encoding='utf-8', newline='') as f:
        return list(csv.DictReader(f))

def writecsv(p, rows):
    with p.open('w', encoding='utf-8', newline='') as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)

def jsonl(p):
    return [json.loads(s) for s in p.read_text(encoding='utf-8').splitlines() if s.strip()]

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--old-root', required=True, type=Path)
    ap.add_argument('--stages', nargs='+', required=True)
    args = ap.parse_args()
    old = args.old_root/'pipeline_v2/reviews'
    ref = old/'cm4_profile_reference_offline_20261216'
    ev = old/'cm4_profile_eval_f03d4a1'
    sc = load('_old_score_compare', ev/'score_profiles.py')
    config = json.loads((ev/'eval_config.json').read_text(encoding='utf-8'))
    labels = jsonl(ref/'LABELS.jsonl')
    evidences = defaultdict(list)
    traps = defaultdict(list)
    for r in jsonl(ref/'EVIDENCE.jsonl'):
        if r['role_subject'] == 'this_case':
            evidences[r['case_id'], r['field_name']].append(r)
    for r in readcsv(ref/'HARD_NEGATIVES.csv'):
        traps[r['case_id'], r['field_name']].append(r)
    prev = None
    delta, transitions, gates, span_reviews = [], [], [], []
    for stage in args.stages:
        path = HERE/'stages'/stage
        preds = {r['case_id']: r for r in jsonl(path/'PREDICTIONS.jsonl')}
        metrics = {(r['group'], r['field']): r for r in readcsv(path/'FIELD_METRICS.csv')}
        scores = {}
        for l in labels:
            for f in config['p0_fields']:
                k = l['case_id'], f
                scores[k] = sc.score_case_field(*k, preds[k[0]], l['fields'][f], evidences[k], traps[k], config)
        if stage == args.stages[-1]:
            for cid, pred in preds.items():
                if pred.get('error'): continue
                raw = (args.old_root/'data/task1_train_files_2026/cases'/cid).read_bytes()
                for field in pred['profile']['fields']:
                    if field['name'] not in config['p0_fields']: continue
                    evs = evidences[cid, field['name']]
                    for value in field['values']:
                        a, b = value['span_bytes']
                        if value['status'] == 'suppressed': continue
                        if not any(sc.spans_overlap((a,b), (ev['start_byte'],ev['end_byte'])) for ev in evs):
                            span_reviews.append(dict(stage=stage, case_id=cid, field=field['name'], start_byte=a,end_byte=b,
                                value=value['value'],raw_text=value['raw_text'],method=value['method'],
                                literal_exact=raw[a:b].decode('utf-8') == value['raw_text'],
                                context=raw[max(0,a-150):min(len(raw),b+150)].decode('utf-8',errors='replace'),
                                subject_review='PENDING_MANUAL'))
        if prev:
            pstage, pscores, pmetrics = prev
            losses, gains, fpup, tploss = [], [], [], []
            for l in labels:
                for f in config['p0_fields']:
                    k = l['case_id'], f
                    a, b = pscores[k], scores[k]
                    correct = lambda s: bool(not s['is_error'] and (s['exact_match'] if s['is_retrievable'] else s['abstention_ok']))
                    if correct(a) and not correct(b): losses.append(k)
                    if not correct(a) and correct(b): gains.append(k)
                    if b['full_fp'] > a['full_fp']: fpup.append(k)
                    if b['full_tp'] < a['full_tp']: tploss.append(k)
                    if any(a[x] != b[x] for x in ('pred_status','pred_values','pred_raw_texts')):
                        transitions.append(dict(before=pstage, after=stage, case_id=k[0], field=f,
                            split=l['eval_split'], before_correct=int(correct(a)), after_correct=int(correct(b)),
                            before_tp=a['full_tp'], after_tp=b['full_tp'], before_fp=a['full_fp'], after_fp=b['full_fp'],
                            before_fn=a['full_fn'], after_fn=b['full_fn'],
                            before_values=json.dumps(a['pred_values'], ensure_ascii=False), after_values=json.dumps(b['pred_values'], ensure_ascii=False),
                            before_status=a['pred_status'], after_status=b['pred_status']))
            for k, b in metrics.items():
                a = pmetrics[k]
                for metric in ('full_tp','full_fp','full_fn','full_precision','full_recall','full_f1',
                    'exact_match_on_retrievable','coverage_on_retrievable','over_suppression_count',
                    'suppression_hallucination_count','trap_span_overlap_values'):
                    delta.append(dict(before=pstage, after=stage, split=k[0], field=k[1], metric=metric,
                        before_value=a[metric], after_value=b[metric]))
            gate = dict(before=pstage, after=stage, wrong_to_correct=gains, correct_to_wrong=losses,
                        increased_fp=fpup, lost_tp=tploss)
            gates.append(gate)
            print(json.dumps(gate))
        prev = stage, scores, metrics
    if delta: writecsv(HERE/'FIELD_DELTA.csv', delta)
    if transitions: writecsv(HERE/'ERROR_TRANSITIONS.csv', transitions)
    if span_reviews: writecsv(HERE/'EVIDENCE_REVIEW.csv', span_reviews)
    (HERE/'GATES.json').write_text(json.dumps(gates, indent=2)+'\n', encoding='utf-8')

if __name__ == '__main__':
    main()
