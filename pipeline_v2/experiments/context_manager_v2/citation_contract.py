"""Scoped Task-1 citation claims; no similarity/assessment selector fallback."""
from copy import deepcopy

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint

LEGACY = 'legacy_identity_v1'
VERSION = 'citation_v1'
CONTRACTS = (LEGACY, VERSION)
RELATIONS = ('cites_B', 'cites_other', 'unresolved')
NATIVE_SCHEMA_POLICY = 'citation_native_refs_v2'
INSTRUCTIONS = (
    'Determine whether the source targeted by the supplied query case reference context is this candidate case. '
    'Search leads and similar rules are not citation findings. Before the final check, choose query case refs for '
    'one logical source target, possibly spanning several excerpts or supra references, and declare '
    'target_status=bound only when that scope is clear; otherwise use unbound. No case name or reporter '
    'is required to bind a target. Return cites_B only when that target refers to the candidate case itself; cites_other '
    'only with evidence it is another decision; otherwise unresolved. Compare the source referenced by '
    'the query case with the candidate case, never the query case ID with the candidate case ID. A candidate case quoting a third case does not exclude it when the query case references it. '
    'Missing identifiers are not contradictions. Shared parties, judge, topic, rule or paragraph number '
    'alone do not identify the source. The candidate case need not entail the query case or contain an exact quotation. Use offered '
    'refs and one short reason. b_refs may be empty when no candidate case content passage is needed. '
    'A negative is local to this source target, not a claim that the entire query case never references candidate case. '
    'Unreceived/unopened candidate case remains pending, not an invented unresolved decision.')


def enabled(engine):
    return getattr(engine, 'decision_contract', LEGACY) == VERSION


def final_fields(a_refs, b_identity_refs, b_rule_refs):
    def refs(values, minimum=0):
        values = list(dict.fromkeys(values))
        return {'type': 'array', 'items': {'type': 'string', **({'enum': values} if values else {})},
                'minItems': minimum, 'maxItems': len(values)}
    return {'citation_relation': {'type': 'string', 'enum': list(RELATIONS)},
            'a_refs': refs(a_refs, 1), 'identity_refs': refs(b_identity_refs),
            'b_refs': refs(b_rule_refs),
            'reason': {'type': 'string', 'minLength': 4, 'maxLength': 240}}


def native_parameters(a_refs, b_identity_refs, b_rule_refs, *, target_status='bound',
                      relations=RELATIONS, optional=None, max_a_refs=None):
    """Native-only label/ref dependency; frozen P0/P1 final_fields stays unchanged."""
    if target_status not in ('bound','unbound') or not set(relations) <= set(RELATIONS):
        raise HarnessError('Invalid native citation target or labels')
    fields = final_fields(a_refs,b_identity_refs,b_rule_refs)
    if max_a_refs is not None:
        fields['a_refs']['maxItems'] = min(fields['a_refs']['maxItems'], max_a_refs)
    labels = [r for r in RELATIONS if r in relations
              and (r == 'unresolved' or target_status == 'bound' and b_identity_refs)]
    if not labels:
        raise HarnessError('No native citation conclusion is available')
    fields['citation_relation']['enum'] = labels
    properties = {**fields,**deepcopy(optional or {})}
    result = {'type':'object','properties':properties,'required':list(fields),'additionalProperties':False}
    branches = []
    for group,minimum in (([r for r in labels if r!='unresolved'],1),
                          ([r for r in labels if r=='unresolved'],0)):
        if not group: continue
        branch_fields = deepcopy(properties)
        branch_fields['citation_relation']['enum'] = group
        branch_fields['identity_refs']['minItems'] = minimum
        branches.append({'type':'object','properties':branch_fields,
                         'required':list(fields),'additionalProperties':False})
    result['anyOf'] = branches
    return result


