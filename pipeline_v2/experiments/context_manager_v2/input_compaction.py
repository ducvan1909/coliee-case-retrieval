"""Opt-in prompt projection; canonical evidence, state and decoder stay at host."""
from collections import Counter
from copy import deepcopy

from pipeline_v2.agent_harness.contracts import encode


VERSION = 'cm4-input-compaction-v2'
TOOL_SPEC_VERSION = 'cm4-shared-tool-descriptors-v1'
TOOL_SPEC_GUIDANCE = (
    'A spec_ref names a parameter schema subtree in m6.tool_field_specs. '
    'Expand these references recursively to read tool parameters. '
    'spec_ref and the definition table are input descriptors, not output fields.')


def compact_metadata(payload):
    """Remove only phase-local irrelevance or mechanically duplicated values.

    Nonempty coverage, pending evidence, source scope, errors and uncertainty
    stay visible. The input is detached before any transformation.
    """
    result = deepcopy(payload)
    m6 = result.get('m6', {})
    mode = m6.get('cm_context', {}).get('mode')
    for key in ('context_projection', 'query_delivery', 'observation_omitted'):
        result.pop(key, None)
    refs = result.get('current_payload_source_refs')
    if isinstance(refs, list) and refs == [row['ref'] for row in result.get('excerpts', [])]:
        result.pop('current_payload_source_refs')
    if mode in ('assessment', 'identity_check', 'results'):
        result.pop('candidate_count', None)
        if result.get('active_assessment_count') == 0:
            result.pop('active_assessment_count')
    if result.get('cm_coverage') == []:
        result.pop('cm_coverage')
    if result.get('pending_source_count') == 0:
        result.pop('pending_source_count')
    for key in ('citation_prompt_version', 'citation_schema_policy'):
        m6.pop(key, None)
    if m6.get('settled_source_spans') == []:
        m6.pop('settled_source_spans')

    last = result.get('last_action_feedback', {}).get('last_action')
    if isinstance(last, dict):
        last.pop('action_id', None)
        for key in ('canonical_action', 'model_tool'):
            if key in last and last[key] == last.get('action'):
                last.pop(key)
        for key in ('hit_count', 'search_executed'):
            if key in last and last[key] is None:
                last.pop(key)
        if last.get('reason') == '':
            last.pop('reason')

    query_id = m6.get('query_review', {}).get('query_id')
    options = m6.get('reading_options', {})
    for option in options.values():
        if query_id is not None and option.get('query_id') == query_id:
            option.pop('query_id')
        if 'requested_span' in option and option['requested_span'] == option.get('span_bytes'):
            option.pop('requested_span')
    for region in m6.get('query_source_regions', []):
        target = options.get(region.get('target_ref'), {})
        if 'span_bytes' in region and region['span_bytes'] == target.get('span_bytes'):
            region.pop('span_bytes')

    cards = m6.get('cm_page', {}).get('candidates', [])
    for card in cards:
        accepted = card.get('accepted_conclusion')
        if (mode == 'results' and card.get('review_complete') is True
                and card.get('conclusion_status') == 'final' and isinstance(accepted, dict)
                and accepted.get('citation_relation') in ('cites_B', 'cites_other', 'unresolved')
                and isinstance(accepted.get('reason'), str)):
            card.pop('preview', None)
        _pending_label(card)
    progress = m6.get('candidate_progress')
    if isinstance(progress, dict):
        _pending_label(progress)
    identity = m6.get('identity_check')
    if isinstance(identity, dict):
        for key in ('packet_id', 'contract_version', 'schema_policy', 'citation_prompt_version'):
            identity.pop(key, None)
    return result


def _pending_label(row):
    # A host placeholder is not an accepted semantic negative.
    if row.get('conclusion_status') == 'pending':
        if row.get('decision') == 'not_select':
            row.pop('decision')
        if row.get('selected') is False:
            row.pop('selected')


def _walk(value):
    yield value
    if isinstance(value, dict):
        for child in value.values():
            yield from _walk(child)
    elif isinstance(value, list):
        for child in value:
            yield from _walk(child)


