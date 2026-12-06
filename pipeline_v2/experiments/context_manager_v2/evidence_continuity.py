"""Versioned literal context preservation; no authority inference or model calls."""
LEGACY = 'legacy_v1'
POLICY = 'paired_source_v1'
POLICIES = (LEGACY, POLICY)


def survey_prefix_spans(engine, primary_spans):
    """Keep the first and preceding sentence of the same paragraph as context.

    These rows are read-only context, never extra primary survey work. All cuts
    come from the existing source boundary index; no pronoun/authority guessing.
    """
    if getattr(engine, 'evidence_continuity_policy', LEGACY) != POLICY:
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
