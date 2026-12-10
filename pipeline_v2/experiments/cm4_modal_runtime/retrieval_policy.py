"""Canonical accepted-reason/source branch contract; no generation or source mutation."""
from hashlib import sha256
from copy import deepcopy
from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint

HISTORICAL_SOURCE_POLICY = 'locked_source_v1'
REASON_SOURCE_POLICY = 'reason_plus_locked_source_v1'
LEGACY_QUERY_SOURCE_POLICY = 'retrieval_query_plus_attributed_source_v2'
QUERY_SOURCE_POLICY = 'retrieval_query_plus_attributed_source_v3'
GROUNDED_QUERY_POLICY = 'retrieval_query_grounded_source_v1'
QUERY_POLICIES = (LEGACY_QUERY_SOURCE_POLICY, QUERY_SOURCE_POLICY, GROUNDED_QUERY_POLICY)
DUAL_POLICIES = (REASON_SOURCE_POLICY,*QUERY_POLICIES)
POLICIES = (HISTORICAL_SOURCE_POLICY, *DUAL_POLICIES)


def is_query_policy(policy):
    return policy in QUERY_POLICIES


def query_contract_for_policy(policy):
    from pipeline_v2.experiments.context_manager_v2.source_gate import LEGACY_QUERY_CONTRACT,QUERY_CONTRACT
    return QUERY_CONTRACT if policy in (QUERY_SOURCE_POLICY, GROUNDED_QUERY_POLICY) else LEGACY_QUERY_CONTRACT


def proof_field(policy):
    return 'retrieval_query_provenance' if is_query_policy(policy) else 'reason_provenance'


def query_provenance(decision):
    from pipeline_v2.experiments.context_manager_v2.source_gate import QUERY_CONTRACT,is_query_contract,validate_query_budget
    query=decision.get('retrieval_query')
    args=decision.get('group_query_args',decision.get('requested_args'))
    grouped='group_query_args' in decision
    replay=decision.get('query_regeneration')
    if replay is not None:
        from .query_replay import ORIGIN,SOURCE_CONTRACT_SHA,source_choice
        if (decision.get('source_query_contract')!=QUERY_CONTRACT or replay.get('origin')!=ORIGIN
                or replay.get('source_contract_sha256')!=SOURCE_CONTRACT_SHA
                or replay.get('retrieval_query')!=query
                or replay.get('source_choice_sha256')!=fingerprint(source_choice(decision))
                or not isinstance(args,dict) or grouped or 'reason'in decision
                or not isinstance(replay.get('original_decision_sha256'),str)
                or not isinstance(replay.get('receipt_sha256'),str)):
            raise HarnessError('Frozen source query regeneration provenance differs')
        validate_query_budget(query)
        return {'origin':ORIGIN,'source_query_contract':decision['source_query_contract'],
            'decision_fingerprint':fingerprint(decision),'retrieval_query_sha256':sha256(query.encode()).hexdigest(),
            'origin_args_fingerprint':fingerprint(args),'generation_receipt_sha256':replay['receipt_sha256'],
            'generation_raw_sha256':replay['raw_sha256'],'source_choice_sha256':replay['source_choice_sha256'],
            'original_decision_sha256':replay['original_decision_sha256']}
    if (not is_query_contract(decision.get('source_query_contract'))
            or not isinstance(query,str) or not query.strip()
            or 'reason' in decision or not isinstance(args,dict) or args.get('retrieval_query')!=query
            or not grouped and ('reason' in args or args.get('decision')!='search_needed')):
        raise HarnessError('Dual retrieval requires exact accepted retrieval_query contract/provenance')
    validate_query_budget(query)
    return {'origin':'survey_model_group.retrieval_query' if grouped else 'survey_model_decision.retrieval_query',
            'source_query_contract':decision['source_query_contract'],'decision_fingerprint':fingerprint(decision),
            'retrieval_query_sha256':sha256(query.encode('utf-8')).hexdigest(),
            'origin_args_fingerprint':fingerprint(args)}


