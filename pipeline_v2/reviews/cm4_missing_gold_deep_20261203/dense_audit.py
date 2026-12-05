"""Offline cosine audit using historical query and checked document shards."""
import os
os.environ['OPENBLAS_NUM_THREADS']='1'
os.environ['OMP_NUM_THREADS']='1'
import json, hashlib, sqlite3, time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor
import numpy as np

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
RUN=ROOT/'pipeline_v2/artifacts/m3_full_train_20261108_v1'
def read(p):return json.loads(p.read_bytes())
def main():
    started=time.perf_counter()
    h=read(OUT/'evidence/a20-hybrid.json'); response=read(OUT/'evidence/a20-embedding-raw.json')
    assert hashlib.sha256((OUT/'evidence/a20-embedding-raw.json').read_bytes()).hexdigest()==h['query_vector']['provider_result_sha256']
    assert response['input_hashes'][0]==h['query_vector']['rendered_input_sha256']
    assert hashlib.sha256((RUN/'manifest.json').read_bytes()).hexdigest()==h['full_manifest_sha256']
    fp=h['embedding_fingerprint']; q=np.asarray(response['vectors'][0],dtype=np.float64);q/=np.linalg.norm(q)
    def score(path):
        meta=read(path.with_suffix('.json')); raw=path.read_bytes()
        assert hashlib.sha256(raw).hexdigest()==meta['array_sha256'] and meta['fingerprint']==fp
        with np.load(path,allow_pickle=False) as z:
            ids=z['ids'].tolist(); assert ids==meta['ids'] and z['input_hashes'].tolist()==meta['input_hashes'] and str(z['fingerprint'])==fp
            a=np.asarray(z['vectors'],dtype=np.float64)
        assert a.shape==(len(ids),2560) and np.isfinite(a).all()
        norms=np.linalg.norm(a,axis=1);assert np.allclose(norms,1,atol=.002,rtol=0)
        return list(zip(ids,(a@q/norms).tolist()))
    all_scores={};paths=sorted((RUN/'vectors').glob('*.npz'))
    with ThreadPoolExecutor(max_workers=6) as ex:
        for i,rows in enumerate(ex.map(score,paths),1):
            for pid,s in rows:
                assert pid not in all_scores;all_scores[pid]=s
            if i%1000==0:print('SHARDS',i,'POINTS',len(all_scores),'SECONDS',round(time.perf_counter()-started,1),flush=True)
    assert len(all_scores)==415693
    db=sqlite3.connect((RUN/'lexical.sqlite3').resolve().as_uri()+'?mode=ro',uri=True)
    metadata={pid:json.loads(m) for pid,m in db.execute("SELECT id,metadata FROM documents WHERE kind='passage'")}
    assert set(metadata)==set(all_scores)
    rows=sorted(((s,pid) for pid,s in all_scores.items() if metadata[pid]['case_id']!='053591.txt'),key=lambda x:(-x[0],x[1]))
    cases={};case_rank={};passage_rank={}
    for rank,(s,pid) in enumerate(rows,1):
        case=metadata[pid]['case_id'];passage_rank[pid]=rank
        if case not in cases:cases[case]=(s,pid);case_rank[case]=len(cases)
    # Compare saved cloud hits with CPU exact cosine; ranking differences near ties are reported.
    compare=[{'case':x['case_id'],'saved_rank':i,'offline_rank':case_rank[x['case_id']],
        'saved_score':x['score'],'offline_score':cases[x['case_id']][0]} for i,x in enumerate(h['channels']['dense_passage'],1)]
    assert max(abs(x['saved_score']-x['offline_score']) for x in compare)<1e-5
    gold={}
    for c in ['009880.txt','036378.txt']:
        ps=sorted(((s,pid) for pid,s in all_scores.items() if metadata[pid]['case_id']==c),reverse=True)
        gold[c]={'case_rank':case_rank[c],'best_score':ps[0][0],'top_passages':[
            {'passage_rank':passage_rank[pid],'score':s,'metadata':metadata[pid]} for s,pid in ps[:8]]}
    result={'method':'historical_query_vector_exact_cpu_float64_cosine_all_checked_frozen_npz',
        'new_provider_calls':0,'points':len(all_scores),'eligible':len(rows),'case_count':len(cases),
        'query_input_tokens':response['input_tokens'],'historical_cutoff':h['channels']['dense_passage'][-1]['score'],
        'rank_agreements':sum(x['saved_rank']==x['offline_rank'] for x in compare),
        'max_saved_score_error':max(abs(x['saved_score']-x['offline_score']) for x in compare),
        'gold':gold,'saved_top100_comparison':compare,'elapsed_seconds':time.perf_counter()-started}
    (OUT/'dense-results.json').write_text(json.dumps(result,indent=2),encoding='utf-8')
    print(json.dumps({k:v for k,v in result.items() if k!='saved_top100_comparison'}),flush=True)
if __name__=='__main__':main()
