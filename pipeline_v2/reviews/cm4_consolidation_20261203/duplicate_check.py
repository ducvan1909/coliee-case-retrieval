"""Five-pair offline identity diagnostic; never changes IDs, gold or retrieval."""
from pathlib import Path
from hashlib import sha256
import json,re,difflib

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
PAIRS=[('005464','080686'),('011383','094500'),('013935','090357'),
       ('034926','071884'),('030760','050745')]

def tokens(raw):
    return re.findall(r'\w+',raw.decode('utf-8').replace('<FRAGMENT_SUPPRESSED>','').casefold())

def main():
    review_path=ROOT/'pipeline_v2/reviews/cm4_fresh_053591_20261201/evaluation/terminal-review.json'
    raw_review=review_path.read_bytes()
    assert sha256(raw_review).hexdigest()=='c0e07daa885f282fa73848042f42726c69ef7b0eba62281a0a07ad41a4853777'
    review=json.loads(raw_review)
    manifest=json.loads((ROOT/'pipeline_v2/artifacts/m3_full_train_20261108_v1/manifest.json').read_bytes())
    rows=[]
    for pair in PAIRS:
        sources=[]
        for case in pair:
            ident=case+'.txt';raw=(ROOT/'data/task1_train_files_2026/cases'/ident).read_bytes()
            assert sha256(raw).hexdigest()==manifest['source_hashes'][ident]
            sources.append({'case_id':ident,'sha256':sha256(raw).hexdigest(),'bytes':len(raw),
                            'header_span':[0,min(1000,len(raw))],'header_text':raw[:1000].decode('utf-8'),
                            'tokens':tokens(raw)})
        a,b=[s['tokens'] for s in sources];m=difflib.SequenceMatcher(None,a,b,autojunk=False)
        differences=[{'operation':op,'a_tokens':a[i:j],'b_tokens':b[k:l]}
                     for op,i,j,k,l in m.get_opcodes() if op!='equal']
        exact=a==b
        # The fifth pair was independently inspected: changes are omitted cross-reference
        # words and one recovered Dunsmuir name, not a distinct judge/counsel/facts/ruling.
        near=(pair==('030760','050745') and all(
            (d['operation']=='delete' and d['a_tokens'] in (['in'],['above'])) or
            (d['operation']=='insert' and d['b_tokens']==['dunsmuir']) for d in differences))
        assert exact or near
        co=[]
        for q in review['query_review']['queries'].values():
            if set(pair_case+'.txt' for pair_case in pair)<=set(q['candidate_ids']):co.append(q['query_id'])
        ids=[s['case_id'] for s in sources]
        rows.append({'files':[{k:v for k,v in s.items() if k!='tokens'} for s in sources],
            'reviewer_identity_assessment':'same_decision_confirmed_from_full_text_and_identity',
            'basis':'identical_full_normalized_text' if exact else
                'same_Lagace_date_counsel_facts_paras_and_ruling_only_cross_reference_suppression_differences',
            'normalized_token_ratio':m.ratio(),'differences':differences,
            'co_present_query_ids':co,'selected_file_ids':[c for c in ids if c in review['prediction']],
            'runtime_alias_created':False})
    result={'pairs_checked':len(rows),'scope':'five_preidentified_pairs_only',
        'reviewer_assertions_not_gold_mapping':True,'terminal_review_sha256':sha256(raw_review).hexdigest(),
        'rows':rows,'selected_alias_in_these_pairs':any(r['selected_file_ids'] for r in rows),
        'conclusion':'These confirmed duplicate pairs occupied repeated review slots; none was selected in this run, so no observed selected-other-ID gold penalty is established here.',
        'new_provider_calls':0,'gold_changed':False,'retrieval_changed':False,'file_ids_changed':False}
    (OUT/'duplicate-check.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'pairs_checked':5,'same_decision_reviewed':5,
        'co_present_pair_queries':sum(len(r['co_present_query_ids']) for r in rows),
        'selected_alias':result['selected_alias_in_these_pairs'],'provider_calls':0}))

if __name__=='__main__':main()
