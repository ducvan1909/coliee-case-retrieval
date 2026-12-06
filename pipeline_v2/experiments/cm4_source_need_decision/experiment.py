"""Frozen 24-call native survey comparison; extra sequence stage is not admitted."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import uuid

from pipeline_v2.agent_harness.contracts import encode, fingerprint
from pipeline_v2.experiments.cm4_modal_runtime import controller_smoke as smoke
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once
from pipeline_v2.experiments.cm4_need_diagnostic.core import effect, verify_local_effect
from . import native
from .policy import LEGACY, VERSION as POLICY

VERSION='cm4-source-need-decision-stage1-v1'
ROOT=Path(__file__).resolve().parents[3]
FENCE='cm4-source-need-decision:'


def require(ok,message):
    if not ok:raise RuntimeError('Source need experiment: '+message)


def pins(root):
    from pipeline_v2.experiments.context_manager_v2.engine import code_binding
    value=code_binding()
    require(isinstance(value,dict),'native code pins required')
    result={}
    for name in ('pipeline_v2/experiments/context_manager_v2/prompt_profiles.py',
                 'pipeline_v2/experiments/context_manager_v2/live.py',
                 'pipeline_v2/experiments/cm4_modal_runtime/worker.py',
                 'pipeline_v2/experiments/cm4_need_diagnostic/core.py',
                 'pipeline_v2/experiments/cm4_modal_runtime/controller_smoke.py',
                 'pipeline_v2/agent_harness/modal_qwen.py'):
        result[name]=digest(Path(root)/name)
    for p in (Path(root)/'pipeline_v2/experiments/cm4_source_need_decision').glob('*.py'):
        result[p.relative_to(root).as_posix()]=digest(p)
    return {'native_engine_binding':value,'experiment_files':result}


def validate_packets(packets,root):
    require(isinstance(packets,list)and len(packets)==12,'exactly12 source packets required')
    require(len({p['id']for p in packets})==12,'unique packet identifiers required')
    for p in packets:
        path=(Path(root)/p['source_path']).resolve()
        require(path.is_relative_to(Path(root).resolve()),'source outside root')
        raw=path.read_bytes()
        require(sha256(raw).hexdigest()==p['source_sha256'],'source hash differs')
        require(bool(p.get('paragraph_spans')),'physical paragraph spans required independently of task focal scope')
        for span in [*p['visible_spans'],p['focal_span'],*p['paragraph_spans']]:
            require(len(span)==2 and all(type(n)is int for n in span)and 0<=span[0]<span[1]<=len(raw),'invalid byte span')
            raw[slice(*span)].decode('utf-8')
        focal=p['focal_span']
        require(any(s[0]<=focal[0]<focal[1]<=s[1]for s in p['visible_spans']),'focal text must actually be visible')
    return deepcopy(packets)


def prepare(root,packets,configuration,run_id,outdir):
    root=Path(root).resolve();packets=validate_packets(packets,root)
    require(run_id.startswith('source-need-')and len(run_id)<=64,'distinct finite experiment run ID required')
    require(configuration['models']['controller']['model']=='Qwen/Qwen3.8-27B-FP8','Qwen3.8 only')
    probes=[];native_packets=[]
    for packet in packets:
        pair=[]
        for arm,policy in (('baseline',LEGACY),('decision',POLICY)):
            with TemporaryDirectory(prefix='source-need-freeze-')as tmp:
                engine,prepared=native.freeze(root,packet,configuration,tmp,policy)
                manifest=prepared['manifest'];spec=manifest['cm_prompt_spec']
                prompt,tokens=engine.input_policy.transport.verify_frozen_request(encode(prepared['payload']),manifest['schema'],spec)
                ident=packet['id']+'-'+arm
                probe={'id':ident,'rendered_prompt':prompt,'schema':manifest['schema'],
                       'expected_input_tokens':tokens,'max_output_tokens':spec['output_token_cap'],'semantic_claim':False}
                probes.append(probe)
                entry={'id':ident,'packet_id':packet['id'],'arm':arm,'policy':policy,'payload':prepared['payload'],
                       'manifest':manifest,'frozen_request':spec}
                native_packets.append(entry);pair.append(entry)
        require(pair[0]['manifest']['schema']==pair[1]['manifest']['schema'],'paired native schema changed')
        def source_payload(entry):
            value=deepcopy(entry['payload'])
            for tool in value.get('available_tools',[]):
                if tool.get('name')in('assess_source_need','assess_source_needs'):tool.pop('description',None)
            return value
        require(source_payload(pair[0])==source_payload(pair[1]),'paired native model payload changed beyond decision tool guidance')
    execution={'version':smoke.VERSION,'run_id':run_id,'profile':'ducvan122006','configuration':configuration,
        'controller_source_sha256':digest(root/'pipeline_v2/deployments/configured_controller/app.py'),
        'expected_xgrammar_version':'0.1.33','max_generation_calls':24,'max_runtime_calls':1,
        'allow_provider_execution':True,'probes':probes}
    smoke.validate_plan(execution,root)
    plan={'version':VERSION,'run_id':run_id,'execution':execution,'packets':packets,'native_packets':native_packets,
          'code_pins':pins(root),'controller_calls':24,'runtime_calls':1,'embedding_calls':0,'reranker_calls':0,
          'retries':0,'stage2':{'status':'NOT_READY_REQUIRES_STAGE1_REVIEW','authorized_calls':0,
             'proposed_future_max_additional_calls':16},'native_full_catalog':True,'native_dispatch':True,
          'semantic_quality_claim':False,'examples_in_new_policy':False}
    plan['seal']=fingerprint(plan)
    outdir=Path(outdir);outdir.mkdir(parents=True,exist_ok=True)
    write_once(outdir/'PLAN.json',plan)
    write_once(outdir/'COST_BUDGET.json',{'controller_calls':24,'runtime_inspections':1,
        'controller_input_token_cap':sum(p['expected_input_tokens']for p in probes),
        'controller_output_token_cap':sum(p['max_output_tokens']for p in probes),
        'embedding_calls':0,'reranker_calls':0,'retries':0,'stage2_calls':0,
        'money_cost':None,'GPU_billed_seconds':None})
    return plan


def validate_plan(plan,root=ROOT):
    body=deepcopy(plan);seal=body.pop('seal',None)
    require(plan.get('version')==VERSION and seal==fingerprint(body),'plan seal differs')
    require(plan['code_pins']==pins(Path(root)),'native or experimental source changed')
    validate_packets(plan['packets'],root)
    smoke.validate_plan(plan['execution'],root)
    require(plan['controller_calls']==24 and plan['runtime_calls']==1 and plan['embedding_calls']==plan['reranker_calls']==plan['retries']==0,
            'finite stage1 allowance changed')
    require(plan['stage2']['authorized_calls']==0,'sequence stage is not admitted')
    require(len(plan['native_packets'])==len(plan['execution']['probes'])==24,'native packet count changed')
    require({(e['packet_id'],e['arm'])for e in plan['native_packets']}=={(p['id'],arm)for p in plan['packets']for arm in ('baseline','decision')},
            'paired stage1 matrix changed')
    for entry,probe in zip(plan['native_packets'],plan['execution']['probes']):
        spec=entry['frozen_request'];schema=entry['manifest']['schema'];payload=entry['payload']
        from pipeline_v2.agent_harness.modal_qwen import ProfiledQwenTransport
        cfg=plan['execution']['configuration'];model=cfg['models']['controller']
        transport=ProfiledQwenTransport(Path(root)/model['tokenizer_dir'],model_profile=model,resources=cfg['resources'],remote_factory=lambda:None,wait_seconds=None)
        prompt,tokens=transport.verify_frozen_request(encode(payload),schema,spec)
        require(probe['id']==entry['id']and probe['schema']==schema and probe['rendered_prompt']==prompt
                and probe['expected_input_tokens']==tokens,'frozen native request binding differs')
        require(entry['policy']==(LEGACY if entry['arm']=='baseline'else POLICY),'arm policy mapping differs')
        packet=next(p for p in plan['packets']if p['id']==entry['packet_id'])
        with TemporaryDirectory(prefix='source-need-validate-')as tmp:
            engine,current=native.freeze(root,packet,cfg,tmp,entry['policy'])
            require(current['payload']==payload and current['manifest']['schema']==schema
                    and current['manifest']['cm_prompt_spec']==spec,'native request reconstruction differs')
    return deepcopy(plan)


def readonly_owners(plan):
    import modal
    from modal.config import _profile
    target=plan['execution']['configuration']['target']
    require(_profile==plan['execution']['profile']and modal.Workspace.from_context().hydrate().name==target['workspace'],'SDK workspace/profile differs')
    return modal.Dict.from_name(target['storage']['owners'],environment_name=target['environment'],create_if_missing=False).hydrate()


def idle(owners):require(owners.get('global-cpu-owner')is None,'active global-cpu-owner blocks start/resume')


def claim(plan,directory,owners,collect_only=False):
    idle(owners);path=Path(directory)/'admission.json';key=FENCE+plan['run_id']
    if path.exists():
        record=read_json(path)
        require(record.get('plan_sha256')==fingerprint(plan)and owners.get(key)==record,'existing grant/admission differs')
    else:
        require(not collect_only,'collect cannot create admission')
        require(owners.get(key)is None,'remote grant exists without local admission')
        require(not Path(directory).exists()or not any(Path(directory).iterdir()),'foreign journal contents')
        record={'version':VERSION,'run_id':plan['run_id'],'plan_sha256':fingerprint(plan),'nonce':uuid.uuid4().hex,
                'controller_calls':24,'runtime_calls':1,'embedding_calls':0,'reranker_calls':0,'retries':0}
        write_once(path,record)
        require(owners.put(key,record,skip_if_exists=True)is True,'grant admission raced; never reset')


def run(plan,directory,*,root=ROOT,owners=None,methods=None,resolve=None,wait=None,collect_only=False):
    plan=validate_plan(plan,root);owners=readonly_owners(plan)if owners is None else owners
    idle(owners);claim(plan,directory,owners,collect_only)
    if methods is None:
        from pipeline_v2.experiments.cm4_need_diagnostic.core import default_methods
        methods=default_methods(plan)
    resolve=resolve or smoke._resolve
    wait=wait or(lambda call,telemetry:smoke._wait(plan['execution'],call,telemetry))
    runtime=Path(directory)/'effects/runtime/admission.json'
    if not collect_only or runtime.exists():
        effect(plan,directory,'runtime','controller','inspect_runtime',[],lambda raw:smoke.validate_runtime(plan['execution'],raw),
               owners,methods,resolve,wait,collect_only=collect_only)
    for probe in plan['execution']['probes']:
        if collect_only and not(Path(directory)/'effects'/probe['id']/'admission.json').exists():continue
        idle(owners)
        try:
            effect(plan,directory,probe['id'],'controller','generate',[probe['rendered_prompt'],probe['schema'],probe['max_output_tokens']],
                   lambda raw,p=probe:smoke.validate_generation(plan['execution'],p,raw),owners,methods,resolve,wait,collect_only=collect_only)
        except Exception:
            receipt=Path(directory)/'effects'/probe['id']/'receipt.json'
            if not receipt.exists()or read_json(receipt).get('status')!='invalid':raise
        print(json.dumps({'phase':'native_source_need_stage1','effect_id':probe['id'],'provider_retry':False}),flush=True)
    return report(plan,directory,root=root)


def report(plan,directory,*,root=ROOT,evaluate=True):
    validate_plan(plan,root);directory=Path(directory);rows=[]
    byid={e['id']:e for e in plan['native_packets']}
    for probe in plan['execution']['probes']:
        folder=directory/'effects'/probe['id'];receipt=read_json(folder/'receipt.json')if(folder/'receipt.json').exists()else{}
        raw=read_json(folder/'raw.json')if(folder/'raw.json').exists()else{}
        metrics=raw if isinstance(raw,dict)else{}
        verify_local_effect(plan,directory,probe['id'],'controller','generate',[probe['rendered_prompt'],probe['schema'],probe['max_output_tokens']])
        def metric(value,integer=False):
            return value if type(value)in((int,)if integer else(int,float))and value>=0 and value<float('inf')else None
        row={'id':probe['id'],'packet_id':byid[probe['id']]['packet_id'],'arm':byid[probe['id']]['arm'],
             'status':receipt.get('status','unknown'if(folder/'admission.json').exists()else'not_started'),
             'input_tokens':metric(metrics.get('input_tokens'),True),'output_tokens':metric(metrics.get('output_tokens'),True),
             'provider_seconds':metric(metrics.get('latency_seconds')),'semantic_review':'PENDING','host_status':'not_evaluated'}
        if receipt.get('status')=='success':
            action=smoke.validate_generation(plan['execution'],probe,raw);row['proposed_action']=action
            proposals=action['args'].get('items',[])if action['action']=='assess_source_needs'else[action['args']]if action['action']=='assess_source_need'else[]
            row['proposed_decisions']=[{'decision':p.get('decision'),'context_complete':p.get('context_complete'),
                'sufficient_for_search_explicit':'sufficient_for_search'in p,'sufficient_for_search':p.get('sufficient_for_search'),
                'missing_context':p.get('missing_context'),'reason':p.get('reason')}for p in proposals]
            row['action_kind']=('assessment'if action['action']in('assess_source_need','assess_source_needs')else
                                'context_read'if action['action']in('read_survey_region','reopen_source_region')else
                                'closure_action'if action['action']=='complete_source_survey'else'alternative_action')
            if evaluate:
                packet=next(p for p in plan['packets']if p['id']==row['packet_id'])
                entry=byid[row['id']]
                try:
                    with TemporaryDirectory(prefix='source-need-host-eval-')as tmp:
                        result=native.evaluate_action(root,packet,plan['execution']['configuration'],tmp,action,entry['policy'])
                        require(result['schema']==entry['manifest']['schema']and result['payload']==entry['payload'],
                                'native host fixture drift after generation')
                except Exception as exc:
                    row.update(host_status='rejected',host_error_type=type(exc).__name__,host_error=str(exc))
                    rows.append(row)
                    continue
                path=directory/'host-evaluation'/(row['id']+'.json')
                if path.exists():
                    # Runtime event timestamps may vary; immutable evaluation is
                    # reused once its action/native schema/payload is verified.
                    saved=read_json(path)
                    require(saved['proposed_action']==action and saved['schema']==result['schema']and saved['payload']==result['payload'],'saved host evaluation differs')
                    result=saved
                else:write_once(path,result)
                row['effective_source_gate']=result['context_after'].get('source_gate',{})
                rejected=any(f.get('status')not in(None,'success')for f in result.get('host_feedback',[]))
                row['host_status']=('rejected'if rejected else'dispatched')if result['host_dispatch_performed']else'alternative_action_not_executed'
                row['host_feedback']=result.get('host_feedback',[])
                row['host_evaluation_path']=str(path)
                row['host_last_action_feedback']=result['state_after'].get('last_receipt')
        rows.append(row)
    verify_local_effect(plan,directory,'runtime','controller','inspect_runtime',[])
    runtime=directory/'effects/runtime';runtime_receipt=read_json(runtime/'receipt.json')if(runtime/'receipt.json').exists()else{}
    runtime_status=runtime_receipt.get('status','unknown'if(runtime/'admission.json').exists()else'not_started')
    runtime_observation=None
    if runtime_status=='success':runtime_observation=smoke.validate_runtime(plan['execution'],read_json(runtime/'raw.json'))
    calls=[read_json(p)['call_id']for p in(directory/'effects').glob('*/submission.json')]
    require(len(calls)==len(set(calls)),'provider call ID repeated across cells')
    def count(value):return value if type(value)in(int,float)and value>=0 and value<float('inf')else None
    admitted=[r for r in rows if r['status']!='not_started']
    all_terminal=runtime_status=='success'and all(r['status']in('success','invalid','failed')for r in rows)
    status=('STAGE1_TERMINAL_WITH_HOST_REJECTIONS'if all_terminal and any(r['host_status']=='rejected'for r in rows)else
            'STAGE1_COMPLETE_REVIEW_PENDING'if runtime_status=='success'and all(r['status']=='success'for r in rows)else'INCOMPLETE_OR_INVALID')
    pairs=[]
    for packet in plan['packets']:
        cells={r['arm']:r for r in rows if r['packet_id']==packet['id']}
        pairs.append({'packet_id':packet['id'],'category':packet.get('category'),'reference':packet.get('reference'),
                      'cells':cells,'review_status':'PENDING_MANUAL_SOURCE_REVIEW'})
    return {'version':VERSION,'run_id':plan['run_id'],'status':status,
        'rows':rows,'controller_admissions':len(admitted),'known_input_tokens':sum(count(r['input_tokens'])or 0 for r in admitted),
        'known_output_tokens':sum(count(r['output_tokens'])or 0 for r in admitted),'known_provider_seconds':sum(count(r['provider_seconds'])or 0 for r in admitted),
        'unknown_usage_calls':sum(any(count(r[k])is None for k in('input_tokens','output_tokens','provider_seconds'))for r in admitted),
        'embedding_calls':0,'reranker_calls':0,'semantic_quality':'NOT_ASSESSED','stage2':plan['stage2'],
        'runtime_status':runtime_status,'runtime_observation':runtime_observation,
        'runtime_collection_seconds':count(runtime_receipt.get('elapsed_seconds')),
        'runtime_admissions':int((runtime/'admission.json').exists()),'review_tasks':pairs,
        'money_cost':None,'GPU_billed_seconds':None,'native_full_catalog':True,
        'limitations':['Source-only native fixture; no retrieval/candidate confirmation measured.',
                       'Alternative read/skip/close actions are not an accepted source decision.',
                       'Reviewer references are held out hypotheses, not gold; correlated packets are not independent samples.']}
