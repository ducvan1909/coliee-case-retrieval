"""Offline adapter around existing prepare, fitting, and provider serialization.

No send/admit method is called. Supply only an isolated fixture engine and local
transport. Production engines/campaigns are outside this prototype's contract.
"""
from copy import deepcopy
from dataclasses import dataclass, replace
import json
from pipeline_v2.agent_harness.contracts import encode
from .prototype import PROFILE_NONE, project_profile, shared_context

SECTION = 'compact_case_profiles'

@dataclass(frozen=True)
class ProfileInput:
    host: object
    raw: bytes
    binding: object
    selection: object = None


def serialized_body(transport, payload, schema, spec):
    """Use the actual frozen prompt verifier and OpenRouter body formatter."""
    prompt, _ = transport.verify_frozen_request(encode(payload), schema, spec)
    body = transport._request_body(prompt, schema, spec['output_token_cap'])
    return json.dumps(body, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')


def fit_prepared(engine, prepared, profiles=(), variant=PROFILE_NONE, policy=None):
    """Add to a detached baseline; drop before any evidence can be removed.

    Returns host audit information alongside wire/provider bytes. Never returns
    an admitting manifest: the baseline manifest remains authoritative only for
    the original request and cannot authorize this experimental payload.
    """
    baseline = deepcopy(prepared['payload'])
    manifest = prepared['manifest']
    schema = deepcopy(manifest['schema'])
    spec = deepcopy(manifest.get('cm_prompt_spec'))
    transport = engine.input_policy.transport
    original_body = serialized_body(transport, baseline, schema, spec)
    result = {'variant': PROFILE_NONE, 'payload': baseline, 'schema': schema,
              'spec': spec, 'provider_body': original_body, 'fallback': False,
              'reason': 'disabled', 'evidence_changed': False}
    if variant == PROFILE_NONE:
        return result
    try:
        if SECTION in baseline:
            raise ValueError('Existing compact section')
        inputs = tuple(profiles)
        dtos = {}
        for item in inputs:
            projection = project_profile(item.host, item.raw, item.binding, variant, policy, item.selection)
            if projection.reason == 'validation_failed':
                raise ValueError('Profile validation failed')
            role = item.binding.source_role
            if not request_binding_valid(item.binding, prepared):
                raise ValueError('Request source binding unavailable')
            if role in dtos:
                raise ValueError('Ambiguous role')
            dto = projection.dto
            if variant == 'PROFILE_SELECTIVE' and dto is not None:
                seen = build_visibility(item.host, item.raw, item.binding, prepared)
                dto = replace(dto, fields=tuple(f for f in dto.fields if f.name not in seen))
                if not dto.fields:
                    dto = None
            dtos[role] = dto
        section = shared_context(dtos.get('query case'), dtos.get('candidate case'))
        if not section:
            result['reason'] = 'empty'
            return result
        proposed = deepcopy(baseline)
        proposed[SECTION] = section
        fitted, _, frozen = engine.input_policy.prepare(proposed, schema,
            max_payload_tokens=engine.harness.budget.max_payload_tokens)
        restored = deepcopy(fitted)
        if restored.pop(SECTION, None) != section or restored != baseline:
            raise ValueError('Baseline evidence or tools changed')
        if frozen['instructions'] != spec['instructions']:
            raise ValueError('Instructions changed')
        cap = getattr(transport, 'max_context_tokens', None)
        if cap is not None and frozen['input_tokens'] + frozen['output_token_cap'] > cap:
            raise ValueError('Context budget exceeded')
        # Revalidate host bindings after fitting, before final serialization.
        repeated = {}
        for item in inputs:
            if not request_binding_valid(item.binding, {**prepared, 'payload': restored}):
                raise ValueError('Final request binding failed')
            checked = project_profile(item.host, item.raw, item.binding, variant, policy, item.selection)
            if checked.reason == 'validation_failed':
                raise ValueError('Final binding failed')
            dto = checked.dto
            if variant == 'PROFILE_SELECTIVE' and dto is not None:
                seen = build_visibility(item.host, item.raw, item.binding, prepared)
                dto = replace(dto, fields=tuple(f for f in dto.fields if f.name not in seen))
                if not dto.fields:
                    dto = None
            repeated[item.binding.source_role] = dto
        if shared_context(repeated.get('query case'), repeated.get('candidate case')) != section:
            raise ValueError('Projection changed')
        body = serialized_body(transport, fitted, schema, frozen)
        # Verify the serialized provider envelope changes only its user message.
        old, new = json.loads(original_body), json.loads(body)
        old.pop('messages'); new.pop('messages')
        if old != new:
            raise ValueError('Provider envelope changed')
        return {**result, 'variant': variant, 'payload': fitted, 'spec': frozen,
                'provider_body': body, 'reason': 'selected'}
    except Exception:
        # Error detail is intentionally host-generic; no profile sent on failure.
        return {**result, 'fallback': True, 'reason': 'verification_or_budget_failed'}


def offline_prepare(engine, profiles=(), variant=PROFILE_NONE, policy=None):
    """Caller must supply a fixture/mock engine, never an operational campaign."""
    prepared = engine.prepare(admit=False)
    if prepared.get('status') != 'ready' or prepared.get('admitted') is not False:
        raise ValueError('Offline preparation did not produce a non-admitted request')
    return fit_prepared(engine, prepared, profiles, variant, policy)


def build_visibility(host, raw, binding, prepared):
    """Prove complete field display from canonical rows and actual final wire.

    Returns host-only field names. Missing request/revision/source evidence never
    hides information. No substring search of prompt, feedback or profile text.
    """
    from hashlib import sha256
    from pipeline_v2.agent_harness.contracts import fingerprint
    from pipeline_v2.experiments.context_manager_v2.model_view import expand_candidate_text
    try:
        from pipeline_v2.experiments.context_manager_v2.case_identity_profile import validate_profile
        validate_profile(host, raw, expected_role=binding.source_role,
                         expected_version=binding.source_version,
                         expected_case_id=binding.case_id, expected_hash=binding.source_hash)
        manifest, wire = prepared['manifest'], prepared['payload']
        if not request_binding_valid(binding, prepared):
            return frozenset()
        aliases = manifest.get('wire_aliases', {})
        rows = manifest['excerpts']
        expanded = expand_candidate_text(wire, rows, aliases)
        if expanded is None:
            return frozenset()
        visible = []
        for row in rows:
            if row.get('case_id') != binding.case_id or row.get('source_hash') != binding.source_hash:
                continue
            if row.get('source_version') != binding.source_version:
                continue
            start, end = row['span_bytes']
            if row['text'] != raw[start:end].decode('utf-8'):
                continue
            if row.get('text_sha256') != sha256(row['text'].encode('utf-8')).hexdigest():
                continue
            for item in expanded.get('excerpts', []):
                if (item.get('case_id') == row['case_id']
                        and aliases.get(item.get('ref'), item.get('ref')) == row['ref']
                        and item.get('text') == row['text']
                        and item.get('span_bytes') == row['span_bytes']):
                    visible.append((start, end))
        # A bare value is insufficient: retain its complete original source
        # line/cue. Inference semantics are host-derived, so never omit inferred
        # fields even if the underlying date/name literal has been displayed.
        def whole_line_seen(value):
            left, right = value.span_bytes
            line_start = raw.rfind(b'\n', 0, left) + 1
            line_end = raw.find(b'\n', right)
            if line_end < 0:
                line_end = len(raw)
            return any(start <= line_start < line_end <= end for start, end in visible)
        return frozenset(field.name for field in host.fields if field.values
            and all(value.status == 'explicit' for value in field.values)
            and all(whole_line_seen(value) for value in field.values))
    except (KeyError, TypeError, ValueError, AttributeError):
        return frozenset()






def request_binding_valid(binding, prepared):
    """Check a modern request proof against the actual baseline wire source.

    This is source attribution only; it creates no delivery or lifecycle grant.
    Final-fit callers remove only the compact section before rechecking.
    """
    from hashlib import sha256
    from pipeline_v2.agent_harness.contracts import fingerprint
    try:
        manifest, wire = prepared['manifest'], prepared['payload']
        proof = manifest['review_evidence_visibility']
        source = proof['binding']
        context = manifest['context']
        if (not manifest['request_id'] or type(context['revision']) is not int
                or proof['request_id'] != manifest['request_id']
                or proof['revision'] != context['revision']
                or proof['payload_sha256'] != sha256(encode(wire)).hexdigest()
                or proof['schema_sha256'] != fingerprint(manifest['schema'])):
            return False
        if wire['query_id'] != source['query_case_id']:
            return False
        active = wire['m6']['cm_context']['candidate_id']
        if active != source['candidate_id']:
            return False
        context_active = context.get('passage_session', {}).get('candidate_id')
        if context_active is not None and context_active != active:
            return False
        if context.get('candidate_id') is not None and context['candidate_id'] != active:
            return False
        if binding.source_role == 'query case':
            return (binding.case_id == source['query_case_id']
                    and binding.source_hash == source['query_source_hash'])
        if binding.source_role == 'candidate case':
            return (binding.case_id == active
                    and binding.source_hash == source['candidate_source_hash'])
        return False
    except (KeyError, TypeError, ValueError, AttributeError):
        return False
