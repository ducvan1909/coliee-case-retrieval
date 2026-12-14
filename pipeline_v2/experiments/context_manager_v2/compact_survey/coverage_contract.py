"""Exact source-byte interval mapping; whitespace extension is proven locally."""
from .source_repr import union_intervals
def intersect_intervals(first, second):
    return union_intervals([[max(a,c),min(b,d)] for a,b in first for c,d in second if max(a,c)<min(b,d)])
def resolve_unit_anchor_span_with_trailing_ws(unit, span, raw):
    left,right=span
    if not unit.byte_start<=left<right<=unit.byte_end:
        raise ValueError('Anchor outside primary unit')
    if not raw[unit.byte_start:left].strip(): left=unit.byte_start
    if not raw[right:unit.byte_end].strip(): right=unit.byte_end
    return left,right
