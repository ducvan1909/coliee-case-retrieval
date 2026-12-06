"""Strict read-only saved4B baseline loader. Never reads current8B pins as old pins."""
from pathlib import Path
from hashlib import sha256
from .core import read,validate_input,validate_scores,ranked,digest


def load_baseline(payload,directory,labels_path):
    validate_input(payload)
    directory=Path(directory);package=directory.parent
    ready=read(package/'READY.json')
    pins=ready['pins'];source_pins={}
    # Verify all old sealed package files, not newly generated8B files.
    root=Path(__file__).resolve().parents[3]
    for name,pin in pins.items():
        if sha256((root/name).read_bytes()).hexdigest()!=pin:raise ValueError('Historical4B source pin mismatch: '+name)
        source_pins[name]=pin
    if ready['input_binding']!=payload['binding']:raise ValueError('Historical input mismatch')
    manifest=read(directory/'manifest.json')
    expected_pins={k: pins['pipeline_v2/experiments/cm4_reranker_compare/'+k] for k in ('core.py','modal_app.py')}
    if manifest['input_binding']!=payload['binding'] or manifest['worker_pins']!=expected_pins:raise ValueError('Baseline manifest mismatch')
    plan=read(directory/'plan.json');by_id={r['id']:r for r in payload['requests']}
    inspect=read(directory/'inspect-receipt.json')
    if inspect.get('status')!='success' or inspect.get('operation')!='inspect' or inspect['input_binding']!=payload['binding'] or inspect['worker_pins']!=expected_pins or inspect['model']!='Qwen/Qwen3-Reranker-4B' or inspect['revision']!='22e683669bc0f0bd69640a1354a6d0aebcfeede5':raise ValueError('Historical inspector mismatch')
    lengths=inspect['pair_tokens']
    if set(lengths)!=set(by_id):raise ValueError('Historical inspector coverage')
    for key,tokens in lengths.items():
        if len(tokens)!=len(by_id[key]['documents']) or any(type(n)is not int or not 0<n<=8192 for n in tokens):raise ValueError('Historical inspector tokens')
    order=sorted(payload['requests'],key=lambda r:(max(lengths[r['id']]),r['id']))
    smoke=[order[10]['id'],order[-1]['id']]
    if inspect['smoke_ids']!=smoke:raise ValueError('Historical smoke order')
    ids=smoke+[r['id'] for r in payload['requests'] if r['id'] not in smoke]
    expected=[{'label':f'baseline-{i+1:02d}','arm':'baseline','request_id':key} for i,key in enumerate(smoke)]
    expected += [{'label':f'4b-{i+1:02d}','arm':'4b','request_id':key} for i,key in enumerate(ids)]
    if plan!=expected:raise ValueError('Historical plan mismatch')
    scores={};calls=[]
    complete=read(directory/'complete.json')
    if complete!={'status':'COMPLETE','score_calls':24,'inspect_calls':1,'input_binding':payload['binding']}:raise ValueError('Historical run incomplete')
    for label in ['inspect']+[c['label'] for c in plan]:
        admission=read(directory/f'{label}-admission.json');submission=read(directory/f'{label}-submission.json')
        if admission['binding']!=submission['binding'] or admission['label']!=submission['label'] or submission['label']!=label:raise ValueError('Historical call binding')
        if label=='inspect' and submission['binding']!=payload['binding']:raise ValueError('Historical inspector admission')
        calls.append(submission['call_id'])
    if len(set(calls))!=25:raise ValueError('Historical duplicate calls')
    for cell in plan:
        r=by_id[cell['request_id']];receipt=read(directory/f'{cell["label"]}-receipt.json')
        model,rev,batch=('Qwen/Qwen3-Reranker-4B','22e683669bc0f0bd69640a1354a6d0aebcfeede5',1) if cell['arm']=='4b' else ('Qwen/Qwen3-Reranker-0.6B','e61197ed45024b0ed8a2d74b80b4d909f1255473',8)
        expected_receipt={'model':model,'revision':rev,'batch_size':batch,'max_tokens':8192,'dtype':'bfloat16','operation':'score','status':'success','input_binding':payload['binding'],'request_sha256':r['request_sha256'],'worker_pins':expected_pins}
        if any(receipt.get(k)!=v for k,v in expected_receipt.items()) or 'L4' not in receipt.get('gpu','').split():raise ValueError('Historical score receipt mismatch')
        validate_scores(receipt['scores'],len(r['documents']))
        tokens=receipt['pair_tokens']
        if len(tokens)!=len(r['documents']) or any(type(n)is not int or not 0<n<=8192 for n in tokens):raise ValueError('Historical token mismatch')
        submission=read(directory/f'{cell["label"]}-submission.json')
        if submission['binding']!={'input_binding':payload['binding'],**cell,'request_sha256':r['request_sha256']}:raise ValueError('Historical submission mismatch')
        if cell['arm']=='4b':
            if tokens!=lengths[r['id']]:raise ValueError('Historical inspector/score tokens')
            scores[r['id']]=receipt['scores']
        elif receipt['scores']!=r['baseline_scores']:raise ValueError('Historical parity drift')
    if set(scores)!=set(by_id):raise ValueError('Historical4B coverage incomplete')
    labels=read(labels_path)
    review=read(package/'evaluation/blinded_review.json');review_ids={r['review_id'] for r in review}
    expected_review={}
    for r in payload['requests']:
        choices=set(ranked(r,r['baseline_scores'])[:10])|set(ranked(r,scores[r['id']])[:10])
        for i in choices:
            passage=r['passages'][i];key=digest([r['id'],passage['hit_ref']])
            expected_review[key]={'review_id':key,'request_id':r['id'],'query':r['query'],'candidate_case':passage['case_id'],'passage':r['documents'][i],'source_hash':passage['source_hash'],'span_bytes':passage['span_bytes'],'open_ref':passage['open_ref']}
    if {v['review_id']:v for v in review}!=expected_review or len(review)!=len(expected_review):raise ValueError('Historical blinded review provenance mismatch')
    if not isinstance(labels,dict) or set(labels)-review_ids or any(type(v)is not bool for v in labels.values()):raise ValueError('Historical labels invalid')
    paths=[*directory.glob('*.json'),Path(labels_path),package/'evaluation/blinded_review.json',package/'READY.json']
    for file in paths:source_pins[str(file.resolve().relative_to(root)).replace('\\','/')]=sha256(file.read_bytes()).hexdigest()
    return scores,labels,{'input_binding':payload['binding'],'pins':source_pins,'binding':digest(source_pins),'historical_calls':25}
