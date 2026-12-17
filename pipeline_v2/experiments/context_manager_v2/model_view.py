"""Compact CM4 model input while retaining canonical dispatch data at the host."""
from copy import deepcopy
from hashlib import sha256
import re

from .input_compaction import VERSION as PROJECTION_V2_VERSION


_OPAQUE = re.compile(r'(?:[a-f0-9]{32,}|[a-z][a-f0-9]{16,}|need-[a-f0-9]+|qn-.+|\d{6}:[a-f0-9:.-]+)\Z')
_ISSUED_HANDLE = re.compile(
    r'(?:case|page|target|identity|continue|revisit|survey-region|survey-page|citation-target|'
    r'context|source|region|read|reload|query|paragraph|candidate|need|gate)-[a-f0-9]{12,}\Z')
_V2_PRIOR_ALIAS = re.compile(r'r[a-f0-9]{10,}\Z')
_LITERAL_FIELDS = {'text', 'preview', 'reason', 'retrieval_query', 'finding', 'issue', 'intent', 'focus', 'anchor_quote', 'proposition_quote',
                   'source_proposition', 'guidance', 'message', 'hint', 'description',
                   'when', 'examples', 'result', 'heading', 'label', 'missing_reason',
                   'reported_missing_evidence', 'attribution_cues'}
_V2_LITERAL_FIELDS = _LITERAL_FIELDS | {'source_label', 'observed_text', 'speaker', 'uncertainties', 'retrieval_query'}
_HOST_FIELDS = {'binding', 'open_ref', 'source_hash', 'query_source_hash', 'text_sha256',
                'schema_fingerprint', 'cm_schema_fingerprint', 'tree_binding', 'source_revision',
                'provenance_overlay', 'reading_expansion', 'paragraph_span_bytes', 'text_hash',
                'replacement_context_parents', 'requires_replacement_lineage'}
_M6_HOST_FIELDS = {'channel', 'policy_version', 'audit_untriggered', 'max_reviews',
                   'no_progress_actions', 'hybrid_budget_remaining', 'schema_fingerprint',
                   'requested_context_bindings', 'failed_selector_bindings'}
_SIDE_NAMES = {'A': 'query case', 'B': 'candidate case', 'A+B': 'both cases'}
_INTERNAL_SIDES = {name: side for side, name in _SIDE_NAMES.items()}
_SIDE_FIELDS = {'side', 'identity_support_choice', 'counterevidence_choice'}
_TOOL_TERMS = {
    'raw A/B excerpts': 'raw excerpts from the query case and candidate case',
    'a known A/B pair': 'a known pair of query and candidate cases',
    'chosen A/B pair only': 'selected query and candidate cases only',
    'raw query A': 'raw text of the query case',
    'query A': 'the query case',
    'raw A excerpts': 'raw excerpts from the query case',
    'raw A.': 'raw text from the query case.',
    'Raw A text': 'Raw text from the query case',
    'current A': 'the current query case excerpt',
    'map of A': 'map of the query case',
    'A context': 'query case context',
    'raw B passages': 'raw passages from the candidate case',
    'within B': 'within the candidate case',
    'whether A cites or relies on B': 'whether the query case cites or relies on the candidate case',
    'A-to-B use': 'use of the candidate case by the query case',
    'Do not infer A-to-B merely because both quote C.': 'A shared quotation from a third case is insufficient to infer reliance.',
}


def _tool_guidance(value, field=None):
    if isinstance(value, dict):
        return {key: _tool_guidance(item, key) for key, item in value.items()}
    if isinstance(value, list):
        return [_tool_guidance(item, field) for item in value]
    if isinstance(value, str) and field in {'description', 'when', 'result', 'examples', 'choices_from'}:
        for old, new in _TOOL_TERMS.items():
            value = value.replace(old, new)
    return value


