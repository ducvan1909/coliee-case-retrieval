"""Provider-free contracts, extraction and evaluation."""
import json
import math
from hashlib import sha256
from pathlib import Path

RUN_ID = 'cpu-qwen38-053591-paired-20261205-01'
MODEL = 'Qwen/Qwen3-Reranker-4B'
REVISION = '22e683669bc0f0bd69640a1354a6d0aebcfeede5'
BASE_MODEL = 'Qwen/Qwen3-Reranker-0.6B'
BASE_REVISION = 'e61197ed45024b0ed8a2d74b80b4d909f1255473'
APP_NAME = 'coliee-cm4-reranker-compare-4b-20261206'
INSTRUCTION = ('Given a passage from a Canadian court decision, retrieve passages relevant to identifying '
               'the legal proposition and the judicial authority being discussed.')
PREFIX = ('<|im_start|>system\nJudge whether the Document meets the requirements based on the Query '
          'and the Instruct provided. Note that the answer can only be "yes" or "no".'
          '<|im_end|>\n<|im_start|>user\n')
SUFFIX = '<|im_end|>\n<|im_start|>assistant\n<think>\n\n</think>\n\n'
MAX_TOKENS = 8192

def digest(value):
    return sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                             separators=(',', ':'), allow_nan=False).encode()).hexdigest()

def read(path):
    return json.loads(Path(path).read_bytes())

def worker_pins():
    return {name:sha256(Path(__file__).with_name(name).read_bytes()).hexdigest()
            for name in ('core.py','modal_app.py')}

def write(path, value):
    with Path(path).open('x', encoding='utf-8') as stream:
        json.dump(value, stream, ensure_ascii=False, indent=2, allow_nan=False)

def ranked(request, scores):
    validate_scores(scores, len(request['documents']))
    return sorted(range(len(scores)), key=lambda i: (-scores[i],
                  request['passages'][i]['case_rank'], request['passages'][i]['hit_ref']))

def validate_scores(scores, count):
    if (not isinstance(scores, list) or len(scores) != count or
        any(type(x) not in (int, float) or not math.isfinite(x) or not 0 <= x <= 1 for x in scores)):
        raise ValueError('Incomplete, nonfinite or out-of-range scores')

def request_hash(request):
    return digest({k: request[k] for k in ('id', 'query', 'documents', 'passages', 'prepared_binding')})

def validate_input(payload, *, expected_counts=True):
    if payload.get('version') != 'cm4-reranker-compare-v1' or payload.get('source_run_id') != RUN_ID:
        raise ValueError('Unexpected input version/source run')
    unsigned = {k:v for k,v in payload.items() if k != 'binding'}
    if payload.get('binding') != digest(unsigned):
        raise ValueError('Input binding mismatch')
    requests = payload['requests']
    if not isinstance(requests, list) or not requests or len({r['id'] for r in requests}) != len(requests):
        raise ValueError('Requests must have unique IDs')
    for r in requests:
        if not isinstance(r['query'], str) or not r['query'].strip():
            raise ValueError('Empty search query')
        need=r['need']
        if (need['source_query_text']!=r['query'] or need['source_query_sha256']!=sha256(r['query'].encode()).hexdigest()
            or any(x['case_id']!=r['query_case'] for x in [*need['a_sources'],*need.get('a_supports',[])])):
            raise ValueError('Query provenance mismatch')
        if not 1 <= len(r['documents']) <= 200 or len(r['documents']) != len(r['passages']):
            raise ValueError('Invalid candidate case passage count')
        if any(not isinstance(d,str) or not d.strip() for d in r['documents']):
            raise ValueError('Empty candidate case passage')
        if len({p['hit_ref'] for p in r['passages']}) != len(r['passages']):
            raise ValueError('Duplicate passage refs')
        for p,d in zip(r['passages'],r['documents']):
            if p['text_sha256'] != sha256(d.encode()).hexdigest():
                raise ValueError('Passage text binding mismatch')
            span=p['span_bytes'];ref=p['open_ref'];case=p['case_id']
            if (Path(case).name!=case or type(p['case_rank'])is not int or not 1<=p['case_rank']<=50 or
                not isinstance(span,list) or len(span)!=2 or any(type(n)is not int for n in span) or
                not 0<=span[0]<span[1] or span[1]-span[0]!=len(d.encode()) or
                ref['case_id']!=case or ref['source_hash']!=p['source_hash'] or
                p['hit_ref']!=digest([case,p['source_hash'],span])):
                raise ValueError('Candidate case provenance mismatch')
        validate_scores(r['baseline_scores'],len(r['documents']))
        refs=[r['passages'][i]['hit_ref'] for i in ranked(r,r['baseline_scores'])[:10]]
        if refs != r['baseline_top10'] or r.get('request_sha256') != request_hash(r):
            raise ValueError('Saved baseline shortlist/request binding mismatch')
    if expected_counts and (len(requests) != 22 or sum(len(r['documents']) for r in requests) != 1643):
        raise ValueError('Expected 22 requests / 1643 pairs')
    return requests

