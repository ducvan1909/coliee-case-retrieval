"""Source Index metadata lookup, distinct from permission to read text."""


def resolve_target(index, case_id, source_hash, subject_case_id, paragraphs):
    base=dict(status='UNKNOWN',spans=[],reason=None,content_returned=False)
    if index.query_case_id!=case_id or index.source_hash!=source_hash:
        return dict(base,reason='SOURCE_BINDING_MISMATCH')
    if subject_case_id!=case_id:return dict(base,reason='SUBJECT_UNKNOWN_OR_OTHER_CASE')
    if (not isinstance(paragraphs,list) or not paragraphs or len(paragraphs)>50
            or any(type(number)is not int or number<0 for number in paragraphs)):
        return dict(base,reason='UNRESOLVED_PARAGRAPH_RANGE')
    if len(set(paragraphs))!=len(paragraphs):return dict(base,reason='DUPLICATE_REQUESTED_MARKER')
    spans=[]
    for number in paragraphs:
        matches=index.paragraph(number)
        if not matches:return dict(base,reason='MISSING_PARAGRAPH_MARKER')
        if len(matches)!=1:return dict(base,reason='AMBIGUOUS_PARAGRAPH_MARKER')
        row=matches[0]
        if index.lookup(*row.span_bytes,kinds='quotation'):
            return dict(base,reason='QUOTED_TARGET_OWNERSHIP_UNRESOLVED')
        spans.append(list(row.span_bytes))
    return dict(base,status='LOCATED_METADATA_ONLY',spans=spans,reason='UNIQUE_SUBJECT_BOUND_PARAGRAPHS')