def _cue_text(cue, raw, start, end):
    span = cue.get('span_bytes')
    if not isinstance(span, (list, tuple)) or len(span) != 2 or not all(type(n) is int for n in span):
        return None
    left, right = span
    if start <= left < right <= end:
        return raw[left-start:right-start].decode('utf-8')
    return None


def _structure(record):
    """Keep paragraph identity, ownership and quotation cues visible to the model."""
    result = []
    raw = record['text'].encode('utf-8')
    start, end = record['span_bytes']
    for component in record.get('provenance', {}).get('components', []):
        kind = component.get('unit_kind')
        if kind == 'whitespace':
            continue
        row = {}
        if component.get('unit_id'):
            row['unit_ref'] = component['unit_id']
        if component.get('handle'):
            row['paragraph_ref'] = component['handle']
        if component.get('observed_marker') is not None:
            row['paragraph'] = component['observed_marker']
        if kind not in ('paragraph', None):
            row['kind'] = kind
        role = component.get('paragraph_role')
        if role not in (None, 'unknown'):
            row['role'] = role
        if component.get('attribution_unit_id'):
            row['attribution_source'] = component['attribution_unit_id']
        cues = []
        for cue in component.get('role_evidence_refs', []):
            text = _cue_text(cue, raw, start, end)
            if text is not None:
                cues.append(text)
            else:
                row['attribution_cue_outside_excerpt'] = True
        if cues:
            row['attribution_cues'] = list(dict.fromkeys(cues))
        ownership = []
        for cue in component.get('ownership_cue_observations', []):
            if not isinstance(cue, dict):
                continue
            observation = {key: cue[key] for key in ('kind', 'role', 'speaker_role', 'speaker',
                                                     'type', 'label', 'observed_text', 'text') if key in cue}
            text = _cue_text(cue, raw, start, end)
            if text is not None:
                observation['text'] = text
            elif cue.get('span_bytes'):
                observation['outside_excerpt'] = True
            if observation and observation not in ownership:
                ownership.append(observation)
        if ownership:
            row['ownership_cues'] = ownership
        uncertainties = component.get('uncertainties', [])
        if uncertainties:
            row['uncertainties'] = uncertainties
        if row and row not in result:
            result.append(row)
    return result


def _compact(payload):
    wire = deepcopy(payload)
    wire.pop('query_source_hash', None)
    wire.pop('cm_schema_fingerprint', None)
    wire.pop('observation_scope', None)
    wire['context_projection'] = 'compact_model_view'
    wire['excerpts'] = [
        {**{key: record[key] for key in ('case_id', 'ref', 'span_bytes', 'text')},
         **({'provenance': {'source_label': record['provenance']['source_label']}}
            if record.get('provenance', {}).get('source_label') else {}),
         'structure': _structure(record)}
        for record in payload['excerpts']
    ]
    m6 = wire['m6']
    if sides := m6.get('assessment_ref_sides'):
        m6['assessment_ref_sides'] = {'query case': sides['A'], 'candidate case': sides['B_by_candidate']}
    if 'available_tools' in wire:
        wire['available_tools'] = _tool_guidance(wire['available_tools'])
        retained = False
        controls = set()
        for tool in wire['available_tools']:
            fields = tool.get('parameters', {}).get('properties', {})
            if 'retain_evidence' in fields:
                retained = True
                fields.pop('retain_evidence')
            for name in ('ready', 'missing_reason', 'release_requests'):
                if name in fields:
                    controls.add(name)
                    fields.pop(name)
        if retained or controls:
            # Decoder retains exact optional schemas; describe common controls
            # once instead of copying the object into every reading tool.
            guidance = []
            if retained:
                guidance.append('Optional read retain_evidence={a_refs:[],b_identity_refs:[],b_rule_refs:[]} replaces selection; omit keeps. Use current/retained refs.')
            if controls:
                guidance.append('Optional fields: ' + ', '.join(sorted(controls)) + '.')
            if 'release_requests' in controls:
                guidance.append('release_requests:[{request_key,reason}] releases unread scopes.')
            wire['m6']['evidence_controls'] = ' '.join(guidance)
    for key in _M6_HOST_FIELDS:
        m6.pop(key, None)
    for row in m6.get('source_needs', {}).values():
        anchor = row.get('a_anchor')
        if anchor:
            row['anchor_quote'] = anchor['text']
        for key in list(row):
            if key not in ('source_need_id', 'intent', 'route', 'source_proposition', 'anchor_quote', 'a_refs'):
                row.pop(key)
    for row in m6.get('a_paragraphs', {}).values():
        for key in list(row):
            if key not in ('paragraph_handle', 'paragraph_coverage', 'span_bytes', 'source_ref'):
                row.pop(key)
    for segment in m6.get('source_gate_segments', {}).values():
        segment.pop('source_ref', None)
    for row in m6.get('candidates', {}).values():
        row.pop('open_ref', None)
        for lead in row.get('leads', []):
            lead.pop('channel_ranks', None)
            lead.pop('discovery_channel', None)
            lead.pop('score', None)
    return wire