def verify_accepted_queries(context,events):
    """Bind query, raw supports and group composition to their successful origin.

    Current rows/requested_args cannot attest themselves. Old reason artifacts
    are intentionally not interpreted as outputs of the new prompt.
    """
    from pipeline_v2.experiments.context_manager_v2.source_gate import QUERY_CONTRACT,is_query_contract
    starts={e['action_id']:e.get('action',{}) for e in events if e.get('kind')=='action_started'}
    fields=('source_query_contract','source_hash','source_ref','paragraph_handle','proposition',
            'a_supports','retrieval_query','requested_args','group_members','group_kind','group_query_args','query_regeneration')
    def bound(row):return {key:deepcopy(row[key]) for key in fields if key in row}
    def assessments(value):
        if isinstance(value,dict):
            if 'proposition' in value and 'retrieval_query' in value:yield value
            for child in value.values():yield from assessments(child)
        elif isinstance(value,list):
            for child in value:yield from assessments(child)
    origins={}
    for event in events:
        if event.get('kind')=='frozen_survey_queries_replayed':
            from .query_replay import validate_import_event,SOURCE_SUFFIX_SHA
            validate_import_event(event)
            prefix=[e for e in events if e['seq']<event['seq']]
            if len(prefix)!=117 or fingerprint(prefix[1:])!=SOURCE_SUFFIX_SHA:
                raise HarnessError('Query replay original source receipt prefix differs')
            for key,row in event['cm_context']['source_gate'].items():
                if row.get('query_regeneration'):
                    origins.setdefault((key,row.get('decision_revision',1)),[]).append(bound(row))
            continue
        if event.get('kind')!='action_result' or event.get('status')!='success':continue
        action=starts.get(event.get('action_id'),{})
        name=action.get('action');args=action.get('args',{})
        snapshots=(event.get('cm_context') or {}).get('source_gate',{})
        if name in ('assess_source_need','assess_source_needs','revise_source_need','choose_source_span'):
            candidates=list(assessments(args))
            for key,row in snapshots.items():
                if not is_query_contract(row.get('source_query_contract')):continue
                if any(all(candidate.get(k)==row.get(k) for k in ('source_hash','source_ref','paragraph_handle',
                        'proposition','a_supports','retrieval_query','source_query_contract','requested_args')) for candidate in candidates):
                    origins.setdefault((key,row.get('decision_revision',1)),[]).append(bound(row))
        elif name=='group_source_needs':
            refs=args.get('source_need_refs',[])
            if not refs:continue
            row=snapshots.get(refs[0],{})
            if (is_query_contract(row.get('source_query_contract')) and row.get('group_query_args')==args
                    and row.get('retrieval_query')==args.get('retrieval_query')
                    and all(ref in row.get('group_members',[]) for ref in refs)):
                origins.setdefault((refs[0],row.get('decision_revision',1)),[]).append(bound(row))
    result=deepcopy(context)
    for key,row in result.get('source_gate',{}).items():
        if row.get('status')!='approved':continue
        query_provenance(row)
        if bound(row) not in origins.get((key,row.get('decision_revision',1)),[]):
            raise HarnessError('Retrieval query/supports/group are not bound to a successful durable model action')
    return result


def verify_accepted(context,events,policy):
    validate_policy(policy)
    return verify_accepted_queries(context,events) if is_query_policy(policy) else verify_accepted_reasons(context,events)

def validate_policy(policy):
    if policy not in POLICIES:
        raise HarnessError('Unknown retrieval policy')
    return policy

def reason_provenance(decision):
    reason = decision.get('reason')
    requested=decision.get('requested_args')
    if (not isinstance(reason, str) or not reason.strip()
            or not isinstance(requested,dict) or requested.get('reason') != reason):
        raise HarnessError('Dual retrieval requires exact accepted survey reason provenance')
    return {'origin': 'survey_model_decision.reason',
            'decision_fingerprint': fingerprint(decision),
            'reason_sha256': sha256(reason.encode('utf-8')).hexdigest()}

