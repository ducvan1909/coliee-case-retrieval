"""Provider-free contracts, extraction and evaluation."""
import json
import math
from hashlib import sha256
from pathlib import Path

RUN_ID = 'cpu-qwen38-053591-paired-20261205-01'
MODEL = 'Qwen/Qwen3-Reranker-8B'
REVISION = '77d193c791ed757ca307ee72715aa132723da912'
BASE_MODEL = 'Qwen/Qwen3-Reranker-0.6B'
BASE_REVISION = 'e61197ed45024b0ed8a2d74b80b4d909f1255473'
APP_NAME = 'coliee-cm4-reranker-compare-8b-20261206'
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


def validate_receipt(receipt, request, input_binding):
    expected={'model':MODEL,'revision':REVISION,'batch_size':1,'max_tokens':MAX_TOKENS,
              'dtype':'bfloat16','request_sha256':request['request_sha256'],
              'input_binding':input_binding,'operation':'score','status':'success'}
    if any(receipt.get(k)!=v for k,v in expected.items()):raise ValueError('8B receipt binding mismatch')
    if 'L4' not in receipt.get('gpu','').split() or receipt.get('worker_pins')!=worker_pins():
        raise ValueError('GPU or worker code mismatch')
    lengths=receipt.get('pair_tokens')
    if not isinstance(lengths,list) or len(lengths)!=len(request['documents']) or any(type(n)is not int or not 0<n<=MAX_TOKENS for n in lengths):
        raise ValueError('Invalid token lengths')
    validate_scores(receipt.get('scores'),len(lengths))
    return receipt


def wire_request(request):
    value={k:request[k] for k in ('id','query','documents','request_sha256')}
    value['wire_sha256']=digest(value)
    return value


def validate_wire(request):
    if set(request)!={'id','query','documents','request_sha256','wire_sha256'} or request['wire_sha256']!=digest({k:v for k,v in request.items() if k!='wire_sha256'}):
        raise ValueError('Worker request wire mismatch')
