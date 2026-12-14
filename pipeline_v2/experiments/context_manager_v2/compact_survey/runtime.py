"""E1 integration at existing CM4 admission, receipt and action boundaries."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
from dataclasses import asdict
from pipeline_v2.agent_harness.contracts import SourceExcerpt, WorkflowPaused, encode, fingerprint, HarnessError
from .. import source_gate, survey_policy, survey_completion
from pipeline_v2.experiments.context_manager_v1.core import require
from . import VERSION, CONTRACT
from . import state_machine
from .source_repr import prepare_source, union_intervals
from .planner import PlannerConfig, render_and_measure_batch, plan_batches
from .tokenizer_runtime import RuntimeTokenizer
from .evidence_gate import adapt_need_to_source_gate_row, adapt_negative_unit_to_source_gate_row

OPTION = {
    'version':VERSION,'contract':CONTRACT,'domain':'existing_domain',
    'granularity':'flat_sentence','planner':'hybrid_planner','overlap_mode':'on_demand',
    'overflow_policy':'hybrid','max_source_tokens_per_batch':3800,'soft_output_target':720,
    'max_input_tokens':8500,'max_output_tokens':1024,'context_tokens':12288,
    'allow_subspan':False,'allow_same_unit_continuation':True,
    'max_repairs_per_batch':2,'max_split_depth':6,'max_context_expansions_per_unit':2,
    'max_continuations_per_batch':6,
}

def validate_option(value):
    if value != OPTION:
        raise HarnessError('E1-Compact requires the exact versioned experimental configuration')
    return deepcopy(OPTION)

def validate_effective(configuration):
    models=configuration['models']
    if (configuration['policy']['max_input_tokens']!=8500
            or configuration['policy']['max_output_tokens']!=1024
            or models['controller']['context_tokens']!=12288
            or models['controller']['output_tokens']!=1024
            or models['embedding']['max_tokens']!=448):
        raise HarnessError('Effective model/token caps do not match fixed E1-Compact comparison conditions')

def enforce_isolation(root,directory,*,run_name=None):
    root=Path(root).resolve()
    directory=Path(directory).resolve()
    module_root=Path(__file__).resolve().parents[4]
    if root != module_root or not directory.is_relative_to(root/'cache'/'cm4-runs'):
        raise HarnessError('Compact survey writes must resolve inside the experimental worktree run root')
    git_file=root/'.git'
    if not git_file.is_file() or 'compact-survey' not in root.parts:
        raise HarnessError('Compact survey requires the isolated compact-survey Git worktree')
    gitdir_line=git_file.read_text(encoding='utf-8').strip()
    if not gitdir_line.startswith('gitdir: '):
        raise HarnessError('Compact survey requires a Git-linked worktree')
    gitdir=Path(gitdir_line[len('gitdir: '):])
    if not gitdir.is_absolute(): gitdir=root/gitdir
    if (gitdir.resolve()/'HEAD').read_text(encoding='utf-8').strip()!='ref: refs/heads/compact-survey':
        raise HarnessError('Compact survey requires branch compact-survey')
    if run_name is None:
        run_name=directory.relative_to(root/'cache'/'cm4-runs').parts[0]
    if not run_name.startswith('compact-survey-'):
        raise HarnessError('Compact survey run ID must start with compact-survey-')
    return directory

def _source(engine):
    raw=engine.store.raw_reader(engine.harness.identity.query_id)
    require(sha256(raw).hexdigest()==engine.harness.identity.query_source_hash,'Query case source hash changed')
    return prepare_source(raw,{'paragraphs':engine.harness.query_paragraphs},engine.harness.identity.query_id)

def _tokenizer(engine):
    transport=getattr(engine.input_policy,'transport',None)
    raw_tokenizer=getattr(transport,'_tokenizer',None)
    if raw_tokenizer is not None:
        count=lambda body:len(raw_tokenizer.encode(body.decode('utf-8'),add_special_tokens=False).ids)
    else:
        count=engine.harness.transport.count_tokens
    return RuntimeTokenizer(count,engine._embedding_query_budget)

def _state(engine,context,prepared):
    result=context.get('compact_survey')
    if result is None:
        require(not engine._state().requests and not context.get('source_gate'),
                'Compact survey cannot resume a legacy survey checkpoint')
        result=state_machine.initial_state(prepared)
    require(result['version']==VERSION and result['contract']==CONTRACT
        and result['source_sha256']==prepared.source_sha256
        and result['mapping_fingerprint']==prepared.mapping_fingerprint,
        'Compact survey checkpoint pins/source/version mismatch')
    return deepcopy(result)

def _descriptor(batch):
    return {'batch_id':batch.batch_id,'batch_index':batch.batch_index,
        'primary_unit_ids':batch.primary_unit_ids,
        'readonly_prev_ids':[u.source_unit_id for u in batch.readonly_prev_units],
        'readonly_next_ids':[u.source_unit_id for u in batch.readonly_next_units],
        'split_depth':batch.split_depth,'request_kind':batch.request_kind,
        'origin_batch_id':batch.origin_batch_id or batch.batch_id,
        'parent_batch_id':batch.parent_batch_id,'parent_request_id':batch.parent_request_id}

def _batch(prepared,tokenizer,desc,compact):
    ids=desc['primary_unit_ids']
    prior=[{'refs':n['source_refs'],'anc':n.get('anchor_quote'),'rq':n['retrieval_query']}
        for n in compact['accepted_needs'] if set(n['source_refs'])&set(ids)]
    batch=render_and_measure_batch(tokenizer=tokenizer,architecture='E',e_variant='E1_Compact',
        query_case_id=prepared.query_case_id,batch_id=desc['batch_id'],batch_index=desc['batch_index'],
        primary_units=[prepared.unit_by_id[k] for k in ids],
        readonly_prev_units=[prepared.unit_by_id[k] for k in desc.get('readonly_prev_ids',[])],
        readonly_next_units=[prepared.unit_by_id[k] for k in desc.get('readonly_next_ids',[])],
        split_depth=desc.get('split_depth',0),allow_same_unit_continuation=True,
        dynamic_state={'revision':compact['revision'],'previously_accepted_needs':prior},
        continuation_meta=compact.get('continuation'), recovery_feedback=compact.get('last_validation_error'))
    for key in ('request_kind','origin_batch_id','parent_batch_id','parent_request_id'):
        setattr(batch,key,desc.get(key,getattr(batch,key)))
    return batch


def prepare(engine,db,state,context,*,admit=True):
    prepared=_source(engine)
    tokenizer=_tokenizer(engine)
    compact=_state(engine,context,prepared)
    if compact['status']=='blocked':
        raise WorkflowPaused('PAUSED','compact_survey:'+str(compact['blocked_reason']))
    queue=compact['queue']
    if not queue:
        done=set(compact.get('completed_unit_ids',[]))
        remaining=[u for u in prepared.units if u.source_unit_id not in done]
        if not remaining:
            return {'status':'generation_paused','model_requests':0,'admitted':False,
                'diagnostic':{'code':'compact_survey_unassessed_bytes',**state_machine.readiness(compact,prepared)}}
        rate=None
        if compact['completed_batches']:
            rate=len(compact['accepted_needs'])/max(1,len(done))
        plan=plan_batches(prepared,tokenizer,PlannerConfig(),skip_unit_ids=done,observed_rate=rate)
        if plan.status!='PLANNED':
            return {'status':'unfit','reason':plan.blocked_reason,'model_requests':0,'admitted':False}
        desc=_descriptor(plan.batches[0])
        compact['planned_batches']=compact.get('planned_batches',0)+1
        desc.update(batch_id=f"B{compact['planned_batches']:03d}",batch_index=compact['planned_batches']-1)
        desc.update(lineage_id=desc['batch_id'],origin_batch_id=desc['batch_id'],
            request_kind='primary',repair_scope_id=desc['batch_id'])
        queue.append(desc)
    desc=queue[0]
    batch=_batch(prepared,tokenizer,desc,compact)
    payload={'max_output_tokens':1024,'compact_survey':batch.rendered_wire['user_content']}
    schema=batch.response_schema
    body=encode(payload)
    spec=None
    transport=getattr(engine.input_policy,'transport',None)
    if transport is not None:
        spec=transport.freeze_request(body,schema,instructions='Follow the E1-Compact survey instructions in the payload; return only the requested JSON.',
            profile_id=CONTRACT,policy_fingerprint=fingerprint(engine.compact_survey))
        tokens=spec['input_tokens']
    else:
        require(engine.execution_mode=='offline','Live compact requests require frozen inherited transport')
        tokens=engine.harness._count(body)
    if tokens>8500 or tokens+1024>12288:
        return {'status':'unfit','reason':'compact_final_payload_input_cap','model_requests':0,'admitted':False}
    rows=[SourceExcerpt(u.query_case_id,u.source_sha256,(u.byte_start,u.byte_end),u.text,u.original_text_sha256,
        {'extraction_method':CONTRACT,'source_unit_id':u.source_unit_id,'readonly':u.source_unit_id in batch.readonly_unit_ids}).to_record()
        for u in batch.all_exposed_units]
    context=deepcopy(context)
    context['compact_survey']=compact
    request_id=fingerprint([engine.harness.identity.run_id,'request',state.usage()['requests']+1])
    from ..engine import VERSION as ENGINE_VERSION, code_binding
    manifest={'version':ENGINE_VERSION,'request_id':request_id,'context':context,
        'schema':schema,'schema_sha256':fingerprint(schema),'handles':{},
        'source_revision':engine._runtime.prefix_sha256,'code_binding':code_binding(),
        'counter_binding':engine.counter_binding,'payload_sha256':sha256(body).hexdigest(),
        'coverage':[],'dispatch_m6':{},'wire_aliases':{},'excerpts':rows,
        'excerpts_sha256':fingerprint(rows),'compact_batch':desc,
        'compact_binding':fingerprint([engine.compact_survey,prepared.mapping_fingerprint]),
        **({'cm_prompt_spec':spec} if spec is not None else {})}
    if not admit:
        return {'status':'ready','input_tokens':tokens,'payload':payload,'manifest':manifest,'admitted':False}
    from pipeline_v2.experiments.context_manager_v1.core import write_once
    relative=f'manifests/{request_id}.json'
    write_once(engine.directory/relative,manifest)
    engine.harness._write(db,state,'request_admitted',request_id=request_id,retry_of=None,
        payload=body.decode('utf-8'),admitted_input_tokens=tokens,output_token_cap=1024,
        consumed_refs=[],remaining_excerpts=[],excerpts=rows,current_payload_source_refs=[r['ref'] for r in rows],
        cm_manifest_path=relative,cm_manifest_sha256=fingerprint(manifest),cm_context=context,
        cm_scripted_offline=engine.execution_mode=='offline',
        compact_request_kind=desc['request_kind'],
        compact_origin_batch_id=desc['origin_batch_id'],compact_parent_batch_id=desc.get('parent_batch_id'),
        compact_parent_request_id=desc.get('parent_request_id'),
        **({'cm_prompt_spec':spec} if spec is not None else {}))
    return {'status':'ready','request_id':request_id,'input_tokens':tokens,
        'payload':payload,'manifest':deepcopy(manifest),'model_requests':0}

def _recorded_rows(engine,state,outcome,prepared,tokenizer,revision):
    rows=[]
    for need in outcome.resolved_needs:
        rows.append(adapt_need_to_source_gate_row(need,prepared,tokenizer,
            decision_revision=revision,provenance_kind='model_e1_compact'))
    for ref in outcome.coverage_summary['no_search_needed_ids']:
        rows.append(adapt_negative_unit_to_source_gate_row(ref,prepared,
            decision_revision=revision,provenance_kind='model_e1_compact_explicit_negative'))
    catalog=dict(state.catalog)
    if state.in_flight is not None:
        for record in state.in_flight.get('excerpts',[]):
            catalog.setdefault(record['ref'],record)
    def recorded(span):
        matches=[record for record in catalog.values()
            if record['case_id']==prepared.query_case_id and record['source_hash']==prepared.source_sha256
            and record['span_bytes'][0]<=span[0]<span[1]<=record['span_bytes'][1]]
        require(bool(matches),'Compact survey evidence has no recorded canonical source excerpt')
        record=max(matches,key=lambda r:r['span_bytes'][1]-r['span_bytes'][0])
        engine.store.verify(record)
        return record['ref']
    for key,row in rows:
        row['source_ref']=recorded(row['visible_span_bytes'])
        if row.get('proposition'):
            row['proposition']['source_ref']=recorded(row['proposition']['span_bytes'])
        for support in row['a_supports']:
            support['source_ref']=recorded(support['span_bytes'])
        parent=next(p for p in engine.harness.query_paragraphs if p['handle']==row['paragraph_handle'])
        row['paragraph']={'source_ref':row['source_ref'],'source_hash':row['source_hash'],
            'paragraph_handle':row['paragraph_handle'],'span_bytes':list(row['paragraph_span_bytes']),
            'paragraph_span_bytes':list(parent['span_bytes']),
            'paragraph_coverage':'full' if row['paragraph_span_bytes']==list(parent['span_bytes']) else 'partial'}
        row['requested_args']={'decision':'search_needed' if row['proposed_decision']=='search_needed' else 'no_search_needed',
            'attribution':row['attribution'],'reason_code':row['reason_code'],
            'context_complete':row['context_complete']}
        if row['proposed_decision']=='search_needed':
            row['requested_args']['retrieval_query']=row['retrieval_query']
        # The canonical raw source ref replaces the prototype-only synthetic
        # ref; the span/hash and raw E1 response remain unchanged.
        if row['status']=='approved':
            row['need_id']=source_gate.search_need_id(row,row['source_hash'],row['proposition'],row['a_supports'])
    return rows

def _blocked_context(context,manifest,reason):
    context=deepcopy(context)
    compact=deepcopy(context.get('compact_survey') or manifest['context']['compact_survey'])
    compact.update(status='blocked',blocked_reason=reason)
    context['compact_survey']=compact
    return context

def _reject_known_received(engine,db,state,manifest,exc,*,telemetry=None,started=None,status='malformed',received=True):
    reason='source_or_checkpoint_binding:'+type(exc).__name__+':'+str(exc)
    context=_blocked_context(manifest['context'],manifest,reason)
    context['compact_survey']['attempts'].append({
        'batch_id':manifest['compact_batch']['batch_id'],'request_id':state.in_flight['request_id'],
        'kind':manifest['compact_batch']['request_kind'],
        'origin_batch_id':manifest['compact_batch']['origin_batch_id'],
        'parent_batch_id':manifest['compact_batch'].get('parent_batch_id'),
        'parent_request_id':manifest['compact_batch'].get('parent_request_id'),
        'valid':False,'failure_kind':'evidence_mismatch','errors':[reason]})
    engine._reply_metadata.update(cm_context=context,
        compact_validation={'failure_kind':'evidence_mismatch','errors':[reason]})
    engine.harness._receipt(db,state,state.in_flight,status,received=received,
        telemetry=telemetry,started=started,error='compact_survey:source_binding_changed',
        schema_validation='rejected')
    raise WorkflowPaused('PAUSED','compact_survey:'+reason)

def _reject_pending_action(engine,db,state,manifest,exc):
    reason='local_commit_binding:'+type(exc).__name__+':'+str(exc)
    receipt=state.pending_action
    context=_blocked_context(engine.context(),manifest,reason)
    action_id=fingerprint([receipt['request_id'],'action'])
    engine.harness._write(db,state,'action_started',action_id=action_id,request_id=receipt['request_id'],
        action=receipt['action'],action_fingerprint=fingerprint(receipt['action']),executes_tool=False)
    engine.harness._write(db,state,'action_result',action_id=action_id,status='error',result=None,
        reason=reason,reload_refs=[],invalidated_assessments=[],assessments=[],pending_assessments=[],
        final=None,local_elapsed_ms=0,cm_context=context)
    raise WorkflowPaused('PAUSED','compact_survey:'+reason)

def receive(engine,db,state,manifest,action,*,telemetry=None,started=None):
    try:
        prepared=_source(engine)
        compact=_state(engine,manifest['context'],prepared)
        tokenizer=_tokenizer(engine)
        batch=_batch(prepared,tokenizer,manifest['compact_batch'],compact)
    except Exception as exc:
        return _reject_known_received(engine,db,state,manifest,exc,telemetry=telemetry,started=started)
    try:
        raw=json.dumps(action,ensure_ascii=False) if isinstance(action,dict) else action
        outcome=state_machine.validate_received_response(compact,batch,raw,prepared.raw_bytes,tokenizer,
            finish_reason=(engine._reply_metadata.get('transport_metadata') or {}).get('finish_reason','stop'),
            reported_output_tokens=getattr(telemetry,'output_tokens',None))
    except (ValueError,TypeError,UnicodeError,OverflowError,RecursionError) as exc:
        from .common_validation import ValidationOutcome
        outcome=ValidationOutcome(False,'malformed_json',['Invalid model JSON: '+type(exc).__name__])

    if not outcome.valid:
        return reject(engine,db,state,manifest,batch,compact,outcome,
            telemetry=telemetry,started=started,received=True)
    try:
        assessments=_recorded_rows(engine,state,outcome,prepared,tokenizer,compact['revision']+1)
    except Exception as exc:
        from .common_validation import ValidationOutcome
        blocked=ValidationOutcome(False,'evidence_mismatch',['Canonical source binding failed: '+str(exc)])
        return reject(engine,db,state,manifest,batch,compact,blocked,telemetry=telemetry,started=started)
    internal={'action':'assess_source_needs','args':{'compact_response':outcome.parsed_json,
        'assessments':[row for _,row in assessments]}}
    engine.harness._receipt(db,state,state.in_flight,'success',received=True,
        telemetry=telemetry,started=started,action=internal,schema_validation='passed')

def reject(engine,db,state,manifest,batch,compact,outcome,*,telemetry=None,started=None,received=True,status='malformed'):
    from .common_validation import ValidationOutcome
    context=deepcopy(manifest['context'])
    updated=state_machine.commit_or_recover(compact,batch,outcome,b'')
    updated['last_validation_error']='; '.join(outcome.errors)[:800]
    desc=deepcopy(manifest['compact_batch'])
    parent_request_id=desc.get('parent_request_id')
    root=desc.get('repair_scope_id',desc['batch_id'])
    parent_batch_id=desc['batch_id']
    count=updated['repair_count'].get(root,0)
    fatal=outcome.failure_kind in ('evidence_mismatch','stale_revision','output_cap_exceeded') or any('prior_response' in e for e in outcome.errors)
    retry=False
    recovery_kind='blocked'
    if not fatal and outcome.failure_kind not in ('truncated_length',) and count<2:
        updated['repair_count'][root]=count+1
        desc.update(batch_id=root+f'.P{count+1}',request_kind='repair',parent_batch_id=parent_batch_id,parent_request_id=state.in_flight['request_id'])
        updated['queue']=[desc,*updated['queue'][1:]]
        retry=True
        recovery_kind='repair'
    elif not fatal and len(desc['primary_unit_ids'])>1 and desc.get('split_depth',0)<6:
        ids=desc['primary_unit_ids'];mid=len(ids)//2
        children=[]
        for suffix,part in (('L',ids[:mid]),('R',ids[mid:])):
            child=deepcopy(desc)
            child.update(batch_id=root+'.'+suffix,lineage_id=root+'.'+suffix,repair_scope_id=root+'.'+suffix,
                request_kind='split_child',parent_batch_id=parent_batch_id,primary_unit_ids=part,
                split_depth=desc.get('split_depth',0)+1,parent_request_id=state.in_flight['request_id'])
            children.append(child)
        updated['queue']=[*children,*updated['queue'][1:]]
        updated['split_events']+=1
        updated['split_children']+=2
        retry=True
        recovery_kind='split'
    if retry:
        updated.update(status='survey',blocked_reason=None)
    updated['attempts'][-1].update(request_id=state.in_flight['request_id'],
        parent_request_id=parent_request_id,recovery=recovery_kind)
    context['compact_survey']=updated
    engine._reply_metadata['cm_context']=context
    engine._reply_metadata['compact_validation']={'failure_kind':outcome.failure_kind,'errors':outcome.errors}
    if retry:
        engine._reply_metadata['cm_generation_recovery']={'compact_survey':True,'max_items':len(desc['primary_unit_ids'])}
        engine._reply_metadata['cm_tool_repair']={'retry_allowed':True,'compact_survey':True,
            'error_code':outcome.failure_kind,'attempt':count+1}
    engine.harness._receipt(db,state,state.in_flight,status,received=received,
        telemetry=telemetry,started=started,error='compact_survey:'+str(outcome.failure_kind),schema_validation='rejected')
    if not retry:
        raise WorkflowPaused('PAUSED','compact_survey:'+str(outcome.failure_kind))

def transport_error(engine,db,state,manifest,status,*,telemetry=None,started=None,error=None):
    from .. import generation_recovery
    if status=='error' and generation_recovery.confirmed_length(error,
            engine._reply_metadata.get('transport_metadata') or {},telemetry,state.in_flight):
        from .common_validation import ValidationOutcome
        try:
            prepared=_source(engine)
            compact=_state(engine,manifest['context'],prepared)
            batch=_batch(prepared,_tokenizer(engine),manifest['compact_batch'],compact)
        except Exception as exc:
            return _reject_known_received(engine,db,state,manifest,exc,telemetry=telemetry,
                started=started,status='error',received=False)
        outcome=ValidationOutcome(False,'truncated_length',['Confirmed provider output truncation'])
        return reject(engine,db,state,manifest,batch,compact,outcome,
            telemetry=telemetry,started=started,received=False,status='error')
    engine.harness._receipt(db,state,state.in_flight,status,telemetry=telemetry,
        started=started,error=error or 'compact_transport_'+status)
    raise WorkflowPaused('PAUSED','compact_survey:transport_'+status)

def execute(engine,db,state):
    receipt=state.pending_action
    manifest=engine._manifest(state.requests[receipt['request_id']])
    try:
        context=engine.context()
        require(context==manifest['context'],'Context changed since compact admission')
        prepared=_source(engine)
        tokenizer=_tokenizer(engine)
        compact=_state(engine,context,prepared)
        batch=_batch(prepared,tokenizer,manifest['compact_batch'],compact)
        original_receipt=state.receipts[receipt['request_id']]
        original_raw=original_receipt.get('raw_model_reply')
        if isinstance(original_raw,dict):
            original_raw=json.dumps(original_raw,ensure_ascii=False,separators=(',',':'))
        require(isinstance(original_raw,str),'Compact action lost the original raw response receipt')
        outcome=state_machine.validate_received_response(compact,batch,
            original_raw,prepared.raw_bytes,tokenizer,
            reported_output_tokens=original_receipt.get('output_tokens'))
        updated=state_machine.commit_or_recover(compact,batch,outcome,prepared.raw_bytes)
    except Exception as exc:
        return _reject_pending_action(engine,db,state,manifest,exc)
    action_id=fingerprint([receipt['request_id'],'action'])
    engine.harness._write(db,state,'action_started',action_id=action_id,request_id=receipt['request_id'],
        action=receipt['action'],action_fingerprint=fingerprint(receipt['action']),executes_tool=False)
    try:
        context=deepcopy(context)
        if updated['status']!='blocked':
            updated['queue']=updated['queue'][1:]
            cont=updated['continuation']
            if cont:
                desc=_descriptor(batch)
                count=updated['continuation_count'][batch.origin_batch_id or batch.batch_id]
                desc.update(batch_id=manifest['compact_batch']['lineage_id']+f'.C{count}',
                    lineage_id=manifest['compact_batch']['lineage_id'],
                    parent_request_id=receipt['request_id'],parent_batch_id=batch.batch_id,request_kind='continuation',
                    primary_unit_ids=list(cont['pending_unit_ids']))
                desc['repair_scope_id']=desc['batch_id']
                updated['queue'].insert(0,desc)
            elif updated['context_requests']:
                ids=list(dict.fromkeys(k for row in updated['context_requests'] for k in row['unit_ids']))
                previous=[]; following=[]
                for row in updated['context_requests']:
                    for ref in row['unit_ids']:
                        idx=prepared.units.index(prepared.unit_by_id[ref])
                        if row['direction'] in ('prev','both') and idx: previous.append(prepared.units[idx-1].source_unit_id)
                        if row['direction'] in ('next','both') and idx+1<len(prepared.units): following.append(prepared.units[idx+1].source_unit_id)
                desc=_descriptor(batch)
                desc.update(batch_id=batch.batch_id+'.X',primary_unit_ids=ids,request_kind='context',
                    parent_batch_id=batch.batch_id,parent_request_id=receipt['request_id'],
                    readonly_prev_ids=list(dict.fromkeys(k for k in previous if k not in ids)),
                    readonly_next_ids=list(dict.fromkeys(k for k in following if k not in ids)))
                desc['repair_scope_id']=desc['batch_id']
                updated['queue'].insert(0,desc)
            rows=_recorded_rows(engine,state,outcome,prepared,tokenizer,updated['revision'])
            require([row for _,row in rows]==receipt['action']['args']['assessments'],
                'Compact translated assessment changed after response validation')
            for key,row in rows:
                require(key not in context.setdefault('source_gate',{}),'Duplicate compact source decision')
                context['source_gate'][key]=row
            from .. import shared_query_source_context
            if engine.query_source_context_policy == shared_query_source_context.POLICY:
                admission=state.requests[receipt['request_id']]
                wire=json.loads(admission['payload'])['compact_survey']
                literal_rows=[]
                for evidence in admission['excerpts']:
                    source_id=evidence['provenance']['source_unit_id']
                    require('['+source_id+'] '+evidence['text'] in wire,
                            'Compact writer context is not literal delivered source')
                    literal_rows.append(evidence)
                for key,row in rows:
                    if row.get('proposed_decision')=='search_needed':
                        row['query_source_context']=shared_query_source_context.freeze(literal_rows,
                            query_case=engine.harness.identity.query_id,
                            source_hash=prepared.source_sha256,request_id=receipt['request_id'],
                            payload_sha256=manifest['payload_sha256'],
                            retrieval_query=row['retrieval_query'],origin_need_id=key,
                            target_span=row['proposition']['span_bytes'],target_supports=row['a_supports'])
            pending=set(updated['pending_unit_ids']) | {k for r in updated['context_requests'] for k in r['unit_ids']}
            completed_refs=[k for k in outcome.coverage_summary['search_needed_ids'] if k not in pending]
            if completed_refs:
                for key,row in rows:
                    if row.get('proposed_decision')=='search_needed':
                        covered=list(row.get('settled_spans',[]))
                        for k in completed_refs:
                            u=prepared.unit_by_id[k]
                            if any(u.byte_start<span[1] and span[0]<u.byte_end for span in covered):
                                covered.append(list(u.span_bytes))
                        row['settled_spans']=union_intervals(covered)
            for row in context.get('source_gate',{}).values():
                evidence=row.setdefault('compact_evidence_spans',deepcopy(row.get('settled_spans',[])))
                is_pending=any(prepared.unit_by_id[k].byte_start<span[1] and span[0]<prepared.unit_by_id[k].byte_end
                    for k in pending for span in evidence)
                if is_pending:
                    row.setdefault('compact_resume_status',row['status'])
                    row.update(status='pending',settled_spans=[])
                elif 'compact_resume_status' in row:
                    row['status']=row.pop('compact_resume_status')
                    row['settled_spans']=deepcopy(evidence)
            source_gate.fit_query_permits(context,engine.harness.identity.query_id,engine._embedding_query_budget)
            context['compact_survey']=updated
            context['survey']['revision']+=1
            ready=state_machine.readiness(updated,prepared)
            if ready['ready'] and not updated['queue']:
                require(survey_completion.snapshot(engine,context)['ready'],'Compact source-gate readiness mismatch')
                survey_policy.close(engine,context,'E1-Compact full assessed source domain',action_id)
                updated['status']='complete'
    except Exception as exc:
        context=deepcopy(manifest['context'])
        updated=deepcopy(compact)
        updated.update(status='blocked',blocked_reason='local_commit_validation:'+type(exc).__name__+':'+str(exc))
    if updated.get('attempts'):
        updated['attempts'][-1].update(request_id=receipt['request_id'],
            parent_request_id=manifest['compact_batch'].get('parent_request_id'))
    context['compact_survey']=updated
    context['revision']+=1
    engine.harness._write(db,state,'action_result',action_id=action_id,
        status='error' if updated['status']=='blocked' else 'success',result=None,
        reason=updated['blocked_reason'],reload_refs=[],invalidated_assessments=[],assessments=[],
        pending_assessments=[],final=None,local_elapsed_ms=0,cm_context=context)
    if updated['status']=='blocked':
        raise WorkflowPaused('PAUSED','compact_survey:'+str(updated['blocked_reason']))
    return deepcopy(state.snapshot())
