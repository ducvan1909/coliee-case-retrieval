"""Pure bounded source-region selection for host case identity observations.

Regions are (kind, start_byte, end_byte); the extractor consumes these exact
spans. Index signals remain structural hints, never judicial identity verdicts.
"""
import re

HEADER_BYTE_LIMIT = 16384
HEADER_LINE_LIMIT = 128
FIRST_BYTE_LIMIT = 2048
FIRST_LINE_LIMIT = 16
ENDING_BYTE_LIMIT = 2048
ENDING_LINE_LIMIT = 24
ENDING_SEARCH_BYTES = 16384
ENDING_WINDOW_LIMIT = 4

_HEADER_STOP = re.compile(r'(?im)^\s*(?:Footnotes?|Notes de bas de page|Summary|Sommaire|Statutes Noticed|Lois citées|Reasons|Motifs|Background|Facts|The applicant|Le demandeur|Counsel|(?:On )?Appeal from|En appel de|Appel de|The court (?:follows|cites|relies)|(?:Decision under review|Décision attaquée)(?!\s*:)|Quoted decision|Cited decision|Party submissions|\[\d+\])\b')


def profile_source_regions(raw, index):
    """Return exact UTF-8-safe regions examined by the host extractor.

    At most one header, one first paragraph and four ending windows. Footnote
    entries are excluded; an explicit footnote heading closes the remaining
    source domain. Unmarked footnotes cannot be classified by CPU structure.
    """
    paragraphs=sorted((s for s in index.signals if s.kind=='paragraph'),key=lambda s:s.span_bytes)
    first=paragraphs[0].span_bytes[0] if paragraphs else len(raw)
    excluded=[s.span_bytes for s in (*index.partition,*index.signals) if s.kind=='footnote']
    footnote_start=len(raw)
    for s in index.signals:
        if s.kind=='footnote' and re.match(rb'\s*(?:Footnotes?|Notes? de bas de page)\b',raw[s.span_bytes[0]:s.span_bytes[1]],re.I):
            footnote_start=min(footnote_start,s.span_bytes[0])
    excluded.append((footnote_start,len(raw)))

    def bounded(start,end,byte_limit,line_limit):
        end=min(end,footnote_start)
        for a,b in excluded:
            if a<=start<b:return None
            if start<a<end:end=a
        natural_end=end
        end=min(end,start+byte_limit)
        while end>start and end<len(raw) and raw[end]&0xC0==0x80:end-=1
        # Artificial byte limits never turn a line prefix into a complete
        # identity observation. Preserve complete original lines only.
        if end<natural_end and end>start and raw[end-1:end] not in (b'\n',b'\r'):
            end=max(raw.rfind(b'\n',start,end),raw.rfind(b'\r',start,end))+1
            if end<=start:return None
        chunk=raw[start:end]
        chunks=chunk.splitlines(keepends=True)
        if len(chunks)>line_limit:end=start+sum(map(len,chunks[:line_limit]))
        return (start,end) if end>start else None

    regions=[]
    header=bounded(0,first,HEADER_BYTE_LIMIT,HEADER_LINE_LIMIT)
    if header:
        stop=_HEADER_STOP.search(raw[:header[1]].decode('utf-8'))
        if stop:header=(0,len(raw[:header[1]].decode('utf-8')[:stop.start()].encode('utf-8')))
        if header[1]:regions.append(('header',*header))
    if paragraphs:
        # Publisher notices describe the present unedited judgment, not its
        # substantive summary. Only this exact preamble form is eligible.
        preamble=bounded(0,first,HEADER_BYTE_LIMIT,HEADER_LINE_LIMIT)
        if preamble:
            chunk=raw[:preamble[1]].decode('utf-8')
            for notice in re.finditer(r'(?m)^[ \t]*This case is unedited, therefore contains no summary\. This case was originally cited as [^\r\n]+\.[ \t]*\r?$',chunk):
                regions.append(('publisher_notice',len(chunk[:notice.start()].encode('utf-8')),len(chunk[:notice.end()].encode('utf-8'))))
        span=bounded(*paragraphs[0].span_bytes,FIRST_BYTE_LIMIT,FIRST_LINE_LIMIT)
        if span:regions.append(('first_paragraph',*span))
    anchors=sorted((s for s in index.signals if s.kind in ('judgment','signature')
                    and s.span_bytes[0]>=max(first,len(raw)-ENDING_SEARCH_BYTES)),key=lambda s:s.span_bytes)
    selected=[]
    for anchor in reversed(anchors):
        a=anchor.span_bytes[0]
        if any(left<=a<right for left,right in selected):continue
        span=bounded(a,len(raw),ENDING_BYTE_LIMIT,ENDING_LINE_LIMIT)
        if span:selected.append(span)
        if len(selected)>=ENDING_WINDOW_LIMIT:break
    regions.extend(('ending',a,b) for a,b in sorted(selected))
    return tuple(regions)
