"""The sole active fresh-run policy; historical specs are reconstructed separately."""
from copy import deepcopy

VERSION = 'cm4-consolidated-runtime-v2'
FRESH_VERSION = 'cm4-consolidated-runtime-v6'
QUERY_CONTRACT = 'cm4-source-bound-v5'
QUERY_POLICY = 'retrieval_query_plus_attributed_source_v3'
RETRIEVAL_POLICY = 'reason_plus_locked_source_v1'
ALLOWANCE = {
    'version': 'cm4-fresh-dual-helper-allowance-v1',
    'embedding': {'max_requests': 46, 'max_input_tokens': 522720},
    'reranker': {'max_requests': 24, 'max_reserved_tokens': 149684224},
}
SURVEY_OPTIONS = {
    'survey_read_order': 'mechanical_need_observe_v1',
    'survey_pack_mode': 'multi_span_v1',
    'survey_boundary_policy': 'sentence_v1',
    'survey_priority_group_size': 3,
    'survey_max_primary_windows': 2,
    'survey_completion_policy': 'model_controlled_v1',
}


def descriptor():
    return {'version': VERSION, 'retrieval_policy': RETRIEVAL_POLICY,
            'helper_allowance': deepcopy(ALLOWANCE),
            'survey_options': deepcopy(SURVEY_OPTIONS),
            'shortlist': {'kind': 'passage_top_then_case_dedup', 'review_hit_limit': 10,
                          'rerank_pool_limit': 50, 'rerank_query': 'locked_source'},
            'decision_contract': 'citation_v1', 'citation_prompt_version': 'citation_v2',
            'max_input_tokens': 8500, 'max_output_tokens': 1024}


def fresh_descriptor():
    """Current fresh controller input; historical matched launch stays v2."""
    from pipeline_v2.experiments.context_manager_v2.model_view import PROJECTION_V2_VERSION
    result=descriptor()
    result.update(version=FRESH_VERSION,retrieval_policy=QUERY_POLICY,source_query_contract=QUERY_CONTRACT,model_input={
        'catalog_profile':'compact_catalog_v2','instruction_profile':'phase_instructions_v1',
        'projection_version':PROJECTION_V2_VERSION})
    return result


def apply_fresh(options):
    result=apply(options)
    result.update(catalog_profile='compact_catalog_v2',instruction_profile='phase_instructions_v1')
    result.update(source_query_contract=QUERY_CONTRACT,retrieval_policy=QUERY_POLICY)
    return result


def shared_context_descriptor():
    """New runs only; leave the sealed fresh v6 descriptor unchanged."""
    result = fresh_descriptor()
    result.update(version='cm4-consolidated-runtime-v7',
                  query_source_context_policy='writer_source_v1')
    return result


def apply_shared_context(options):
    result = apply_fresh(options)
    result['query_source_context_policy'] = 'writer_source_v1'
    return result


def evidence_continuity_descriptor():
    result = shared_context_descriptor()
    result.update(version='cm4-consolidated-runtime-v8', evidence_continuity_policy='paired_source_v1')
    return result


def apply_evidence_continuity(options):
    result = apply_shared_context(options)
    result['evidence_continuity_policy'] = 'paired_source_v1'
    return result


def paragraph_context_descriptor():
    """Explicit whole-paragraph/locality trial; configured v3 remains default."""
    result = shared_context_descriptor()
    result.update(version='cm4-consolidated-runtime-v9',
                  evidence_continuity_policy='paragraph_context_v1',
                  survey_batch_locality='paragraph_v1')
    return result


def apply_paragraph_context(options):
    result = apply_shared_context(options)
    result.update(evidence_continuity_policy='paragraph_context_v1',
                  survey_batch_locality='paragraph_v1')
    return result


def validate_fresh(profile,options):
    if not isinstance(profile,dict) or profile!=fresh_descriptor():
        raise ValueError('Fresh run requires the exact token-budget retrieval-query v6 one-way runtime profile')
    base=deepcopy(profile);base.pop('model_input');base.pop('source_query_contract');base['version']=VERSION
    base['retrieval_policy']=RETRIEVAL_POLICY
    validate(base,{**options,'retrieval_policy':RETRIEVAL_POLICY})
    if options.get('source_query_contract')!=QUERY_CONTRACT or options.get('retrieval_policy')!=QUERY_POLICY:
        raise ValueError('Fresh retrieval query policy/contract changed')
    for key,value in fresh_descriptor()['model_input'].items():
        if key!='projection_version' and options.get(key)!=value:
            raise ValueError('Fresh compact input option changed: '+key)
    return deepcopy(profile)


def effective_budgets(base):
    """New fresh authorization only; never modify sealed/base allowances."""
    result=deepcopy(base)
    for component in ('embedding','reranker'):
        result[component].update(ALLOWANCE[component])
    return result


def apply(options):
    result = deepcopy(options)
    result.update(SURVEY_OPTIONS, retrieval_policy=RETRIEVAL_POLICY)
    return result


def validate(profile, options):
    allowance=profile.get('helper_allowance',{}) if isinstance(profile,dict) else {}
    for component in ('embedding','reranker'):
        fields=allowance.get(component,{})
        if (not isinstance(fields,dict) or set(fields)!=set(ALLOWANCE[component])
                or any(type(value)is not int for value in fields.values())):
            raise ValueError('Fresh helper allowance requires exact integer budgets')
    if profile != descriptor():
        raise ValueError('Fresh run requires the exact consolidated runtime profile/version')
    for key, value in {**SURVEY_OPTIONS, 'retrieval_policy': RETRIEVAL_POLICY}.items():
        if options.get(key) != value or type(options.get(key)) is not type(value):
            raise ValueError('Fresh run rejects missing/legacy profile option: '+key)
    if 'survey_arm' in options or 'survey_ab' in options:
        raise ValueError('Survey A/B presets are retired from fresh runs')
    return deepcopy(profile)
