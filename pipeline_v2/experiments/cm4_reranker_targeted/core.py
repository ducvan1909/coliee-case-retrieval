"""Frozen targeted reranker replay; no provider imports during local preparation."""
import json
import math
from hashlib import sha256
from pathlib import Path
from pipeline_v2.experiments.cm4_reranker_compare import core as four
from pipeline_v2.experiments.cm4_reranker_compare_8b import core as eight

digest, read, write, ranked = four.digest, four.read, four.write, four.ranked
ARMS = {'4b': four, '8b': eight}
ITEMS = ('9dc081ddd437c8a8', '1cac6a61a4bcf13a', '2b176d24bf1cd63a')
SOURCE = Path('cache/cm4-runs/selected10-evidencefix-20261213/cases/0003-016438')
WAVE = '53e41acf61fa82b5c9df0f3add4e6f07a8fb6453d99241875ea94106796ad1cd'
CACHE = Path('cache/cm4-reranker-targeted-016438-20261213')

def root_default():
    return Path(__file__).resolve().parents[3]

def file_pin(root, path):
    return {'path': str(path).replace('\\', '/'), 'sha256': sha256((root/path).read_bytes()).hexdigest()}

def source_check(root, prepared):
    base = root/'data/task1_train_files_2026/cases'
    query_raw = (base/'016438.txt').read_bytes()
    need = prepared['need']
    if need.get('source_query_text') != prepared['query'] or need.get('source_query_sha256') != sha256(prepared['query'].encode()).hexdigest():
        raise ValueError('Search query provenance mismatch')
    for source in [*need['a_sources'], *need.get('a_supports', [])]:
        lo, hi = source['span_bytes']
        if source['case_id'] != '016438.txt' or source['source_hash'] != sha256(query_raw).hexdigest() or not 0 <= lo < hi <= len(query_raw):
            raise ValueError('Query case source binding mismatch')
    for row, text in zip(prepared['passages'], prepared['documents']):
        case = row['case_id']
        if Path(case).name != case:
            raise ValueError('Unsafe candidate case path')
        raw = (base/case).read_bytes(); lo, hi = row['span_bytes']
        if sha256(raw).hexdigest() != row['source_hash'] or raw[lo:hi].decode('utf-8') != text or row['hit_ref'] != digest([case, row['source_hash'], [lo, hi]]):
            raise ValueError('Candidate case source binding mismatch')

def build(root):
    root = Path(root)
    requests, pins = [], []
    for item in ITEMS:
        rel = SOURCE/'work/waves'/WAVE/'items'/item
        p = read(root/rel/'prepared.json'); result = read(root/rel/'result.json')
        if p['binding'] != digest({k:v for k,v in p.items() if k != 'binding'}) or p['review_limit'] != 10 or p['pool_limit'] != 50:
            raise ValueError('Frozen preparation mismatch')
        source_check(root, p)
        scored = result['observation']['dual_retrieval']['scored_passages']
        scores = {v['hit_ref']:v for v in scored}
        if len(scores) != len(scored) or len(p['passages']) != len(p['documents']):
            raise ValueError('Incomplete saved scores')
        baseline = []
        for row in p['passages']:
            saved = scores.pop(row['hit_ref'])
            if any(saved[k] != row[k] for k in ('case_id','case_rank','source_hash','span_bytes','open_ref','origins')):
                raise ValueError('Saved score provenance mismatch')
            baseline.append(saved['score'])
        if scores:
            raise ValueError('Extra saved scores')
        r = {'id':item, 'query':p['query'], 'documents':p['documents'], 'passages':p['passages'],
             'prepared_binding':p['binding'], 'baseline_scores':baseline}
        r['request_sha256'] = four.request_hash(r)
        refs = [p['passages'][i]['hit_ref'] for i in ranked(r, baseline)[:10]]
        if refs != [v['hit_ref'] for v in result['observation']['hits']]:
            raise ValueError('Baseline top10 not reproduced')
        r['baseline_top10'] = refs
        requests.append(r)
        pins += [file_pin(root, rel/name) for name in ('prepared.json','result.json')]
    payload = {'version':'cm4-reranker-targeted-v1', 'query_case':'016438.txt', 'source_run':'selected10-evidencefix-20261213',
               'requests':requests, 'source_pins':pins, 'worker_pins':{arm:mod.worker_pins() for arm,mod in ARMS.items()}}
    payload['binding'] = digest(payload)
    return payload