def project(payload, schema, *, compact_v2=False):
    """Return a compact payload, equivalent wire schema, and short-to-canonical refs."""
    wire = _compact(payload)
    if compact_v2:
        return _project_v2(wire, schema)
    aliases, canonical_aliases = {}, {}

    def alias(value):
        if not _OPAQUE.fullmatch(value):
            return value
        if value in canonical_aliases:
            return canonical_aliases[value]
        digest = sha256(value.encode('utf-8')).hexdigest()
        length = 10
        key = 'r' + digest[:length]
        while key in aliases and aliases[key] != value:
            length += 2
            if length > len(digest):
                raise ValueError('Model reference alias collision')
            key = 'r' + digest[:length]
        aliases[key] = value
        canonical_aliases[value] = key
        return key

    def transform(value, field=None):
        if isinstance(value, dict):
            result = {}
            for key, item in value.items():
                if key in _HOST_FIELDS:
                    continue
                # Text inside descriptions is literal, while a description object
                # still contains technical source refs and host binding fields.
                if key in _LITERAL_FIELDS and isinstance(item, str):
                    result[alias(key)] = item
                elif key == 'examples':
                    result[key] = deepcopy(item)
                else:
                    item_field = field if field in _SIDE_FIELDS and key in ('enum', 'const') else key
                    result[alias(key)] = transform(item, item_field)
            return result
        if isinstance(value, list):
            return [transform(item, field) for item in value]
        if isinstance(value, tuple):
            return [transform(item, field) for item in value]
        if isinstance(value, str):
            if field in _SIDE_FIELDS:
                return _SIDE_NAMES.get(value, value)
            return value if field in _LITERAL_FIELDS else alias(value)
        return value

    wire = transform(wire)
    wire_schema = transform(schema)
    # The tool description in the prompt may use lookup paths. Explicit enums
    # in its schema are projected by the same alias table as those lookup maps.
    return wire, wire_schema, aliases