def expand_tool_descriptors(payload):
    """Recover exact prompt tool descriptors, not the independent decoder schema."""
    result = deepcopy(payload)
    m6 = result.get('m6', {})
    if m6.get('tool_descriptor_compaction') != TOOL_SPEC_VERSION:
        return result
    library = m6.get('tool_field_specs')
    if not isinstance(library, dict) or not library:
        raise ValueError('Shared tool descriptor definitions are missing')

    def expand(value, active=()):
        if isinstance(value, dict):
            if set(value) == {'spec_ref'} and isinstance(value['spec_ref'], str):
                name = value['spec_ref']
                if name not in library or name in active:
                    raise ValueError('Unknown or cyclic shared tool descriptor')
                return expand(library[name], (*active, name))
            return {key: expand(child, active) for key, child in value.items()}
        if isinstance(value, list):
            return [expand(child, active) for child in value]
        return value

    for tool in result.get('available_tools', []):
        if 'parameters' in tool:
            tool['parameters'] = expand(tool['parameters'])
    for key in ('tool_descriptor_compaction', 'tool_field_specs', 'tool_field_spec_guidance'):
        m6.pop(key, None)
    return result


def compact_tool_descriptors(payload):
    """Intern identical parameter subtrees without changing any choice or rule."""
    result = deepcopy(payload)
    m6 = result.get('m6', {})
    if 'tool_descriptor_compaction' in m6:
        if m6['tool_descriptor_compaction'] != TOOL_SPEC_VERSION:
            raise ValueError('Unknown shared tool descriptor projection')
        expand_tool_descriptors(result)  # Validate a restored/idempotent projection.
        return result
    if 'tool_field_specs' in m6 or 'tool_field_spec_guidance' in m6:
        raise ValueError('Unversioned shared tool descriptor definitions')
    tools = result.get('available_tools', [])
    # A future tool can use this spelling itself; do not reinterpret its node.
    if any(isinstance(node, dict) and set(node) == {'spec_ref'}
           for tool in tools for node in _walk(tool.get('parameters', {}))):
        return result
    counts = Counter()
    for tool in tools:
        for node in _walk(tool.get('parameters', {})):
            if isinstance(node, dict) and any(key in node for key in ('type', 'properties', 'anyOf')):
                key = encode(node).decode('utf-8')
                if len(key) >= 96:
                    counts[key] += 1
    identifiers, library = {}, {}

    def intern(value):
        if isinstance(value, dict):
            key = encode(value).decode('utf-8')
            if counts.get(key, 0) > 1:
                if key in identifiers:
                    return {'spec_ref': identifiers[key]}
                name = 's' + str(len(identifiers) + 1)
                identifiers[key] = name
                library[name] = {field: intern(child) for field, child in value.items()}
                return {'spec_ref': name}
            return {field: intern(child) for field, child in value.items()}
        if isinstance(value, list):
            return [intern(child) for child in value]
        return value

    for tool in tools:
        if 'parameters' in tool:
            tool['parameters'] = intern(tool['parameters'])
    if not library:
        return result
    m6 = result.setdefault('m6', {})
    m6.update(tool_descriptor_compaction=TOOL_SPEC_VERSION, tool_field_specs=library,
              tool_field_spec_guidance=TOOL_SPEC_GUIDANCE)
    # Avoid expanding a small descriptor just to introduce a lookup table.
    if len(encode(result)) >= len(encode(payload)):
        return deepcopy(payload)
    return result


REVIEW_INSTRUCTIONS_VERSION = 'cm4-review-instructions-v1'


def compact_review_instructions(payload, instructions, phase):
    """Remove only exact review duplicates after phase/recovery consumers ran.

    Custom/full instructions and unknown phases retain their original payload.
    Schemas, choices, source evidence and substantive survey state stay intact.
    """
    if phase not in ('candidate_review', 'identity_only', 'candidate_list'):
        return payload
    feedback = payload.get('last_action_feedback', {})
    guidance = feedback.get('guidance')
    duplicated = isinstance(guidance, str) and bool(guidance.strip()) and (
        guidance == instructions or any(guidance == tool.get('description')
            for tool in payload.get('available_tools', [])))
    survey = payload.get('m6', {}).get('source_survey', {})
    label = (survey.get('policy') == 'model_controlled_v1'
             and survey.get('phase') == 'retrieval' and survey.get('label') == 'RETRIEVAL PHASE')
    if not duplicated and not label:
        return payload
    result = deepcopy(payload)
    if duplicated:
        result['last_action_feedback'].pop('guidance')
    if label:
        result['m6']['source_survey'].pop('label')
    return result
