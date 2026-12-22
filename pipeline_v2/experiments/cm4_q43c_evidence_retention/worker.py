"""Instrument historical calls before freeze; never modifies historical files."""
import json,sys,socket,runpy,os,traceback,time,hashlib,importlib.util
from copy import deepcopy
from pathlib import Path
specpath=Path(sys.argv[1]);output=Path(sys.argv[2]);spec=json.loads(specpath.read_text(encoding='utf-8-sig'));root=Path(spec['fixture_root']);arm=spec.get('arm','B_Q43B');trace=[]
def write(p,v):Path(p).write_text(json.dumps(v,sort_keys=True,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
def deny(*args,**kwargs):raise RuntimeError('Q43C_NETWORK_FORBIDDEN')
socket.socket.connect=deny;socket.socket.connect_ex=deny;socket.create_connection=deny;socket.getaddrinfo=deny
sys.path.insert(0,spec['code_view'])
from pipeline_v2.experiments.context_manager_v2 import passage_review
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.agent_harness.contracts import fingerprint
original=json.loads((Path(spec['pilot_root'])/'attempts'/spec['attempt_id']/'prepared.json').read_text(encoding='utf-8-sig'))
request=json.loads(Path(spec['q43_request_path']).read_text(encoding='utf-8-sig'))
def rows(value):
    if isinstance(value,dict):
        if all(k in value for k in ('case_id','span_bytes')):
            row={k:value[k] for k in ('case_id','source_hash','span_bytes','ref') if k in value}
            if 'provenance' in value:row['source_label']=value['provenance'].get('source_label')
            if 'source_hash' not in row:
                hashes={r['source_hash'] for r in original['manifest']['excerpts'] if r['case_id']==row['case_id']}
                if len(hashes)==1:row['source_hash']=next(iter(hashes));row['source_hash_proof']='UNIQUE_CANONICAL_CASE_BINDING'
            return [row]
        return [r for k,v in value.items() if k in ('excerpts','rows','windows','query_case','candidate_case') for r in rows(v)]
    if isinstance(value,(list,tuple)):return [r for v in value for r in rows(v)]
    return []
def record(stage,value,**extra):trace.append(dict(stage=stage,source_rows=rows(value),**extra))
def guard_retained(engine,records,stage):
    if arm!='C_RETAIN' or ((engine.context().get('passage_session') or {}).get('extra_target') or {}).get('span_bytes')!=spec.get('expected_offered_span'):return
    try:verified=retention.verified_rows(required,records,engine.store.raw_reader)
    except ValueError as error:raise RetentionConflict(str(error)) from error
    check=coverage.compare(required,verified);record(stage,verified,coverage=check)
    if not check['preserved']:raise RetentionConflict('Required source evidence missing before native freeze/admission')
orig_capture=passage_review._capture_comparison_context
def capture(engine,query,local,case,manifest):
    record('comparison_capture_before',local.get('comparison_context',{}))
    value=orig_capture(engine,query,local,case,manifest)
    record('comparison_capture_after',local.get('comparison_context',{}))
    return value
passage_review._capture_comparison_context=capture
orig_comparison=passage_review._comparison_rows
def comparison(engine,query,local,case,*,include_active=False):
    record('comparison_state',local.get('comparison_context',{}),active=local.get('extra_target'))
    value=orig_comparison(engine,query,local,case,include_active=include_active)
    record('comparison_selection_original',value,include_active=include_active)
    if arm in ('C_RETAIN','C_COMPARISON_INCLUDE_ACTIVE') and not include_active:
        draft=local.get('review_evidence',{});binding=draft.get('binding',{});windows=(local.get('comparison_context') or {}).get('windows',{})
        selected={ref for refs in draft.get('roles',{}).values() for ref in refs};state=engine.state()
        eligible=bool(selected) and binding.get('candidate_id')==case and binding.get('need_id')==request['scope']['need_id'] and binding.get('query_source_hash')==request['source']['source_hash'] and binding.get('query_id')==query['query_id'] and binding.get('query_case_id')==engine.harness.identity.query_id
        for window in windows.values():
            active=local.get('extra_target')
            if not active or active.get('case_id')!=window['case_id']:continue
            pieces=[tuple(window['span_bytes'])]
            for ref in selected:
                row=state.catalog.get(ref)
                if not row or row['case_id']!=window['case_id'] or row['source_hash']!=window['source_hash']:continue
                a,b=row['span_bytes'];pieces=[(x,y) for lo,hi in pieces for x,y in ((lo,min(hi,a)),(max(lo,b),hi)) if x<y]
            eligible=eligible and not pieces
        if eligible:
            value=orig_comparison(engine,query,local,case,include_active=True)
            record('comparison_selection_experimental_include_active',value,policy='EXPLICIT_SELECTED_RECEIVED_COMPARISON_ONLY')
        else:record('comparison_selection_retention_not_authorized',value)

    return value
passage_review._comparison_rows=comparison
orig_compile=passage_review.compile_view
def compile_view(*args,**kwargs):
    if arm=='C_RETAIN':
        preview=list(args);preview[2]=deepcopy(args[2])
        passage_review._comparison_rows=orig_comparison
        try:prior=orig_compile(*preview,**kwargs);record('C_NATIVE_RETAIN_ONLY_PREVIEW',prior[3])
        finally:passage_review._comparison_rows=comparison
    value=orig_compile(*args,**kwargs);guard_retained(args[0],value[3],'C_compile_pre_freeze_guard');record('compile_view_pre_fit',value[3],byte_limit=args[4] if len(args)>4 else kwargs.get('byte_limit'));return value
passage_review.compile_view=compile_view
for method_name in ('_project_model_view','_fit_review_payload'):
    if not hasattr(Engine,method_name):continue
    original_method=getattr(Engine,method_name)
    def make_trace(name,method):
        def traced(self,*args,**kwargs):
            if args:record(name+'_entry',args[0])
            value=method(self,*args,**kwargs)
            record(name+'_exit',value[0] if isinstance(value,tuple) else value)
            if name=='_fit_review_payload':guard_retained(self,value[0]['excerpts'],'C_native_fit_pre_freeze_guard')
            return value
        return traced
    setattr(Engine,method_name,make_trace(method_name,original_method))
orig_pack=Engine._pack_payload
def pack(self,*args,**kwargs):
    record('pre_projection_serialization',args[0]);value=orig_pack(self,*args,**kwargs);record('post_projection_serialization',value[0]);return value
Engine._pack_payload=pack
pressure=[];pressure_done=False;contract_checks={};contract_done=False;gate_checks={};gate_done=False
class RetentionConflict(ValueError):pass
coverage_spec=importlib.util.spec_from_file_location('q43c_coverage',Path(__file__).with_name('coverage.py'));coverage=importlib.util.module_from_spec(coverage_spec);coverage_spec.loader.exec_module(coverage)
retention_spec=importlib.util.spec_from_file_location('q43c_retention',Path(__file__).with_name('retention.py'));retention=importlib.util.module_from_spec(retention_spec);retention_spec.loader.exec_module(retention)
required=original['manifest']['excerpts']+[dict(case_id=request['source']['case_id'],source_hash=request['source']['source_hash'],span_bytes=spec['expected_offered_span'],ref='required_new_offer')]
orig_prepare=Engine.prepare
def prepare(self,*args,**kwargs):
    global pressure_done,contract_done,gate_done
    if arm=='C_RETAIN' and kwargs.get('admit',True) and ((self.context().get('passage_session') or {}).get('extra_target') or {}).get('span_bytes')==spec.get('expected_offered_span'):
        preflight=orig_prepare(self,admit=False);check=coverage.compare(required,preflight['manifest']['excerpts'])
        if not check['preserved']:raise RetentionConflict('Protected evidence conflict before admission')
    if not contract_done:
        contract_done=True
        from pipeline_v2.experiments.context_manager_v2 import evidence_packet,query_review
        state=self.state();context=self.context();query=query_review.active(self._events(),context);local=context.get('passage_session',{});case=local.get('candidate_id')
        packet=evidence_packet.draft(self,deepcopy(local),query,case)
        candidates=[(ref,row) for ref,row in state.current_records.items() if ref in state.delivered and row['case_id']==self.harness.identity.query_id]
        if candidates:
            ref,row=candidates[0];base={'a_refs':[ref],'b_identity_refs':[],'b_rule_refs':[]};allowed=deepcopy(base)
            for label in ('valid_control','noncurrent','unreceived','wrong_source_hash','wrong_role','stale_ref'):
                value_copy=deepcopy(packet);value_copy['roles']={role:[] for role in evidence_packet.ROLES};roles=deepcopy(base);current=deepcopy(state.current_records);received=set(state.delivered);permitted=deepcopy(allowed)
                if label=='noncurrent':current={}
                if label=='unreceived':received=set()
                if label=='wrong_source_hash':current[ref]['source_hash']='0'*64
                if label=='wrong_role':roles={'a_refs':[],'b_identity_refs':[],'b_rule_refs':[ref]};permitted=deepcopy(roles)
                if label=='stale_ref':roles['a_refs']=['missing'];permitted=deepcopy(roles)
                try:evidence_packet.replace(value_copy,roles,current,state.catalog,received,permitted);contract_checks[label]='ACCEPTED'
                except BaseException as error:contract_checks[label]='REJECTED_'+type(error).__name__
        else:contract_checks['status']='UNKNOWN_NO_RECEIVED_CURRENT_QUERY_REF'
    record('catalog_before_prepare',list(self.state().catalog.values()))
    value=orig_prepare(self,*args,**kwargs)
    if value.get('status')=='ready':record('native_prepared_after_fit',value['manifest']['excerpts'],admit=kwargs.get('admit',True),input_tokens=value.get('input_tokens'))
    if arm=='C_RETAIN' and ((self.context().get('passage_session') or {}).get('extra_target') or {}).get('span_bytes')==spec.get('expected_offered_span') and value.get('status')=='ready':
        check=coverage.compare(required,value['manifest']['excerpts']);record('required_coverage_guard',[],coverage=check)
        if not check['preserved']:raise RetentionConflict('Protected baseline plus full offered window cannot coexist; no next request admitted')
    if not gate_done and ((self.context().get('passage_session') or {}).get('extra_target') or {}).get('span_bytes')==spec.get('expected_offered_span') and value.get('status')=='ready':
        gate_done=True;head=fingerprint(self._events());draft=deepcopy((self.context().get('passage_session') or {}).get('review_evidence'))
        if draft:
            from pipeline_v2.experiments.context_manager_v2 import evidence_packet
            gate_checks['scope']='CLONED_DRAFT_READINESS_NOT_FULL_SOURCE_GATE_OR_VERDICT'
            try:evidence_packet.require_ready(deepcopy(draft));gate_checks['unrefreshed_draft']='ACCEPTED'
            except BaseException as error:gate_checks['unrefreshed_draft']='REJECTED_'+type(error).__name__
            refreshed=deepcopy(draft);evidence_packet.refresh(refreshed,lambda case,digest:passage_review.delivered(self,case,digest))
            gate_checks['refreshed_read_request_statuses']=[r['status'] for r in refreshed['read_requests']]
            try:evidence_packet.require_ready(deepcopy(refreshed),ready=True,missing_reason='Isolated fixture readiness assertion only.');gate_checks['native_received_fixture_ready']='ACCEPTED_CLONED_MODEL_ASSERTION'
            except BaseException as error:gate_checks['native_received_fixture_ready']='REJECTED_'+type(error).__name__
            try:evidence_packet.require_ready(deepcopy(refreshed),ready=False);gate_checks['model_not_ready']='FAILED_ACCEPTED'
            except BaseException as error:gate_checks['model_not_ready']='REJECTED_'+type(error).__name__
            missing=deepcopy(draft)
            for row in missing['read_requests']:row['status']='pending'
            evidence_packet.refresh(missing,lambda case,digest:[])
            try:evidence_packet.require_ready(missing,ready=True);gate_checks['missing_delivery_proof']='FAILED_ACCEPTED'
            except BaseException as error:gate_checks['missing_delivery_proof']='REJECTED_'+type(error).__name__
        else:gate_checks['status']='UNKNOWN_NO_DRAFT'
        if fingerprint(self._events())!=head:raise ValueError('Cloned readiness check mutated ledger')
    if arm in ('B_Q43B','C_RETAIN') and not pressure_done and kwargs.get('admit') is False and ((self.context().get('passage_session') or {}).get('extra_target') or {}).get('span_bytes')==spec.get('expected_offered_span'):
        pressure_done=True;before=fingerprint(self._events());case=request['source']['case_id'];sourcehash=request['source']['source_hash'];target=spec['expected_offered_span']
        def edge_probe(size):
            started=time.perf_counter();cpu=time.process_time()
            try:
                edge=orig_prepare(self,admit=False,progress_warning='ISOLATED FIXTURE PRESSURE NO SEMANTIC ASSERTION. '+('pad '*((size+3)//4)))
                if edge.get('status')!='ready':item=dict(padding_bytes=size,status='NATIVE_UNFIT',native_status=edge.get('status'),detail=edge.get('reason'))
                else:
                    intervals=[row['span_bytes'] for row in edge['manifest']['excerpts'] if row['case_id']==case and row['source_hash']==sourcehash]
                    covered=[]
                    for lo,hi in intervals:
                        a,b=max(lo,target[0]),min(hi,target[1])
                        if a<b:covered.append([a,b])
                    missing=coverage.compare([dict(case_id=case,source_hash=sourcehash,span_bytes=target)],edge['manifest']['excerpts'])['missing_unique_bytes']
                    item=dict(padding_bytes=size,status='NATIVE_FITTED_FULL_TARGET' if missing==0 else 'NATIVE_FITTED_PARTIAL_TARGET' if missing<target[1]-target[0] else 'NATIVE_FITTED_TARGET_ABSENT',target_visible_spans=covered,missing_target_bytes=missing,input_tokens=edge['input_tokens'])
            except BaseException as error:item=dict(padding_bytes=size,status='NATIVE_UNFIT_OR_CONFLICT',error=type(error).__name__,detail=str(error))
            item.update(wall_seconds=time.perf_counter()-started,cpu_seconds=time.process_time()-cpu);pressure.append(item)
            if fingerprint(self._events())!=before:raise ValueError('Pressure preflight mutated ledger')
            return item
        lower=0;upper=None
        for size in (2000,8000,16000,24000,32000,48000):
            item=edge_probe(size)
            if item['status']=='NATIVE_FITTED_FULL_TARGET':lower=size
            elif upper is None:upper=size
        if upper is not None:
            # Deterministic boundary refinement, independent of case IDs/labels.
            lower=max((p['padding_bytes'] for p in pressure if p['padding_bytes']<upper and p['status']=='NATIVE_FITTED_FULL_TARGET'),default=0)
            for unused in range(9):
                if upper-lower<=4:break
                size=((lower+upper)//8)*4
                if size<=lower:size=lower+4
                item=edge_probe(size)
                if item['status']=='NATIVE_FITTED_FULL_TARGET':lower=size
                else:upper=size
        record('pressure_fixtures_complete',[],fixtures=pressure)
    return value
Engine.prepare=prepare
if arm in ('C_RETAIN','C_COMPARISON_INCLUDE_ACTIVE'):
    queryrefs=[r['ref'] for r in original['payload']['excerpts'] if r['case_id']==request['scope']['query_case_id']]
    candidaterefs=[r['ref'] for r in original['payload']['excerpts'] if r['case_id']==request['scope']['candidate_case_id']]
    spec['read_action']['args']['retain_evidence']=dict(a_refs=queryrefs,b_identity_refs=candidaterefs,b_rule_refs=candidaterefs)
    specpath.write_text(json.dumps(spec,ensure_ascii=False,indent=2),encoding='utf-8')
# Existing Q43b worker executes pinned native lifecycle on this new isolated root.
# Its source remains an immutable dependency and its HTTP boundary stays fenced.
worker=Path(__file__).parents[1]/'cm4_q43b_native_read/worker.py'
try:
    if arm in ('A_ORIGINAL','D_REUSE'):
        # Run baseline through native factory but forbid modeled extra read.
        spec['locator_authorized']=False;write(specpath,spec)
    runpy.run_path(str(worker),run_name='__main__')
finally:
    record('original_frozen_alias_binding',original['manifest']['excerpts'],wire_aliases=original['manifest']['wire_aliases'])
    folder=root/'native_fixture'
    for name,stage in [('NEXT_PREPARED.json','final_serialized_next'),('MODELED_READ_RECEIPT.json','modeled_read_native_receipt'),('NEXT_REQUEST_RECEIPT.json','next_native_receipt'),('SERIALIZED_PROVIDER_BODIES.json','http_serialization')]:
        path=folder/name
        if path.exists():
            data=json.loads(path.read_text(encoding='utf-8-sig'))
            record(stage,data if stage=='final_serialized_next' else [],artifact=name,artifact_sha256=hashlib.sha256(path.read_bytes()).hexdigest())
    write(root/'RETENTION_TRACE.json',trace)
    if output.exists():
        result=json.loads(output.read_text(encoding='utf-8-sig'));result['retention_arm']=arm;result['trace_sha256']=fingerprint(trace);result['pressure_probes']=pressure;result['native_retention_contract_checks']=contract_checks;result['cloned_readiness_checks']=gate_checks;result['experimental_wrapper_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest()
        if (result.get('blocker') or {}).get('type')=='RetentionConflict':result['status']='EXPLICIT_PROTECTED_EVIDENCE_CONFLICT_NO_NEXT_ADMISSION'
        if arm=='A_ORIGINAL':result['status']='A_ORIGINAL_NATIVE_BASELINE_PARITY_NO_EXTRA_HTTP' if result.get('layers',{}).get('baseline_payload')=='VERIFIED' else result['status']
        if arm=='D_REUSE':
            decision=retention.reuse_check(original,required[-1],coverage.compare);result['direct_reuse']=decision
            result['status']='D_REUSE_AVAILABLE_ORIGINAL_REQUEST' if decision['available'] else 'D_REUSE_NOT_AVAILABLE_NO_EXTRA_HTTP'
        if arm in ('C_RETAIN','C_COMPARISON_INCLUDE_ACTIVE'):
            checks=[r['coverage'] for r in trace if r['stage']=='required_coverage_guard']
            result['protected_evidence_status']='ALL_REQUIRED_SOURCE_BYTES_PRESERVED' if checks and all(c['preserved'] for c in checks) else 'EXPLICIT_CONFLICT_OR_UNPROVEN_REQUIRED_EVIDENCE'
        write(output,result)
