"""Narrow structural proof for a top-level footnote containing nested quotation.

This establishes the source container, never a judge, citation identity or rights.
"""
import re
from pipeline_v2.experiments.cm4_q43_targeted_read.core import execute, locate
from pipeline_v2.experiments.context_manager_v2.whole_case_source_index import build_index


def locate_owned(request, sources):
    control = execute(request, sources)
    current = control['locator']
    result = dict(status=current['status'], targets=current['targets'],
                  proof=dict(kind='UNCHANGED_Q43_LOCATOR', reason=current['reason']),
                  semantic_author='UNKNOWN', read_authority=False, cite_authority=False)
    if current['reason'] != 'TARGET_QUOTATION_CONTAINER_OWNERSHIP_UNKNOWN':
        return result
    if request['marker']['kind'] != 'footnote' or request['source']['role'] != 'query_case':
        return result
    raw = sources[request['source']['case_id']]
    index = build_index(request['source']['case_id'], 'q43b-ownership-v1', request['source']['source_hash'], raw)
    candidate = locate(index, request['marker'])
    if candidate['status'] != 'FOUND' or len(candidate['targets']) != 1:
        return result
    lo, hi = candidate['targets'][0]
    quotes = index.lookup(lo, hi, kinds='quotation')
    if not quotes or any(not dict(row.attributes).get('closed') or
                         not lo <= row.span_bytes[0] < row.span_bytes[1] <= hi for row in quotes):
        return result
    # An outer quoted container, even closed, cannot be adopted as an own note.
    if index.lookup(*request['marker']['span_bytes'], kinds='quotation'):
        return result
    prefix = raw[:lo].decode('utf-8')
    headings = list(re.finditer(r'(?im)^[ \t]*(?:Footnotes?|Notes? de bas de page)[ \t]*:?[ \t]*\r?$', prefix))
    if not headings:
        return result
    heading = headings[-1]
    heading_span = [len(prefix[:heading.start()].encode('utf-8')), len(prefix[:heading.end()].encode('utf-8'))]
    if index.lookup(*heading_span, kinds='quotation'):
        return result
    number = re.search(r'(?i)\b(?:footnote|note)\s*(\d+)\b', request['marker']['text'])
    line_start = raw.rfind(b'\n', 0, lo) + 1
    label = raw[line_start:lo].decode('utf-8')
    if not number or not re.fullmatch(r'[ \t]*' + re.escape(number[1]) + r'[.)][ \t]*', label):
        return result
    if request['marker']['span_bytes'][1] > heading_span[0] or heading_span[1] > line_start:
        return result
    return dict(status='FOUND', targets=[[lo, hi]],
                proof=dict(kind='TOP_LEVEL_NUMBERED_FOOTNOTE_WITH_CLOSED_CHILD_QUOTES',
                           heading_span_bytes=heading_span, entry_label_span_bytes=[line_start, lo],
                           child_quote_spans=[list(row.span_bytes) for row in quotes],
                           source_hash=request['source']['source_hash'],
                           scope='STRUCTURAL_SOURCE_CONTAINER_NOT_SEMANTIC_AUTHOR'),
                semantic_author='UNKNOWN', read_authority=False, cite_authority=False)
