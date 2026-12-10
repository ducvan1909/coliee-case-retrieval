"""Known model-input errors CM4 can return to the controller for correction."""
from copy import deepcopy
from pipeline_v2.agent_harness.contracts import fingerprint, HarnessError
from .anchor_quote import _normalized_text


TRANSLATION_FIELDS = {
    'source_quote_not_found': ('proposition_quote','This same quote still does not match the current source. Select a literal source suggestion/ref, correct the quote, read more, or report a blocker.'),
    'source_quote_ambiguous': ('proposition_quote','This same quote matches multiple source spans. Select an exact source suggestion/ref or use a distinctive complete literal quote.'),
    'source_query_embedding_cap': ('source_need_ref', 'Revise this permit and select a smaller complete source proposition or citation supports. The rendered embedding input exceeds the pinned token cap; no source text was truncated.'),
    'invalid_survey_batch': ('items', 'Use one to three distinct nonoverlapping offered spans. You can assess a single span first.'),
    'invalid_source_group': ('source_need_refs', 'Choose distinct queued needs for the same decision. Keep distinct cited decisions separate.'),
    'source_span_required': ('proposition_ref', 'Choose exactly one offered remaining source ref, or copy a literal proposition_quote. no_search_needed also requires a selected span.'),
    'issue_requires_legal_phrase': ('issue', 'Use at least two words for the search.'),
    'issue_contains_case_id': ('issue', 'Use a search phrase without a corpus case ID.'),
    'focus_requires_legal_phrase': ('focus', 'Give a legal focus of at least two words.'),
    'source_proposition_requires_short_nonblank_line': ('source_proposition', 'Write one nonblank line of at least four characters.'),
    'anchor_quote_not_found': ('anchor_quote', 'Copy at least 12 characters from one visible query paragraph and keep its wording and punctuation.'),
    'anchor_quote_ambiguous': ('anchor_quote', 'Copy a longer distinctive phrase from the same paragraph, including words next to the repeated quote.'),
    'anchor_quote_outside_paragraph': ('anchor_quote', 'Copy a continuous phrase that stays inside one visible query paragraph.'),
    'invalid_query_conclusion': ('unresolved_reason', 'Keep unknown or unread candidates unresolved, explain the gap, and use a partial conclusion where required.'),
    'blank_reason': ('reason', 'State a concrete reason.'),
    'blank_finding': ('finding', 'State a concrete review finding.'),
    'blank_missing_evidence': ('missing_evidence', 'Describe the missing evidence or omit the optional note.'),
    'duplicate_missing_evidence': ('missing_evidence', 'Describe each missing item once.'),
    'reserved_review_marker': ('reason', 'State the reason without the reserved targeted review prefix.'),
    'counterevidence_not_in_assessment_dependencies': ('counterevidence', 'Choose evidence already bound to this assessment.'),
    'survey_not_ready': ('reason', 'Assess all remaining unassessed source spans and resolve pending context/drafts before completing the survey.'),
    'repeated_source_context': ('reason', 'The requested source context is already present; assess the offered primary span instead of repeating the same context request.'),
}
PROVENANCE_FIELDS = {
    'speaker_ref_lacks_matching_provenance': ('speaker_evidence_refs', 'Choose a ref that supports this speaker role.'),
    'container_ref_lacks_matching_provenance': ('container_refs', 'Choose a ref that contains the relevant quotation.'),
    'quote_chain_ref_lacks_matching_provenance': ('quote_chain_refs', 'Choose raw refs with recorded attribution provenance.'),
    'quote_chain_ref_lacks_a_delivered_attribution_cue': ('quote_chain_refs', 'Choose the cue attached to this quotation, or read it first.'),
}


def repair_feedback(action, code, *, provenance=False):
    """Identify actionable fields without treating state or source faults as model mistakes."""
    args = action['args']
    table = PROVENANCE_FIELDS if provenance else TRANSLATION_FIELDS
    if code in table:
        field, hint = table[code]
        fields = [field]
    elif not provenance and code == 'duplicate_evidence_refs':
        fields = [key for key, values in args.items() if key.endswith('_refs') or key == 'counterevidence'
                  if len(set(values)) < len(values)]
        hint = 'Use each selected ref only once per field.'
    else:
        return None
    refs = {field: list(dict.fromkeys(args[field])) for field in fields
            if field.endswith('_refs') or field == 'counterevidence'}
    return {'tool': action['action'], 'code': code, 'fields': fields, 'refs': refs, 'hint': hint}


