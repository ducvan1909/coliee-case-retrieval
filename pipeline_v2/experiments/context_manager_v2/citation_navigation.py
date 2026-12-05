"""Literal source navigation, without deciding citation identity or attribution."""
from collections import Counter
import re

from pipeline_v2.agent_harness.contracts import HarnessError

VERSION = 'citation-literal-navigation-v1'
MARKER = re.compile(rb'(?m)^[ \t]*\[(\d+)\][ \t]*\r?$')


def enabled(engine):
    return (getattr(engine, 'decision_contract', None) == 'citation_v1'
            and getattr(engine, 'citation_prompt_version', 'citation_v1') == 'citation_v2')


def paragraphs(raw):
    """Index line-start bracket markers; duplicates stay separate, in byte order."""
    markers = list(MARKER.finditer(raw))
    counts = Counter()
    rows = []
    for i, marker in enumerate(markers):
        number = int(marker.group(1))
        counts[number] += 1
        rows.append({'number': number, 'occurrence': counts[number],
                     'span_bytes': [marker.start(), markers[i+1].start() if i+1 < len(markers) else len(raw)]})
    return rows


def structure(raw):
    counts = Counter(row['number'] for row in paragraphs(raw))
    return {'version': VERSION, 'source_bytes': len(raw),
            'literal_marker_count': sum(counts.values()),
            'literal_labels': sorted(counts),
            'repeated_labels': {str(k): v for k, v in sorted(counts.items()) if v > 1},
            'meaning': 'Literal bracket markers in this source, not decision identity or citation proof. '
                       'Index metadata is not received raw evidence or a semantic paragraph boundary.'}


def resolve(raw, number, occurrence=None):
    if type(number) is not int or number < 0:
        raise HarnessError('Literal paragraph number must be a nonnegative integer')
    if occurrence is not None and (type(occurrence) is not int or occurrence < 1):
        raise HarnessError('Literal paragraph occurrence is one-based')
    matches = [row for row in paragraphs(raw) if row['number'] == number]
    if not matches:
        return {'status': 'marker_not_found', 'number': number, 'matches': [],
                'note': 'No such literal marker in this source; this is not a citation decision.'}
    if occurrence is None and len(matches) > 1:
        return {'status': 'ambiguous_marker', 'number': number, 'matches': matches,
                'note': 'Choose a one-based occurrence; equal marker numbers do not establish equal decisions.'}
    occurrence = 1 if occurrence is None else occurrence
    match = next((row for row in matches if row['occurrence'] == occurrence), None)
    if match is None:
        return {'status': 'occurrence_not_found', 'number': number, 'matches': matches,
                'note': 'No such occurrence; no evidence was read and no citation decision was made.'}
    return {'status': 'literal_target', **match,
            'note': 'Open these source bytes; readiness is counted only after their response is received.'}


def nearby_context(raw, spans):
    """Prefer anchor/support neighborhoods, preserving every original target span."""
    rows = paragraphs(raw)
    result = []
    for span in spans:
        for i, row in enumerate(rows):
            if max(span[0], row['span_bytes'][0]) >= min(span[1], row['span_bytes'][1]):
                continue
            # Whole literal block and immediately adjacent block on each side.
            # This locates text, and makes no assertion about shared attribution.
            left, right = rows[max(0, i-1)]['span_bytes'][0], rows[min(len(rows)-1, i+1)]['span_bytes'][1]
            if [left, right] not in result:
                result.append([left, right])
            if len(result) == 6:
                return result
    return result


def read_parameters(parameters):
    """Two explicit routes in the existing tool; keep retention controls in both."""
    from copy import deepcopy
    result = deepcopy(parameters)
    result['properties'].update(paragraph_number={'type': 'integer', 'minimum': 0},
                                occurrence={'type': 'integer', 'minimum': 1})
    result['required'] = []
    result['anyOf'] = []
    for required, excluded in (('focus', {'paragraph_number', 'occurrence'}),
                               ('paragraph_number', {'focus'})):
        properties = {k: deepcopy(v) for k, v in result['properties'].items() if k not in excluded}
        result['anyOf'].append({'type': 'object', 'properties': properties,
                                'required': [required], 'additionalProperties': False})
    return result
