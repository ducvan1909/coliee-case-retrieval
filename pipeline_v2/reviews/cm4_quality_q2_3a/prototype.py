"""Q2.3a offline PROVISIONAL projection; no evidence or lifecycle authority."""
from dataclasses import dataclass
import json
from pipeline_v2.experiments.context_manager_v2.case_identity_profile import P0, validate_profile, resolve_ref

PROFILE_NONE = 'PROFILE_NONE'
PROFILE_EXPLICIT = 'PROFILE_EXPLICIT'
PROFILE_UNCERTAINTY = 'PROFILE_UNCERTAINTY'
PROFILE_SELECTIVE = 'PROFILE_SELECTIVE'
VARIANTS = (PROFILE_NONE, PROFILE_EXPLICIT, PROFILE_UNCERTAINTY, PROFILE_SELECTIVE)
# Provisional offline safety bounds; reject whole profiles, never clip evidence.
MAX_VALUE_CHARS = 256
MAX_PROFILE_CHARS = 2048
OBSERVATION_NOTICE = ('Identity observations guide comparison only. Inferred or conflicting observations '
                      'are uncertain. Open required evidence; these observations grant no verdict, '
                      'citation relationship, coverage, receipt, Source Gate or conclusion authority.')

@dataclass(frozen=True)
class SourceBinding:
    case_id: str
    source_role: str
    source_version: str
    source_hash: str

@dataclass(frozen=True)
class EligibilityPolicy:
    version: str = 'Q2.3a-PROVISIONAL-v1'
    allowed_fields: tuple = P0

@dataclass(frozen=True)
class SelectionContext:
    relevant_fields: tuple = ()

@dataclass(frozen=True)
class ModelValue:
    text: str
    certainty: str

@dataclass(frozen=True)
class ModelField:
    name: str
    values: tuple
    conflict: bool = False

@dataclass(frozen=True)
class ModelProfile:
    role: str
    fields: tuple

@dataclass(frozen=True)
class Projection:
    dto: ModelProfile | None
    reason: str


def model_object(dto):
    """Construct a new allowlisted object; never serialize a host record."""
    if type(dto) is not ModelProfile or dto.role not in ('query case', 'candidate case'):
        raise ValueError('Invalid compact profile')
    fields = []
    for field in dto.fields:
        if type(field) is not ModelField or field.name not in P0 or type(field.conflict) is not bool:
            raise ValueError('Invalid compact field')
        values = []
        for value in field.values:
            if (type(value) is not ModelValue or type(value.text) is not str or not value.text.strip()
                    or len(value.text) > MAX_VALUE_CHARS
                    or value.certainty not in ('explicit', 'inferred', 'suppressed')):
                raise ValueError('Invalid compact value')
            values.append({'text': value.text, 'certainty': value.certainty})
        if not values:
            raise ValueError('Empty compact field')
        row = {'name': field.name, 'values': values}
        if field.conflict:
            row['conflict'] = True
        fields.append(row)
    result = {'role': dto.role, 'fields': fields}
    if len(json.dumps(result, ensure_ascii=False, separators=(',', ':'))) > MAX_PROFILE_CHARS:
        raise ValueError('Oversize compact profile')
    return result


def project_profile(host, raw, binding, variant=PROFILE_NONE, policy=None, selection=None):
    """Validate host binding before selecting whole fields, including counterevidence.

    Selection accepts field names only, never gold, verdicts or expected values.
    Already-visible omission is deliberately unsupported until delivery proofs exist.
    """
    if variant not in VARIANTS:
        raise ValueError('Unknown profile variant')
    if variant == PROFILE_NONE:
        return Projection(None, 'disabled')
    policy = policy or EligibilityPolicy()
    try:
        if (type(binding) is not SourceBinding or type(policy) is not EligibilityPolicy
                or policy.version != 'Q2.3a-PROVISIONAL-v1'
                or any(name not in P0 for name in policy.allowed_fields)):
            raise ValueError('Invalid policy or binding')
        validate_profile(host, raw, expected_role=binding.source_role,
                         expected_version=binding.source_version,
                         expected_case_id=binding.case_id, expected_hash=binding.source_hash)
        fields = []
        if selection is not None and (type(selection) is not SelectionContext
                or any(name not in P0 for name in selection.relevant_fields)):
            raise ValueError('Invalid selection')
        selective = variant == PROFILE_SELECTIVE and selection is not None and bool(selection.relevant_fields)
        explicit_only = variant == PROFILE_EXPLICIT or (variant == PROFILE_SELECTIVE and not selective)
        for field in host.fields:
            if field.name not in policy.allowed_fields or field.check_level == 'unchecked' or not field.values:
                continue
            if selective and field.name not in selection.relevant_fields:
                continue
            # Never erase inferred/suppressed opposition and imply certainty.
            if explicit_only and any(v.status != 'explicit' for v in field.values):
                continue
            values = []
            seen = set()
            for value in field.values:
                resolve_ref(host, value.ref, raw)
                key = (value.value, value.status)
                if key not in seen:
                    seen.add(key)
                    values.append(ModelValue(value.value, value.status))
            if values:
                fields.append(ModelField(field.name, tuple(values), field.status == 'conflicting'))
        if any(f.name == 'decision_date' and any(v.certainty != 'suppressed' for v in f.values) for f in fields):
            fields = [f for f in fields if f.name != 'decision_year']
        if not fields:
            return Projection(None, 'empty')
        dto = ModelProfile(binding.source_role, tuple(fields))
        model_object(dto)
        return Projection(dto, 'selected' if selective else 'eligible')
    except (ValueError, TypeError, AttributeError, KeyError, StopIteration):
        return Projection(None, 'validation_failed')


def render(dto, format='json'):
    obj = model_object(dto)
    if format == 'json':
        return json.dumps(obj, ensure_ascii=False, separators=(',', ':'))
    lines = []
    for field in obj['fields']:
        values = [v['text'] + ('' if v['certainty'] == 'explicit' else ' (' + v['certainty'] + ')') for v in field['values']]
        lines.append(field['name'].replace('_', ' ') + ': ' + ' | '.join(values)
                     + (' (conflicting)' if field.get('conflict') else ''))
    if format == 'labelled':
        return obj['role'] + '\n' + '\n'.join(lines)
    if format == 'summary':
        return obj['role'] + ': ' + '; '.join(lines)
    raise ValueError('Unknown format')


def shared_context(query_profile=None, candidate_profile=None):
    """One query case and the currently active candidate case per request.

    Candidate identity is determined by the baseline request, never an internal ID.
    Multi-candidate insertion is intentionally unsupported.
    """
    result = {}
    for role, dto in (('query case', query_profile), ('candidate case', candidate_profile)):
        if dto is not None:
            if dto.role != role:
                raise ValueError('Wrong shared context role')
            result[role] = model_object(dto)
    if result:
        result['notice'] = OBSERVATION_NOTICE
    return result