def validate_receipt(receipt, request, arm, input_binding, operation='score'):
    if arm not in ('4b','baseline'):raise ValueError('Unknown arm')
    model,rev,batch = (MODEL,REVISION,1) if arm == '4b' else (BASE_MODEL,BASE_REVISION,8)
    expected={'model':model,'revision':rev,'batch_size':batch,'max_tokens':MAX_TOKENS,
              'dtype':'bfloat16','request_sha256':request['request_sha256'],
              'input_binding':input_binding,'operation':operation}
    if any(receipt.get(k)!=v for k,v in expected.items()):
        raise ValueError('Worker receipt target/input binding mismatch')
    if receipt.get('status') != 'success':
        raise ValueError('Worker did not complete successfully')
    if 'L4' not in receipt.get('gpu','').split():raise ValueError('Wrong GPU')
    if receipt.get('worker_pins')!=worker_pins():raise ValueError('Worker code pins differ')
    lengths=receipt.get('pair_tokens')
    if (not isinstance(lengths,list) or len(lengths)!=len(request['documents']) or
        any(type(n)is not int or not 0<n<=MAX_TOKENS for n in lengths)):
        raise ValueError('Invalid pair token lengths')
    if operation=='score': validate_scores(receipt.get('scores'),len(lengths))
    return receipt

def extract(output, missing_output=None):
    from pipeline_v2.reviews.cm4_paired_fresh_audit_20261206.evidence import Evidence, ROOT, CACHE
    e=Evidence()
    prepared_names=sorted(k for k in e.files if k.endswith('/prepared.json'))
    missing=[{'path':k,**e.files[k]} for k in prepared_names
             if not (CACHE/'blobs'/e.files[k]['sha256']).exists()]
    if missing:
        if missing_output: write(missing_output,{'source_run_id':RUN_ID,'files':missing})
        raise ValueError(f'Missing {len(missing)} sealed prepared blobs; read-only fetch required')
    events=[v for v in e.events() if v.get('kind')=='action_result' and
            (v.get('result')or{}).get('observation',{}).get('dual_retrieval')]
    observations={}
    for event in events:
        o=event['result']['observation']; key=digest([o['m6_source_need'],o['query_case']])
        if key in observations: raise ValueError('Duplicate retrieval result')
        observations[key]=(event['action_id'],o)
    requests=[]
    for name in prepared_names:
        p=e.json(name); unsigned={k:v for k,v in p.items() if k!='binding'}
        if p['binding']!=digest(unsigned) or p['review_limit']!=10 or p['pool_limit']!=50:
            raise ValueError('Prepared binding/ranking policy mismatch')
        action_id,o=observations.pop(digest([p['need'],p['query_case']]))
        from pipeline_v2.experiments.context_manager_v2.source_gate import query_text
        need=p['need'];query_raw=(ROOT/'data/task1_train_files_2026/cases'/p['query_case']).read_bytes()
        query_hash=sha256(query_raw).hexdigest()
        for source in [*need['a_sources'],*need.get('a_supports',[])]:
            if source['case_id']!=p['query_case'] or source['source_hash']!=query_hash:
                raise ValueError('Query case source mismatch')
            if 'span_bytes' in source:
                lo,hi=source['span_bytes']
                if not 0<=lo<hi<=len(query_raw):raise ValueError('Query source span mismatch')
                if 'text' in source and source['text']!=query_raw[lo:hi].decode('utf-8'):
                    raise ValueError('Query support text mismatch')
        lo,hi=need['a_anchor']['span_bytes'];anchor=query_raw[lo:hi].decode('utf-8')
        canonical={'proposition':{'text':anchor},'a_supports':need.get('a_supports',[])}
        if 'source_query_contract' in need:canonical['source_query_contract']=need['source_query_contract']
        if (query_text(canonical)!=p['query'] or p['query']!=need['source_query_text'] or
            sha256(p['query'].encode()).hexdigest()!=need['source_query_sha256']):
            raise ValueError('Canonical search query mismatch')
        scored={x['hit_ref']:x for x in o['dual_retrieval']['scored_passages']}
        if len(scored)!=len(o['dual_retrieval']['scored_passages']) or len(p['documents'])!=len(p['passages']):
            raise ValueError('Duplicate score refs or unequal prepared lengths')
        passages=[];scores=[]
        for row,text in zip(p['passages'],p['documents']):
            case=row['case_id']
            if Path(case).name!=case: raise ValueError('Unsafe source case filename')
            raw=(ROOT/'data/task1_train_files_2026/cases'/case).read_bytes()
            start,end=row['span_bytes']
            if (sha256(raw).hexdigest()!=row['source_hash'] or type(start)is not int or type(end)is not int
                or not 0<=start<end<=len(raw) or raw[start:end].decode('utf-8')!=text):
                raise ValueError('Original candidate case source/hash/span mismatch')
            saved=scored.pop(row['hit_ref'])
            for field in ('case_id','source_hash','span_bytes','case_rank','open_ref','origins'):
                if saved[field]!=row[field]: raise ValueError('Saved scored passage provenance mismatch')
            passages.append({**{k:v for k,v in row.items() if k!='preview'},
                             'text_sha256':sha256(text.encode()).hexdigest()})
            scores.append(saved['score'])
        if scored or len(passages)!=len(p['documents']): raise ValueError('Saved score coverage mismatch')
        r={'id':action_id,'query':p['query'],'query_case':p['query_case'],'need':p['need'],
           'documents':p['documents'],'passages':passages,'prepared_binding':p['binding'],
           'prepared_artifact':{'path':name,**e.files[name]},'baseline_scores':scores,
           'baseline_top10':[h['hit_ref'] for h in o['hits']]}
        r['request_sha256']=request_hash(r);requests.append(r)
    if observations: raise ValueError('Unmatched retrieval observations')
    payload={'version':'cm4-reranker-compare-v1','source_run_id':RUN_ID,
             'checkpoint_head_sha256':e.head_sha256,'requests':sorted(requests,key=lambda r:r['id'])}
    payload['binding']=digest(payload);validate_input(payload);write(output,payload)
    return {'requests':len(requests),'pairs':sum(len(r['documents']) for r in requests),
            'binding':payload['binding']}