def _project_v2(payload, schema):
    """Short local refs while keeping literal text and schema field names exact."""
    from .input_compaction import compact_metadata
    wire = compact_metadata(payload)
    aliases, canonical_aliases = {}, {}
    reserved = set()

    def reserve(value):
        if isinstance(value, dict):
            for key, item in value.items():
                reserved.add(key)
                reserve(item)
        elif isinstance(value, (list, tuple)):
            for item in value:
                reserve(item)
        elif isinstance(value, str):
            reserved.add(value)
    reserve(wire)
    reserve(schema)
    counter = 0

    def alias(value):
        nonlocal counter
        if not isinstance(value, str) or not (_OPAQUE.fullmatch(value) or _ISSUED_HANDLE.fullmatch(value)
                                             or _V2_PRIOR_ALIAS.fullmatch(value)):
            return value
        if value not in canonical_aliases:
            while True:
                counter += 1
                key = 'r' + str(counter)
                if key not in reserved and key not in aliases:
                    break
            aliases[key] = value
            canonical_aliases[value] = key
        return canonical_aliases[value]

    def schema_value(value, field=None):
        if isinstance(value, dict):
            return {key: schema_value(item, key) for key, item in value.items()}
        if isinstance(value, list):
            return [schema_value(item, field) for item in value]
        return alias(value)

    def transform_schema(value, field=None):
        if isinstance(value, dict):
            result = {}
            for key in sorted(value):
                item = value[key]
                if key in ('properties', 'patternProperties', '$defs', 'definitions', 'dependentSchemas'):
                    # JSON-schema property/definition names are never source refs.
                    result[key] = {name: transform_schema(child, name) for name, child in item.items()}
                elif key in ('enum', 'const'):
                    if field in _SIDE_FIELDS:
                        def side(child):
                            return [side(v) for v in child] if isinstance(child, list) else _SIDE_NAMES.get(child, child)
                        result[key] = side(item)
                    elif field in _V2_LITERAL_FIELDS or field in ('action', 'name'):
                        result[key] = deepcopy(item)
                    else:
                        result[key] = schema_value(item)
                elif key in ('required', 'dependentRequired', 'description', 'title', 'examples',
                             'default', 'pattern', 'format', '$id', '$schema', '$ref', 'propertyNames'):
                    result[key] = deepcopy(item)
                else:
                    result[key] = transform_schema(item, field)
            return result
        if isinstance(value, (list, tuple)):
            return [transform_schema(item, field) for item in value]
        return value

    def transform(value, field=None):
        if isinstance(value, dict):
            result = {}
            for key in sorted(value):
                item = value[key]
                if key in _HOST_FIELDS:
                    continue
                if key == 'examples':
                    result[key] = deepcopy(item)
                elif key == 'parameters' and isinstance(item, dict):
                    result[key] = transform_schema(item)
                elif key == 'tool_field_specs' and isinstance(item, dict):
                    result[key] = {name: transform_schema(spec) for name, spec in item.items()}
                elif key in _V2_LITERAL_FIELDS and isinstance(item, str):
                    result[key] = item
                else:
                    next_field = field if field in _SIDE_FIELDS and key in ('enum', 'const') else key
                    result[alias(key)] = transform(item, next_field)
            return result
        if isinstance(value, (list, tuple)):
            return [transform(item, field) for item in value]
        if isinstance(value, str):
            if field in _SIDE_FIELDS:
                return _SIDE_NAMES.get(value, value)
            if field in _V2_LITERAL_FIELDS or field in ('name', 'action', 'canonical_action', 'model_tool'):
                return value
            return alias(value)
        return value

    wire = transform(wire)
    wire_schema = transform_schema(schema)
    return wire, wire_schema, aliases


