"""Small synthetic fixture only; never a historical campaign or model call."""
from copy import deepcopy
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.reviews.cm4_quality_r2_7b.build_inputs import documents_digest
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import scorer_config,VERSION,UNSUPPORTED

HERE=Path(__file__).parent

def create(output_dir=None):
    sources={}
    for i in range(1,12):
        # Two texts equal but distinct case IDs/hit refs must stay distinct.
        sources[f'mock_candidate_{i:02d}.txt']=('Same document text.' if i in (2,3) else f'Fixture authority number {i}.')
    sources['mock_candidate_01.txt']='First evidence.\nSecond evidence.'
    docs=[];passages=[]
    for i in range(12):
        case=f'mock_candidate_{i+1:02d}.txt' if i<10 else 'mock_candidate_01.txt' if i==10 else 'mock_candidate_11.txt'
        raw=sources[case].encode('utf-8')
        span=[0,len('First evidence.'.encode())] if i==0 else [len('First evidence.\n'.encode()),len(raw)] if i==10 else [0,len(raw)]
        digest=sha256(raw).hexdigest();docs.append(raw[span[0]:span[1]].decode())
        passages.append({'document_index':i,'case_id':case,'case_rank':1 if i==10 else i+1 if i<10 else 11,
            'hit_ref':fingerprint([case,digest,span]),'source_hash':digest,'span_bytes':span})
    baseline=[.99-i*.01 for i in range(12)]
    proposition=list(baseline);proposition[11]=.999
    scorer=scorer_config();scorer['function_id']='MOCK_ONLY_NO_REMOTE_FUNCTION'
    budget={'requests':4,'pairs':48,'batches':8,'tokens':12288,'attempts':5,'retries':1,'inflight':1,
            **{key:None for key in UNSUPPORTED},'unsupported_ack':list(UNSUPPORTED)}
    arms=[]
    for sq in (1,2):
        for variant,query in [('BASELINE','The Court stated the rule.'),('PROPOSITION','Identify the authority.\nThe Court stated the rule.')]:
            preparation={'documents':docs,'passages':passages}
            arms.append({'run_id':'MOCK_R27C','query_case_id':f'mock_query_{sq:02d}.txt','search_query_id':f'mock_search_{sq:02d}',
                'need_id':f'mock_need_{sq:02d}','variant':variant,'query':query,'query_sha256':sha256(query.encode()).hexdigest(),
                'documents':deepcopy(docs),'documents_sha256':documents_digest(docs),'passages':deepcopy(passages),
                'sources':deepcopy(sources),'token_status':'MOCK','pair_tokens':[256]*len(docs),
                'historical_mapping_status':'UNKNOWN','cohort':'MOCK_COMPLETE','cohort_censored':False,
                'preparation':deepcopy(preparation),'preparation_binding':fingerprint(preparation)})
    bundle={'version':VERSION,'mode':'mock','scorer':scorer,'budget':budget,'arms':arms,
            'context_enabled':False,'reuse_identical':False,'operator_authorized':False,
            'mock_plan':{'BASELINE':{'scores':baseline},'PROPOSITION':{'scores':proposition}}}
    gold={'mock_query_01.txt':['mock_candidate_10.txt','mock_candidate_11.txt'],
          'mock_query_02.txt':['mock_candidate_11.txt']}
    target=Path(output_dir) if output_dir is not None else HERE/'fixtures'
    target.mkdir(parents=True,exist_ok=True)
    for name,value in [('bundle.json',bundle),('gold.json',gold)]:
        path=target/name
        if path.exists():raise FileExistsError('Fixture exists; never overwrite: '+str(path))
        path.write_text(json.dumps(value,ensure_ascii=False,indent=2),encoding='utf-8')
    return {'fixture_only':True,'logical_arms':4,'documents_per_arm':12,'pairs':48,
            'expected_gold_baseline':1,'expected_gold_proposition':2,'lost_gold_in_first_query_case':True}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--output-dir',type=Path)
    print(json.dumps(create(parser.parse_args().output_dir),indent=2))
