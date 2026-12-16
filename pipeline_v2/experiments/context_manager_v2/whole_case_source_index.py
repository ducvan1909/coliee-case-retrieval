"""CPU structure over complete query case bytes; never received evidence.

Partition rows reuse M1 source parsing. Overlapping lexical signals are hints,
not decision identity, attribution ownership, citation relations or verdicts.
No runtime cache, Survey domain, prompt or evidence lifecycle is involved.
"""
from dataclasses import dataclass
import re

from pipeline_v2.source.core import Utf8Map, parse_source, canonical, digest
from .source_boundaries import BoundaryIndex, VERSION as BOUNDARY_VERSION

VERSION = 'cm4-whole-query-case-source-index-v1'


@dataclass(frozen=True)
class SourceSpan:
    id: str
    kind: str
    span_bytes: tuple[int, int]
    source_hash: str
    query_case_id: str
    source_version: str
    method: str
    confidence: str
    attributes: tuple = ()

    def to_dict(self):
        return dict(id=self.id, kind=self.kind, span_bytes=list(self.span_bytes),
            source_hash=self.source_hash, query_case_id=self.query_case_id,
            source_version=self.source_version, method=self.method,
            confidence=self.confidence, attributes=dict(self.attributes))


@dataclass(frozen=True)
class WholeCaseSourceIndex:
    query_case_id: str
    source_version: str
    source_hash: str
    raw_bytes: bytes
    partition: tuple[SourceSpan, ...]
    signals: tuple[SourceSpan, ...]
    algorithms: tuple = ()
    version: str = VERSION

    def _validate(self, start, end):
        if type(start) is not int or type(end) is not int or not 0 <= start <= end <= len(self.raw_bytes):
            raise ValueError('Invalid query case byte interval')
        # Continuation bytes can never be a UTF-8 boundary in verified input.
        for offset in (start, end):
            if offset < len(self.raw_bytes) and self.raw_bytes[offset] & 0xC0 == 0x80:
                raise ValueError('Query case offset is inside a UTF-8 codepoint')

    def slice(self, start, end):
        self._validate(start, end)
        return self.raw_bytes[start:end]

    def lookup(self, start, end, kinds=None):
        self._validate(start, end)
        if start == end:
            return ()
        kinds = {kinds} if isinstance(kinds, str) else set(kinds) if kinds is not None else None
        return tuple(row for row in self.signals if (kinds is None or row.kind in kinds)
            and row.span_bytes[0] < end and start < row.span_bytes[1])

    def paragraph(self, number, occurrence=None):
        if type(number) is not int or number < 0 or (occurrence is not None and
                (type(occurrence) is not int or occurrence < 1)):
            raise ValueError('Paragraph number is nonnegative; occurrence is one-based')
        return tuple(row for row in self.signals if row.kind == 'paragraph'
            and dict(row.attributes).get('number') == number and (occurrence is None or
            dict(row.attributes).get('occurrence') == occurrence))

    def neighborhood(self, start, end, before=1, after=1):
        self._validate(start, end)
        if any(type(v) is not int or v < 0 for v in (before, after)):
            raise ValueError('Neighborhood counts must be nonnegative integers')
        hits = [i for i, row in enumerate(self.partition)
                if row.span_bytes[0] < end and start < row.span_bytes[1]]
        if not hits:
            return ()
        return self.partition[max(0, hits[0]-before):hits[-1]+after+1]

    def to_dict(self):
        """Detached JSON representation; raw bytes stay at the source boundary."""
        return dict(version=self.version, query_case_id=self.query_case_id,
            source_version=self.source_version, source_hash=self.source_hash,
            byte_length=len(self.raw_bytes), partition=[r.to_dict() for r in self.partition],
            signals=[r.to_dict() for r in self.signals],
            algorithms=dict(self.algorithms),
            evidence_status='index_only_not_delivered')


