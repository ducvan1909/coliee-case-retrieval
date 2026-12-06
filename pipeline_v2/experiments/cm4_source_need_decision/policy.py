"""Decision guidance only: no examples, schema changes or host fallback changes."""
from copy import deepcopy

LEGACY = 'legacy_v1'
VERSION = 'source_need_decision_v1'
POLICIES = (LEGACY, VERSION)
GUIDANCE = (
    'SOURCE NEED DECISION POLICY v1: Keep three judgments separate: whether the query case presents a '
    'source need; whether the delivered evidence is sufficient to begin searching for that source; and '
    'whether a retrieved candidate case is actually the cited or relied-on decision. Survey decides the '
    'first two, not the third. A source need can exist before its decision identity is known. '
    'Suppressed or missing case names do not by themselves make a legal proposition unsearchable. '
    'An observed citation does not by itself justify no_search_needed, nor prove a candidate identity. '
    'Use search_needed when the source question and selected legal proposition are sufficiently clear '
    'for retrieval from the delivered evidence. Explicitly set sufficient_for_search to your judgment '
    'when using search_needed; distinguish it from context_complete. Preserve the proposition\'s '
    'conditions, exceptions, speaker, citation scope and necessary supports in the selection and query. '
    'Use need_more_context when a specific ambiguity prevents a defensible search: explain the missing '
    'information, why it affects the source question and where the offered query case read can resolve '
    'it, using existing reason/missing_context fields and offered read actions. Do not request more '
    'context solely to recover a masked name when the source question is already searchable. '
    'Use no_search_needed only for a supported judgment that the selected visible text does not '
    'require a source search; absence of a name or the mere presence of a citation is not that judgment. '
    'Do not convert uncertainty about candidate confirmation into a negative survey decision. '
    'Distinguish source text not yet delivered from identifiers suppressed in the underlying source. '
    'Read an offered location for information that can still be obtained; do not repeatedly read to '
    'recover a name absent from the full source. If the source question remains ambiguous after '
    'available context, retain unresolved work and use an offered defer route when available. '
    'Keep unresolved work explicit and follow the offered schema without inventing fields.'
)


def apply_registry(registry, policy=LEGACY):
    if policy not in POLICIES:
        raise ValueError('Unknown source-need decision policy')
    if policy == LEGACY:
        return registry
    result = deepcopy(registry)
    result['version'] += '-source-need-decision-v1'
    result['source_need_decision_policy'] = VERSION
    for phase in ('source_survey', 'source_resolution'):
        text=result['templates'][phase]
        text=text.replace('If speaker, proposition or quotation is unclear, use need_more_context and missing_context; keep it unresolved.',
            'Use need_more_context and missing_context when uncertainty about speaker, proposition or quotation prevents a defensible source search; otherwise preserve the uncertainty and search the clear source question.')
        text=text.replace('when evidence is insufficient. Do not screen unseen ranges or silently approve an unresolved source.',
            'when missing evidence prevents a defensible source search. Unknown candidate identity alone is not that barrier. Do not screen unseen ranges or silently approve an unresolved source.')
        result['templates'][phase] = text + '\n' + GUIDANCE
    return result


TOOL_GUIDANCE = (' Separate existence of a source need, sufficiency for search, and later candidate confirmation. '
                 'For search_needed explicitly judge sufficient_for_search. For need_more_context identify the missing evidence, '
                 'its effect on the source question and an offered location to read. A masked name or an already visible citation alone is not no_search_needed.')
