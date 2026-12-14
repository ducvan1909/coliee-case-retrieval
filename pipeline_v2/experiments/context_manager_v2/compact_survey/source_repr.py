"""Source-bound sentence representation for the existing navigation domain."""
from dataclasses import dataclass
from hashlib import sha256
import json
from typing import Any
from ..source_boundaries import BoundaryIndex, VERSION as BOUNDARY_VERSION
SOURCE_REPR_VERSION = 'cm4-source-repr-v2'
def union_intervals(spans: list[list[int]] | list[tuple[int, int]]) -> list[list[int]]:
    result: list[list[int]] = []
    for a, b in sorted((int(x[0]), int(x[1])) for x in spans):
        if a >= b:
            continue
        if result and a <= result[-1][1]:
            result[-1][1] = max(result[-1][1], b)
        else:
            result.append([a, b])
    return result

def subtract_intervals(base_spans: list[list[int]], remove_spans: list[list[int]]) -> list[list[int]]:
    base = union_intervals(base_spans)
    rem = union_intervals(remove_spans)
    out: list[list[int]] = []
    for a, b in base:
        cur = a
        for ra, rb in rem:
            if rb <= cur:
                continue
            if ra >= b:
                break
            if ra > cur:
                out.append([cur, ra])
            cur = max(cur, rb)
        if cur < b:
            out.append([cur, b])
    return out

def interval_bytes(spans: list[list[int]]) -> int:
    return sum(b - a for a, b in union_intervals(spans))

@dataclass(frozen=True)
class SourceUnit:
    query_case_id: str
    source_sha256: str
    source_unit_id: str
    parent_unit_id: str
    paragraph_handle: str
    sentence_id: str | None
    byte_start: int
    byte_end: int
    original_text_sha256: str
    provenance: str
    source_role: str
    citation_evidence_eligible: bool
    segmentation_version: str
    text: str

    @property
    def span_bytes(self) -> list[int]:
        return [self.byte_start, self.byte_end]

    @property
    def byte_length(self) -> int:
        return self.byte_end - self.byte_start

    def model_line(self) -> str:
        return f'[{self.source_unit_id}] {self.text}'

    def controller_metadata(self) -> dict[str, Any]:
        return {
            'query_case_id': self.query_case_id,
            'source_sha256': self.source_sha256,
            'source_unit_id': self.source_unit_id,
            'parent_unit_id': self.parent_unit_id,
            'paragraph_handle': self.paragraph_handle,
            'sentence_id': self.sentence_id,
            'byte_start': self.byte_start,
            'byte_end': self.byte_end,
            'span_bytes': [self.byte_start, self.byte_end],
            'original_text_sha256': self.original_text_sha256,
            'provenance': self.provenance,
            'source_role': self.source_role,
            'citation_evidence_eligible': self.citation_evidence_eligible,
            'segmentation_version': self.segmentation_version,
        }

@dataclass
class PreparedSource:
    query_case_id: str
    source_sha256: str
    raw_bytes: bytes
    domain: str
    granularity: str
    units: list[SourceUnit]
    unit_by_id: dict[str, SourceUnit]
    mapping_fingerprint: str
    domain_fingerprint: str
    domain_spans: list[list[int]]
    existing_domain_spans: list[list[int]]
    full_non_ws_spans: list[list[int]]
    diagnostics: dict[str, Any]

    def render_compact_text(self, unit_ids: list[str] | None = None) -> str:
        if unit_ids is None:
            selected = self.units
        else:
            selected = [self.unit_by_id[uid] for uid in unit_ids]
        return '\n'.join(u.model_line() for u in selected)

    def resolve_unit_span(self, unit_id: str) -> dict[str, Any]:
        u = self.unit_by_id[unit_id]
        sliced = self.raw_bytes[u.byte_start:u.byte_end]
        if sha256(sliced).hexdigest() != u.original_text_sha256:
            raise ValueError(f'Source unit {unit_id} hash mismatch against raw bytes')
        return {
            **u.controller_metadata(),
            'text': sliced.decode('utf-8'),
        }
def prepare_source(raw, nav, query_case_id, *, domain='existing_domain', granularity='flat_sentence'):
    if domain != 'existing_domain' or granularity != 'flat_sentence':
        raise ValueError('E1-Compact supports existing_domain / flat_sentence only')
    raw = bytes(raw)
    raw.decode('utf-8')
    digest = sha256(raw).hexdigest()
    boundary = BoundaryIndex(raw)
    paragraphs = nav.get('paragraphs')
    if paragraphs is None:
        paragraphs = [row for row in nav.get('navigation',[]) if row.get('unit_kind')=='paragraph']
    if isinstance(paragraphs, dict):
        paragraphs = list(paragraphs.values())
    units = []
    domain_spans = []
    for index, paragraph in enumerate(sorted(paragraphs,key=lambda p:p['span_bytes'][0]),1):
        start,end = paragraph['span_bytes']
        if not 0 <= start < end <= len(raw):
            raise ValueError('Invalid paragraph source interval')
        if domain_spans and start < domain_spans[-1][1]:
            raise ValueError('Overlapping paragraph source intervals')
        domain_spans.append([start,end])
        parent = f'P{index:03d}'
        handle = paragraph.get('paragraph_handle',paragraph.get('handle',parent))
        for sentence_index,(left,right) in enumerate(boundary.segment_spans(start,end),1):
            text = raw[left:right].decode('utf-8')
            units.append(SourceUnit(query_case_id,digest,f'S{len(units)+1:03d}',parent,handle,
                f'S{sentence_index:02d}',left,right,sha256(raw[left:right]).hexdigest(),
                'm2_navigation_20261106_v3:paragraph','paragraph',True,
                SOURCE_REPR_VERSION+'+'+BOUNDARY_VERSION,text))
    mapped = union_intervals([u.span_bytes for u in units])
    # BoundaryIndex may exclude whitespace-only list fragments. Such bytes are
    # never silently assessed; source-gate readiness retains the gap.
    mapping = sha256(json.dumps([u.controller_metadata() for u in units],sort_keys=True).encode()).hexdigest()
    domain_digest = sha256(json.dumps({'source_sha256':digest,'spans':domain_spans,
        'domain':domain,'granularity':granularity},sort_keys=True).encode()).hexdigest()
    return PreparedSource(query_case_id,digest,raw,domain,granularity,units,
        {u.source_unit_id:u for u in units},mapping,domain_digest,union_intervals(domain_spans),
        union_intervals(domain_spans),mapped,{'unit_count':len(units)})

def validate_round_trip(prepared):
    for unit in prepared.units:
        if prepared.raw_bytes[unit.byte_start:unit.byte_end].decode('utf-8') != unit.text:
            raise ValueError('Source reconstruction mismatch')
        if sha256(unit.text.encode('utf-8')).hexdigest() != unit.original_text_sha256:
            raise ValueError('Source unit hash mismatch')
    return {'valid':True,'unit_count':len(prepared.units)}
