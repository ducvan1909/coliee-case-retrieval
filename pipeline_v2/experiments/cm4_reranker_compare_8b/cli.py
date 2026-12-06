"""CPU preparation/evaluation and explicit AG remote execution commands."""
import argparse
import json
import os
from pathlib import Path
from time import time,perf_counter
from .core import (APP_NAME,MODEL,REVISION,read,write,digest,validate_input,
                   validate_receipt,ranked,worker_pins,wire_request)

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


def canonical_campaign():
    return Path(__file__).resolve().parents[3]/'cache/cm4-reranker-compare-8b-20261206-campaign'


def fixed_plan(payload,smoke):
    order=smoke+[r['id'] for r in payload['requests'] if r['id'] not in smoke]
    return [{'label':f'8b-{i+1:02d}','arm':'8b','request_id':key} for i,key in enumerate(order)]


def run(payload,directory,campaign,baseline_dir,baseline_labels,baseline_manifest):
    from .baseline import load_baseline
    requests=validate_input(payload);target()
    _,_,baseline=load_baseline(payload,baseline_dir,baseline_labels)
    if read(baseline_manifest)!=baseline:raise ValueError('Prepared baseline source manifest differs')
    if campaign.resolve()!=canonical_campaign().resolve():raise ValueError('Use canonical campaign directory')
    campaign.mkdir(parents=True,exist_ok=False)
    write(campaign/'owner.json',{'experiment':'cm4-reranker-compare-8b-20261206','input_binding':payload['binding'],'output_dir':str(directory.resolve()),'automatic_retries':0})
    directory.mkdir(parents=True,exist_ok=False)
    import modal
    inspector=modal.Cls.from_name(APP_NAME,'TokenInspector',environment_name='main')()
    worker=modal.Cls.from_name(APP_NAME,'Replay8B',environment_name='main')()
    methods={'inspect':inspector.inspect,'8b':worker.score}
    functions={k:m.hydrate().object_id for k,m in methods.items()}
    if len(set(functions.values()))!=2:raise ValueError('Worker functionIDs must be distinct')
    write(directory/'manifest.json',{'input_binding':payload['binding'],'max_score_calls':22,'max_inspect_calls':1,'automatic_retries':0,'cost_usd':None,'app_name':APP_NAME,'function_ids':functions,'worker_pins':worker_pins(),'baseline':baseline})
    receipt=remote_call(directory,'inspect',methods['inspect'],([wire_request(r) for r in requests],payload['binding']),payload['binding'])
    smoke=inspect_valid(receipt,payload);plan=fixed_plan(payload,smoke);write(directory/'plan.json',plan)
    by_id={r['id']:r for r in requests}
    for cell in plan:
        request=by_id[cell['request_id']]
        if methods['8b'].object_id!=functions['8b']:raise ValueError('Worker target changed')
        result=remote_call(directory,cell['label'],methods['8b'],(wire_request(request),payload['binding']),{'input_binding':payload['binding'],**cell,'request_sha256':request['request_sha256']})
        validate_receipt(result,request,payload['binding'])
        if result['pair_tokens']!=receipt['pair_tokens'][request['id']]:raise ValueError('Inspector/score token mismatch')
    write(directory/'complete.json',{'status':'COMPLETE','score_calls':22,'inspect_calls':1,'input_binding':payload['binding']})


def collect(payload,directory,baseline_manifest):
    target();requests=validate_input(payload);by_id={r['id']:r for r in requests}
    manifest=read(directory/'manifest.json')
    if manifest['input_binding']!=payload['binding'] or manifest['worker_pins']!=worker_pins() or manifest['baseline']!=read(baseline_manifest):raise ValueError('Manifest mismatch')
    import modal
    seen=set()
    for path in sorted(directory.glob('*-submission.json')):
        label=path.name.removesuffix('-submission.json');submission=read(path);admission=read(directory/f'{label}-admission.json')
        if submission['label']!=label or admission['label']!=label or admission['binding']!=submission['binding'] or submission['call_id'] in seen:raise ValueError('Submission/admission mismatch')
        seen.add(submission['call_id']);binding=submission['binding']
        if label=='inspect':
            if binding!=payload['binding']:raise ValueError('Inspector binding')
        else:
            if not (directory/'plan.json').exists() or not (directory/'inspect-receipt.json').exists():raise ValueError('Score submission without canonical plan')
            expected=fixed_plan(payload,inspect_valid(read(directory/'inspect-receipt.json'),payload))
            if read(directory/'plan.json')!=expected:raise ValueError('Collect plan mismatch')
            cell=next((c for c in expected if c['label']==label),None)
            if cell is None or binding!={'input_binding':payload['binding'],**cell,'request_sha256':by_id[cell['request_id']]['request_sha256']}:raise ValueError('Collect submission outside fixed plan')
            if not isinstance(binding,dict) or binding.get('input_binding')!=payload['binding'] or binding.get('arm')!='8b' or binding.get('label')!=label or binding.get('request_id') not in by_id or binding.get('request_sha256')!=by_id[binding['request_id']]['request_sha256']:raise ValueError('Score submission binding')
        receipt_path=directory/f'{label}-receipt.json'
        if receipt_path.exists():value=read(receipt_path)
        else:value=json.loads(modal.FunctionCall.from_id(submission['call_id']).get(timeout=1800));write(receipt_path,value)
        if label=='inspect':inspect_valid(value,payload)
        else:validate_receipt(value,by_id[binding['request_id']],payload['binding'])


