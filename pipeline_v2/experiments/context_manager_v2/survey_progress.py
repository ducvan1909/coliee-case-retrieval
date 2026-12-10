"""Canonical strict-survey progress projection and mechanical unread recovery."""
from . import survey_completion, survey_policy


def _valid_span(span):
    return (isinstance(span, (list, tuple)) and len(span) == 2
            and all(type(offset) is int for offset in span)
            and 0 <= span[0] < span[1])


def _query_case_id(state):
    return ((getattr(state, 'config', None) or {}).get('identity') or {}).get('query_id')


def _fetched_query_spans(state, context):
    digest = (context.get('survey') or {}).get('integrity_source_hash')
    if digest is None:
        return []
    query_case = _query_case_id(state)
    spans = []
    for row in getattr(state, 'delivered_excerpts', {}).values():
        if not isinstance(row, dict):
            continue
        if row.get('source_hash') != digest:
            continue
        if query_case is not None and row.get('case_id') != query_case:
            continue
        span = row.get('span_bytes')
        if _valid_span(span):
            spans.append(list(span))
    return survey_policy.union(spans)


def projection(state, context, capabilities):
    """Distinguish primary capability from context-only raw spans without reason/ref churn."""
    snap = survey_completion.readiness(context)
    fetched = _fetched_query_spans(state, context)
    primary = []
    if context.get('mode') == 'query_span':
        rec = context.get('query_span_record') or {}
        if rec.get('span_bytes'):
            primary.append(list(rec['span_bytes']))
        for item in context.get('survey_packet_windows') or []:
            if item.get('offered_span'):
                primary.append(list(item['offered_span']))
    primary_union = survey_policy.union(primary)
    prev_primary = capabilities.get('primary_spans', [])
    prev_fetched = capabilities.get('fetched_spans', [])
    capabilities['primary_spans'] = survey_policy.union(prev_primary + primary_union)
    capabilities['fetched_spans'] = survey_policy.union(prev_fetched + fetched)
    decisions = sorted(
        (key, row.get('status'), row.get('decision'), row.get('decision_revision', 1),
         (row.get('proposition') or {}).get('span_bytes') or row.get('visible_span_bytes'))
        for key, row in context.get('source_gate', {}).items()
    )
    return {
        'version': 'survey_work_v1',
        'assessed_spans': snap['assessed_spans'],
        'unassessed_spans': snap['unassessed_spans'],
        'primary_capabilities': capabilities['primary_spans'],
        'fetched_raw': capabilities['fetched_spans'],
        'decisions': decisions,
    }


def diagnostic(state, context, fetched=None):
    """Compute remaining unassessed source intervals not yet fetched for mechanical recovery."""
    snap = survey_completion.readiness(context)
    seen = _fetched_query_spans(state, context)
    if fetched is not None:
        digest = snap.get('source_hash')
        query_case = _query_case_id(state)
        extra = []
        for item in fetched:
            if isinstance(item, (list, tuple)) and len(item) >= 3:
                case_id, item_hash, spans = item[:3]
                if digest is None or item_hash != digest:
                    continue
                if query_case is not None and case_id != query_case:
                    continue
                # live._intervals groups all fetched intervals by case and hash.
                # Retain the older single-interval shape for saved observations.
                if _valid_span(spans):
                    spans = [spans]
                if isinstance(spans, (list, tuple)):
                    extra.extend(list(span) for span in spans if _valid_span(span))
        if extra:
            seen = survey_policy.union(seen + extra)
    new_reads = survey_policy.subtract(snap['unassessed_spans'], seen)
    return {
        'version': 'survey-stall-v1',
        'ready': snap['ready'],
        'assessed_bytes': snap['assessed_bytes'],
        'total_bytes': snap['total_bytes'],
        'unassessed_bytes': snap['unassessed_bytes'],
        'unassessed_spans': snap['unassessed_spans'],
        'fetched_spans': seen,
        'new_source_read_spans': new_reads,
        'blockers': snap['blockers'],
    }
