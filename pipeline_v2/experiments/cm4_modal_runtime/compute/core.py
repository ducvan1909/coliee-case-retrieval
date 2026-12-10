"""Freeze mechanical work only; no model judgment or semantic state mutation."""
from copy import deepcopy
from hashlib import sha256
from pipeline_v2.agent_harness.contracts import HarnessError,fingerprint
from pipeline_v2.experiments.context_manager_v2 import source_gate,survey_policy

VERSION='cm4-gpu-wave-v1'


def source_text(raw,span):
    if (not isinstance(span,(list,tuple))or len(span)!=2 or any(type(x)is not int for x in span)
            or not 0<=span[0]<span[1]<=len(raw)):raise HarnessError('Invalid canonical source span')
    return raw[span[0]:span[1]].decode('utf-8')


def canonical_action(context,key,query_case,raw, *, retrieval_policy="locked_source_v1"):
    permit=survey_policy.permit(context,key)
    if permit is None:raise HarnessError('No current unconsumed survey permit')
    d=context['source_gate'][key];query=source_gate.query_text(d);anchor={**d['proposition'],'source_ref':d['source_ref']}
    h=sha256(raw).hexdigest()
    if not d.get('bound_mode')or d['source_hash']!=h or source_text(raw,anchor['span_bytes'])!=anchor['text']:
        raise HarnessError('Prefetch requires a source-bound canonical query')
    supports=deepcopy(d.get('a_supports',[]))
    for s in supports:
        if s['case_id']!=query_case or s['source_hash']!=h or source_text(raw,s['span_bytes'])!=s['text']:
            raise HarnessError('Source support drift')
    need={'a_refs':[anchor['source_ref']],'intent':query,'route':'issue',
          'a_paragraph':{'handle':d['paragraph_handle'],**deepcopy(d['paragraph'])},
          'a_sources':[{'case_id':query_case,'source_hash':h,'span_bytes':anchor['span_bytes']}],
          'a_anchor':anchor,'source_proposition':d['proposition']['text'],'source_bound':True,
          'a_supports':supports,'source_query_text':query,'source_query_sha256':sha256(query.encode()).hexdigest(),
          'source_gate_ref':key,'survey_closure_id':context['survey']['completion']}
    from pipeline_v2.experiments.cm4_modal_runtime.retrieval_policy import branches, REASON_SOURCE_POLICY,QUERY_SOURCE_POLICY,is_query_policy
    texts, proof = branches(d, query, retrieval_policy)
    if retrieval_policy == REASON_SOURCE_POLICY:
        need.update(retrieval_policy=retrieval_policy, retrieval_branches=texts,
                    reason_query=d['reason'], reason_provenance=proof)
    elif is_query_policy(retrieval_policy):
        need.update(retrieval_policy=retrieval_policy,retrieval_branches=texts,
            source_query_contract=d['source_query_contract'],retrieval_query=d['retrieval_query'],retrieval_query_provenance=proof)
    from pipeline_v2.experiments.cm4_modal_runtime.retrieval_policy import bind_grounding
    if retrieval_policy == 'retrieval_query_grounded_source_v1' and (d.get('query_source_context') or {}).get('origin_need_id') != key:
        raise HarnessError('Grounding writer context belongs to another source need')
    bind_grounding(need, d, query, retrieval_policy, raw)
    if d.get('group_members'):need.update(group_members=deepcopy(d['group_members']),group_kind=d['group_kind'])
    need['source_need_id']=source_gate.search_need_id(d,h,anchor,supports)
    if 'query_source_context' in d:
        need['query_source_context'] = deepcopy(d['query_source_context'])
    return {'action':'search_corpus','args':{'text':query,'channel':'hybrid','limit':50,'_m6_need':need}}


def action_binding(action):
    a=action['args'];n=a['_m6_need']
    result={'query':a['text'],'channel':a['channel'],'limit':a['limit'],
        'need':{k:deepcopy(n.get(k))for k in ('source_need_id','source_gate_ref','survey_closure_id',
            'source_query_sha256','source_bound','a_sources','a_anchor','a_supports','group_members','group_kind')}}
    if source_gate.is_query_contract(n.get('source_query_contract')):
        result['need'].update({key:deepcopy(n.get(key)) for key in ('source_query_contract','retrieval_policy',
            'retrieval_query','retrieval_query_provenance','retrieval_branches')})
    if 'query_grounding' in n:
        result['need']['query_grounding'] = deepcopy(n['query_grounding'])
        result['need']['query_source_context'] = deepcopy(n.get('query_source_context'))
    return result


def freeze(context,query_case,source_raw,bindings,blocked_refs=(),count=None,token_budget=None, *, retrieval_policy="locked_source_v1"):
    if count is not None and(type(count)is not int or count<1):raise HarnessError('Positive finite wave count required')
    context=deepcopy(context);items=[];blocked=[];budget=token_budget or source_gate.embedding_query_budget
    for key,d in context.get('source_gate',{}).items():
        if d['status']!='approved':continue
        if key in blocked_refs:
            blocked.append({'source_need_ref':key,'reason':'existing_unknown_or_active_admission'});continue
        if survey_policy.permit(context,key)is None:
            blocked.append({'source_need_ref':key,'reason':'invalid_current_permit'});continue
        action=canonical_action(context,key,query_case,source_raw,retrieval_policy=retrieval_policy);query=action['args']['text'];fit=budget(query)
        if not fit['accepted']:raise HarnessError('Approved query exceeds embedding input cap')
        binding={'version':VERSION,'closure_id':context['survey']['completion'],
            'decision_fingerprint':survey_policy.decision_identity(d),'action':action_binding(action),'pins':deepcopy(bindings)}
        branch_rows = None
        from pipeline_v2.experiments.cm4_modal_runtime.retrieval_policy import DUAL_POLICIES,proof_field
        if retrieval_policy in DUAL_POLICIES:
            need=action['args']['_m6_need']
            binding['retrieval_policy']=retrieval_policy
            binding[proof_field(retrieval_policy)]=deepcopy(need[proof_field(retrieval_policy)])
            binding['retrieval_branches']=deepcopy(need['retrieval_branches'])
            branch_rows={}
            for name,text in need['retrieval_branches'].items():
                branch_fit=budget(text)
                if not branch_fit['accepted']:raise HarnessError('Approved retrieval branch exceeds embedding cap')
                branch_rows[name]={'query':text,'input_tokens':branch_fit['input_tokens'],
                                   'query_sha256':sha256(text.encode()).hexdigest()}
            binding['branch_inputs']=deepcopy(branch_rows)
        item={'item_id':fingerprint(binding),'source_need_ref':key,'decision_fingerprint':binding['decision_fingerprint'],
              'query':query,'input_tokens':fit['input_tokens'],'action':action,'binding':binding}
        if branch_rows is not None:item['branches']=branch_rows
        items.append(item)
    # Endpoint coverage without gold: shortest, longest, then remaining token-sorted queries.
    items.sort(key=lambda x:(x['input_tokens'],x['item_id']))
    if count is not None and len(items)>count:
        order=[items[0],items[-1],*items[1:-1]];items=order[:count]
    result={'version':VERSION,'query_case':query_case,'source_hash':sha256(source_raw).hexdigest(),
            'closure_id':context.get('survey',{}).get('completion'),'bindings':deepcopy(bindings),
            'items':items,'blocked_items':blocked,'selection':'token_endpoints_then_ascending_no_gold',
            'semantic_mutations':0}
    if retrieval_policy != 'locked_source_v1':result['retrieval_policy']=retrieval_policy
    return result