def evidence_identity(manifest):
    """Exact source bytes, invariant under aliases, packing and row ordering."""
    groups = {}
    for row in manifest.get('excerpts', []):
        groups.setdefault((row['case_id'],row['source_hash']), []).append(row)
    result = []
    for source, rows in sorted(groups.items()):
        intervals = []
        for row in sorted(rows,key=lambda row:row['span_bytes']):
            left,right = row['span_bytes']
            raw = row['text'].encode('utf-8')
            if intervals and left <= intervals[-1][1]:
                old_left,old_right,old_raw = intervals[-1]
                overlap = min(old_right,right)-left
                if overlap and old_raw[left-old_left:left-old_left+overlap] != raw[:overlap]:
                    raise HarnessError('Repair evidence contains inconsistent source bytes')
                intervals[-1] = (old_left,max(old_right,right),old_raw+raw[max(0,old_right-left):])
            else:
                intervals.append((left,right,raw))
        result.append([*source,[[left,right,fingerprint(raw.hex())] for left,right,raw in intervals]])
    return fingerprint(result)


def _normalized_input(action, feedback, manifest):
    dispatch = manifest.get('dispatch_m6', {})
    aliases = manifest.get('wire_aliases', {})
    refs = {}
    for key,row in dispatch.get('a_paragraphs',{}).items():
        refs[key] = ['paragraph',row.get('source_hash'),row['paragraph_handle'],row['span_bytes']]
    for key,row in dispatch.get('source_gate_segments',{}).items():
        paragraph = dispatch.get('a_paragraphs',{}).get(row.get('paragraph_ref'),{})
        refs[key] = ['segment',row.get('source_hash',paragraph.get('source_hash')),paragraph.get('paragraph_handle'),row['span_bytes']]
    for row in manifest.get('excerpts',[]):
        refs[row['ref']] = ['source',row['case_id'],row['source_hash'],row['span_bytes']]
    for key,row in manifest['context'].get('source_gate',{}).items():
        refs[key] = ['need',row['source_hash'],row['paragraph_handle'],(row.get('proposition') or {}).get('span_bytes',row['visible_span_bytes']),row.get('decision_revision',1)]
    def normalize(value, field=None):
        if isinstance(value,dict):
            result = {key:normalize(item,key) for key,item in sorted(value.items())
                      if key not in ('reason','finding','missing_context') or key in feedback['fields']}
            if value.get('proposition_ref') or value.get('proposition_quote'):
                paragraph = result.get('paragraph_ref')
                if isinstance(paragraph,list) and paragraph[:1]==['paragraph']:
                    result['paragraph_ref'] = paragraph[:3]
            return result
        if isinstance(value,list):
            items = [normalize(item,field) for item in value]
            return sorted(items,key=fingerprint) if field in ('items','source_need_refs') or (field or '').endswith('_refs') else items
        if isinstance(value,str):
            if field=='retrieval_query':
                return value
            value = aliases.get(value,value)
            if value in refs:
                return deepcopy(refs[value])
            if field=='proposition_quote' and feedback['code'] in ('source_quote_not_found','source_quote_ambiguous'):
                return _normalized_text(value.strip())[0]
            return value.strip() if field in feedback['fields'] else value
        return value
    return normalize(action['args']) if action is not None else None


def bind_repair(events, feedback, manifest, action=None):
    context = manifest['context']
    evidence = evidence_identity(manifest)
    scope = fingerprint(['cm4-repair-v2',context.get('need_id'),context.get('candidate_id'),
                         feedback['tool'],feedback['code'],evidence,_normalized_input(action,feedback,manifest)])
    runtime = getattr(events, 'runtime', None)
    already_offered = (scope in runtime.repair_scopes if runtime is not None else
                       any(row.get('cm_tool_repair', {}).get('scope') == scope for row in events))
    paragraphs = manifest.get('dispatch_m6',{}).get('a_paragraphs',{})
    targets = []
    if action is not None:
        for item in action['args'].get('items',[]):
            ref = manifest.get('wire_aliases',{}).get(item.get('paragraph_ref'),item.get('paragraph_ref'))
            if ref in paragraphs:
                targets.append(paragraphs[ref]['paragraph_handle'])
    fallback = 'single_assessment' if already_offered and feedback['code']=='invalid_survey_batch' else None
    if fallback:
        feedback = {**feedback,'hint':'This unchanged batch was rejected again. Assess one source span at a time, read other evidence, or report a blocker.'}
    return {**feedback, 'version':'cm4-repair-v2', 'scope':scope, 'evidence':evidence,
            'paragraph_handles':sorted(set(targets)), 'correction_allowed':not already_offered,
            'fallback':fallback, 'retry_allowed':not already_offered or fallback is not None}


