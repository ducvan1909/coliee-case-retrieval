"""Runs only in the verified historical code subprocess, globally network fenced."""
import sys,json,os,socket,sqlite3,traceback,time,faulthandler
from pathlib import Path
spec=json.loads(Path(sys.argv[1]).read_text(encoding='utf-8-sig'));output=Path(sys.argv[2]);sys.path.insert(0,spec['code_view'])
blocked=[]
def deny(*a,**k):
    blocked.append('SOCKET_ATTEMPT');raise RuntimeError('Q43B_NETWORK_FORBIDDEN')
socket.socket.connect=deny;socket.socket.connect_ex=deny;socket.create_connection=deny;socket.getaddrinfo=deny
os.environ['OPENROUTER_API_KEY']='Q43B_ISOLATED_FAKE_KEY'
result={'status':'UNKNOWN','layers':{},'http_mock_calls':0,'real_network_calls':0,'delivery':'UNKNOWN','cite_authority':'UNKNOWN','exact_fitter':'UNKNOWN'}
def read(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def write(path,value):Path(path).write_text(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
started_wall=time.perf_counter();started_cpu=time.process_time();stage_timings=[]
def measured(label,callback):
    wall=time.perf_counter();cpu=time.process_time()
    try:return callback()
    finally:stage_timings.append({'stage':label,'wall_seconds':time.perf_counter()-wall,'cpu_seconds':time.process_time()-cpu})
stackfile=(Path(spec['fixture_root'])/'WORKER_STACKS.log').open('w',encoding='utf-8');faulthandler.dump_traceback_later(30,repeat=True,file=stackfile)
def progress(stage):write(Path(spec['fixture_root'])/'PROGRESS.json',{'stage':stage,'elapsed_wall':time.perf_counter()-started_wall})
try:
    progress('IMPORT_VERIFIED_NATIVE')
    import requests
    from requests import Response
    from pipeline_v2.agent_harness.contracts import fingerprint
    from pipeline_v2.agent_harness.ledger import Ledger
    from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pilot import native_factory,native
    pilot=Path(spec['pilot_root']);session_dir=pilot/'sessions'/spec['session_id'];attempt=pilot/'attempts'/spec['attempt_id']
    prior=read(attempt/'prior_events.json');events=prior['events'];prepared_original=read(attempt/'prepared.json');admission_original=read(attempt/'admission.json')
    plan=read(session_dir/'PLAN.json');mapping=read(session_dir/'mapping.json');observation=read(session_dir/'observation.json')
    manifest=read(pilot/'MANIFEST.json');session=next(s for s in manifest['sessions'] if s['session_id']==spec['session_id'])
    if session['scope']['query_case_id']!=plan['query_id']:raise ValueError('Session/plan scope mismatch')
    frozen=read(spec['q43_request_path'])
    for key in ('query_case_id','need_id','search_query_id'):
        if session['scope'][key]!=frozen['scope'][key]:raise ValueError('Q43 request/native scope mismatch')
    if session['variant']!=frozen['scope']['variant'] or frozen['scope']['session_id']!=spec['session_id'] or frozen['scope']['cutoff_seq']!=admission_original['seq']:raise ValueError('Variant/session/cutoff differs')
    directory=Path(spec['fixture_root'])/'native_fixture';directory.mkdir()
    write(directory/'mapping.json',mapping);write(directory/'PLAN.json',plan)
    (directory/'prefix.jsonl').write_text(''.join(json.dumps(e,ensure_ascii=False)+'\n' for e in events),encoding='utf-8')
    with Ledger(directory/'native').writer() as db:
        for event in events:db.execute('INSERT INTO events(seq,record) VALUES (?,?)',(event['seq'],json.dumps({k:v for k,v in event.items() if k!='seq'},ensure_ascii=False)))
        db.commit()
    # Session.send is the actual requests boundary after native body serialization.
    captured=[];expected_http={}
    def http_mock(self,request,**kwargs):
        if not spec.get('locator_authorized'):raise RuntimeError('No authorized offered read')
        body=json.loads(request.body)
        if request.method!='POST' or request.url!=expected_http.get('url') or body!=expected_http.get('body'):
            blocked.append('UNEXPECTED_HTTP');raise RuntimeError('Q43B_UNEXPECTED_HTTP_BOUNDARY')
        captured.append(body);result['http_mock_calls']+=1
        response=Response();response.status_code=200;response.headers['Content-Type']='application/json';response.request=request;response.url=request.url
        response._content=json.dumps({'id':'q43b-fixture-response-'+str(len(captured)),'provider':body['provider']['only'][0],'model':body['model'],'choices':[{'index':0,'message':{'role':'assistant','content':json.dumps(expected_http['action'])},'finish_reason':'stop'}],'usage':{'prompt_tokens':expected_http['tokens'],'completion_tokens':expected_http['output_tokens'],'total_tokens':expected_http['tokens']+expected_http['output_tokens'],'cost':0}}).encode()
        return response
    requests.Session.send=http_mock
    progress('NATIVE_FACTORY_BUILD')
    with native_factory.build(Path(spec['assets_root']),directory,plan,session,observation) as (engine,transport):
        if transport.tokenizer_fingerprint!=admission_original['cm_prompt_spec']['tokenizer_fingerprint']:raise ValueError('Native tokenizer fingerprint differs')
        progress('NATIVE_ENGINE_PREPARE_BASELINE')
        baseline=measured('baseline_native_prepare',lambda:engine.prepare(admit=False))
        write(directory/'BASELINE_PREPARED.json',baseline)
        result['layers']['baseline_payload']='VERIFIED' if fingerprint(baseline['payload'])==prepared_original['manifest']['payload_sha256'] else 'UNKNOWN_DIFFERENT_PREDECISION_PAYLOAD'
        result['baseline_input_tokens']=baseline.get('input_tokens');result['baseline_payload_sha256']=fingerprint(baseline['payload'])
        result['baseline_expected_payload_sha256']=prepared_original['manifest']['payload_sha256']
        result['exact_fitter']='VERIFIED_NATIVE_ENGINE_PREPARE';result['tokenizer_fingerprint']=transport.tokenizer_fingerprint
        if result['layers']['baseline_payload']!='VERIFIED':raise ValueError('Native baseline reconstruction differs; counterfactual blocked')
        if not spec.get('locator_authorized'):
            result['status']='NATIVE_BASELINE_VERIFIED_NO_AUTHORIZED_TARGET'
        else:
            action=spec['read_action'];options=baseline['payload'].get('m6',{}).get('reading_options',{})
            option=options.get(action['args']['target_ref'],{})
            tools=[t for t in baseline['payload']['available_tools'] if t['name']==action['action']]
            if len(tools)!=1 or action['args']['target_ref'] not in tools[0]['parameters'].get('properties',{}).get('target_ref',{}).get('enum',[]) or option.get('case_id')!=frozen['source']['case_id'] or option.get('span_bytes')!=spec['expected_offered_span']:raise ValueError('Read not in exact frozen tool/window offer')
            progress('ADMIT_MODELED_READ')
            admitted=measured('modeled_read_native_admit',lambda:engine.prepare(admit=True))
            if any(admitted[k]!=baseline[k] for k in ('payload','input_tokens')) or admitted['manifest']['schema']!=baseline['manifest']['schema']:raise ValueError('Preflight/admitted state differs')
            def send_commit(current,modeled_action,label):
                frozen_spec=current['manifest'].get('cm_prompt_spec')
                body=json.dumps(current['payload'],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()
                if frozen_spec:
                    prompt,count=transport.verify_frozen_request(body,current['manifest']['schema'],frozen_spec);cap=frozen_spec['output_token_cap']
                else:prompt,cap=transport._request(body);count=transport._count_prompt(prompt)
                expected_http.update(action=modeled_action,tokens=count,output_tokens=transport._count_prompt(json.dumps(modeled_action)),url=transport.api['base_url']+'/chat/completions',body=transport._request_body(prompt,current['manifest']['schema'],cap))
                progress('HTTP_MOCK_'+label)
                reply=measured(label+'_native_transport_http_mock',lambda:transport.send_frozen(body,current['request_id'],current['manifest']['schema'],frozen_spec) if frozen_spec else transport.send_structured(body,current['request_id'],current['manifest']['schema']))
                receipt=dict(request_id=current['request_id'],action=reply.action,input_tokens=reply.input_tokens,output_tokens=reply.output_tokens,latency_ms=reply.latency_ms,metadata=transport.receipts[-1])
                measured(label+'_native_receipt_validate',lambda:native._validate_receipt(receipt,current['request_id'],manifest))
                measured(label+'_native_commit',lambda:native._commit(engine,receipt));write(directory/(label+'_RECEIPT.json'),receipt)
                return receipt
            receipt=send_commit(admitted,spec['read_action'],'MODELED_READ')
            next_request=measured('next_native_prepare',lambda:engine.prepare(admit=False));write(directory/'NEXT_PREPARED.json',next_request)
            from copy import deepcopy
            negative={}
            edge_events=fingerprint(engine._events());edge_http=result['http_mock_calls']
            try:
                measured('native_input_policy_low_cap_fixture',lambda:engine.input_policy.prepare(deepcopy(next_request['payload']),deepcopy(next_request['manifest']['schema']),max_payload_tokens=1))
                result['native_low_cap_edge']='UNKNOWN_NO_BUDGET_REJECTION'
            except Exception as edge_error:
                result['native_low_cap_edge']='VERIFIED_NATIVE_PROMPT_BUDGET_EXCEEDED_SEPARATE_CAP_FIXTURE' if type(edge_error).__name__=='PromptBudgetExceeded' else 'UNKNOWN_'+type(edge_error).__name__
            if fingerprint(engine._events())!=edge_events or result['http_mock_calls']!=edge_http:raise ValueError('Read-only budget fixture mutated native state or sent HTTP')
            target_indices=[i for i,row in enumerate(next_request['payload']['excerpts']) if row['case_id']==frozen['source']['case_id'] and row['span_bytes']==spec['expected_offered_span']]
            if len(target_indices)!=1:raise ValueError('Exact offered target is not uniquely present after native fit')
            target_index=target_indices[0]
            for label in ('payload_tamper','partial_excerpt_cut','full_excerpt_drop','wrong_source_case'):
                changed=deepcopy(next_request['payload'])
                if label=='payload_tamper':changed['query_id']='invalid-fixture-scope'
                elif label=='wrong_source_case':changed['excerpts'][target_index]['case_id']='999999.txt'
                elif label=='partial_excerpt_cut':changed['excerpts'][target_index]['text']=changed['excerpts'][target_index]['text'][:-1]
                else:changed['excerpts'].pop(target_index)
                try:transport.verify_frozen_request(json.dumps(changed,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode(),next_request['manifest']['schema'],next_request['manifest']['cm_prompt_spec']);negative[label]='FAILED_ACCEPTED'
                except Exception:negative[label]='REJECTED_BEFORE_HTTP'
            try:engine.reply('0'*64,action=spec['read_action']);negative['stale_receipt']='FAILED_ACCEPTED'
            except BaseException:negative['stale_receipt']='REJECTED_BEFORE_COMMIT'
            bad_receipt=dict(receipt,metadata=dict(receipt['metadata'],request_id='0'*64))
            try:native._validate_receipt(bad_receipt,admitted['request_id'],manifest);negative['stale_transport_receipt']='FAILED_ACCEPTED'
            except BaseException:negative['stale_transport_receipt']='REJECTED_NATIVE_RECEIPT_VALIDATOR'
            for label,changed_schema in [('missing_schema_proof',{})]:
                try:transport.verify_frozen_request(json.dumps(next_request['payload'],ensure_ascii=False,sort_keys=True,separators=(',',':')).encode(),changed_schema,next_request['manifest']['cm_prompt_spec']);negative[label]='FAILED_ACCEPTED'
                except BaseException:negative[label]='REJECTED_BEFORE_HTTP'
            result['negative_checks']=negative
            result['actual_native_fitter_cut_edge']='UNKNOWN_NOT_EXERCISED_AT_HISTORICAL_CAP;POST_FREEZE_MUTATION_IS_NOT_FITTER_TRUNCATION'
            target_refs=[next_request['payload']['excerpts'][target_index]['ref']]
            branches=[branch for branch in next_request['manifest']['schema'].get('anyOf',[]) if branch.get('properties',{}).get('action',{}).get('const')=='conclude_candidate']
            permission=[]
            for branch in branches:
                properties=branch['properties']['args']['properties']
                refs=properties.get('a_refs',{}).get('items',{}).get('enum',[])
                if all(ref in refs for ref in target_refs):permission.extend(properties.get('citation_relation',{}).get('enum',[]))
            result['cite_authority']='FROZEN_RESPONSE_SCHEMA_QUERY_REF_ELIGIBLE_NOT_GATE_OR_VERDICT' if permission else 'UNKNOWN_MISSING_SCHEMA_QUERY_ROLE'
            result['cite_schema_relations']=permission
            result['target_wire_refs']=target_refs
            result['pre_next_packet_readiness']=(next_request['manifest']['context'].get('passage_session') or {}).get('review_evidence')
            result.update(status='NATIVE_HTTP_MOCK_COMMITTED',delivery='UNKNOWN_NEXT_RECEIPT_NOT_COMMITTED',next_input_tokens=next_request['input_tokens'],additional_requests=1)
            result['input_token_scope']='FULL_NATIVE_SERIALIZED_REQUEST_PINNED_RENDERER'
            result['input_token_total_read_plus_next']=admitted['input_tokens']+next_request['input_tokens']
            result['input_token_delta_vs_original_one_request']=result['input_token_total_read_plus_next']-baseline['input_tokens']
            result['provider_usage_classification']='SIMULATED_LOCAL_USAGE_NOT_PROVIDER'
            safe=None
            for tool in next_request['payload'].get('available_tools',[]):
                if tool['name']=='read_query_citation_context':
                    for alias in tool['parameters'].get('properties',{}).get('target_ref',{}).get('enum',[]):
                        offer=next_request['payload'].get('m6',{}).get('reading_options',{}).get(alias,{})
                        if offer.get('case_id')==frozen['source']['case_id'] and offer.get('span_bytes')==spec['expected_offered_span']:safe={'action':tool['name'],'args':{'target_ref':alias}};break
                if safe:break
            if safe is None and any(t['name']=='return_to_candidates' for t in next_request['payload'].get('available_tools',[])):safe={'action':'return_to_candidates','args':{'reason':'Isolated mock evidence delivery boundary; no candidate verdict.'}}
            if safe:
                followup=measured('next_native_admit',lambda:engine.prepare(admit=True))
                if followup['payload']!=next_request['payload'] or followup['manifest']['schema']!=next_request['manifest']['schema'] or followup['input_tokens']!=next_request['input_tokens']:raise ValueError('Next request admission changed')
                next_receipt=send_commit(followup,safe,'NEXT_REQUEST')
                appended=engine._events()[len(events):]
                received=[e for e in appended if e['kind']=='request_result' and e.get('request_id')==followup['request_id'] and e.get('received_response') is True and e.get('status')=='success']
                admission_state=engine.state().requests[followup['request_id']]
                current_refs=set(admission_state['current_payload_source_refs'])
                records=[e for e in admission_state['excerpts'] if e['ref'] in current_refs and e['case_id']==frozen['source']['case_id'] and e['source_hash']==frozen['source']['source_hash']]
                lo,hi=spec['expected_offered_span'];pieces=[(lo,hi)]
                for row in records:
                    x,y=row['span_bytes'];pieces=[(a,b) for start,end in pieces for a,b in ((start,min(end,x)),(max(start,y),end)) if a<b]
                result['delivery']='VERIFIED_ISOLATED_NATIVE_RECEIVED_RESPONSE_AND_BOUND_COVERAGE' if received and not pieces and (engine.state().last_receipt or {}).get('status')=='success' and (engine.state().last_receipt or {}).get('request_id')==followup['request_id'] else 'UNKNOWN_PARTIAL_OR_MISSING_RECEIVED_COVERAGE'
                result['layers']['next_request_commit']='VERIFIED_ISOLATED_MOCK';result['next_delivery_request_id']=followup['request_id']
                write(directory/'POST_NEXT_CONTEXT.json',engine.context())
            else:result['layers']['next_request_commit']='UNKNOWN_NO_SAFE_OFFERED_MOCK_ACTION'
            result['layers']['native_commit']='VERIFIED_ISOLATED_MOCK';result['native_receipt_status']=(engine.state().last_receipt or {}).get('status')
            old={e['ref'] for e in prepared_original['manifest']['excerpts']};new={e['ref'] for e in next_request['manifest']['excerpts']}
            lost=[]
            for item in prepared_original['manifest']['excerpts']:
                pieces=[tuple(item['span_bytes'])]
                for kept in next_request['manifest']['excerpts']:
                    if kept['case_id']!=item['case_id'] or kept['source_hash']!=item['source_hash']:continue
                    x,y=kept['span_bytes'];pieces=[(a,b) for lo,hi in pieces for a,b in ((lo,min(hi,x)),(max(lo,y),hi)) if a<b]
                if pieces:lost.append({'case_id':item['case_id'],'source_hash':item['source_hash'],'old_ref':item['ref'],'lost_spans':pieces,'lost_bytes':sum(b-a for a,b in pieces)})
            result['old_source_spans_lost']=lost
            result['old_source_bytes_lost']=sum(r['lost_bytes'] for r in lost)
            result['old_refs_lost']=sorted(old-new);result['native_event_kinds']=[e['kind'] for e in engine._events()[len(events):]]
    write(directory/'SERIALIZED_PROVIDER_BODIES.json',captured)
except BaseException as error:
    result['blocker']={'type':type(error).__name__,'detail':str(error),'traceback':traceback.format_exc()[-5000:]}
faulthandler.cancel_dump_traceback_later();stackfile.close()
try:
    import psutil
    memory=psutil.Process().memory_info();result['child_rss_bytes']=memory.rss;result['child_peak_working_set_bytes']=getattr(memory,'peak_wset',None)
except ImportError:
    try:
        import importlib.util
        metrics_spec=importlib.util.spec_from_file_location('q43b_local_metrics',Path(__file__).with_name('metrics.py'));metrics=importlib.util.module_from_spec(metrics_spec);metrics_spec.loader.exec_module(metrics)
        result['child_rss_bytes'],result['child_peak_working_set_bytes']=metrics.process_memory();result['memory_method']='WINDOWS_GET_PROCESS_MEMORY_INFO'
    except (OSError,AttributeError):result['child_rss_bytes']='UNKNOWN_PROCESS_MEMORY_UNAVAILABLE'
result['stage_timings']=stage_timings
result.update(blocked_network_attempts=len(blocked),blocked_attempt_kinds=blocked,local_wall_seconds=time.perf_counter()-started_wall,local_cpu_seconds=time.process_time()-started_cpu)
write(output,result)