def restore_action(action, aliases, *, compact_v2=False):
    """Resolve issued argument refs without changing free-form model text."""
    restored = deepcopy(action)
    args = restored.get('args')
    if not isinstance(args, dict):
        return restored

    if compact_v2:
        def restore_fields(value):
            if isinstance(value, list):
                return [restore_fields(item) for item in value]
            if not isinstance(value, dict):
                return value
            result = {}
            for field, item in value.items():
                if field.endswith(('_ref', '_refs')) or field in ('counterevidence', 'request_key'):
                    def resolve_ref(ref):
                        if isinstance(ref, list):
                            return [resolve_ref(v) for v in ref]
                        if isinstance(ref, dict):
                            return restore_fields(ref)
                        return aliases.get(ref, ref) if isinstance(ref, str) else ref
                    result[field] = resolve_ref(item)
                elif field in _SIDE_FIELDS:
                    result[field] = _INTERNAL_SIDES.get(item, item) if isinstance(item, str) else item
                elif field in ('items', 'assessments', 'a_supports', 'retain_evidence', 'release_requests', 'speaker'):
                    result[field] = restore_fields(item)
                else:
                    result[field] = deepcopy(item)
            return result
        restored['args'] = restore_fields(args)
        return restored

    def resolve(value):
        if isinstance(value, str):
            return aliases.get(value, value)
        if isinstance(value, list):
            return [resolve(item) for item in value]
        if isinstance(value, dict):
            return {key: resolve(item) for key, item in value.items()}
        return value

    for field, value in args.items():
        if field.endswith(('_ref', '_refs')) or field == 'counterevidence':
            args[field] = resolve(value)
        elif field == 'retain_evidence' and isinstance(value, dict):
            for role in ('a_refs', 'b_identity_refs', 'b_rule_refs'):
                if role in value:
                    value[role] = resolve(value[role])
        elif field == 'release_requests' and isinstance(value, list):
            for request in value:
                if isinstance(request, dict) and 'request_key' in request:
                    request['request_key'] = resolve(request['request_key'])
        elif field in _SIDE_FIELDS and isinstance(value, str):
            args[field] = _INTERNAL_SIDES.get(value, value)
        elif field == 'speaker' and isinstance(value, dict) and isinstance(side := value.get('side'), str):
            value['side'] = _INTERNAL_SIDES.get(side, side)
    return restored


def expand_candidate_text(wire, rows, aliases):
    """Reconstruct only source-bound literal slices actually present on the wire."""
    if 'candidate_text_blocks' not in wire:
        return wire
    blocks = wire['candidate_text_blocks']
    if not isinstance(blocks, dict) or not blocks:
        return None
    canonical = {row['ref']: row for row in rows}
    if len(canonical) != len(rows) or len(set(aliases.values())) != len(aliases):
        return None
    result = deepcopy(wire)
    result.pop('candidate_text_blocks')
    if result.pop('candidate_text_guidance', None) != _CANDIDATE_TEXT_GUIDANCE:
        return None
    used, seen = set(), set()
    for item in result.get('excerpts', []):
        if 'text_block' not in item:
            continue
        key = item.pop('text_block')
        ref = aliases.get(item.get('ref'), item.get('ref'))
        row = canonical.get(ref)
        if not isinstance(key, str):
            return None
        block = blocks.get(key)
        if ref in seen or key in aliases or key in canonical or row is None or not isinstance(block, dict) or 'text' in item:
            return None
        seen.add(ref)
        used.add(key)
        span, outer = item.get('span_bytes'), block.get('span_bytes')
        if not all(isinstance(v, (list, tuple)) and len(v) == 2 and all(type(n) is int for n in v) for v in (span, outer)):
            return None
        if not (outer[0] <= span[0] < span[1] <= outer[1]) or not isinstance(block.get('text'), str):
            return None
        raw = block['text'].encode('utf-8')
        if len(raw) != outer[1]-outer[0] or (block.get('case_id'), block.get('source_hash')) != (row['case_id'], row.get('source_hash')):
            return None
        if block.get('source_version') != repr((row.get('source_version'), row.get('version'), row.get('source_revision'))):
            return None
        if item.get('case_id') != row['case_id'] or list(span) != list(row['span_bytes']):
            return None
        try:
            item['text'] = raw[span[0]-outer[0]:span[1]-outer[0]].decode('utf-8')
        except UnicodeDecodeError:
            return None
        if item['text'] != row['text']:
            return None
    if used != set(blocks):
        return None
    # Every block byte must be accounted for by an original canonical ref.
    for key in used:
        spans = sorted(tuple(item['span_bytes']) for item in wire['excerpts'] if item.get('text_block') == key)
        cursor = blocks[key]['span_bytes'][0]
        for left, right in spans:
            if left > cursor:
                return None
            cursor = max(cursor, right)
        if cursor != blocks[key]['span_bytes'][1]:
            return None
    return result


