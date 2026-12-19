"""Explicit offline contracts; annotations belong in separate evaluation files."""
from copy import deepcopy
import json
import math
from pathlib import Path

VERSION = 'cm4-q31-offline-v1'
BINDING = ('episode_id', 'query_case_id', 'candidate_case_id', 'need_id')
TRACE_FIELDS = ('need', 'source', 'attribution', 'state', 'read_permissions',
                'release', 'receipt', 'aggregation', 'next_action', 'model_input')
SIGNALS = ('decision_reporter_year', 'quoted_signing_judge', 'citation_conflict',
           'suppressed_name', 'nested_quote', 'adopted_quote', 'pinpoint_outside_excerpt',
           'unresolved_paragraph', 'near_duplicate_id')


def strict(value, allowed, required):
    if not isinstance(value, dict) or set(value) - set(allowed) or set(required) - set(value):
        raise ValueError('Invalid offline object fields')


def binding(value):
    if value.get('version') != VERSION:
        raise ValueError('Unsupported offline version')
    for key in BINDING:
        if not isinstance(value.get(key), str) or not value[key].strip():
            raise ValueError('Missing episode binding: ' + key)
    return {key: value[key] for key in BINDING}


def span(value):
    return (isinstance(value, list) and len(value) == 2
            and all(type(v) is int for v in value) and 0 <= value[0] < value[1])


def unknown(value):
    if value is None or value == 'UNKNOWN': return True
    if isinstance(value, dict): return any(unknown(v) for v in value.values())
    if isinstance(value, list): return any(unknown(v) for v in value)
    return False


def canonical_json(value):
    """Type-preserving JSON comparison, excluding non-JSON/nonfinite values."""
    def validate(item):
        kind = type(item)
        if item is None or kind in (bool, int, str): return
        if kind is float:
            if not math.isfinite(item): raise ValueError('Nonfinite JSON value')
            return
        if kind is list:
            for nested in item: validate(nested)
            return
        if kind is dict and all(type(key) is str for key in item):
            for nested in item.values(): validate(nested)
            return
        raise ValueError('Expected JSON value with string object keys')
    validate(value)
    return json.dumps(value, sort_keys=True, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def read(path):
    def invalid_constant(value):
        raise ValueError('Nonfinite JSON constant: ' + value)
    return json.loads(Path(path).read_text(encoding='utf-8-sig'), parse_constant=invalid_constant)


def write(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(deepcopy(value), ensure_ascii=False, indent=2, allow_nan=False) + '\n', encoding='utf-8')
