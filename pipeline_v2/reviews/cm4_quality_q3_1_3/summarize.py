"""Write label-free lineage tables from an already locked offline analysis."""
import argparse
from collections import Counter
from datetime import datetime,timezone
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_q313_review.adapter import digest
from pipeline_v2.reviews.cm4_quality_q3_1.historical_audit import writecsv


def dump(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--locked',type=Path,required=True)
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--report-dir',type=Path,default=HERE)
    args=parser.parse_args()
    locked=json.loads(args.locked.read_bytes());analysis=locked['analysis']
    assert digest(analysis)==locked['analysis_sha256']
    source=json.loads(args.input.read_bytes())
    episodes={r['episode_id']:r for r in source['episodes']}
    assert analysis['bindings']['input_sha256']==digest(source)
    destination=args.report_dir;destination.mkdir(parents=True,exist_ok=True)
    cue_rows=[]
    for row in analysis['cue_rows']:
        episode=episodes[row['episode_id']]
        cue_rows.append(dict(cue_id=row['cue_id'],episode_id=row['episode_id'],request_id=episode['request_id'],
            query_case_id=episode['query_case_id'],candidate_case_id=episode['candidate_case_id'],
            role=row.get('role','NONE'),case_id=row.get('case_id','NONE'),source_hash=row.get('source_hash','NONE'),
            cue_ref=row.get('cue_ref','NONE'),signal=row.get('signal','NONE'),origin=row.get('origin','NONE'),
            first_stop=row['first_stop'],**{key:json.dumps(value) if isinstance(value,list) else value for key,value in row['layers'].items()},
            target_spans=json.dumps(row.get('target_spans',[])),new_to_current_payload_spans=json.dumps(row.get('new_spans',[])),
            semantic_usefulness='UNKNOWN',runtime_authority=False))
    writecsv(destination/'CUE_FIRST_STOP.csv',cue_rows)
    episode_rows=[]
    for row in analysis['episodes']:
        episode=episodes[row['episode_id']]
        suggestions=[r for r in analysis['suggestion_rows'] if r['episode_id']==row['episode_id']]
        episode_rows.append(dict(episode_id=row['episode_id'],request_id=episode['request_id'],
            query_case_id=episode['query_case_id'],candidate_case_id=episode['candidate_case_id'],need_id=episode['need_id'],
            visible_evidence_rows=len(episode['evidence']),cue_rows=row['cue_rows'],first_stops=json.dumps(row['first_stops'],sort_keys=True),
            query_suggestions=sum(r['role']=='query_case' for r in suggestions),candidate_suggestions=sum(r['role']=='candidate_case' for r in suggestions),
            known_revisit=sum(r['prior_delivery']=='KNOWN_REVISIT' for r in suggestions),semantic_usefulness='UNKNOWN'))
    writecsv(destination/'EPISODE_FIRST_STOP.csv',episode_rows)
    writecsv(destination/'SUGGESTIONS.csv',[{**row,'span_bytes':json.dumps(row['span_bytes'])} for row in analysis['suggestion_rows']])
    roles={}
    for role in ('query_case','candidate_case'):
        rows=[r for r in analysis['suggestion_rows'] if r['role']==role]
        roles[role]=dict(suggestions=len(rows),prior_delivery=dict(Counter(r['prior_delivery'] for r in rows)),
            not_currently_visible_bytes=sum(r['span_bytes'][1]-r['span_bytes'][0] for r in rows),
            known_revisit_bytes=sum(r['span_bytes'][1]-r['span_bytes'][0] for r in rows if r['prior_delivery']=='KNOWN_REVISIT'),
            usefulness=dict(USEFUL=0,EXCESS=0,UNKNOWN=len(rows)))
    dump(destination/'ANALYSIS_SUMMARY.json',dict(**analysis['summary'],role_metrics=roles,
        first_stop_semantics='FIRST_UNPROVED_LINK_FOR_SEMANTIC_TARGET;CONTEXT_OFFERS_ARE_SEPARATE',
        known_revisit_semantics='FROZEN_HOST_FLAG_NOT_INDEPENDENT_RECEIPT_REPLAY',
        remaining_new_bytes='UNKNOWN_FALSE_FLAG_MAY_BE_PARTIAL',labels_joined=False,
        direct_removal_12='CLOSED',contract_60='DEFERRED',redesign_303='DEFERRED',provider_calls=0))
    module=ROOT/'pipeline_v2/experiments/cm4_q313_review'
    dump(destination/'OUTPUT_LOCK.json',dict(locked_at_utc=datetime.now(timezone.utc).isoformat(),
        analysis_sha256=locked['analysis_sha256'],locked_file_sha256=sha256(args.locked.read_bytes()).hexdigest(),
        bindings=analysis['bindings'],file_bindings=analysis.get('file_bindings',{}),labels_read_before_lock=False,
        code_sha256={p.relative_to(ROOT).as_posix():sha256(p.read_bytes()).hexdigest() for p in sorted(module.glob('*.py'))}))
    print(json.dumps(dict(summary=analysis['summary'],analysis_sha256=locked['analysis_sha256'],role_metrics=roles)))


if __name__=='__main__':main()