def verify_accepted_reasons(context, events):
    """Join accepted assessment actions to successful durable result snapshots.

    A copied row in an unrelated later action is not an origin receipt.
    """
    starts={e['action_id']:e for e in events if e.get('kind')=='action_started'}
    origins={}
    def assessments(value):
        if isinstance(value,dict):
            if 'proposition' in value and 'reason' in value:
                yield value
            for child in value.values():yield from assessments(child)
        elif isinstance(value,list):
            for child in value:yield from assessments(child)
    for e in events:
        if e.get('kind')!='action_result' or e.get('status')!='success':continue
        a=starts.get(e.get('action_id'),{}).get('action',{})
        if a.get('action') not in ('assess_source_need','assess_source_needs','revise_source_need','choose_source_span'):
            continue
        accepted=(e.get('cm_context') or {}).get('source_gate',{})
        candidates=list(assessments(a.get('args',{})))
        for key,row in accepted.items():
            matching=[x for x in candidates if x.get('reason')==row.get('reason')
                and x.get('source_hash')==row.get('source_hash')
                and x.get('proposition')==row.get('proposition')]
            if matching:
                origins.setdefault((key,row.get('decision_revision',1)),[]).append(
                    {'reason':row.get('reason'),'source_hash':row.get('source_hash'),
                     'proposition':deepcopy(row.get('proposition')),
                     'args':deepcopy(matching[0].get('requested_args',matching[0]))})
    normalized=deepcopy(context)
    for key,row in normalized.get('source_gate',{}).items():
        if row.get('status')!='approved':continue
        matches=[entry for entry in origins.get((key,row.get('decision_revision',1)),[])
                 if entry['reason']==row.get('reason') and entry['source_hash']==row.get('source_hash')
                 and entry['proposition']==row.get('proposition')]
        if not matches:
            raise HarnessError('Dual reason is not bound to a successful durable survey assessment')
        # Some sealed legacy decisions omitted this projection. Recover it only
        # from the matching original successful action, never from the current
        # row itself. This private host copy does not rewrite ledger/model data.
        if 'requested_args' not in row:
            row['requested_args']=deepcopy(matches[-1]['args'])
        elif not any(fingerprint(row['requested_args'])==fingerprint(entry['args']) for entry in matches):
            raise HarnessError('Survey requested arguments differ from the original accepted action')
        reason_provenance(row)
    return normalized

def branches(decision, source, policy):
    validate_policy(policy)
    from pipeline_v2.experiments.context_manager_v2.source_gate import QUERY_CONTRACT,is_query_contract
    if not is_query_policy(policy) and is_query_contract(decision.get('source_query_contract')):
        raise HarnessError('New source-query contract cannot use a historical retrieval purpose')
    if not isinstance(source, str) or not source.strip():
        raise HarnessError('Retrieval source query must be nonempty')
    if policy == HISTORICAL_SOURCE_POLICY:
        return {'source': source}, None
    if is_query_policy(policy):
        if decision.get('source_query_contract') != query_contract_for_policy(policy):
            raise HarnessError('Query contract and retrieval purpose differ')
        proof=query_provenance(decision);query=decision['retrieval_query']
        gate = grounding(decision, policy)
        return ({'source':source} if query==source or gate and gate.get('fallback_to_source_only') else {'retrieval_query':query,'source':source}),proof
    proof = reason_provenance(decision)
    reason = decision['reason']
    # Exact equal text has exactly one physical branch and one RRF vote.
    return ({'source': source} if reason == source else {'reason': reason, 'source': source}), proof

