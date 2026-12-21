"""Compare unchanged host profiles with per-decision post-fit source coverage."""
import argparse
from collections import Counter
from hashlib import sha256
import csv
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.context_manager_v2.case_identity_profile import CaseIdentityProfile,ProfileField,ProfileValue,validate_profile
from pipeline_v2.experiments.context_manager_v2.case_profile_projection import project


def remaining(target,covered):
    parts=[list(target)]
    for lo,hi in covered:
        parts=[[a,b] for x,y in parts for a,b in ((x,min(y,lo)),(max(x,hi),y)) if a<b]
    return parts


def profile_object(value):
    fields=[]
    for field in value['fields']:
        fields.append(ProfileField(**{**field,'values':tuple(ProfileValue(**{**row,'span_bytes':tuple(row['span_bytes'])}) for row in field['values'])}))
    return CaseIdentityProfile(**{**value,'fields':tuple(fields)})


def writecsv(path,rows):
    with path.open('w',encoding='utf-8',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=list(dict.fromkeys(key for row in rows for key in row)))
        writer.writeheader();writer.writerows(rows)


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--audit',type=Path,required=True)
    parser.add_argument('--profiles',type=Path,required=True)
    parser.add_argument('--pilot-root',type=Path,required=True)
    parser.add_argument('--output',type=Path,default=HERE/'local/comparison')
    args=parser.parse_args()
    if not args.output.resolve().is_relative_to(HERE.resolve()) or args.output.exists():raise ValueError('Fresh output within audit required')
    args.output.mkdir(parents=True)
    audit=json.loads(args.audit.read_bytes());profiles=json.loads(args.profiles.read_bytes())
    lookup={(r['session_id'],r['case_id'],r['role']):r['profile'] for r in profiles}
    fields=[];projections=[];source_before={};profile_status=Counter()
    for value in profiles:
        profile_status.update(f['name']+':'+f['status'] for f in value['profile']['fields'])
    for pair in audit['pair_rows']:
        profile=lookup[(pair['session_id'],pair['candidate_case_id'],'candidate case')]
        observed=[r for r in audit['evidence_rows'] if r['pair_id']==pair['pair_id'] and
            r['case_id']==profile['case_id'] and r['source_hash']==profile['source_hash'] and r['postfit']=='EXACT_WIRE_MATCH']
        spans=[r['span_bytes'] for r in observed]
        for field in profile['fields']:
            for observation in field['values'] or [None]:
                target=observation['span_bytes'] if observation else None
                unseen=remaining(target,spans) if target else []
                status='NO_DECISION_SNAPSHOT' if pair['decision']=='PENDING' else 'MISSING_PROFILE_VALUE' if not target else 'ALREADY_IN_POSTFIT' if not unseen else 'OFFLINE_ONLY_OR_PARTIAL'
                fields.append(dict(pair_id=pair['pair_id'],session_id=pair['session_id'],variant=pair['variant'],
                    query_case_id=pair['query_case_id'],need_id=pair['need_id'],search_query_id=pair['search_query_id'],
                    candidate_case_id=pair['candidate_case_id'],source_hash=profile['source_hash'],decision=pair['decision'],
                    field=field['name'],field_status=field['status'],value_status=observation['status'] if observation else 'unknown',
                    value=observation['value'] if observation else '',span_bytes=json.dumps(target) if target else '',
                    visibility=status,profile_ref=observation['ref'] if observation else '',
                    correctness='HOST_OBSERVATION_NOT_INDEPENDENT_SEMANTIC_GOLD',verdict_effect='NOT_RUN'))
        if pair['decision']=='PENDING':continue
        path=args.pilot_root/'sessions'/pair['session_id']
        source_map=json.loads((path/'sources.json').read_bytes())
        source_path=(path/'sources'/source_map[pair['candidate_case_id']]).resolve()
        if not source_path.is_relative_to((path/'sources').resolve()):raise ValueError('Foreign profile source')
        raw=source_path.read_bytes();source_before[str(source_path)]=sha256(raw).hexdigest()
        if sha256(raw).hexdigest()!=profile['source_hash']:raise ValueError('Profile/candidate source mismatch')
        obj=profile_object(profile);validate_profile(obj,raw)
        local=[]
        for attempt in audit['attempt_rows']:
            if attempt['pair_id']!=pair['pair_id']:continue
            prepared=json.loads((args.pilot_root/'attempts'/attempt['attempt_id']/'prepared.json').read_bytes())
            local.extend(row['text'] for row in prepared['payload']['excerpts'] if row['case_id']==pair['candidate_case_id'])
        visible_lines=tuple(line.strip() for text in local for line in text.splitlines())
        for mode,names in [('CORE',('neutral_citation','decision_date')),('CORE_WITH_JUDGES',('neutral_citation','decision_date','judges'))]:
            observations=project(obj,raw,fields=names,visible_lines=visible_lines)
            projections.append(dict(pair_id=pair['pair_id'],session_id=pair['session_id'],variant=pair['variant'],
                query_case_id=pair['query_case_id'],candidate_case_id=pair['candidate_case_id'],mode=mode,
                fields=json.dumps(observations),fields_count=len(observations),
                scope='POTENTIAL_UPPER_BOUND_NOT_NEED_ELIGIBILITY_OR_FINAL_FITTING',actual_injected=False,verdict_effect='NOT_RUN'))
    assert all(sha256(Path(path).read_bytes()).hexdigest()==expected for path,expected in source_before.items())
    writecsv(args.output/'PROFILE_COMPARISON.csv',fields)
    writecsv(args.output/'COMPACT_POTENTIAL.csv',projections)
    summary=dict(pair_count=len(audit['pair_rows']),decision_count=len(audit['decision_rows']),
        profile_field_instances=sum(len(r['profile']['fields']) for r in profiles),profile_status_counts=dict(profile_status),
        comparison_value_rows=len(fields),visibility_counts=dict(Counter(r['visibility'] for r in fields)),
        core_potential_nonempty=sum(r['mode']=='CORE' and r['fields_count']>0 for r in projections),
        judges_potential_nonempty=sum(r['mode']=='CORE_WITH_JUDGES' and r['fields_count']>0 for r in projections),
        actual_profile_mode='OFF',actual_injected=0,need_eligibility_and_final_fitting_not_run=True,verdict_effect='UNKNOWN')
    (args.output/'SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(summary))


if __name__=='__main__':main()
