"""Project only frozen pre-decision capabilities; never infer rights from a hit."""
import argparse
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
from time import perf_counter, process_time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from pipeline_v2.reviews.cm4_quality_q3_1.historical_audit import CASES, digest, writecsv
from pipeline_v2.reviews.cm4_quality_q3_1_1.export_history import episode_from_wire
from pipeline_v2.experiments.cm4_q31_review.contracts import span


def dump(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def capabilities(episode,payload):
    tools={tool['name']:tool for tool in payload.get('available_tools',[])}
    menu=(payload.get('m6') or {}).get('reading_options') or {}
    grants,assessments=[],[]
    for role in ('query_case','candidate_case'):
        case=episode[role+'_id']
        evidence=[r for r in episode['evidence'] if r['role']==role]
        hashes={r['source_hash'] for r in evidence}
        source_hash=next(iter(hashes)) if len(hashes)==1 else None
        supported=('read_query_citation_context',) if role=='query_case' else ('read_passage_attribution','read_candidate_identity')
        verified,unexported=[],[]
        for name in supported:
            tool=tools.get(name)
            if tool is None:continue
            enum=(tool.get('parameters',{}).get('properties',{}).get('target_ref',{}).get('enum'))
            if not isinstance(enum,list):
                unexported.append(dict(tool=name,reason='TARGET_ENUM_UNEXPORTED'));continue
            for alias in enum:
                option=menu.get(alias) or {}
                if option.get('case_id')!=case or source_hash is None or not span(option.get('span_bytes')):
                    unexported.append(dict(tool=name,target_ref=alias,reason='MISSING_BOUND_SOURCE_OR_WINDOW'));continue
                bound=option['span_bytes']
                old=[g for g in episode['grants'] if g['role']==role and g['span_bytes']==bound and
                     g.get('origin_proof',{}).get('tool')==name and g['origin_proof'].get('target_ref')==alias]
                if old:
                    verified.extend(g['id'] for g in old);continue
                # Association only: requested_span may explain which visible
                # passage this offer surrounds; it NEVER enlarges the grant.
                association=option.get('requested_span')
                if not span(association):association=bound
                supporting=max(evidence,key=lambda r:max(0,min(r['span_bytes'][1],association[1])-max(r['span_bytes'][0],association[0])))
                ident='q312-offer:'+name+':'+alias
                grant=dict(id=ident,role=role,case_id=case,source_hash=source_hash,actions=['read_source'],
                    span_bytes=list(bound),episode_id=episode['episode_id'],need_id=episode['need_id'],
                    provenance='LOG_OBSERVED',valid_from_seq=episode['cutoff_seq'],valid_through_seq=episode['cutoff_seq'],
                    evidence_ref=supporting['ref'],origin_proof=dict(kind='FROZEN_TOOL_SCHEMA_ENUM',tool=name,
                    target_ref=alias,payload_sha256=episode['provenance']['payload_sha256']))
                grants.append(grant);verified.append(ident)
        base=dict(role=role,case_id=case,source_hash=source_hash or '0'*64)
        if verified:
            assessments.append(dict(**base,status='VERIFIED',grant_ids=verified,
                proof=dict(kind='FROZEN_SCHEMA_ENUM_AND_CURRENT_READING_WINDOW',payload_sha256=episode['provenance']['payload_sha256'])))
        if unexported:
            assessments.append(dict(**base,status='UNEXPORTED',proof=dict(reasons=unexported)))
        if role=='candidate_case' and 'read_case_passages' in tools:
            props=tools['read_case_passages'].get('parameters',{}).get('properties',{})
            assessments.append(dict(**base,status='OTHER_TYPE',proof=dict(tool='read_case_passages',
                paragraph_route='paragraph_number' in props,focus_route='focus' in props,
                reason='LITERAL_NAVIGATION_OR_DYNAMIC_FOCUS_IS_NOT_A_BYTE_WINDOW_GRANT',
                payload_sha256=episode['provenance']['payload_sha256'])))
        if not verified and not unexported and not (role=='candidate_case' and 'read_case_passages' in tools):
            assessments.append(dict(**base,status='NO_PERMISSION',proof=dict(
                scope='EXPORTED_CAPABILITIES_ONLY',reason='NO_SUPPORTED_OFFER_IN_FROZEN_SCHEMA',
                payload_sha256=episode['provenance']['payload_sha256'])))
    return grants,assessments


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--main-root',type=Path,required=True)
    parser.add_argument('--baseline',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--report-dir',type=Path,default=HERE)
    args=parser.parse_args()
    cpu,wall=process_time(),perf_counter()
    baseline=json.loads(args.baseline.read_bytes())
    byrequest={r['request_id']:r for r in baseline['episodes']}
    if len(byrequest)!=473:raise ValueError('Expected locked 473-episode baseline')
    selected,ledgers,coverage=[],[],[]
    for run,query_case,relative in CASES:
        directory=args.main_root/'cache/cm4-runs'/relative/'work/native/session'
        path=directory/'events.sqlite3'
        if any(path.with_name(path.name+suffix).exists() for suffix in ('-wal','-shm')):raise ValueError('Consistent snapshot required')
        before=digest(path)
        db=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
        try:
            for seq,record in db.execute("SELECT seq,record FROM events WHERE json_extract(record,'$.kind')='request_admitted' ORDER BY seq"):
                request=json.loads(record);rid=request['request_id']
                if rid not in byrequest:continue
                expected=byrequest[rid]
                # Reverify frozen wire/manifest, not the verdict or historical continuation.
                episode,_=episode_from_wire(run,query_case,seq,request,directory,before)
                if episode!=expected:raise ValueError('Q311 baseline/native admission drift')
                extra,assessments=capabilities(episode,json.loads(request['payload']))
                projected=deepcopy(episode)
                projected.update(extra_grants=extra,grant_assessments=assessments)
                selected.append(projected)
                coverage.append(dict(episode_id=episode['episode_id'],request_id=rid,query_case_id=query_case,
                    candidate_case_id=episode['candidate_case_id'],baseline_query_grants=len(episode['grants']),
                    new_query_grants=sum(g['role']=='query_case' for g in extra),
                    new_candidate_grants=sum(g['role']=='candidate_case' for g in extra),
                    candidate_byte_permission='VERIFIED' if any(g['role']=='candidate_case' for g in extra) else 'UNKNOWN',
                    future_features=False))
        finally:db.close()
        after=digest(path)
        if before!=after:raise ValueError('Historical ledger changed')
        ledgers.append(dict(path=str(path),sha256=before,unchanged=True))
        print(json.dumps(dict(query_case=query_case,episodes=sum(r['query_case_id']==query_case for r in selected))),flush=True)
    if len(selected)!=473 or {r['request_id'] for r in selected}!=set(byrequest):raise ValueError('Incomplete cohort')
    # All source reads are host structure access, not evidence delivery. No source text is exported here.
    source_root=args.main_root/'data/task1_train_files_2026/cases'
    hashes={}
    for episode in selected:
        for row in episode['evidence']:
            if row['case_id'] in hashes and hashes[row['case_id']]!=row['source_hash']:raise ValueError('Conflicting source versions')
            hashes[row['case_id']]=row['source_hash']
    files=[]
    for case,expected in sorted(hashes.items()):
        path=source_root/case
        if digest(path)!=expected:raise ValueError('Full source hash differs from frozen evidence')
        files.append(dict(case_id=case,path=case,sha256=expected))
    args.report_dir.mkdir(parents=True,exist_ok=True)
    dump(args.output/'EPISODES.json',dict(version='cm4-q312-review-v1',episodes=selected))
    dump(args.output/'SOURCES.json',dict(root=str(source_root.resolve()),files=files))
    writecsv(args.report_dir/'GRANT_COVERAGE.csv',coverage)
    writecsv(args.report_dir/'SOURCE_INVENTORY.csv',files)
    summary=dict(episodes=473,sources=len(files),source_bytes=sum((source_root/r['case_id']).stat().st_size for r in files),
        baseline_sha256=digest(args.baseline),export_sha256=digest(args.output/'EPISODES.json'),
        sources_inventory_sha256=digest(args.output/'SOURCES.json'),ledgers=ledgers,
        baseline_query_grants=sum(r['baseline_query_grants'] for r in coverage),
        new_query_grants=sum(r['new_query_grants'] for r in coverage),new_candidate_grants=sum(r['new_candidate_grants'] for r in coverage),
        episodes_with_candidate_grants=sum(r['new_candidate_grants']>0 for r in coverage),
        candidate_cases_with_grants=len({r['candidate_case_id'] for r in coverage if r['new_candidate_grants']}),
        assessments=dict(Counter((a['role']+':'+a['status']) for e in selected for a in e['grant_assessments'])),
        wall_seconds=perf_counter()-wall,cpu_seconds=process_time()-cpu,provider_calls=0,gold_features=False,
        historical_baseline='Q311_FROZEN_WIRE_IDENTICAL',direct_removal_12='CLOSED',contract_60='DEFERRED',redesign_303='DEFERRED')
    dump(args.report_dir/'EXPORT_SUMMARY.json',summary)
    print(json.dumps({k:v for k,v in summary.items() if k!='ledgers'}))


if __name__=='__main__':main()
