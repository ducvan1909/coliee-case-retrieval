"""Audit all native conclude actions within each locked pilot session boundary."""
import argparse
from collections import Counter
from hashlib import sha256
import csv
import json
from pathlib import Path
import sqlite3
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--pilot-root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    if not args.output.resolve().is_relative_to(HERE.resolve()) or args.output.exists():raise ValueError('Fresh audit output required')
    raw=subprocess.check_output(['git','show','0d1d5b4:pipeline_v2/reviews/cm4_r32b3b_pilot_evaluation_20261221/LOCKED_OUTPUTS.json'],cwd=ROOT)
    assert sha256(raw).hexdigest()=='878bc044b7eb1e62d4bad3be04308128f40ea60e6b28c53dabc1056a7f527004'
    locked=json.loads(raw);manifest_raw=(args.pilot_root/'MANIFEST.json').read_bytes()
    assert sha256(manifest_raw).hexdigest()==locked['manifest_sha256']
    manifest={s['session_id']:s for s in json.loads(manifest_raw)['sessions']}
    rows=[];sources=[]
    for session in locked['sessions']:
        path=(args.pilot_root/'sessions'/session['session_id']/'native/events.sqlite3').resolve()
        if not path.is_relative_to(args.pilot_root.resolve()) or any(path.with_name(path.name+s).exists() for s in ('-wal','-shm')):raise ValueError('Invalid or inconsistent source')
        before=sha256(path.read_bytes()).hexdigest()
        connection=sqlite3.connect(path.as_uri()+'?mode=ro',uri=True)
        try:
            admissions={}
            for seq,record in connection.execute('SELECT seq,record FROM events WHERE seq<=? ORDER BY seq',(session['final_seq'],)):
                event=json.loads(record)
                if event.get('kind')=='request_admitted':admissions[event['request_id']]=(seq,event)
                action=event.get('action') or {}
                if event.get('kind')!='action_started' or action.get('action')!='conclude_candidate':continue
                rid=event['request_id'];admission_seq,admission=admissions.get(rid,(None,{}))
                context=admission.get('cm_context') or {}
                row=dict(session_id=session['session_id'],variant=session['variant'],query_case_id=session['scope']['query_case_id'],
                    need_id=context.get('need_id'),search_query_id=admission.get('cm_search_query_id'),
                    candidate_case_id=context.get('candidate_id'),native_request_id=rid,action_id=event.get('action_id'),
                    admission_seq=admission_seq,action_seq=seq,citation_relation=action.get('args',{}).get('citation_relation'),
                    action_record_sha256=sha256(record.encode() if isinstance(record,str) else record).hexdigest(),
                    within_pilot=seq>manifest[session['session_id']]['boundary']['prefix_last_seq'],
                    scope_match=context.get('need_id')==session['scope']['need_id'] and admission.get('cm_search_query_id')==session['scope']['search_query_id'])
                rows.append(row)
        finally:connection.close()
        assert sha256(path.read_bytes()).hexdigest()==before
        sources.append(dict(path=str(path),sha256=before,unchanged=True))
    args.output.mkdir(parents=True)
    with (args.output/'DECISION_HISTORY.csv').open('w',encoding='utf-8',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    grouped={}
    for row in rows:
        key=(row['query_case_id'],row['candidate_case_id'])
        grouped.setdefault(key,[]).append(row['citation_relation'])
    summary=dict(action_rows=len(rows),pilot_actions=sum(r['within_pilot'] for r in rows),
        scopes=dict(Counter(str(r['scope_match']) for r in rows)),sources=sources,
        within_session_repeated_conclusions=sum(count-1 for count in Counter((r['session_id'],r['need_id'],r['search_query_id'],r['candidate_case_id']) for r in rows).values() if count>1),
        changed_relations_between_variants=[dict(query_case_id=q,candidate_case_id=c,relations=values) for (q,c),values in grouped.items() if len(set(values))>1],
        multi_decision_candidates=[dict(query_case_id=q,candidate_case_id=c,relations=values) for (q,c),values in grouped.items() if len(values)>1],
        source_unchanged=True,provider_calls=0)
    (args.output/'SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8');print(json.dumps({k:v for k,v in summary.items() if k!='sources'}))


if __name__=='__main__':main()
