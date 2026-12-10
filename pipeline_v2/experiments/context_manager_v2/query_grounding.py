"""Opt-in host grounding check for structured citations in retrieval_query."""
from hashlib import sha256
import re

from pipeline_v2.agent_harness.contracts import HarnessError
from .anchor_quote import _normalized_text

VERSION = 'cm4-structured-query-grounding-v1'
NORMALIZATION = 'citation-punctuation-spacing-v1'
COURTS = ('SCC', 'FCA', 'FC', 'FCT', 'FCTD', 'ONCA', 'BCCA', 'ABCA', 'QCCA',
          'NSCA', 'NBCA', 'MBCA', 'SKCA', 'NLCA', 'PECA', 'YKCA', 'NWTCA', 'NUCA')
REPORTERS = ('S.C.R.', 'F.C.R.', 'F.C.', 'A.C.')
NEUTRAL = re.compile(rf'(?<![A-Za-z0-9])((?:19|20)\d{{2}})\s+({"|".join(COURTS)})\s+(\d{{1,5}})(?![A-Za-z0-9])', re.IGNORECASE)
BRACKET_REPORTER = re.compile(r'\[((?:18|19|20)\d{2})\]\s*(?:(\d+)\s+)?(S\.?\s*C\.?\s*R\.?|F\.?\s*C\.?\s*R\.?|F\.?\s*C\.?|A\.?\s*C\.?)\s+(\d{1,5})(?![A-Za-z0-9])', re.IGNORECASE)
FCJ = re.compile(r'\[((?:18|19|20)\d{2})\]\s*F\.?\s*C\.?\s*J\.?\s*No\.?\s*(\d{1,5})(?![A-Za-z0-9])', re.IGNORECASE)
UNSUPPORTED_REPORTER = re.compile(r'(?<![A-Za-z0-9])(?:\d+\s+)?(?:D\.?\s*L\.?\s*R\.?|F\.?\s*T\.?\s*R\.?|N\.?\s*R\.?|I\.?\s*L\.?\s*R\.?|Imm\.?\s*L\.?\s*R\.?|C\.?\s*R\.?\s*R\.?|W\.?\s*W\.?\s*R\.?|O\.?\s*R\.?|B\.?\s*C\.?\s*L\.?\s*R\.?|A\.?\s*R\.?)\s*(?:\(\d+(?:st|nd|rd|th)\)\s*)?\d+(?![A-Za-z0-9])', re.IGNORECASE)
PINPOINT = re.compile(r'(?<![A-Za-z0-9])(?:at\s+)?(?:paras?\.?|paragraphs?|pp?\.?)\s*(\d+(?:\s*[-–]\s*\d+)?)(?![A-Za-z0-9])', re.IGNORECASE)


def _canon_reporter(value):
    letters = ''.join(ch for ch in value.upper() if ch.isalpha())
    return {'SCR': 'S.C.R.', 'FCR': 'F.C.R.', 'FC': 'F.C.', 'AC': 'A.C.'}[letters]


def identifiers(text):
    rows = []
    for match in NEUTRAL.finditer(text):
        year, court, number = match.group(1), match.group(2).upper(), str(int(match.group(3)))
        rows.append({'kind': 'neutral_citation', 'raw': match.group(0), 'canonical': f'{year} {court} {number}',
                     'char_span': [match.start(), match.end()]})
    for match in BRACKET_REPORTER.finditer(text):
        year, vol, rep, page = match.group(1), match.group(2), _canon_reporter(match.group(3)), str(int(match.group(4)))
        key = f'[{year}] {int(vol)} {rep} {page}' if vol else f'[{year}] {rep} {page}'
        rows.append({'kind': 'bracket_reporter', 'raw': match.group(0), 'canonical': key,
                     'char_span': [match.start(), match.end()]})
    for match in FCJ.finditer(text):
        year, number = match.group(1), str(int(match.group(2)))
        rows.append({'kind': 'fcj_citation', 'raw': match.group(0), 'canonical': f'[{year}] F.C.J. No. {number}',
                     'char_span': [match.start(), match.end()]})
    rows.sort(key=lambda row: (row['char_span'][0], row['char_span'][1], row['canonical']))
    return rows


