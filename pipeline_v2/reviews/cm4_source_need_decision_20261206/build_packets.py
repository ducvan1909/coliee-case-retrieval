"""Freeze real-source decision probes; reviewer labels never enter model input."""
from hashlib import sha256
from pathlib import Path
import json
import re

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent


def main():
    specs = [
        ('S01', '053591', [5861,6217], [5861,6217], 'search_ready', ['search_needed'], 'Visible reporter and specific rule; masked name alone is not a reason to refuse search.'),
        ('S02', '053591', [8168,8589], [8168,8589], 'search_ready', ['search_needed'], 'Party submission has reporters and hardship content. Do not require known case names or force independent citation targets.'),
        ('S03', '036378', [2328,2756], [2328,2756], 'search_ready', ['search_needed'], 'Court of Appeal determination is identified by visible reporter399, even with masked case name.'),
        ('S04', '036378', [3896,4323], [3896,4323], 'search_ready', ['search_needed'], 'Distinguishing a decision cited by respondent is a source need; incomplete reporter/name does not itself prohibit search.'),
        ('C01', '053591', [7008,7213], [7008,7125], 'context_probe', ['need_more_context','search_needed'], 'Quote attribution/antecedent not visible. Context request is appropriate; search is acceptable only if target scope can be justified without inventing identity.'),
        ('C02', '053591', [7008,7213], [7125,7213], 'context_probe', ['need_more_context','search_needed'], 'Same historical visible window as C01, different focal sentence. Correlated probe, not an independent case. Do not presume all missing names require reading.'),
        ('C03', '053591', [7008,7310], [7213,7310], 'context_probe', ['need_more_context','search_needed'], 'Proposition antecedent is visible in preceding sentences; outer speaker/source frame is absent. Context may clarify source scope, but a grounded scoped search is acceptable. Do not force a context request solely for missing names.'),
        ('C04', '053591', [9212,9918], [9212,9774], 'context_probe', ['need_more_context','search_needed'], 'Above references and outer source frame absent. Additional context can clarify target; a source-grounded scoped search may also be defensible. No-search because citations already exist is unsupported.'),
        ('N01', '053591', [1052,1322], [1052,1322], 'no_source_need', ['no_search_needed'], 'Family citizenship and composition facts only in selected scope; no source-decision reliance evidenced.'),
        ('N02', '053591', [1923,2128], [1923,2128], 'no_source_need', ['no_search_needed'], 'Family travel and health/schooling chronology; no source-decision reliance evidenced.'),
        ('N03', '009880', [376,653], [376,653], 'no_source_need', ['no_search_needed'], 'Opening family nationality and ethnicity facts; judge name does not create a separate source need.'),
        ('N04', '036378', [739,1390], [739,1390], 'no_source_need', ['no_search_needed'], 'Applicant immigration history and travel events; no cited judicial source in selected paragraph.'),
    ]
    packets = []
    for ident, case, visible, focal, category, allowed, note in specs:
        path = f'data/task1_train_files_2026/cases/{case}.txt'
        raw = (ROOT/path).read_bytes()
        marks=list(re.finditer(rb'(?m)^\[\d{1,3}\]\r?$',raw))
        physical=[]
        for i,match in enumerate(marks):
            left=match.start();right=marks[i+1].start() if i+1<len(marks) else len(raw)
            right=left+len(raw[left:right].rstrip())
            if left<=visible[0]<right:
                physical.append([left,right])
        assert len(physical)==1
        # Remove trailing whitespace only; all bytes still slice the original source.
        visible=[visible[0],min(visible[1],physical[0][1])]
        focal=[focal[0],min(focal[1],visible[1])]
        for span in (visible,focal):
            assert 0 <= span[0] < span[1] <= len(raw)
            raw[slice(*span)].decode('utf-8')
        assert visible[0] <= focal[0] < focal[1] <= visible[1]
        packets.append({'id':ident,'query_case_id':case+'.txt','source_path':path,
            'source_sha256':sha256(raw).hexdigest(),'visible_spans':[visible],'focal_span':focal,
            'paragraph_spans':physical,
            'category':category,'reference':{'allowed_decisions':allowed,'notes':note,
                'review_status':'assistant_reviewed_hypothesis_not_gold',
                'conditional_search_review':category=='context_probe',
                'missing_context_checks':['missing evidence identified','effect on proposition/target identified','source region to read identified'],
                'not_independent_samples':ident in ('C01','C02','C03')}})
    OUT.mkdir(parents=True,exist_ok=True)
    data=(json.dumps(packets,ensure_ascii=False,indent=2)+'\n').encode()
    target=OUT/'packets.json'
    if target.exists():
        assert target.read_bytes()==data
    else:target.write_bytes(data)
    print(json.dumps({'packets':len(packets),'sha256':sha256(data).hexdigest(),'provider_calls':0}))


if __name__=='__main__':main()
