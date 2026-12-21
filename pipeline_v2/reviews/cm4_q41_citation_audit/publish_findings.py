"""Publish metadata and lock independent findings before reading EVALUATION.json."""
import argparse
from collections import Counter
from datetime import datetime,timezone
from hashlib import sha256
import csv
import json
from pathlib import Path
import shutil

HERE=Path(__file__).resolve().parent


def dump(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def csvwrite(path,rows):
    with path.open('w',encoding='utf-8',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=list(dict.fromkeys(k for r in rows for k in r)));writer.writeheader();writer.writerows(rows)


def main():
    p=argparse.ArgumentParser(description=__doc__)
    for name in ('audit','profile','comparison','authority','history'):p.add_argument('--'+name,type=Path,required=True)
    args=p.parse_args()
    if (HERE/'INDEPENDENT_LOCK.json').exists():raise ValueError('Preserve existing independent lock')
    audit=json.loads((args.audit/'AUDIT.json').read_bytes())
    # Copy compact metadata only. Frozen raw contexts/corpus remain ignored local.
    for name in ('PAIR_ROWS.csv','DECISION_ROWS.csv','ATTEMPT_ROWS.csv','EVIDENCE_ROWS.csv'):
        shutil.copyfile(args.audit/name,HERE/name)
    for root,name,target in [(args.profile,'PROFILE_FIELDS.csv','PROFILE_FIELDS.csv'),
        (args.comparison,'PROFILE_COMPARISON.csv','PROFILE_COMPARISON.csv'),
        (args.comparison,'COMPACT_POTENTIAL.csv','COMPACT_POTENTIAL.csv'),
        (args.authority,'RESPONSE_SCHEMA_AUTHORITY.csv','RESPONSE_SCHEMA_AUTHORITY.csv'),
        (args.history,'DECISION_HISTORY.csv','DECISION_HISTORY.csv')]:shutil.copyfile(root/name,HERE/target)
    dump(HERE/'SOURCE_INVENTORY.json',audit['input_inventory'])
    for root,target in [(args.profile,'PROFILE_SUMMARY.json'),(args.comparison,'PROFILE_COMPARISON_SUMMARY.json'),
                        (args.authority,'AUTHORITY_SUMMARY.json'),(args.history,'HISTORY_SUMMARY.json')]:
        shutil.copyfile(root/'SUMMARY.json',HERE/target)
    deep={('028250.txt','003821.txt'):'PLAUSIBLE_ORIGINAL_QUOTED_AUTHORITY_FORMAL_CITATION_ID_UNKNOWN',
        ('028250.txt','004608.txt'):'PLAUSIBLE_ORIGINAL_QUOTED_AUTHORITY_FORMAL_CITATION_ID_UNKNOWN',
        ('028250.txt','063754.txt'):'CONTAINING_CASE_AND_QUOTED_AUTHORITY_DISTINGUISHED_TARGET_SCOPE_LIMITED',
        ('024310.txt','064454.txt'):'RULE_SEEN_NEGATIVE_IDENTITY_BRIDGE_NOT_ESTABLISHED_FROM_FOOTNOTE_POINTER',
        ('024310.txt','092108.txt'):'RULE_SEEN_P4_TEITELBAUM_NOT_VISIBLE_AT_THIS_DECISION_TARGET_SCOPE_UNRESOLVED'}
    decisions={r['pair_id']:r for r in audit['decision_rows']}
    findings=[];focus=[]
    for pair in audit['pair_rows']:
        row=dict(pair)
        decision=decisions.get(pair['pair_id'])
        relation=None
        if decision:
            local=json.loads((args.audit/'LOCAL_EVIDENCE.json').read_bytes()) if not hasattr(main,'_local') else main._local
            main._local=local
            relation=local[pair['pair_id']]['canonical_conclusion']['citation_relation']
        row.update(model_citation_relation=relation or 'PENDING',
            model_reason=decision['reason'] if decision else '',
            independent_finding='NO_CONCLUSION_NOT_NEGATIVE' if not decision else deep.get((pair['query_case_id'],pair['candidate_case_id']),'MODEL_CLAIM_INVENTORIED_NOT_MANUALLY_ADJUDICATED'),
            formal_citation_identity='UNKNOWN_UNLESS_INDEPENDENTLY_BOUND',
            scope='CURRENT_NEED_AND_SEARCH_QUERY_NOT_WHOLE_QUERY_CASE',
            runtime_verdict_changed=False)
        findings.append(row)
    for (query,candidate),assessment in deep.items():
        for variant in ('BASELINE','CONTEXT'):
            match=[r for r in findings if r['query_case_id']==query and r['candidate_case_id']==candidate and r['variant']==variant]
            focus.append(dict(query_case_id=query,candidate_case_id=candidate,variant=variant,
                pair_id=match[0]['pair_id'] if match else '',
                state=match[0]['decision'] if match else 'OUTSIDE_SHORTLIST',
                need_id=match[0]['need_id'] if match else '',search_query_id=match[0]['search_query_id'] if match else '',
                session_id=match[0]['session_id'] if match else '',
                independent_finding=match[0]['independent_finding'] if match else 'NO_MATCHED_ARM_CANDIDATE_COMPARISON',
                formal_identity='UNKNOWN',gold_joined=False))
    csvwrite(HERE/'ASSESSMENTS.csv',findings);csvwrite(HERE/'FOCUS_MATRIX.csv',focus)
    summary=dict(pairs=len(findings),concluded=len(decisions),pending=sum(r['decision']=='PENDING' for r in findings),
        by_variant={variant:dict(Counter(r['decision'] for r in findings if r['variant']==variant)) for variant in ('BASELINE','CONTEXT')},
        model_relations=dict(Counter(r['model_citation_relation'] for r in findings)),source_unchanged=audit['source_unchanged'],
        model_evidence_proof='HOST_PREPARED_ADMITTED_RECEIPT_BOUND_NOT_NETWORK_CAPTURE',
        semantic_citation_accuracy='NOT_ESTABLISHED_BY_PROTOCOL_CHECKS',evaluation_json_read=False,
        Q42_R33_results_read=False,runtime_changes=False,provider_calls=0)
    dump(HERE/'INDEPENDENT_SUMMARY.json',summary)
    names=('ASSESSMENTS.csv','FOCUS_MATRIX.csv','INDEPENDENT_SUMMARY.json','PROFILE_COMPARISON.csv',
        'PROFILE_COMPARISON_SUMMARY.json','MODEL_ASSESSMENT.md')
    hashes={name:sha256((HERE/name).read_bytes()).hexdigest() for name in names}
    dump(HERE/'INDEPENDENT_LOCK.json',dict(locked_at_utc=datetime.now(timezone.utc).isoformat(),
        input_locked_outputs_sha256=audit['locked_sha256'],findings_sha256=hashes,
        EVALUATION_read_before_lock=False,Q42_R33_read_before_lock=False,
        prior_knowledge='Historical Q3.1 audits and their labels, approved pilot aggregate counts and requested focus cases were known. This is not a blind evaluation.'))
    print(json.dumps(summary))


if __name__=='__main__':main()
