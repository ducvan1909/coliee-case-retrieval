"""Verify source passages and assemble semantic inspection packets."""
from pathlib import Path
from hashlib import sha256
import json
ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
packets=[]
for path in (OUT/'retrieval').glob('*/prepared.json'):
    p=json.loads(path.read_bytes());r=json.loads(path.with_name('result.json').read_bytes())['observation']
    q=p['query'];span=p['need']['a_anchor']['span_bytes']
    assert q==r['m6_source_need']['source_query_text']
    documents={x['hit_ref']:text for x,text in zip(p['passages'],p['documents'])}
    rows=[]
    for x in r['hits']:
        raw=(ROOT/'data/task1_train_files_2026/cases'/x['case_id']).read_bytes();a,b=x['span_bytes']
        assert sha256(raw).hexdigest()==x['source_hash'] and raw[a:b].decode('utf-8')==documents[x['hit_ref']]
        rows.append({'case_id':x['case_id'],'rank':x['rank'],'score':x['score'],
            'source_hash':x['source_hash'],'span_bytes':[a,b],'text':documents[x['hit_ref']],
            'preceding_context':raw[max(0,a-500):a].decode('utf-8',errors='replace'),
            'following_context':raw[b:b+250].decode('utf-8',errors='replace')})
    packets.append({'a_span':span,'query':q,'top10':rows,'pool_passages':len(p['passages']),
        'pool_cases':len(p['case_order'][:50])})
packets.sort(key=lambda x:x['a_span'])
assert len(packets)==15 and sum(len(x['top10']) for x in packets)==150
(OUT/'retrieval-packets.json').write_text(json.dumps(packets,ensure_ascii=False,indent=2),encoding='utf-8')
print('VERIFIED15_QUERIES150_HITS',flush=True)