def hypothesis(query, source_hash, records, target_status):
    if target_status not in ('bound', 'unbound') or not records:
        raise HarnessError('Citation target needs query case evidence and a bound/unbound scope assertion')
    spans = sorted({tuple(row['span_bytes']) for row in records})
    scope = {'source_hash': source_hash, 'spans': [list(span) for span in spans]}
    # A proposal exists even when its target identity/scope is unresolved. New
    # selected source scope produces a new hypothesis; old decisions stay locked.
    key = 'citation-target-' + fingerprint([query['query_id'], scope])[:24]
    return {'hypothesis_id': key, 'revision': fingerprint(scope),
            'target_status': target_status, 'scope': scope,
            'origin_need_id': query['need_id'], 'query_id': query['query_id']}


def validate(args, packet, query, case, records, delivered, query_case):
    if set(args) != {'citation_relation', 'a_refs', 'identity_refs', 'b_refs', 'reason'}:
        raise HarnessError('Citation decision uses only relation, role refs and one reason')
    relation = args['citation_relation']
    if relation not in RELATIONS or not isinstance(args['reason'], str) or not 4 <= len(args['reason'].strip()) <= 240:
        raise HarnessError('Invalid citation relation or reason')
    if packet.get('contract_version') != VERSION or packet['query_id'] != query['query_id'] or packet['case_id'] != case:
        raise HarnessError('Citation packet belongs to another contract or pair')
    target = packet.get('source_hypothesis', {})
    if packet.get('query_source_context_id'):
        from .evidence_packet import MAX_ROLE_REFS
        if len(args['a_refs']) > MAX_ROLE_REFS:
            raise HarnessError('Citation source refs exceed the selected-evidence limit')
    if not target.get('hypothesis_id') or not args['a_refs']:
        raise HarnessError('Citation decision needs a scoped query case source proposal')
    if relation != 'unresolved' and (target.get('target_status') != 'bound' or not args['identity_refs']):
        raise HarnessError('Positive/other citation claims require a bound target and candidate case identity evidence')
    for key, role, side in (('a_refs', 'a_refs', query_case),
                            ('identity_refs', 'b_identity_refs', case), ('b_refs', 'b_rule_refs', case)):
        refs = args[key]
        if not isinstance(refs, list) or len(set(refs)) != len(refs) or not set(refs) <= set(packet[role] + (packet.get('query_context_refs', []) if role == 'a_refs' else [])):
            raise HarnessError('Citation refs must be distinct and belong to the frozen role')
        for ref in refs:
            if ref not in records or records[ref]['case_id'] != side or ref not in delivered:
                raise HarnessError('Citation evidence must be received in the current query case/candidate case pair')
    if case not in query.get('raw_exposed', []):
        raise HarnessError('Unopened candidate case remains pending')
    return {**deepcopy(args), **deepcopy(target), 'contract_version': VERSION,
            'candidate_id': case, 'query_id': query['query_id'], 'need_id': query['need_id'],
            'identity_packet_id': packet['packet_id'],
            'decision': 'select' if relation == 'cites_B' else 'not_select',
            'disposition': relation, 'status': 'final'}


def decisions(context):
    return [row for row in context.get('citation_edges', {}).values()
            if row.get('contract_version') == VERSION and row.get('status') == 'final']


def verify_sources(context, catalog, verify):
    """Recheck accepted positive provenance without asking the old selector."""
    refs = {ref for row in decisions(context) if row['citation_relation'] == 'cites_B'
            for field in ('a_refs', 'identity_refs', 'b_refs') for ref in row[field]}
    for ref in refs:
        if ref not in catalog:
            raise HarnessError('Citation edge has lost its source evidence')
        verify(catalog[ref])


def reduce(context):
    rows = decisions(context)
    return {'prediction': sorted({row['candidate_id'] for row in rows
                                  if row['citation_relation'] == 'cites_B'}),
            'unresolved_citation_decisions': sum(row['citation_relation'] == 'unresolved' for row in rows),
            'citation_decisions': len(rows), 'citation_contract': VERSION}
