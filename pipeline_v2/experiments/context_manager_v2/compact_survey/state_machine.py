"""Pure E1 transitions, persisted exclusively in CM4 request/action events."""
from copy import deepcopy
from hashlib import sha256
from . import VERSION, CONTRACT
from .arch_e import validate_e_batch_response
from .source_repr import subtract_intervals, union_intervals
from .coverage_contract import intersect_intervals
from pipeline_v2.agent_harness.contracts import fingerprint

def initial_state(prepared):
    return {'version':VERSION,'contract':CONTRACT,'source_sha256':prepared.source_sha256,
        'mapping_fingerprint':prepared.mapping_fingerprint,'revision':0,'accepted_needs':[],
        'negative_spans':[],'settled_spans':[],'pending_unit_ids':[],
        'continuation':None,'context_requests':[],'queue':[],'attempts':[],
        'completed_batches':0,'planned_batches':0,'status':'survey','blocked_reason':None,
        'repair_count':{},'continuation_count':{},'context_count':{},
        'split_events':0,'split_children':0}

def _identity(unit):
    return (unit.source_sha256,unit.byte_start,unit.byte_end,unit.original_text_sha256)

def _conflicts(state,batch,outcome):
    units={u.source_unit_id:u for u in batch.primary_units}
    prior={}
    for need in state['accepted_needs']:
        for key in need.get('source_identities',[]):
            prior.setdefault(tuple(key),[]).append(need)
    current={}
    for need in outcome.resolved_needs:
        for ref in need['source_refs']:
            current.setdefault(_identity(units[ref]),[]).append(need)
    for identity,needs in current.items():
        old=prior.get(identity,[])
        if old and (any(n['anchor_resolution_mode']=='full_unit_ref' for n in old) or
                    any(n['anchor_resolution_mode']=='full_unit_ref' for n in needs)):
            return 'anchor_conflict_with_prior_response'
    positive=[a['span_bytes'] for n in outcome.resolved_needs for a in n['resolved_anchors']]
    negative=[units[k].span_bytes for k in outcome.coverage_summary.get('no_search_needed_ids',[])]
    old_positive=[a['span_bytes'] for n in state['accepted_needs'] for a in n['resolved_anchors']]
    if intersect_intervals(positive,state['negative_spans']) or intersect_intervals(negative,old_positive):
        return 'contradictory_coverage_with_prior_response'
    return None

def validate_received_response(state,batch,raw_reply,raw_bytes,tokenizer,**kwargs):
    from .common_validation import ValidationOutcome
    if state.get('version')!=VERSION or state.get('contract')!=CONTRACT:
        return ValidationOutcome(False,'stale_revision',['Incompatible compact survey checkpoint'])
    if sha256(raw_bytes).hexdigest()!=state['source_sha256']:
        return ValidationOutcome(False,'evidence_mismatch',['Query case source hash changed'])
    outcome=validate_e_batch_response(batch,raw_reply,raw_bytes,tokenizer,
        seen_need_signatures={n['signature'] for n in state['accepted_needs']},**kwargs)
    if outcome.valid:
        conflict=_conflicts(state,batch,outcome)
        if conflict:
            outcome.valid=False
            outcome.failure_kind='contradictory_coverage' if conflict.startswith('contradictory_coverage') else 'ambiguous_anchor'
            outcome.errors=[conflict]
    if outcome.valid:
        outcome.validation_binding=_binding(state,batch,outcome,raw_bytes)
    return outcome

def _binding(state,batch,outcome,raw_bytes):
    return fingerprint([state,batch.batch_id,batch.primary_unit_ids,batch.readonly_unit_ids,
        batch.request_kind,batch.origin_batch_id,batch.parent_batch_id,batch.parent_request_id,
        batch.response_schema,[list(_identity(u)) for u in batch.all_exposed_units],
        sha256(raw_bytes).hexdigest(),outcome.parsed_json,outcome.canonical_json,
        outcome.resolved_needs,outcome.coverage_summary])

