"""Post-label profile utility diagnostic from historical local source only.

Visible identity cues are agent-assessed hypotheses, not an identity matcher,
gold adjudication, recovered masked text, or a new retrieval/ranking policy.
"""
import argparse
from collections import defaultdict
from hashlib import sha256
import json
from pathlib import Path
import re

HERE=Path(__file__).parent
FIELDS=('case_name','neutral_citation','reporter_citations','court','decision_date','judges','parties','docket')
MONTHS='January|February|March|April|May|June|July|August|September|October|November|December'
# Manually checked applicant/party names in the provided sources. These are
# diagnostic observations; no name is inferred from suppressed title fragments.
VISIBLE_PARTIES={'009880.txt':'Pinter family','014217.txt':'Erwin Carlos Ortiz Osterroth',
    '017299.txt':'R.D. McIlroy','021974.txt':'Mihai Alexandru Codrin','026334.txt':'Suleiman',
    '034516.txt':'Martin Lampron','036378.txt':'Ms. Pacia','064454.txt':'Philips Electronics N.V.',
    '073772.txt':'Mr. Kudar'}


def _span(text,start,end):
    return [len(text[:start].encode('utf-8')),len(text[:end].encode('utf-8'))]


def _entry(text,match,value=None,classification='MEASURED_VISIBLE'):
    return {'value':value or match.group().strip(),'span_bytes':_span(text,match.start(),match.end()),
            'excerpt':match.group(),'classification':classification}


def fields(text,case):
    first=re.search(r'(?m)^\s*\[1\]',text)
    boundary=first.start() if first else min(1800,len(text))
    header=text[:boundary]
    result={field:None for field in FIELDS}
    judge=re.search(r'(?m)^\s*([^\n]{1,45},\s*(?:D\.J\.|C\.J\.|J\.|JJ\.))\s*$',text[:boundary+160])
    if judge:result['judges']=_entry(text,judge,judge.group(1).strip())
    court=re.search(r'(?mi)^\s*(Federal Court(?: of Appeal)?|Supreme Court of Canada|Cour fédérale|Cour d.appel fédérale)\s*$',header)
    if court:result['court']=_entry(text,court,court.group(1))
    date=re.search(r'\b(?:'+MONTHS+r')\s+\d{1,2},\s+\d{4}\b',header)
    if date:result['decision_date']=_entry(text,date)
    neutral=re.search(r'\b\d{4}\s+(?:FC|FCA|SCC|CF|CAF)\s+\d+\b',header)
    if neutral:result['neutral_citation']=_entry(text,neutral)
    else:
        partial=re.search(r'\b(?:FC|FCA|CF|CAF)\s+\d+\b',header[:650])
        if partial:result['neutral_citation']=_entry(text,partial,classification='MEASURED_PARTIAL_YEAR_MASKED')
    reporter=re.search(r'\[\d{4}\]\s*(?:F\.?\s*T\.?\s*R\.?|F\.?\s*C\.?\s*J\.?)[^\n]{0,70}',header)
    if reporter:result['reporter_citations']=_entry(text,reporter)
    title=re.search(r'(?m)^[^\n<>]{2,80}\s+v\.\s+[^\n<>]{2,80}$',header[:450])
    if title:result['case_name']=_entry(text,title)
    docket=re.search(r'(?mi)^(?:Court File|Docket|No\. du dossier|Dossier)\s*(?:No\.?|number)?\s*[:#]?\s*([A-Z]{1,3}-\d+-\d+)\s*$',header)
    if docket:result['docket']=_entry(text,docket,docket.group(1))
    party=VISIBLE_PARTIES.get(case)
    if party:
        match=re.search(re.escape(party),text)
        if match:result['parties']=_entry(text,match,classification='AGENT_ASSESSED_PARTY_ROLE')
    return result,boundary


def _cue(text,body_start,field,value):
    if not value:return None
    value=value['value'];specificity='EXACT_VISIBLE_VALUE'
    if field=='judges':value=value.split(',')[0].strip();specificity='SURNAME_NONUNIQUE'
    if field=='decision_date':
        value=re.search(r'\d{4}',value).group();specificity='YEAR_ONLY_NONUNIQUE'
    # Preserve original bytes; a replacement character in one source is not
    # silently repaired to an accent or a guessed name in the other source.
    matches=list(re.finditer(re.escape(value),text[body_start:],re.IGNORECASE))
    if not matches:return None
    match=matches[0];start=body_start+match.start();end=body_start+match.end()
    left=max(body_start,start-140);right=min(len(text),end+180)
    return {'value':text[start:end],'span_bytes':_span(text,start,end),
            'excerpt':text[left:right],'context_span_bytes':_span(text,left,right),
            'specificity':specificity,'match_count':len(matches),
            'nested_risk':bool(re.search(r'quot|cited|citing|supra|Justice|judge',text[left:right],re.I))}


