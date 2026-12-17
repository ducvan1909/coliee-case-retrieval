"""Compare each stage with unchanged per-set scorers; preserve all regressions."""
import argparse
from collections import Counter,defaultdict
import csv
import json
from pathlib import Path
from replay import HERE,load,rows,jsonl
from check_inputs import verify

def writecsv(path,data):
    if not data:return
    with path.open('w',encoding='utf-8',newline='') as f:
        keys=list(dict.fromkeys(key for row in data for key in row))
        w=csv.DictWriter(f,fieldnames=keys,lineterminator='\n');w.writeheader();w.writerows(data)

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--main-root',type=Path,required=True)
    ap.add_argument('--stages',nargs='+',required=True)
    args=ap.parse_args();verify(args.main_root)
    main_reviews=args.main_root/'pipeline_v2/reviews'
    classifiers=load('_q22c_classifiers',main_reviews/'cm4_profile_eval_q22b_20261217/score_paired.py')
    regressions=rows(main_reviews/'cm4_profile_eval_q22b_20261217/REGRESSIONS.csv')
    if len(regressions)!=24:raise ValueError('Historical regression table changed')
    allmetrics=[];delta=[];transitions=[];gates=[];audit=[];reg24=[];hard=[]
    for cohort,refname,evalname,scorerfile in (
        ('old120','cm4_profile_reference_offline_20261216','cm4_profile_eval_f03d4a1','score_profiles.py'),
        ('new120','cm4_profile_reference_q22b_20261217','cm4_profile_eval_q22b_20261217','score_paired.py')):
        ref=main_reviews/refname;ev=main_reviews/evalname
        scorer=load('_q22c_score_'+cohort,ev/scorerfile)
        config=json.loads((ev/'eval_config.json').read_text(encoding='utf-8'))
        labels=jsonl(ref/'LABELS.jsonl');evmap=defaultdict(list);hnmap=defaultdict(list)
        for r in jsonl(ref/'EVIDENCE.jsonl'):
            if r.get('role_subject')=='this_case':evmap[r['case_id'],r['field_name']].append(r)
        for r in rows(ref/'HARD_NEGATIVES.csv'):hnmap[r['case_id'],r['field_name']].append(r)
        previous=None;baseline_scores=None
        for stage in args.stages:
            out=HERE/'stages'/stage/cohort
            preds={p['case_id']:p for p in jsonl(out/'PREDICTIONS.jsonl')}
            metrics=rows(out/'FIELD_METRICS.csv')
            if cohort=='new120':metrics=[r for r in metrics if r['version']=='Q2.2b']
            indexed={(r['group'],r['field']):r for r in metrics}
            allmetrics.extend(dict(stage=stage,cohort=cohort,**r) for r in metrics)
            hn=rows(out/'HARD_NEGATIVE_RESULTS.csv')
            for r in hn:hard.append(dict(stage=stage,cohort=cohort,**r))
            scores={}
            for label in labels:
                cid=label['case_id']
                for name in config['p0_fields']:
                    k=(cid,name)
                    scores[k]=scorer.score_case_field(cid,name,preds[cid],label['fields'][name],evmap[k],hnmap[k],config)
                    if previous:
                        before_stage,before_scores,before_metrics=previous
                        a,b=before_scores[k],scores[k]
                        transition,isreg=classifiers.classify_transition(a,b)
                        changed=any(a[key]!=b[key] for key in ('pred_status','pred_values','pred_raw_texts','full_tp','full_fp','full_fn','over_suppressed'))
                        if changed or isreg:
                            transitions.append(dict(cohort=cohort,before=before_stage,after=stage,split=label['eval_split'],
                                case_id=cid,field=name,transition=transition,is_regression=int(isreg),
                                before_tp=a['full_tp'],after_tp=b['full_tp'],before_fp=a['full_fp'],after_fp=b['full_fp'],
                                before_fn=a['full_fn'],after_fn=b['full_fn'],before_status=a['pred_status'],after_status=b['pred_status'],
                                before_over_suppressed=a['over_suppressed'],after_over_suppressed=b['over_suppressed'],
                                before_values=json.dumps(a['pred_values'],ensure_ascii=False),after_values=json.dumps(b['pred_values'],ensure_ascii=False)))
            if baseline_scores is None:baseline_scores=scores
            if previous:
                before_stage,before_scores,before_metrics=previous
                keys=sorted(scores)
                losses=[k for k in keys if scores[k]['full_tp']<before_scores[k]['full_tp']]
                fp=[k for k in keys if scores[k]['full_fp']>before_scores[k]['full_fp']]
                regress=[k for k in keys if classifiers.classify_transition(before_scores[k],scores[k])[1]]
                improved=[k for k in keys if classifiers.classify_case_field_state(scores[k]) in ('CORRECT','ABSTENTION_OK')
                          and classifiers.classify_case_field_state(before_scores[k]) not in ('CORRECT','ABSTENTION_OK')]
                gate=dict(cohort=cohort,before=before_stage,after=stage,lost_tp=losses,increased_fp=fp,regressions=regress,
                          wrong_to_correct=improved,extractor_errors=sum(bool(p['error']) for p in preds.values()))
                gates.append(gate);print(json.dumps(gate))
                for k,after in indexed.items():
                    before=before_metrics[k]
                    for metric in ('full_tp','full_fp','full_fn','full_precision','full_recall','full_f1',
                        'exact_match_on_retrievable','coverage_on_retrievable','over_suppression_count','suppression_hallucination_count'):
                        delta.append(dict(cohort=cohort,before=before_stage,after=stage,split=k[0],field=k[1],metric=metric,
                            before_value=before[metric],after_value=after[metric]))
            if cohort=='new120':
                for r in regressions:
                    k=r['case_id'],r['field_name'];a=baseline_scores[k];b=scores[k]
                    kind='SUPPRESSION_HALLUCINATION' if r['gold_status']=='suppressed' else ('OVER_SUPPRESSED' if r['q22b_over_suppressed']=='1' else 'MISSING_TO_INCORRECT')
                    fixed=(classifiers.classify_case_field_state(b)=='CORRECT') if b['is_retrievable'] else bool(b['abstention_ok'])
                    reg24.append(dict(stage=stage,case_id=k[0],split=r['eval_split'],regression_kind=kind,
                        baseline_state=classifiers.classify_case_field_state(a),current_state=classifiers.classify_case_field_state(b),
                        baseline_tp=a['full_tp'],current_tp=b['full_tp'],baseline_fp=a['full_fp'],current_fp=b['full_fp'],
                        current_fn=b['full_fn'],over_suppressed=b['over_suppressed'],suppression_hallucination=b['supp_hallucination'],
                        resolved_exact=int(fixed and not b['over_suppressed']),
                        before_values=json.dumps(a['pred_values'],ensure_ascii=False),current_values=json.dumps(b['pred_values'],ensure_ascii=False),
                        gold_values=r['gold_values']))
            if stage==args.stages[-1]:
                for p in preds.values():
                    if p['error']:continue
                    raw=(args.main_root/'data/task1_train_files_2026/cases'/p['case_id']).read_bytes()
                    for field in p['profile']['fields']:
                        for value in field['values']:
                            a,b=value['span_bytes'];literal=raw[a:b].decode('utf-8')
                            overlaps=any(scorer.spans_overlap((a,b),(r['start_byte'],r['end_byte'])) for r in evmap[p['case_id'],field['name']])
                            audit.append(dict(cohort=cohort,stage=stage,case_id=p['case_id'],field=field['name'],
                                value=value['value'],status=value['status'],method=value['method'],start_byte=a,end_byte=b,
                                literal_exact=int(literal==value['raw_text']),reference_overlap=int(overlaps),
                                subject_review='PENDING_MANUAL' if value['status']!='suppressed' and not overlaps else 'REFERENCE_OVERLAP_OR_SUPPRESSED'))
            previous=stage,scores,indexed
    writecsv(HERE/'FIELD_METRICS.csv',allmetrics)
    writecsv(HERE/'FIELD_DELTA.csv',delta)
    writecsv(HERE/'ERROR_TRANSITIONS.csv',transitions)
    writecsv(HERE/'REGRESSION_24.csv',reg24)
    writecsv(HERE/'EVIDENCE_CORRECTNESS.csv',audit)
    # Hard-negative schemas differ between the two historical protocols.
    for cohort in ('old120','new120'):
        writecsv(HERE/('HARD_NEGATIVES_'+cohort+'.csv'),[r for r in hard if r['cohort']==cohort])
    (HERE/'GATES.json').write_text(json.dumps(gates,indent=2)+'\n',encoding='utf-8')

if __name__=='__main__':main()