def comparison(payload, scores_by_id, gold):
    requests=validate_input(payload);rows=[];unions={'baseline':set(),'4b':set()};review=[]
    if set(scores_by_id)!={r['id'] for r in requests}: raise ValueError('Incomplete replay; no complete comparison')
    for r in requests:
        orders={'baseline':ranked(r,r['baseline_scores']),'4b':ranked(r,scores_by_id[r['id']])}
        entry={'request_id':r['id'],'candidate_cases':{},'gold_ranks':{},'top10':{}}
        for arm,order in orders.items():
            top=order[:10];cases={r['passages'][i]['case_id'] for i in top};unions[arm].update(cases)
            entry['top10'][arm]=[r['passages'][i]['hit_ref'] for i in top]
            entry['candidate_cases'][arm]=sorted(cases)
            entry['gold_ranks'][arm]={case:next((rank for rank,i in enumerate(order,1)
                 if r['passages'][i]['case_id']==case),None) for case in sorted(gold)}
        # Random-looking deterministic order independent of score/model; key stays in private report.
        for i in sorted(set(orders['baseline'][:10])|set(orders['4b'][:10]),
                        key=lambda i:digest([r['id'],r['passages'][i]['hit_ref']])):
            p=r['passages'][i]
            review.append({'review_id':digest([r['id'],p['hit_ref']]),'request_id':r['id'],
                           'query':r['query'],'candidate_case':p['case_id'],'passage':r['documents'][i],
                           'source_hash':p['source_hash'],'span_bytes':p['span_bytes'],'open_ref':p['open_ref']})
        rows.append(entry)
    return {'scope':'single query case frozen retrieval; not end-to-end COLIEE F1',
            'gold_file_coverage':{a:sorted(s&set(gold)) for a,s in unions.items()},
            'candidate_file_union':{a:len(s) for a,s in unions.items()},'queries':rows,
            'semantic_quality':'PENDING_BLINDED_MANUAL_LABELS'},review