def need_branches(need, source):
    policy = validate_policy(need.get('retrieval_policy', HISTORICAL_SOURCE_POLICY))
    from pipeline_v2.experiments.context_manager_v2.source_gate import QUERY_CONTRACT,is_query_contract
    if not is_query_policy(policy) and (is_query_contract(need.get('source_query_contract'))
            or 'retrieval_query' in need or 'retrieval_query_provenance' in need):
        raise HarnessError('Retrieval-query purpose cannot fall back to a historical policy')
    if policy == HISTORICAL_SOURCE_POLICY:
        return (('source', source),)
    if is_query_policy(policy):
        from pipeline_v2.experiments.context_manager_v2.source_gate import QUERY_CONTRACT,is_query_contract,validate_query_budget
        query=need.get('retrieval_query');proof=need.get('retrieval_query_provenance')
        if (need.get('source_query_contract')!=query_contract_for_policy(policy) or not isinstance(query,str) or not query.strip()
                or not isinstance(proof,dict)
                or proof.get('origin') not in ('survey_model_decision.retrieval_query','survey_model_group.retrieval_query',
                                             'frozen_source_query_regeneration')
                or proof.get('source_query_contract')!=need.get('source_query_contract')
                or proof.get('retrieval_query_sha256')!=sha256(query.encode('utf-8')).hexdigest()
                or not isinstance(proof.get('decision_fingerprint'),str)
                or not isinstance(proof.get('origin_args_fingerprint'),str)
                or 'reason_query' in need or 'reason_provenance' in need):
            raise HarnessError('Dual need lost accepted retrieval_query provenance')
        validate_query_budget(query)
        if proof.get('origin')=='frozen_source_query_regeneration':
            fields=('generation_receipt_sha256','generation_raw_sha256','source_choice_sha256','original_decision_sha256')
            if (policy not in (QUERY_SOURCE_POLICY,GROUNDED_QUERY_POLICY) or any(not isinstance(proof.get(k),str) or len(proof[k])!=64
                    or any(c not in '0123456789abcdef'for c in proof[k])for k in fields)):
                raise HarnessError('Frozen query replay provenance requires the current purpose and exact receipt pins')
        gate = None
        if policy == GROUNDED_QUERY_POLICY:
            from pipeline_v2.experiments.context_manager_v2.query_grounding import evaluate, validate
            gate = validate(need.get('query_grounding') or {})
            decision = {'query_case': need['a_sources'][0]['case_id'], 'source_hash': need['a_sources'][0]['source_hash'], 'proposition': need['a_anchor'],
                        'a_supports': need.get('a_supports',[]), 'retrieval_query': query,
                        'query_source_context': need.get('query_source_context')}
            if evaluate(decision) != gate:
                raise HarnessError('Grounding differs from the current witnessed source/query')
        elif 'query_grounding' in need:
            raise HarnessError('Historical retrieval must not carry a grounding gate')
        expected={'source':source} if query==source or gate and gate.get('fallback_to_source_only') else {'retrieval_query':query,'source':source}
        if need.get('retrieval_branches')!=expected:
            raise HarnessError('Retrieval-query branches changed')
        return tuple(expected.items())
    texts = need.get('retrieval_branches')
    proof = need.get('reason_provenance')
    reason = need.get('reason_query')
    if (not isinstance(reason, str) or not reason.strip() or not isinstance(proof, dict)
            or proof.get('origin') != 'survey_model_decision.reason'
            or proof.get('reason_sha256') != sha256(reason.encode('utf-8')).hexdigest()
            or not isinstance(proof.get('decision_fingerprint'), str)):
        raise HarnessError('Dual need lost accepted reason provenance')
    expected = {'source': source} if reason == source else {'reason': reason, 'source': source}
    if texts != expected:
        raise HarnessError('Dual need query branches changed')
    return tuple(expected.items())


def grounding(decision, policy, raw=None):
    if policy != GROUNDED_QUERY_POLICY:
        return None
    from pipeline_v2.experiments.context_manager_v2.query_grounding import evaluate
    return evaluate(decision, raw)


def bind_grounding(need, decision, source, policy, raw=None):
    if policy == GROUNDED_QUERY_POLICY and (decision.get('query_source_context') or {}).get('query_case') != need['a_sources'][0]['case_id']:
        raise HarnessError('Grounding writer context belongs to another query case')
    gate = grounding(decision, policy, raw)
    if gate is not None:
        need['query_grounding'] = gate
        # These are actual branches, not a second requested-query declaration.
        gate_branches = {'source': source} if gate.get('fallback_to_source_only') or decision['retrieval_query'] == source else {
            'retrieval_query': decision['retrieval_query'], 'source': source}
        if need.get('retrieval_branches') != gate_branches:
            raise HarnessError('Grounding and effective branch plan differ')
    return need