def evaluate(payload,directory,baseline_dir,baseline_labels,baseline_manifest,gold_path,report_dir,labels_path=None):
    from .baseline import load_baseline
    from .evaluation import comparison
    requests=validate_input(payload);fourb,oldlabels,baseline=load_baseline(payload,baseline_dir,baseline_labels)
    if read(baseline_manifest)!=baseline:raise ValueError('Prepared baseline source manifest differs')
    manifest=read(directory/'manifest.json')
    if manifest['input_binding']!=payload['binding'] or manifest['worker_pins']!=worker_pins() or manifest['baseline']!=baseline:raise ValueError('Manifest/source baseline mismatch')
    def incomplete(reason):
        report_dir.mkdir(parents=True,exist_ok=False)
        write(report_dir/'comparison.json',{'status':'INCOMPLETE_OR_INVALID','reason':reason,'input_binding':payload['binding'],'quality_comparison':None,'cost_usd':None,'all_admissions':[read(p) for p in sorted(directory.glob('*-admission.json'))],'all_submissions':[read(p) for p in sorted(directory.glob('*-submission.json'))],'all_receipts':[read(p) for p in sorted(directory.glob('*-receipt.json'))],'failed_or_unknown_calls':[read(p) for p in sorted(directory.glob('*-error.json'))]})
    try:
        inspect=read(directory/'inspect-receipt.json');smoke=inspect_valid(inspect,payload);plan=read(directory/'plan.json')
        if plan!=fixed_plan(payload,smoke):raise ValueError('Wrong fixed22 plan')
        expected_labels={'inspect',*[c['label'] for c in plan]}
        for suffix in ('admission','submission','receipt','client'):
            actual={p.name.removesuffix('-'+suffix+'.json') for p in directory.glob('*-'+suffix+'.json')}
            if actual!=expected_labels:raise ValueError('Incomplete or extra '+suffix+' cells')
        if read(directory/'complete.json')!={'status':'COMPLETE','score_calls':22,'inspect_calls':1,'input_binding':payload['binding']}:raise ValueError('Completion mismatch')
        by_id={r['id']:r for r in requests};eightb={};calls=[];usage=[]
        for label in ['inspect']+[c['label'] for c in plan]:
            admission=read(directory/f'{label}-admission.json');submission=read(directory/f'{label}-submission.json')
            if admission['binding']!=submission['binding'] or admission['label']!=label or submission['label']!=label:raise ValueError('Admission mismatch')
            if label=='inspect' and submission['binding']!=payload['binding']:raise ValueError('Inspector admission mismatch')
            calls.append(submission['call_id'])
        if len(set(calls))!=23:raise ValueError('Duplicate call IDs')
        for cell in plan:
            r=by_id[cell['request_id']];label=cell['label'];receipt=read(directory/f'{label}-receipt.json')
            validate_receipt(receipt,r,payload['binding'])
            if read(directory/f'{label}-submission.json')['binding']!={'input_binding':payload['binding'],**cell,'request_sha256':r['request_sha256']}:raise ValueError('Score submission mismatch')
            if receipt['pair_tokens']!=inspect['pair_tokens'][r['id']]:raise ValueError('Token mismatch')
            eightb[r['id']]=receipt['scores'];usage.append({'label':label,'receipt':receipt,'client':read(directory/f'{label}-client.json')})
    except (ValueError,KeyError,FileNotFoundError) as error:incomplete(str(error));return
    labels=read(labels_path) if labels_path else {}
    report,review,pending=comparison(payload,fourb,eightb,read(gold_path)['053591.txt'],oldlabels,labels)
    report.update(input_binding=payload['binding'],baseline_binding=baseline['binding'],usage=usage,inspector=inspect,cost_usd=None,all_admissions=[read(p) for p in sorted(directory.glob('*-admission.json'))],all_clients=[read(p) for p in sorted(directory.glob('*-client.json'))],all_submissions=[read(p) for p in sorted(directory.glob('*-submission.json'))],failed_or_unknown_calls=[read(p) for p in sorted(directory.glob('*-error.json'))])
    report_dir.mkdir(parents=True,exist_ok=False);write(report_dir/'comparison.json',report);write(report_dir/'blinded_review.json',review);write(report_dir/'pending_review.json',pending)


def main():
    p=argparse.ArgumentParser(description=__doc__);s=p.add_subparsers(dest='command',required=True)
    for name in ('validate','run','collect','evaluate'):
        x=s.add_parser(name);x.add_argument('--input',type=Path,required=True)
        x.add_argument('--baseline-manifest',type=Path,required=True)
        if name!='collect':
            x.add_argument('--baseline-dir',type=Path,required=True);x.add_argument('--baseline-labels',type=Path,required=True)
        if name in ('run','collect','evaluate'):x.add_argument('--output-dir',type=Path,required=True)
        if name=='run':x.add_argument('--campaign-dir',type=Path,required=True)
        if name=='evaluate':
            x.add_argument('--gold',type=Path,required=True);x.add_argument('--report-dir',type=Path,required=True);x.add_argument('--labels',type=Path)
    a=p.parse_args();payload=read(a.input)
    if a.command=='validate':
        from .baseline import load_baseline
        requests=validate_input(payload);_,labels,baseline=load_baseline(payload,a.baseline_dir,a.baseline_labels)
        if read(a.baseline_manifest)!=baseline:raise ValueError('Prepared baseline source manifest differs')
        print(json.dumps({'requests':len(requests),'pairs':sum(len(r['documents']) for r in requests),'binding':payload['binding'],'baseline_binding':baseline['binding'],'baseline_labels':len(labels)}))
    elif a.command=='run':run(payload,a.output_dir,a.campaign_dir,a.baseline_dir,a.baseline_labels,a.baseline_manifest)
    elif a.command=='collect':collect(payload,a.output_dir,a.baseline_manifest)
    else:evaluate(payload,a.output_dir,a.baseline_dir,a.baseline_labels,a.baseline_manifest,a.gold,a.report_dir,a.labels)

if __name__=='__main__':main()
