"""Visible-only syntactic features; semantic relationships remain unproved."""
import re

PATTERNS = {
    'LABELLED_DECISION_DATE': r'\b(?:decision date|date of (?:decision|judgment)|judgment dated|date du jugement)\s*:?\s*[^\n]{0,45}\b(?:19|20)\d{2}\b',
    'REPORTER_CITATION_YEAR': r'\[(?:19|20)\d{2}\]\s*(?:\d+\s+)?[A-Z][A-Za-z. ]{1,18}\s+\d+',
    'SIGNATURE_LABEL': r'(?m)^\s*(?:signed|signature|signé|coram|before)\s*:?[^\n]{0,100}',
    'JUDGE_MENTION': r'\b(?:Justice|Judge|juge)\s+[A-ZÀ-Ý][\wÀ-ÿ-]+',
    'QUOTATION_CUE': r'\b(?:quot(?:e|ed|ing|ation)|citing|cité|citant)\b',
    'PRESENT_COURT_ADOPTION_CUE': r'\b(?:we|I|this Court|the present Court)\s+(?:expressly\s+)?(?:adopt(?:s|ed)?|agree(?:s|d)? with|appl(?:y|ies|ied)|accept(?:s|ed)?)\b[^\n]{0,100}',
    'OTHER_COURT_ADOPTION_CUE': r'\b(?:the judge|that court|the earlier court|the trial court)\s+(?:adopted|agreed with|applied|accepted)\b[^\n]{0,100}',
    'EXPLICIT_CASE_NAME_CUE': r'\b[A-Z][\w-]+\s+v\.?\s+[A-Z][\w-]+',
}


def visible_features(episode):
    features=[]
    for row in episode['evidence']:
        for kind,pattern in PATTERNS.items():
            for match in re.finditer(pattern,row['text'],re.I if kind in ('SIGNATURE_LABEL','LABELLED_DECISION_DATE','QUOTATION_CUE','PRESENT_COURT_ADOPTION_CUE','OTHER_COURT_ADOPTION_CUE') else 0):
                start=row['span_bytes'][0]+len(row['text'][:match.start()].encode('utf-8'))
                end=start+len(match[0].encode('utf-8'))
                features.append(dict(kind=kind,ref=row['ref'],role=row['role'],case_id=row['case_id'],source_hash=row['source_hash'],span_bytes=[start,end],
                    meaning='SYNTACTIC_CUE_NOT_SUBJECT_OR_CITATION_IDENTITY'))
    return features


def classify(signal,features):
    own=[f for f in features if f['ref']==signal['ref']]
    kinds={f['kind'] for f in own}
    reason='CUE_ONLY_UNKNOWN_SUBJECT'
    if signal['signal']=='decision_reporter_year':
        reason='LABELLED_DECISION_AND_REPORTER_DISTINCT_ROLES' if {'LABELLED_DECISION_DATE','REPORTER_CITATION_YEAR'}<=kinds else 'UNKNOWN_DATE_ROLE'
    elif signal['signal']=='quoted_signing_judge':
        reason='SIGNATURE_AND_QUOTATION_CUES_NOT_IDENTITY_CONFLICT' if {'SIGNATURE_LABEL','QUOTATION_CUE'}<=kinds else 'UNKNOWN_JUDGE_SUBJECT'
    elif signal['signal']=='adopted_quote':
        reason='PRESENT_COURT_ADOPTION_CUE_REQUIRES_CONTEXT' if 'PRESENT_COURT_ADOPTION_CUE' in kinds else 'UNKNOWN_ADOPTING_SUBJECT'
    elif signal['signal']=='nested_quote':
        reason='QUOTATION_PRESENT_OWNERSHIP_UNKNOWN'
    return dict(disposition='CUE_ONLY',reason=reason,feature_provenance=own,semantic_conflict='UNKNOWN',reject_citation=False)