def repair_fallbacks(events):
    runtime = getattr(events,'runtime',None)
    if runtime is not None:
        return list(runtime.repair_fallbacks.values())
    return [row['cm_tool_repair'] for row in events if row.get('cm_tool_repair',{}).get('fallback')]


def guard_repair_fallback(events, action, manifest):
    if action['action'] != 'assess_source_needs':
        return
    evidence = evidence_identity(manifest)
    blocked = {handle for repair in repair_fallbacks(events) if repair.get('evidence')==evidence
               and repair.get('fallback')=='single_assessment' for handle in repair.get('paragraph_handles',[])}
    paragraphs = manifest.get('dispatch_m6',{}).get('a_paragraphs',{})
    for item in action['args'].get('items',[]):
        if paragraphs.get(item.get('paragraph_ref'),{}).get('paragraph_handle') in blocked:
            raise HarnessError('This unchanged source target requires single-span assessment after repeated batch rejection')


def apply_repair_fallback(events, payload, schema, context):
    evidence = evidence_identity({'excerpts':payload.get('excerpts',[])})
    blocked = {handle for repair in repair_fallbacks(events) if repair.get('evidence')==evidence
               and repair.get('fallback')=='single_assessment' for handle in repair.get('paragraph_handles',[])}
    if not blocked:
        return schema
    paragraphs = payload.get('m6',{}).get('a_paragraphs',{})
    def trim(node):
        if isinstance(node,dict):
            if 'anyOf' in node:
                node['anyOf'] = [child for child in node['anyOf'] if trim(child)]
                if not node['anyOf']: return False
            fields = node.get('properties',{})
            if 'paragraph_ref' in fields and 'enum' in fields['paragraph_ref']:
                fields['paragraph_ref']['enum'] = [ref for ref in fields['paragraph_ref']['enum']
                    if paragraphs.get(ref,{}).get('paragraph_handle') not in blocked]
                if not fields['paragraph_ref']['enum']: return False
            return all(trim(value) for key,value in node.items() if key!='anyOf')
        if isinstance(node,list):
            return all(trim(value) for value in node)
        return True
    branches=[]
    batch_kept=False
    for branch in schema['anyOf']:
        if branch['properties']['action']['const']=='assess_source_needs':
            branch=deepcopy(branch)
            if not trim(branch): continue
            batch_kept=True
        branches.append(branch)
    schema['anyOf']=branches
    if not batch_kept:
        payload['available_tools']=[tool for tool in payload['available_tools'] if tool['name']!='assess_source_needs']
    else:
        for tool in payload['available_tools']:
            if tool['name']=='assess_source_needs':
                trim(tool['parameters'])
    feedback=payload.get('last_action_feedback',{})
    feedback['repair_fallback']='The rejected batch repeats unchanged input. Assess one offered source span at a time, read other evidence, or report a blocker.'
    if 'next_options' in feedback:
        feedback['next_options']=[tool['name'] for tool in payload['available_tools']]
    return schema


def visible_repair(events):
    """Project the latest repair that the model can still act on."""
    runtime = getattr(events, 'runtime', None)
    boundary = (runtime.latest_boundary if runtime is not None else
                next((row for row in reversed(events) if row['kind'] in ('request_result', 'request_reconciled', 'action_result')), {}))
    repair = boundary.get('cm_tool_repair', {})
    if not repair.get('retry_allowed'):
        return None
    return {**{key: repair[key] for key in ('tool', 'code', 'fields', 'refs', 'hint')},
            'guidance': 'Correct the rejected fields using current options or report the evidence gap.'}