def deduplicate_candidate_text(wire, rows, aliases):
    """Offer shared UTF-8 blocks; caller must measure the complete rendered input."""
    if 'candidate_text_blocks' in wire or 'candidate_text_guidance' in wire:
        return wire
    canonical = {row['ref']: row for row in rows}
    if len(canonical) != len(rows) or len(set(aliases.values())) != len(aliases):
        return wire
    context = wire.get('m6', {}).get('cm_context', {})
    candidate_id = context.get('candidate_id')
    if context.get('mode') not in ('assessment', 'identity_check') or not candidate_id:
        return wire
    groups = {}
    seen = set()
    for index, item in enumerate(wire.get('excerpts', [])):
        ref = aliases.get(item.get('ref'), item.get('ref'))
        if ref in seen:
            return wire
        seen.add(ref)
        row = canonical.get(ref)
        if row is None or row.get('case_id') != candidate_id or not row.get('source_hash') or item.get('source_hash', row['source_hash']) != row['source_hash']:
            continue
        span = row.get('span_bytes')
        if not (isinstance(span, (list, tuple)) and len(span) == 2 and all(type(n) is int for n in span) and 0 <= span[0] < span[1]):
            continue
        if (item.get('case_id') != row['case_id'] or item.get('text') != row.get('text') or list(item.get('span_bytes', [])) != list(span)
                or not isinstance(row.get('text'), str) or len(row['text'].encode('utf-8')) != span[1]-span[0]):
            continue
        version = repr((row.get('source_version'), row.get('version'), row.get('source_revision')))
        groups.setdefault((row['case_id'], row['source_hash'], version), []).append((index, row))
    result = deepcopy(wire)
    blocks = {}
    for (case_id, source_hash, version), members in groups.items():
        members.sort(key=lambda pair: tuple(pair[1]['span_bytes']))
        components = []
        for member in members:
            if not components or member[1]['span_bytes'][0] >= max(r['span_bytes'][1] for _, r in components[-1]):
                components.append([])
            components[-1].append(member)
        for component in components:
            if len(component) < 2:
                continue
            start = component[0][1]['span_bytes'][0]
            raw = b''
            valid = True
            for _, row in component:
                left, right = row['span_bytes']
                value = row['text'].encode('utf-8')
                overlap = min(len(raw)-(left-start), len(value))
                if overlap < 0 or raw[left-start:left-start+overlap] != value[:overlap]:
                    valid = False
                    break
                raw += value[overlap:]
            if not valid:
                continue
            key = 'candidate_text_' + str(len(blocks)+1)
            def contains(value):
                if isinstance(value, dict):
                    return key in value or any(contains(v) for v in value.values())
                if isinstance(value, (list, tuple)):
                    return any(contains(v) for v in value)
                return value == key
            if key in aliases or key in canonical or contains(wire):
                return wire
            blocks[key] = {'case_id': case_id, 'source_hash': source_hash, 'source_version': version,
                           'span_bytes': [start, start+len(raw)], 'text': raw.decode('utf-8')}
            for index, _ in component:
                result['excerpts'][index].pop('text')
                result['excerpts'][index]['text_block'] = key
    if not blocks:
        return wire
    result['candidate_text_blocks'] = blocks
    result['candidate_text_guidance'] = _CANDIDATE_TEXT_GUIDANCE
    return result if expand_candidate_text(result, rows, aliases) == wire else wire


_CANDIDATE_TEXT_GUIDANCE = ('Each excerpt text_block points to candidate_text_blocks. Its original span_bytes selects only that UTF-8 byte slice relative to the block span start. Preserve each excerpt ref, role and attribution separately; block keys are not action refs.')


def compact_case_profile_line(guidance, observations):
    """Render a bounded one-line optional observation without host metadata."""
    line=guidance+' | '.join(observations)
    if len(line)>1200 or any(c in line for c in '\r\n'):raise ValueError('Invalid compact observation')
    return line