def evidence(decision, raw=None):
    spans = []
    source_hash = decision['source_hash']
    if raw is not None and sha256(raw).hexdigest() != source_hash:
        raise HarnessError('Grounding source bytes do not match decision source_hash')
    def add(kind, span, text):
        if raw is not None and raw[span[0]:span[1]].decode('utf-8') != text:
            raise HarnessError('Grounding evidence excerpt does not match raw source bytes')
        spans.append({'kind': kind, 'source_hash': source_hash, 'span_bytes': list(span), 'text': text})
    prop = decision.get('proposition')
    if isinstance(prop, dict) and prop.get('span_bytes') and isinstance(prop.get('text'), str):
        add('proposition', prop['span_bytes'], prop['text'])
    for item in decision.get('a_supports', []):
        if isinstance(item, dict) and item.get('span_bytes') and isinstance(item.get('text'), str):
            add('support', item['span_bytes'], item['text'])
    shared = decision.get('query_source_context') or {}
    if shared:
        if shared.get('source_hash') != source_hash:
            raise HarnessError('Shared context source_hash mismatch for grounding')
        if 'version' in shared or 'rows' in shared:
            from .shared_query_source_context import validate
            validate(shared)
            if shared['retrieval_query'] != decision['retrieval_query']:
                raise HarnessError('Writer source context belongs to another search query')
            rows = shared['rows']
        else:
            rows = shared.get('excerpts', [])
        for item in rows:
            if item.get('source_hash') != source_hash:
                raise HarnessError('Shared context excerpt source_hash mismatch for grounding')
            add('writer_context', item['span_bytes'], item['text'])
    if not spans and isinstance(decision.get('visible_span_bytes'), list) and raw is not None:
        left, right = decision['visible_span_bytes']
        add('visible', [left, right], raw[left:right].decode('utf-8'))
    return spans


def evaluate(decision, raw=None):
    """Evaluate structured citations against delivered need evidence only."""
    query = (decision.get('retrieval_query') or '').strip()
    sources = evidence(decision, raw)
    inventory = {}
    pinpoints = {}
    for item in sources:
        for row in identifiers(item['text']):
            inventory.setdefault(row['canonical'], []).append({'kind': item['kind'], 'span_bytes': item['span_bytes'], 'raw': row['raw']})
        for match in PINPOINT.finditer(item['text']):
            key = re.sub(r'\s+', '', match.group(1).replace('–', '-'))
            pinpoints.setdefault(key, []).append({'kind': item['kind'], 'span_bytes': item['span_bytes'], 'raw': match.group(0)})
    query_ids = identifiers(query)
    supported, unsupported, matched = [], [], {}
    for row in query_ids:
        if row['canonical'] in inventory:
            supported.append(row)
            matched[row['canonical']] = inventory[row['canonical']]
        else:
            unsupported.append(row)
    ambiguous = []
    for match in PINPOINT.finditer(query):
        key = re.sub(r'\s+', '', match.group(1).replace('–', '-'))
        ambiguous.append({'kind': 'pinpoint', 'raw': match.group(0), 'canonical': key,
                          'present_in_source_text': key in pinpoints,
                          'matched_source_spans': pinpoints.get(key, []),
                          'status': 'ambiguous_association'})
    covered_spans = [row['char_span'] for row in query_ids]
    unsupported_formats = []
    for match in UNSUPPORTED_REPORTER.finditer(query):
        if any(a <= match.start() and match.end() <= b for a, b in covered_spans):
            continue
        unsupported_formats.append({'kind': 'unsupported_reporter_format', 'raw': match.group(0),
                                    'char_span': [match.start(), match.end()]})
    if unsupported:
        status = 'unsupported_identifier'
    elif unsupported_formats or ambiguous:
        status = 'partial_parser_coverage'
    elif supported:
        status = 'supported_structured_identifiers'
    else:
        status = 'no_structured_identifiers'
    return {
        'version': VERSION,
        'normalization': NORMALIZATION,
        'parser_scope': 'neutral_court_list_and_bracketed_scr_fcr_fc_ac_fcj_only',
        'status': status,
        'raw_retrieval_query': query,
        'normalized_query_preview': _normalized_text(query)[0],
        'source_hash': decision['source_hash'],
        'evidence_spans': [{'kind': item['kind'], 'span_bytes': item['span_bytes']} for item in sources],
        'source_identifiers': sorted(inventory),
        'query_identifiers': query_ids,
        'supported_identifiers': supported,
        'unsupported_identifiers': unsupported,
        'matched_source_spans': matched,
        'ambiguous_pinpoints': ambiguous,
        'unsupported_formats': unsupported_formats,
        'fallback_to_source_only': bool(unsupported),
    }


def validate(value):
    required = {'version', 'normalization', 'parser_scope', 'status', 'raw_retrieval_query',
                'source_hash', 'evidence_spans', 'source_identifiers', 'query_identifiers',
                'supported_identifiers', 'unsupported_identifiers', 'matched_source_spans',
                'ambiguous_pinpoints', 'unsupported_formats', 'fallback_to_source_only'}
    if not isinstance(value, dict) or not required.issubset(value) or value['version'] != VERSION:
        raise HarnessError('Invalid query grounding metadata')
    return value