def build_index(query_case_id, source_version, expected_hash, raw):
    """Index strict UTF-8 bytes using the repository six-digit .txt ID contract.

    expected_hash is SHA-256 of the original bytes, as in EvidenceStore. Version
    and source identity participate in every ID; no text is normalized.
    """
    if not isinstance(query_case_id, str) or not re.fullmatch(r'[0-9]{6}\.txt', query_case_id):
        raise ValueError('Expected six-digit .txt query case ID')
    if not isinstance(source_version, str) or not source_version.strip():
        raise ValueError('Query case source version must be nonempty')
    if not isinstance(raw, (bytes, bytearray, memoryview)):
        raise TypeError('Query case source must be bytes')
    raw = bytes(raw)
    if not isinstance(expected_hash, str) or digest(raw) != expected_hash:
        raise ValueError('Query case source hash mismatch')
    mapping = Utf8Map(raw)
    parsed = parse_source(query_case_id, raw)
    partition, signals = [], []

    def row(kind, span, method, confidence='literal_observation', **attributes):
        left, right = span
        mapping.byte_to_char(left); mapping.byte_to_char(right)
        if left >= right:
            return
        attrs = tuple(sorted(attributes.items()))
        ident = digest(canonical([VERSION, query_case_id, source_version, expected_hash,
                                  kind, left, right, method, attrs]))
        return SourceSpan(ident, kind, (left, right), expected_hash, query_case_id,
                          source_version, method, confidence, attrs)

    counts = {}
    for unit in parsed['units']:
        partition.append(row(unit['unit_kind'], unit['span_bytes'], 'source.core.parse_source:partition'))
        if unit['unit_kind'] == 'paragraph':
            number = unit['observed_marker']; counts[number] = counts.get(number, 0) + 1
            signals.append(row('paragraph', unit['span_bytes'], 'source.core.parse_source:marker',
                number=number, occurrence=counts[number]))
    boundary = BoundaryIndex(raw)
    left = 0
    for right in boundary.sentences:
        if right > left and raw[left:right].strip():
            signals.append(row('sentence', (left, right), 'source_boundaries.BoundaryIndex',
                'heuristic_boundary'))
        left = right

    text = mapping.text
    def matches(kind, pattern, method, confidence='lexical_cue', flags=re.I | re.M):
        for match in re.finditer(pattern, text, flags):
            signals.append(row(kind, (mapping.char_to_byte(match.start()), mapping.char_to_byte(match.end())),
                method, confidence))

    matches('suppression', r'<(?:[A-Z_]+)_SUPPRESSED>', 'suppression:literal_marker')
    matches('citation_marker', r'\[\d{4}\]\s*(?:\d+\s*)?(?:[A-Z][A-Z. ]{0,18})\s*(?:No\.?\s*)?\d+|\b\d{4}\s+(?:FC|FCA|CF|CAF|SCC|CSC)\s+\d+|\b(?:paras?\.?|paragraphs?|alinéas?)\s+\d+(?:[-–]\d+)?', 'citation:lexical_pattern')
    matches('attribution', r'\b(?:stated|states|held|wrote|said|noted|observed|as follows|selon|déclar\w*|précis\w*|a dit)\b', 'attribution:verb_cue')
    matches('judgment', r'^[ \t]*(?:JUDGMENT|JUGEMENT|ORDER|ORDONNANCE|REASONS FOR JUDGMENT)\b[^\r\n]*', 'judgment:heading_cue')
    matches('signature', r'^[ \t]*(?:Signed|Signé|Signature|Editor|Le juge|Judge|Justice)\s*[:/][^\r\n]*|^[ \t]*["“][^\r\n"”]{1,100}["”][ \t]*\r?$', 'signature:line_cue')
    matches('footnote', r'^[ \t]*(?:Footnotes?|Notes? de bas de page)[ \t]*:?[^\r\n]*|\[see footnote[ \t]+\d+\]', 'footnote:label_cue')
    # A numbered entry is a footnote hint only beneath an explicit footnote
    # heading; marker alone never establishes that semantic role.
    headings = list(re.finditer(r'(?im)^[ \t]*(?:Footnotes?|Notes? de bas de page)[ \t]*:?\r?$', text))
    for heading in headings:
        for match in re.finditer(r'(?m)^[ \t]*\d+[.)][ \t]+[^\r\n]+', text[heading.end():]):
            start, end = heading.end()+match.start(), heading.end()+match.end()
            signals.append(row('footnote', (mapping.char_to_byte(start), mapping.char_to_byte(end)),
                'footnote:entry_after_heading', 'heuristic_extent'))
    paragraphs = [s for s in signals if s.kind == 'paragraph']
    if paragraphs and paragraphs[0].span_bytes[0]:
        signals.append(row('header', (0, paragraphs[0].span_bytes[0]), 'header:before_first_paragraph', 'positional_hint'))
    matches('footer', r'^[ \t]*\[End of document\][^\r\n]*|^[ \t]*(?:Solicitors of record|Counsel of record|Avocats inscrits au dossier)\b[^\r\n]*', 'footer:line_cue')

    # Literal delimiters only. Apostrophes in words are excluded. Unclosed
    # delimiters retain an uncertain extent to EOF, with no ownership claims.
    stack = []
    pairs = {'“': '”', '‘': '’', '«': '»', '"': '"', "'": "'"}
    for at, char in enumerate(text):
        if char in ("'", '’') and at and at+1 < len(text) and text[at-1].isalnum() and text[at+1].isalnum():
            continue
        if stack and char == stack[-1][1]:
            start, _, depth = stack.pop()
            signals.append(row('quotation', (mapping.char_to_byte(start), mapping.char_to_byte(at+1)),
                'quotation:paired_delimiters', 'delimiter_extent_only', depth=depth, closed=True))
        elif char in pairs:
            stack.append((at, pairs[char], len(stack)+1))
    for start, _, depth in stack:
        signals.append(row('quotation', (mapping.char_to_byte(start), len(raw)),
            'quotation:unclosed_delimiter', 'uncertain_extent', depth=depth, closed=False))
    # Deduplicate equivalent observations without changing positional order.
    signals = tuple(sorted({s.id: s for s in signals if s}.values(),
        key=lambda s: (s.span_bytes, s.kind, s.id)))
    return WholeCaseSourceIndex(query_case_id, source_version, expected_hash, raw,
        tuple(partition), signals, algorithms=(
            ('partition_schema', parsed['schema_version']),
            ('partition_profile_hash', parsed['profile_hash']),
            ('sentence_boundaries', BOUNDARY_VERSION),
            ('lexical_signals', VERSION)))
