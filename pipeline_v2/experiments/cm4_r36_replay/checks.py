"""Fail-closed, byte-preserving offline prefix checks."""
import copy,hashlib,json

def sha(raw): return hashlib.sha256(raw).hexdigest()
def verify_prefix(raw, last_seq, expected_hash, admission_seq=None):
    kept=[];events=[];admission=None
    for line in raw.splitlines(keepends=True):
        if not line.strip(): kept.append(line);continue
        event=json.loads(line)
        if event['seq']>last_seq:admission=event;break
        kept.append(line);events.append(event)
    if any(type(e.get('seq')) is not int for e in events) or [e['seq'] for e in events]!=list(range(1,last_seq+1)):raise ValueError('Missing, duplicate or reordered prefix event')
    prefix=b''.join(kept)
    if sha(prefix)!=expected_hash:raise ValueError('Original prefix byte hash differs')
    if admission_seq is not None and (admission is None or admission['seq']!=admission_seq or admission['kind']!='request_admitted'):raise ValueError('Wrong admission boundary')
    return prefix,events,admission

def validate_binding(events,admission,scope,selected_action=None):
    starts=[e for e in events if e.get('kind')=='action_started' and e.get('action_id')==scope['search_query_id']]
    # Selected search follows admission, so its need is verified from admission's bound context.
    if admission.get('request_id')!=scope['request_id']:raise ValueError('Request binding differs')
    context=admission.get('cm_context',{})
    need=(selected_action or {}).get('action',{}).get('args',{}).get('_m6_need',{}).get('source_need_id')
    if need!=scope['need_id']:raise ValueError('Need binding differs')
    identity=events[0].get('config',{}).get('identity',{})
    if not identity or identity.get('query_id')!=scope['query_case_id']:raise ValueError('Query case binding differs')
    if selected_action is None:raise ValueError('Selected action proof missing')
    if selected_action.get('action',{}).get('action')!='search_corpus':raise ValueError('Selected action is not search_corpus')
    if selected_action.get('kind')!='action_started' or selected_action.get('action_id')!=scope['search_query_id'] or selected_action.get('request_id')!=scope['request_id']:raise ValueError('Search query/action/request binding differs')
    if starts:raise ValueError('Selected search already executed before boundary')
    return True

def inspect_budget(events,budget=None):
    results=[e for e in events if e.get('kind') in ('request_result','request_reconciled')]
    requests={e['request_id'] for e in events if e.get('kind')=='request_admitted'}
    done={e['request_id'] for e in results if e.get('status') in ('success','error','failure','failed','rejected') or (e.get('status')=='malformed' and e.get('received_response') is True)}
    started={e['action_id'] for e in events if e.get('kind')=='action_started'}
    finished={e['action_id'] for e in events if e.get('kind')=='action_result' and e.get('status') in ('success','error','failure','failed','rejected')}
    usage={}
    for k in ('input_tokens','output_tokens'):
        known=[e[k] for e in results if e.get(k) is not None]
        usage[k]=sum(known) if len(known)==len(results) else None
    usage['requests']=len(requests)
    usage['retries']=sum(e.get('kind')=='request_admitted' and e.get('retry_of') is not None for e in events)
    usage['charged_input_tokens']=None
    usage['charged_total_tokens']=None
    remaining='UNKNOWN'
    if budget is not None:
        aliases={'requests':'requests','max_requests':'requests','input_tokens':'input_tokens','max_input_tokens':'charged_input_tokens','max_total_tokens':'charged_total_tokens','output_tokens':'output_tokens'}
        remaining={}
        for key,limit in budget.items():
            if key not in aliases:raise ValueError('Unrecognized budget field: '+key)
            used=usage[aliases[key]]
            remaining[key]=None if limit is None or used is None else limit-used
            if remaining[key] is not None and remaining[key]<0:raise ValueError('Historical budget exceeded')
    return dict(**usage,request_in_flight=sorted(requests-done),action_in_flight=sorted(started-finished),remaining=remaining,usage_unknown_fields=[k for k,v in usage.items() if v is None])

def isolation(state):
    parent=copy.deepcopy(state);left=copy.deepcopy(state);right=copy.deepcopy(state)
    left['fixture_mutation']=['left-only']
    if state!=parent or right!=parent:raise ValueError('State aliasing')
    return dict(status='PASS',profile='SIMULATED_DEEPCOPY_ONLY',native=False)

def transition_gate(matrix,ag_commit=None,codex_commit=None):
    required={'original_prefix','sqlite_lineage','native_engine','authority','accounting','native_isolation','observations','recovery'}
    import re
    return bool(ag_commit and re.fullmatch('[0-9a-f]{40}',ag_commit) and ag_commit==codex_commit and required<=set(matrix) and all(matrix[k]=='PASS' for k in required))

def guard_output(output,protected_roots):
    from pathlib import Path
    target=Path(output).resolve()
    for source in protected_roots:
        source=Path(source).resolve()
        if target==source or target.is_relative_to(source) or source.is_relative_to(target):raise ValueError('Output overlaps immutable source: '+str(source))
    return target