def validate(payload, root):
    if payload != build(root):
        raise ValueError('Input, local worker or source artifact drift')
    if len(payload['requests']) != 3 or sum(len(r['documents']) for r in payload['requests']) != 232:
        raise ValueError('Expected 3 requests / 232 passages')
    return payload['requests']

def inspect_valid(value, payload, arm):
    mod = ARMS[arm]
    expected = {'status':'success','operation':'inspect','model':mod.MODEL,'revision':mod.REVISION,
                'input_binding':payload['binding'],'worker_pins':mod.worker_pins()}
    if any(value.get(k) != v for k,v in expected.items()):
        raise ValueError('Inspector identity mismatch')
    lengths = value['pair_tokens']
    if set(lengths) != {r['id'] for r in payload['requests']}:
        raise ValueError('Inspector coverage mismatch')
    for r in payload['requests']:
        if len(lengths[r['id']]) != len(r['documents']) or any(type(n) is not int or not 0<n<=8192 for n in lengths[r['id']]):
            raise ValueError('Inspector token mismatch')
    return value

def receipt_valid(value, request, payload, arm, inspector):
    mod = ARMS[arm]
    if arm == '4b': mod.validate_receipt(value, request, '4b', payload['binding'])
    else: mod.validate_receipt(value, request, payload['binding'])
    if (value.get('input_tokens') != sum(value['pair_tokens']) or value.get('output_tokens') != 0
            or any(type(value.get(k)) not in (int,float) or not math.isfinite(value[k]) or value[k]<0
                   for k in ('score_seconds','load_seconds'))):
        raise ValueError('Invalid receipt usage/timing')
    if value['pair_tokens'] != inspector['pair_tokens'][request['id']]:
        raise ValueError('Score/inspector tokens differ')
    return value

def comparison(payload, scores_by_arm, gold):
    if set(scores_by_arm) not in ({'baseline'}, {'baseline','4b','8b'}):
        raise ValueError('Only baseline-only or complete three-arm comparison is allowed')
    gold = set(gold); rows = []; unions = {}
    for arm, scores in scores_by_arm.items():
        if set(scores) != {r['id'] for r in payload['requests']}:
            raise ValueError('Incomplete arm')
        union = set()
        for r in payload['requests']:
            order = ranked(r, scores[r['id']]); top = order[:10]
            cases = list(dict.fromkeys(r['passages'][i]['case_id'] for i in top)); union.update(cases)
            rows.append({'arm':arm,'request_id':r['id'],'candidate_cases':cases,
                'top10_passages':[r['passages'][i]['hit_ref'] for i in top],
                'source_provenance':{'prepared_binding':r['prepared_binding'],
                    'source_artifacts':[v for v in payload['source_pins'] if '/'+r['id']+'/' in v['path']]},
                'gold_ranks':{g:next((j for j,i in enumerate(order,1) if r['passages'][i]['case_id']==g),None) for g in sorted(gold)}})
        unions[arm] = {'candidate_cases':sorted(union), 'gold_hits':sorted(union & gold),
                       'gold_recall':len(union & gold)/len(gold) if gold else None}
    return {'status':'OFFLINE_BASELINE' if set(scores_by_arm)=={'baseline'} else 'COMPLETE',
            'scope':'targeted diagnostic; shortlist coverage, not final COLIEE F1', 'input_binding':payload['binding'], 'rows':rows,'union':unions}
