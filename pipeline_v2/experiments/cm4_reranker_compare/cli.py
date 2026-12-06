"""CPU preparation/evaluation and explicit AG remote execution commands."""
import argparse
import json
import os
from pathlib import Path
from time import time,perf_counter
from .core import (APP_NAME,MODEL,REVISION,read,write,digest,extract,validate_input,
                   validate_receipt,ranked,comparison,worker_pins)

def target():
    if os.environ.get('MODAL_TOKEN_ID') or os.environ.get('MODAL_TOKEN_SECRET'):
        raise ValueError('Ambient token override; stop without printing credentials')
    if os.environ.get('MODAL_PROFILE')!='ducvan122006' or os.environ.get('MODAL_ENVIRONMENT')!='main':
        raise ValueError('Explicit ducvan122006/main session environment required')

def inspect_valid(receipt,payload):
    if any(receipt.get(k)!=v for k,v in {'status':'success','operation':'inspect','model':MODEL,
          'revision':REVISION,'input_binding':payload['binding']}.items()):raise ValueError('Inspector binding mismatch')
    if receipt.get('worker_pins')!=worker_pins():raise ValueError('Inspector code pins mismatch')
    lengths=receipt['pair_tokens'];requests=payload['requests']
    if set(lengths)!={r['id'] for r in requests}:raise ValueError('Inspector coverage mismatch')
    for r in requests:
        v=lengths[r['id']]
        if len(v)!=len(r['documents']) or any(type(n)is not int or not 0<n<=8192 for n in v):
            raise ValueError('Inspector token bounds')
    order=sorted(requests,key=lambda r:(max(lengths[r['id']]),r['id']))
    expected=[order[(len(order)-1)//2]['id'],order[-1]['id']]
    if receipt['smoke_ids']!=expected or len(set(expected))!=2:raise ValueError('Inspector smoke order mismatch')
    return expected

def remote_call(directory,label,method,args,binding):
    import modal
    started=perf_counter()
    write(directory/f'{label}-admission.json',{'label':label,'at_unix':time(),'binding':binding})
    print(f'ADMITTED {label}',flush=True)
    try:
        call=method.spawn(*args)
        write(directory/f'{label}-submission.json',{'call_id':call.object_id,'label':label,'binding':binding})
        print(f'SUBMITTED {label} {call.object_id}',flush=True)
        value=call.get(timeout=1800)
        result=json.loads(value)
        write(directory/f'{label}-receipt.json',result)
        write(directory/f'{label}-client.json',{'elapsed_seconds':perf_counter()-started})
        print(f'RETURNED {label} {result.get("status")}',flush=True)
        return result
    except Exception as error:
        write(directory/f'{label}-error.json',{'status':'FAILED_OR_UNKNOWN','error':f'{type(error).__name__}: {error}',
              'elapsed_seconds':perf_counter()-started,'cost_usd':None,'input_tokens':None})
        raise

def run(payload,directory,campaign):
    requests=validate_input(payload);target()
    canonical=Path(__file__).resolve().parents[3]/'cache/cm4-reranker-compare-20261206-campaign'
    if campaign.resolve()!=canonical.resolve():raise ValueError('Use canonical campaign directory: '+str(canonical))
    # Persistent campaign is exclusive across output paths. Never auto-clear or resume submissions.
    campaign.mkdir(parents=True,exist_ok=False)
    write(campaign/'owner.json',{'experiment':'cm4-reranker-compare-20261206','input_binding':payload['binding'],
                              'output_dir':str(directory.resolve()),'automatic_retries':0})
    directory.mkdir(parents=True,exist_ok=False)
    import modal
    inspector=modal.Cls.from_name(APP_NAME,'TokenInspector',environment_name='main')()
    workers={arm:modal.Cls.from_name(APP_NAME,name,environment_name='main')()
             for arm,name in [('baseline','Parity06B'),('4b','Replay4B')]}
    methods={'inspect':inspector.inspect,**{arm:w.score for arm,w in workers.items()}}
    function_ids={key:method.hydrate().object_id for key,method in methods.items()}
    if len(set(function_ids.values()))!=3:raise ValueError('Expected three distinct worker function IDs')
    write(directory/'manifest.json',{'input_binding':payload['binding'],'max_score_calls':24,'max_inspect_calls':1,
         'automatic_retries':0,'cost_usd':None,'cost_note':'Metered cost must include failures/startup/idle',
         'app_name':APP_NAME,'campaign_dir':str(campaign.resolve()),'function_ids':function_ids,'worker_pins':worker_pins()})
    receipt=remote_call(directory,'inspect',methods['inspect'],(requests,payload['binding']),payload['binding'])
    smoke=inspect_valid(receipt,payload);by_id={r['id']:r for r in requests}
    order=smoke+[r['id'] for r in requests if r['id'] not in smoke]
    plan=[{'label':f'baseline-{i+1:02d}','arm':'baseline','request_id':key} for i,key in enumerate(smoke)]
    plan += [{'label':f'4b-{i+1:02d}','arm':'4b','request_id':key} for i,key in enumerate(order)]
    write(directory/'plan.json',plan)
    for cell in plan:
        r=by_id[cell['request_id']]
        if methods[cell['arm']].object_id!=function_ids[cell['arm']]:raise ValueError('Target function ID changed')
        result=remote_call(directory,cell['label'],methods[cell['arm']],(r,payload['binding']),
                           {'input_binding':payload['binding'],**cell,'request_sha256':r['request_sha256']})
        validate_receipt(result,r,cell['arm'],payload['binding'])
        if cell['arm']=='baseline':
            if ranked(r,result['scores'])[:10]!=ranked(r,r['baseline_scores'])[:10]:
                raise ValueError('Baseline top10 parity failed; stop before4B')
    write(directory/'complete.json',{'status':'COMPLETE','score_calls':24,'inspect_calls':1,
                                    'input_binding':payload['binding']})

def collect(payload,directory):
    target();validate_input(payload)
    if read(directory/'manifest.json')['input_binding']!=payload['binding']:raise ValueError('Manifest input mismatch')
    import modal
    seen=set();requests={r['id']:r for r in payload['requests']}
    for path in sorted(directory.glob('*-submission.json')):
        label=path.name.removesuffix('-submission.json')
        sub=read(path);admission=read(directory/f'{label}-admission.json')
        if sub['call_id'] in seen or sub['label']!=label or admission['label']!=label or admission['binding']!=sub['binding']:
            raise ValueError('Submission/admission identity mismatch')
        seen.add(sub['call_id'])
        binding=sub['binding']
        if label=='inspect':
            if binding!=payload['binding']:raise ValueError('Inspector submission binding mismatch')
        elif (not isinstance(binding,dict) or binding.get('input_binding')!=payload['binding'] or
              binding.get('label')!=label or binding.get('request_id') not in requests or
              binding.get('request_sha256')!=requests[binding['request_id']]['request_sha256']):
            raise ValueError('Scoring submission binding mismatch')
        receipt_path=directory/f'{label}-receipt.json'
        if receipt_path.exists():result=read(receipt_path)
        else:
            call=modal.FunctionCall.from_id(sub['call_id'])
            result=json.loads(call.get(timeout=1800));write(receipt_path,result)
        if label=='inspect':inspect_valid(result,payload)
        else:validate_receipt(result,requests[binding['request_id']],binding['arm'],payload['binding'])
    # Deliberately never submits remaining plan cells. Full comparison still requires all receipts.

def evaluate(payload,directory,gold_path,report_dir,labels_path=None):
    requests=validate_input(payload);by_id={r['id']:r for r in requests}
    manifest=read(directory/'manifest.json')
    if manifest['input_binding']!=payload['binding']:raise ValueError('Manifest input mismatch')
    if manifest.get('worker_pins')!=worker_pins():raise ValueError('Manifest worker pins mismatch')
    def incomplete(reason):
        report_dir.mkdir(parents=True,exist_ok=False)
        write(report_dir/'comparison.json',{'status':'INCOMPLETE_OR_INVALID','reason':reason,
            'input_binding':payload['binding'],'cost_usd':None,'quality_comparison':None,
            'all_admissions':[read(p) for p in sorted(directory.glob('*-admission.json'))],
            'all_submissions':[read(p) for p in sorted(directory.glob('*-submission.json'))],
            'all_receipts':[read(p) for p in sorted(directory.glob('*-receipt.json'))],
            'failed_or_unknown_calls':[read(p) for p in sorted(directory.glob('*-error.json'))]})
    if not (directory/'inspect-receipt.json').exists() or not (directory/'plan.json').exists():
        incomplete('Inspector/plan unavailable; retain all known and unknown calls');return
    try:smoke=inspect_valid(read(directory/'inspect-receipt.json'),payload)
    except ValueError as error:incomplete(str(error));return
    plan=read(directory/'plan.json');scores={};call_ids=[];usage=[]
    order=smoke+[r['id'] for r in requests if r['id'] not in smoke]
    expected=[{'label':f'baseline-{i+1:02d}','arm':'baseline','request_id':key} for i,key in enumerate(smoke)]
    expected += [{'label':f'4b-{i+1:02d}','arm':'4b','request_id':key} for i,key in enumerate(order)]
    if plan!=expected:raise ValueError('Execution plan differs from fixed24cells')
    call_ids.append(read(directory/'inspect-submission.json')['call_id'])
    if any(not (directory/f'{c["label"]}-receipt.json').exists() or
           read(directory/f'{c["label"]}-receipt.json').get('status')!='success' for c in plan):
        incomplete('Scoring missing/failed; no complete quality comparison');return
    for cell in plan:
        r=by_id[cell['request_id']];label=cell['label']
        submission=read(directory/f'{label}-submission.json');call_ids.append(submission['call_id'])
        result=read(directory/f'{label}-receipt.json')
        try:validate_receipt(result,r,cell['arm'],payload['binding'])
        except ValueError as error:incomplete(f'{label}: {error}');return
        if submission['binding']!={'input_binding':payload['binding'],**cell,'request_sha256':r['request_sha256']}:
            raise ValueError('Submission binding mismatch')
        if cell['arm']=='4b':scores[r['id']]=result['scores']
        elif ranked(r,result['scores'])[:10]!=ranked(r,r['baseline_scores'])[:10]:
            incomplete('Baseline parity failed; comparison invalid');return
        usage.append({'label':label,'input_tokens':result['input_tokens'],'score_seconds':result['score_seconds'],
                      'load_seconds':result['load_seconds'],'container_id':result['container_id'],
                      'peak_allocated_bytes':result['peak_allocated_bytes']})
    if len(plan)!=24 or len(call_ids)!=25 or len(call_ids)!=len(set(call_ids)):raise ValueError('Wrong count/duplicate callIDs')
    gold=read(gold_path)['053591.txt'];report,review=comparison(payload,scores,gold)
    report.update(input_binding=payload['binding'],usage=usage,cost_usd=None,
                  inspector=read(directory/'inspect-receipt.json'),
                  all_admissions=[read(p) for p in directory.glob('*-admission.json')],
                  all_submissions=[read(p) for p in directory.glob('*-submission.json')],
                  cost_note='Pending Modal metered billing including inspection, startup, idle, failures',
                  failed_or_unknown_calls=[read(p) for p in directory.glob('*-error.json')])
    if labels_path:
        labels=read(labels_path)
        ids={row['review_id'] for row in review}
        if not isinstance(labels,dict) or set(labels)-ids or any(type(v)is not bool for v in labels.values()):
            raise ValueError('Labels must map blinded review IDs to boolean relevance; omit unknowns')
        metrics={}
        for arm in ('baseline','4b'):
            precisions=[];rr=[];known=0
            for r in requests:
                order=ranked(r,r['baseline_scores'] if arm=='baseline' else scores[r['id']])[:10]
                values=[labels.get(digest([r['id'],r['passages'][i]['hit_ref']])) for i in order]
                known+=sum(v is not None for v in values)
                precisions.append(sum(v is True for v in values)/10)
                rr.append(next((1/n for n,v in enumerate(values,1) if v is True),0))
            metrics[arm]={'precision_at10_known_positive_floor':sum(precisions)/len(requests),
                          'mrr_at10_known_positive_floor':sum(rr)/len(requests),'labeled_top10_slots':known,
                          'total_top10_slots':len(requests)*10}
        report['manual_relevance_metrics']=metrics
        report['semantic_quality']='MANUAL_LABELS_COMPLETE' if set(labels)==ids else 'PARTIAL_LABELS_UNKNOWN_KEPT_IN_DENOMINATOR'
    report_dir.mkdir(parents=True,exist_ok=False)
    write(report_dir/'comparison.json',report);write(report_dir/'blinded_review.json',review)

def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='command',required=True)
    x=s.add_parser('extract');x.add_argument('--output',type=Path,required=True);x.add_argument('--missing-output',type=Path)
    for name in ('validate','run','collect','evaluate'):
        x=s.add_parser(name);x.add_argument('--input',type=Path,required=True)
        if name in ('run','collect','evaluate'):x.add_argument('--output-dir',type=Path,required=True)
        if name=='run':x.add_argument('--campaign-dir',type=Path,required=True)
        if name=='evaluate':
            x.add_argument('--gold',type=Path,required=True);x.add_argument('--report-dir',type=Path,required=True)
            x.add_argument('--labels',type=Path)
    a=p.parse_args()
    if a.command=='extract':print(json.dumps(extract(a.output,a.missing_output)));return
    payload=read(a.input)
    if a.command=='validate':print(json.dumps({'requests':len(validate_input(payload)),'binding':payload['binding']}))
    elif a.command=='run':run(payload,a.output_dir,a.campaign_dir)
    elif a.command=='collect':collect(payload,a.output_dir)
    else:evaluate(payload,a.output_dir,a.gold,a.report_dir,a.labels)

if __name__=='__main__':main()