def commit_or_recover(state,batch,outcome,raw_bytes):
    new=deepcopy(state)
    attempt={'batch_id':batch.batch_id,'parent_batch_id':batch.parent_batch_id,
        'parent_request_id':batch.parent_request_id,'origin_batch_id':batch.origin_batch_id or batch.batch_id,
        'kind':batch.request_kind,
        'valid':outcome.valid,'failure_kind':outcome.failure_kind,'errors':list(outcome.errors)}
    new['attempts'].append(attempt)
    # The commit boundary repeats validation of cross-response invariants.
    conflict=_conflicts(state,batch,outcome) if outcome.valid else None
    if outcome.valid and (sha256(raw_bytes).hexdigest()!=state.get('source_sha256')
            or getattr(outcome,'validation_binding',None)!=_binding(state,batch,outcome,raw_bytes)):
        conflict='stale_or_changed_validated_outcome'
    if not outcome.valid or conflict:
        new['status']='blocked'
        new['blocked_reason']=conflict or '; '.join(outcome.errors) or outcome.failure_kind
        return new
    cont=outcome.canonical_json.get('continuation')
    root=batch.origin_batch_id or batch.batch_id
    context_refs=[ref for row in outcome.canonical_json.get('more_context',[]) for ref in row['unit_ids']]
    if cont and state['continuation_count'].get(root,0)>=6:
        new.update(status='blocked',blocked_reason='continuation_limit_exhausted')
        return new
    if any(state['context_count'].get(ref,0)>=2 for ref in context_refs):
        new.update(status='blocked',blocked_reason='context_limit_exhausted')
        return new
    unit_map={u.source_unit_id:u for u in batch.primary_units}
    additions=[]
    for need in outcome.resolved_needs:
        need=deepcopy(need)
        need['source_identities']=[list(_identity(unit_map[r])) for r in need['source_refs']]
        need['decision_revision']=state['revision']+1
        additions.append(need)
    new['accepted_needs'].extend(additions)
    new['negative_spans']=union_intervals([*new['negative_spans'],
        *[unit_map[ref].span_bytes for ref in outcome.coverage_summary['no_search_needed_ids']]])
    partial=set(outcome.coverage_summary['partially_assessed_continuation_ids'])
    deferred=partial | set(outcome.coverage_summary['pending_continuation_ids']) | set(outcome.coverage_summary['needs_more_context_ids'])
    settled=[a['span_bytes'] for n in new['accepted_needs'] for a in n['resolved_anchors'] if a['source_unit_id'] not in partial]
    completed_need_units=[unit_map[ref].span_bytes for ref in outcome.coverage_summary['search_needed_ids'] if ref in unit_map and ref not in deferred]
    new['settled_spans']=union_intervals([*new['settled_spans'],*settled,*completed_need_units,*new['negative_spans']])
    new['pending_unit_ids']=list(outcome.coverage_summary['pending_continuation_ids'])
    new['continuation']=deepcopy(outcome.canonical_json['continuation'])
    new['context_requests']=deepcopy(outcome.canonical_json['more_context'])
    closed=[k for k,u in unit_map.items() if k not in partial and not subtract_intervals([u.span_bytes],new['settled_spans'])]
    new['completed_unit_ids']=list(dict.fromkeys([*state.get('completed_unit_ids',[]),*closed]))
    new['revision']+=1
    if new['continuation']:
        root=batch.origin_batch_id or batch.batch_id
        new['continuation_count'][root]=new['continuation_count'].get(root,0)+1
        if new['continuation_count'][root]>6:
            new.update(status='blocked',blocked_reason='continuation_limit_exhausted')
    elif new['context_requests']:
        for row in new['context_requests']:
            for ref in row['unit_ids']:
                new['context_count'][ref]=new['context_count'].get(ref,0)+1
                if new['context_count'][ref]>2:
                    new.update(status='blocked',blocked_reason='context_limit_exhausted')
    else:
        new['completed_batches']+=1
    return new

def readiness(state,prepared):
    gaps=subtract_intervals(prepared.domain_spans,state['settled_spans'])
    pending=state['pending_unit_ids'] or state['context_requests']
    return {'ready':state['status']!='blocked' and not gaps and not pending,
        'unassessed_spans':gaps,'unassessed_bytes':sum(b-a for a,b in gaps),
        'blocked_reason':state['blocked_reason']}