def run(root,pack_path):
    root=Path(root);records=json.loads(Path(pack_path).read_text(encoding='utf-8'))['records']
    scopes=defaultdict(list)
    for record in records:scopes[record['run_id'],record['query_case']].append(record)
    rows=[]
    for (run_id,query_case),items in scopes.items():
        qraw=(root/'data/task1_train_files_2026/cases'/query_case).read_bytes();qtext=qraw.decode('utf-8')
        qfields,qstart=fields(qtext,query_case)
        # Exclude own-author line at [1] as well as the query case's own header.
        author=re.search(r'\[1\]\s*[^\n]{1,45},\s*(?:D\.J\.|C\.J\.|J\.)\s*(?:\[Translation\])?\s*:',qtext[qstart:qstart+200])
        if author:qstart+=author.end()
        controls=[]
        for item in items:
            for rank in (1,5,10):
                if len(item['scored_passages'])>=rank:
                    case=item['scored_passages'][rank-1]['case_id']
                    if case not in items[0]['gold'] and case not in controls:controls.append(case)
        control_fields={}
        for case in controls:
            raw=(root/'data/task1_train_files_2026/cases'/case).read_bytes()
            values,_=fields(raw.decode('utf-8'),case)
            control_fields[case]=(sha256(raw).hexdigest(),values)
        for gold in items[0]['gold']:
            path=root/'data/task1_train_files_2026/cases'/gold;raw=path.read_bytes();text=raw.decode('utf-8');values,boundary=fields(text,gold)
            for field in FIELDS:
                value=values[field];cue=_cue(qtext,qstart,field,value)
                distractors=[]
                if value:
                    for case,(digest,other) in control_fields.items():
                        other_value=other[field]
                        if other_value and other_value['value'].casefold()==value['value'].casefold():
                            distractors.append({'case_id':case,'source_hash':digest,**other_value})
                status=(value['classification'] if value else 'MASKED_TITLE_UNRECOVERED'
                        if field=='case_name' and '<FRAGMENT_SUPPRESSED>' in text[:max(boundary,200)]
                        else 'UNKNOWN_NOT_ESTABLISHED_AS_OWN_SOURCE_METADATA')
                utility=('VISIBLE_TARGET_CUE_REQUIRES_ATTRIBUTION' if cue and not distractors else
                         'NONUNIQUE_CUE_SHARED_WITH_DISTRACTORS' if cue else 'NO_BODY_CUE_ESTABLISHED')
                risk='Own query header excluded; body mention can refer to nested/third source. Shared court/judge/year does not prove identity.'
                rows.append({'cohort':items[0]['cohort'],'run_id':run_id,'query_case':query_case,'candidate_case':gold,
                    'field':field,'status':'AGENT_ASSESSED','field_visibility':status,
                    'candidate_value':value['value'] if value else 'UNKNOWN','candidate_excerpt':value['excerpt'] if value else '',
                    'candidate_span_bytes':json.dumps(value['span_bytes']) if value else 'UNKNOWN',
                    'candidate_source_hash':sha256(raw).hexdigest(),'candidate_source_path':str(path),
                    'query_cue_present':bool(cue),'query_cue':cue['value'] if cue else '',
                    'query_cue_span_bytes':json.dumps(cue['span_bytes']) if cue else 'UNKNOWN',
                    'query_context':cue['excerpt'] if cue else '',
                    'query_context_span_bytes':json.dumps(cue['context_span_bytes']) if cue else 'UNKNOWN',
                    'query_source_hash':sha256(qraw).hexdigest(),'query_body_start_byte':len(qtext[:qstart].encode('utf-8')),
                    'cue_specificity':cue['specificity'] if cue else 'UNKNOWN',
                    'nested_or_wrong_subject_risk':cue['nested_risk'] if cue else 'UNKNOWN',
                    'same_field_distractor_count':len(distractors),'same_field_distractors':json.dumps(distractors,ensure_ascii=False),
                    'historical_control_cases_checked':len(controls),
                    'field_in_b0_hit_span':any(gold==hit['case_id'] and value and hit['span_bytes'][0]<=value['span_bytes'][0] and hit['span_bytes'][1]>=value['span_bytes'][1]
                        for item in items for hit in item['observation']['hits']),
                    'availability':'LOCAL_SOURCE_AFTER_READ' if value else 'UNKNOWN',
                    'model_delivery_before_review':'UNKNOWN_PERMISSION_AND_FIT_NOT_VERIFIED',
                    'utility':utility,'risk':risk,'gains':'UNKNOWN_NOT_MEASURED'})
                if value:assert raw[value['span_bytes'][0]:value['span_bytes'][1]].decode('utf-8')==value['excerpt']
                if cue:assert qraw[cue['span_bytes'][0]:cue['span_bytes'][1]].decode('utf-8')==cue['value']
    import csv
    with (HERE/'PROFILE_UTILITY.csv').open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    return {'rows':len(rows),'visible_fields':sum(row['candidate_value']!='UNKNOWN' for row in rows),
            'body_cues':sum(row['query_cue_present'] for row in rows),'source_byte_checks':'PASS'}


if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--root',type=Path,required=True);parser.add_argument('--pack',type=Path,required=True)
    args=parser.parse_args();print(run(args.root,args.pack))
