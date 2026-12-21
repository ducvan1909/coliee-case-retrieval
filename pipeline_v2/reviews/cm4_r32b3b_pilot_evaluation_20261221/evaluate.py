"""Read-only pilot extraction; commit output hash before opening gold labels."""
import argparse
import hashlib
import json
import sqlite3
from datetime import datetime, timezone
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def metrics(pred, gold):
    tp, fp, fn = pred & gold, pred - gold, gold - pred
    return dict(tp=sorted(tp), fp=sorted(fp), fn=sorted(fn),
                precision=len(tp)/len(pred) if pred else None,
                recall=len(tp)/len(gold) if gold else None,
                f1=2*len(tp)/(len(pred)+len(gold)) if pred or gold else None)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--pilot', type=Path, required=True)
    ap.add_argument('--labels', type=Path, required=True)
    ap.add_argument('--output', type=Path, required=True)
    args = ap.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    root = args.pilot.resolve()
    manifest = read(root/'MANIFEST.json')
    sessions, inputs = [], {str(root/name): digest(root/name) for name in ('MANIFEST.json','SEALED.json','PREFLIGHT.json')}
    for spec in manifest['sessions']:
        sid = spec['session_id']
        base = root/'sessions'/sid
        for name in ('observation.json', 'PLAN.json', 'prefix.jsonl'):
            inputs[str(base/name)] = digest(base/name)
        obs = read(base/'observation.json')
        source_paths = read(base/'sources.json')
        inputs[str(base/'sources.json')] = digest(base/'sources.json')
        shortlist = list(dict.fromkeys(h['case_id'] for h in obs['hits']))
        dbpath = base/'native/events.sqlite3'
        inputs[str(dbpath)] = digest(dbpath)
        db = sqlite3.connect(dbpath.as_uri()+'?mode=ro', uri=True)
        try:
            events = [(seq, json.loads(rec)) for seq, rec in db.execute('SELECT seq,record FROM events ORDER BY seq')]
        finally:
            db.close()
        seq, final = next((seq, e) for seq,e in reversed(events) if 'cm_context' in e)
        qid = spec['scope']['search_query_id']
        conclusions = final['cm_context'].get('candidate_conclusions', {}).get(qid, {})
        for candidate, verdict in conclusions.items():
            assert candidate == verdict['candidate_id'] == verdict['source_binding']['candidate_id']
            assert candidate in shortlist
            assert verdict['source_binding']['query_case_id'] == spec['scope']['query_case_id']
            assert verdict['source_binding']['query_id'] == qid
            for field, case_id in [('candidate_source_hash', candidate), ('query_source_hash', spec['scope']['query_case_id'])]:
                source_path = base/'sources'/source_paths[case_id]
                source_hash = digest(source_path)
                assert source_hash == verdict['source_binding'][field]
                inputs[str(source_path)] = source_hash
        query_conclusion = final['cm_context'].get('query_conclusions', {}).get(qid)
        complete = any(e.get('kind') == 'action_started' and e.get('action', {}).get('action') == 'conclude_search_query' for _,e in events[spec['prefix_event_count']:]) and bool(query_conclusion)
        assert not complete or set(shortlist) == set(conclusions), 'Complete session has unreviewed candidate case'
        sessions.append(dict(session_id=sid, scope=spec['scope'], variant=spec['variant'],
                             runtime=spec['runtime'], prefix_id=spec['prefix_id'], final_seq=seq,
                             final_event_sha256=hashlib.sha256(json.dumps(final, sort_keys=True).encode()).hexdigest(),
                             complete=complete, query_conclusion=query_conclusion,
                             shortlist=shortlist, conclusions=conclusions,
                             predictions=sorted(k for k,v in conclusions.items() if v['decision']=='select')))
    assert len(sessions)==10
    counts={v:sum(len(s['shortlist']) for s in sessions if s['variant']==v) for v in ('BASELINE','CONTEXT')}
    assert counts == {'BASELINE':49,'CONTEXT':45}, counts
    for case in {s['scope']['query_case_id'] for s in sessions}:
        pair=[s for s in sessions if s['scope']['query_case_id']==case]
        assert len(pair)==2 and pair[0]['runtime']==pair[1]['runtime'] and pair[0]['prefix_id']==pair[1]['prefix_id']
    locked=dict(schema='cm4-pilot-corrected-output-v1', locked_at_utc=datetime.now(timezone.utc).isoformat(),
                manifest_sha256=digest(root/'MANIFEST.json'), input_hashes=inputs,
                shortlist_counts=counts, prefix_accounting=manifest['prefix_accounting'], sessions=sessions)
    locked_path=args.output/'LOCKED_OUTPUTS.json'
    if locked_path.exists():
        old=read(locked_path)
        assert all(inputs[k]==v for k,v in old['input_hashes'].items()) and old['sessions']==sessions, 'Previously locked outputs differ'
    else:
        write(locked_path,locked)
    lock_hash=digest(locked_path)
    (args.output/'LOCKED_OUTPUTS.sha256').write_text(lock_hash+'  LOCKED_OUTPUTS.json\n',encoding='ascii')
    # Labels first opened only after the corrected output and its digest exist.
    labels=read(args.labels)
    results=[]
    for s in sessions:
        gold=set(labels[s['scope']['query_case_id']]); pred=set(s['predictions']); short=set(s['shortlist'])
        results.append(dict(query_case_id=s['scope']['query_case_id'],variant=s['variant'],session_id=s['session_id'],
                            complete=s['complete'],gold=sorted(gold),**metrics(pred,gold),
                            shortlist_gold=sorted(gold&short),shortlist_misses=sorted(gold-short),
                            shortlist_fn=sorted((gold&short)-pred),
                            concluded_review_misses=sorted((gold&short&set(s['conclusions']))-pred),
                            unreviewed_gold=sorted((gold&short)-set(s['conclusions'])),
                            unfinished_candidates=sorted(short-set(s['conclusions'])),predictions=sorted(pred)))
    aggregates={}
    for variant in ('BASELINE','CONTEXT'):
        rows=[r for r in results if r['variant']==variant]
        tp=sum(len(r['tp']) for r in rows); fp=sum(len(r['fp']) for r in rows); fn=sum(len(r['fn']) for r in rows)
        aggregates[variant]=dict(tp=tp,fp=fp,fn=fn,completed=sum(r['complete'] for r in rows),
                                 precision=tp/(tp+fp) if tp+fp else None,recall=tp/(tp+fn) if tp+fn else None,
                                 f1=2*tp/(2*tp+fp+fn) if 2*tp+fp+fn else None)
    pairs=[]
    for case in sorted({r['query_case_id'] for r in results}):
        b=next(r for r in results if r['query_case_id']==case and r['variant']=='BASELINE')
        c=next(r for r in results if r['query_case_id']==case and r['variant']=='CONTEXT')
        pairs.append(dict(query_case_id=case,both_complete=b['complete'] and c['complete'],
                          added_predictions=sorted(set(c['predictions'])-set(b['predictions'])),
                          lost_predictions=sorted(set(b['predictions'])-set(c['predictions'])),
                          tp_retained=sorted(set(b['tp'])&set(c['tp'])),tp_lost=sorted(set(b['tp'])-set(c['tp'])),
                          fn_recovered=sorted(set(b['fn'])&set(c['tp'])),
                          shortlist_added=sorted(set(next(s['shortlist'] for s in sessions if s['session_id']==c['session_id']))-set(next(s['shortlist'] for s in sessions if s['session_id']==b['session_id']))),
                          shortlist_lost=sorted(set(next(s['shortlist'] for s in sessions if s['session_id']==b['session_id']))-set(next(s['shortlist'] for s in sessions if s['session_id']==c['session_id']))),
                          verdict_changes=[dict(candidate_case_id=k, baseline=bv.get(k),context=cv.get(k))
                              for bv,cv in [(next(s['conclusions'] for s in sessions if s['session_id']==b['session_id']),next(s['conclusions'] for s in sessions if s['session_id']==c['session_id']))]
                              for k in sorted(set(bv)&set(cv)) if bv[k].get('citation_relation')!=cv[k].get('citation_relation')]))
    assert all(digest(Path(p))==h for p,h in inputs.items()), 'Source changed during evaluation'
    write(args.output/'SOURCE_VALIDATION.json',dict(input_hashes=inputs,unchanged_after_scoring=True,
          canonical_source_bytes_match=True,locked_outputs_sha256=lock_hash))
    write(args.output/'EVALUATION.json',dict(locked_outputs_sha256=lock_hash,labels_sha256=digest(args.labels),
          labels_path=str(args.labels.resolve()),sessions=results,aggregates=aggregates,paired=pairs,
          limitations=['Gold scoring uses official IDs only; no duplicate-ID normalization.',
                       'Scores are observed partial pilot outputs, not full-dataset F1.',
                       'Shortlist miss includes retrieval/rerank/selection; does not isolate those stages.',
                       'Read/evidence semantic quality is not established by protocol success.',
                       'Original p4_locked_final.json alias mapping is invalid and was not scored.']))
    print(json.dumps(dict(shortlist_counts=counts,aggregates=aggregates,output=str(args.output)),indent=2))


if __name__=='__main__':
    main()
