"""Diagnostic duplicate candidates among all shortlisted files, never relabel gold."""
from pathlib import Path
import json,re,difflib
from itertools import combinations
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).resolve().parent
review=json.loads((ROOT/'pipeline_v2/reviews/cm4_fresh_053591_20261201/evaluation/terminal-review.json').read_bytes())
cases=sorted({c for q in review['query_review']['queries'].values() for c in q['candidate_ids']})
def words(text):return re.findall(r'\w+',text.replace('<FRAGMENT_SUPPRESSED>','').casefold())
texts={c:(ROOT/'data/task1_train_files_2026/cases'/c).read_text(encoding='utf-8') for c in cases}
tokens={c:words(t) for c,t in texts.items()}
shingles={c:{tuple(ts[i:i+5]) for i in range(len(ts)-4)} for c,ts in tokens.items()}
pairs=[]
for a,b in combinations(cases,2):
    sa,sb=shingles[a],shingles[b];inter=len(sa&sb);j=inter/len(sa|sb) if sa|sb else 0
    containment=inter/min(len(sa),len(sb)) if min(len(sa),len(sb)) else 0
    if j>=.75 or containment>=.95:
        ta=' '.join(tokens[a]);tb=' '.join(tokens[b]);ratio=difflib.SequenceMatcher(None,ta,tb).ratio()
        pairs.append({'cases':[a,b],'shingle_jaccard':j,'containment':containment,
          'normalized_sequence_ratio':ratio,'headers':[texts[a][:700],texts[b][:700]],
          'status':'duplicate_candidate_requires_identity_review_not_automatic_gold_alias'})
packets=json.loads((OUT/'retrieval-packets.json').read_bytes());same_passages=[]
for p in packets:
    groups={}
    for x in p['top10']:groups.setdefault(' '.join(words(x['text'])),[]).append(x['case_id'])
    same_passages.append({'query_span':p['a_span'],'exact_normalized_text_groups':[ids for ids in groups.values() if len(ids)>1],
        'unique_normalized_passages':len(groups),'warning':'identical quote alone does not prove identical case'})
r={'scope_cases':len(cases),'pairs_compared':len(cases)*(len(cases)-1)//2,'candidate_pairs':pairs,
   'shortlist_passage_repetition':same_passages,'gold_changed':False}
(OUT/'duplicate-candidates.json').write_text(json.dumps(r,indent=2,ensure_ascii=False),encoding='utf-8')
print('CASES',len(cases),'PAIR_CANDIDATES',len(pairs))
for p in pairs:print(p['cases'],round(p['shingle_jaccard'],4),round(p['normalized_sequence_ratio'],4),[h[:100] for h in p['headers']])
print('REPETITION',json.dumps(same_passages))
