"""Versioned literal context preservation; no authority inference or model calls."""
LEGACY = 'legacy_v1'
POLICY = 'paired_source_v1'
PARAGRAPH = 'paragraph_context_v1'
POLICIES = (LEGACY, POLICY, PARAGRAPH)


def survey_prefix_spans(engine, primary_spans):
    """Keep read-only same-paragraph context without extra primary survey work."""
    policy = getattr(engine, 'evidence_continuity_policy', LEGACY)
    if policy == PARAGRAPH:
        from .survey_policy import union, subtract
        paragraphs = [p['span_bytes'] for p in engine.harness.query_paragraphs
                      if any(p['span_bytes'][0] <= a < p['span_bytes'][1] for a, _ in primary_spans)]
        return subtract(union(paragraphs), primary_spans)
    if policy != POLICY:
        return []
    from .survey_policy import union, subtract
    boundary = engine._boundary_index()
    result = []
    for start, end in primary_spans:
        paragraph = next((p['span_bytes'] for p in engine.harness.query_paragraphs
                          if p['span_bytes'][0] <= start < p['span_bytes'][1]), None)
        if paragraph is None or start <= paragraph[0]:
            continue
        left = paragraph[0]
        cuts = [left, *sorted(v for v in boundary.sentences if left < v <= start)]
        if len(cuts) == 1:
            # A sentence fragment needs its literal preceding prefix, even if
            # that exposes a legitimate unfit packet instead of hiding context.
            result.append([left, start])
        else:
            result.append([left, cuts[1]])
            previous = cuts[-2] if cuts[-1] == start else cuts[-1]
            result.append([previous, start])
    return subtract(union(result), primary_spans)
