"""Reviewed parser rejection adapter; all checkpoint identities are run data.

The pure reducer gate below reads no files and never calls a provider. Exact
runtime revisions describe the reviewed host defect, not incident identities.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.agent_harness.schema import ResponseSchemaError, parse_model_response

VERSION = 'cm4-response-schema-recovery-v1'
HOST_FILES = ('pipeline_v2/experiments/context_manager_v2/action_contract.py',
              'pipeline_v2/experiments/context_manager_v2/engine.py', 'pipeline_v2/agent_harness/schema.py')
# This reviewed source revision omitted ResponseSchemaError from its pause
# predicate. The same revision applies to arbitrary cohorts/checkpoints.
REVIEWED_AFFECTED_HOSTS = {(
    'a475a2f04aee564dc633c1db8d1170cfb2fd1245eb50cb1d1a833f693208222b',
    '97502597a1709e28e901497b76617323796118d4d04115448e73ae1400a07f2c',
    '2b4dca1666442e713a0d23611b9c1d6fe20fe061609408bde7153364308c305c')}
REVIEWED_PAUSED_HOSTS = REVIEWED_AFFECTED_HOSTS | {(
    'b35ee41febee51493057b81c4a1dd9782199c36aa724ec6074e36c53f398b6b9',
    '97502597a1709e28e901497b76617323796118d4d04115448e73ae1400a07f2c',
    '2b4dca1666442e713a0d23611b9c1d6fe20fe061609408bde7153364308c305c')}
EVENT_TERMINAL = 'host_terminal_reopened'
EVENT_PAUSED = 'response_schema_retry_authorized'
EVENTS = {EVENT_TERMINAL, EVENT_PAUSED}
AUTHORITY_VERSION = 'cm4-response-schema-authority-v1'
PROOF_KEYS = {'version', 'source_prefix_count', 'source_prefix_sha256', 'source_suffix_sha256',
              'request_id', 'admission_seq', 'admission_sha256', 'receipt_seq', 'receipt_sha256',
              'terminal_seq', 'terminal_sha256', 'raw_reply_sha256', 'manifest_sha256',
              'schema_sha256', 'admitted_schema', 'parser_error', 'reviewed_host',
              'source_result_sha256', 'event_kind', 'authorization_id'}


def parser_error(raw, schema):
    try:
        parsed = parse_model_response(raw)
    except ResponseSchemaError as exc:
        if str(exc) not in ('invalid_json', 'duplicate_json_key', 'nonfinite_json_number'):
            raise ValueError('Unsupported response parser rejection') from exc
        return {'exception': 'ResponseSchemaError', 'detail': str(exc)}
    error = next(Draft202012Validator(schema).iter_errors(parsed), None)
    if error is not None:
        return {'exception': 'ValidationError', 'detail': error.validator}
    raise ValueError('Saved model reply passes the admitted response schema')


def rejected(receipt):
    return bool(receipt and receipt.get('status') == 'malformed' and receipt.get('received_response') is True
                and receipt.get('schema_validation') == 'rejected' and not receipt.get('telemetry_error')
                and receipt.get('action') is None and receipt.get('error') in (
                    'response_rejected:ResponseSchemaError', 'scripted_rejected:ResponseSchemaError',
                    'response_rejected:ValidationError', 'scripted_rejected:ValidationError'))


def validate_host(review, compatibility=None, target_code=None, *, terminal=True):
    host = tuple(review.get(name) for name in HOST_FILES)
    if host not in (REVIEWED_AFFECTED_HOSTS if terminal else REVIEWED_PAUSED_HOSTS):
        raise ValueError('Source runtime is not a reviewed affected response parser host')
    if compatibility is not None:
        for name in HOST_FILES:
            target = (target_code or {}).get(name)
            if target != review[name] and {'from': review[name], 'to': target} not in compatibility['changes'].get(name, []):
                raise ValueError('Response recovery host transition is not reviewed: ' + name)


def inspect(case, native, result=None):
    """Verify parser/HTTP/admission provenance before classifying a recovery."""
    from pipeline_v2.agent_harness.ledger import RunState
    from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
    state = RunState(native)
    receipt = state.last_receipt or {}
    if not rejected(receipt) or state.in_flight or state.pending_action or state.active_action:
        raise ValueError('Response rejection is not a settled, received parser outcome')
    request_id = receipt['request_id']
    if request_id in state.action_request_ids or any(event.get('request_id') == request_id and
            event['kind'] in ('action_started', 'action_result') for event in native):
        raise ValueError('Rejected response has an executed action')
    terminal = native[-1] if state.final is not None else None
    if terminal is not None:
        final = terminal.get('final') or {}
        if (terminal['kind'] != 'run_stopped' or terminal['seq'] != receipt['seq'] + 1
                or final.get('stop_reason') != 'failure' or final.get('stop_detail') not in ('response_rejected', 'scripted_response_rejected')
                or final.get('workflow_complete') is True or final.get('review_status', '').startswith('partial_')):
            raise ValueError('Terminal outcome is not the reviewed host response rejection')
        if not receipt['error'].endswith(':ResponseSchemaError'):
            raise ValueError('Terminal parser exception is outside the reviewed host omission')
    elif native[-1] != receipt:
        raise ValueError('Paused parser receipt is not the current checkpoint head')
    admission = state.requests[request_id]
    if receipt['seq'] != admission['seq'] + 1:
        raise ValueError('Response parser receipt must immediately follow its rejected admission')
    plan = storage.read(Path(case) / 'PLAN.json')
    if plan.get('options', {}).get('action_contract_enabled') is not True:
        raise ValueError('Source query case did not enable the reviewed action contract')
    review = {name: plan['manifest']['code'].get(name) for name in HOST_FILES}
    validate_host(review, terminal=terminal is not None)
    relative = Path(admission['cm_manifest_path'])
    manifest_path = (Path(case) / 'work/native/session' / relative).resolve()
    if relative.is_absolute() or not manifest_path.is_relative_to((Path(case) / 'work/native/session').resolve()):
        raise ValueError('Response recovery native manifest escaped the query case')
    manifest = json.loads(manifest_path.read_bytes())
    if (fingerprint(manifest) != admission['cm_manifest_sha256'] or manifest['request_id'] != request_id
            or manifest['schema_sha256'] != fingerprint(manifest['schema'])
            or manifest['payload_sha256'] != sha256(admission['payload'].encode()).hexdigest()):
        raise ValueError('Response recovery admission manifest differs')
    folders = sorted((Path(case) / 'work/native/openrouter_requests').glob(request_id + '*'))
    if not folders:
        raise ValueError('Response recovery has no durable controller attempt')
    metadata = receipt.get('transport_metadata') or {}
    index = metadata.get('retry_index', 0)
    folder = Path(case) / 'work/native/openrouter_requests' / (request_id + ('-retry' + str(index) if index else ''))
    attempt = json.loads((folder / 'attempt.json').read_bytes())
    response = json.loads((folder / 'response.json').read_bytes())
    if (attempt['request_id'] != request_id or attempt['body_sha256'] != fingerprint(attempt['body'])
            or attempt['payload_sha256'] != manifest['payload_sha256'] or attempt['schema_sha256'] != manifest['schema_sha256']
            or attempt['body']['response_format']['json_schema']['schema'] != manifest['schema']
            or response['status_code'] != 200):
        raise ValueError('Response recovery HTTP/attempt binding differs')
    body = json.loads(response['body'])
    choices = body.get('choices', [])
    if (not isinstance(choices, list) or len(choices) != 1 or not isinstance(choices[0], dict)
            or choices[0].get('finish_reason') != 'stop' or metadata.get('finish_reason') != 'stop'
            or isinstance(body.get('error'), dict) or isinstance(choices[0].get('error'), dict)
            or not isinstance(choices[0].get('message'), dict)):
        raise ValueError('Response recovery excludes length or unknown finish reasons')
    raw = choices[0]['message']['content']
    if (not isinstance(raw, str) or not raw.strip() or raw != receipt.get('raw_model_reply')
            or not isinstance(body.get('id'), str) or not body['id'].strip()
            or metadata.get('call_id') != body.get('id')):
        raise ValueError('Response recovery raw reply/call identity differs from its receipt')
    usage = body.get('usage') or {}
    input_tokens, output_tokens = usage.get('prompt_tokens'), usage.get('completion_tokens')
    if (type(input_tokens) is not int or not 0 <= input_tokens <= admission['admitted_input_tokens'] or type(output_tokens) is not int
            or not 0 <= output_tokens <= admission['output_token_cap']
            or receipt.get('input_tokens') != input_tokens or receipt.get('output_tokens') != output_tokens
            or metadata.get('api_usage', usage) != usage):
        raise ValueError('Response recovery provider usage differs from the receipt or admitted cap')
    if metadata.get('reported_model') != body.get('model') or metadata.get('provider') != body.get('provider'):
        raise ValueError('Response recovery provider/model identity differs from the receipt')
    api = plan.get('effective_controller', {}).get('transport')
    if api is not None and (body.get('model') != api.get('model')
            or str(body.get('provider', '')).lower() != str(api.get('provider', '')).lower()):
        raise ValueError('Response recovery provider/model differs from the sealed source plan')
    details = usage.get('completion_tokens_details') or {}
    message = choices[0]['message']
    if (not isinstance(details, dict) or details.get('reasoning_tokens', 0) != 0
            or message.get('reasoning') or message.get('reasoning_details') or metadata.get('reasoning_output_present')):
        raise ValueError('Response recovery cannot authorize a rejected reasoning envelope')
    parsed_error = parser_error(raw, manifest['schema'])
    if not receipt['error'].endswith(':' + parsed_error['exception']):
        raise ValueError('Response recovery reparsed exception differs from the receipt')
    if result is not None:
        saved = result.get('state', {})
        saved_final = saved.get('final') or saved
        if terminal is None or any(saved_final.get(key) != value for key, value in state.final.items()) or saved.get('usage') != state.usage():
            raise ValueError('Response recovery original terminal result differs from the ledger')
    proof = {'version': VERSION, 'source_prefix_count': len(native), 'source_prefix_sha256': fingerprint(native),
             'source_suffix_sha256': fingerprint(native[1:]), 'request_id': request_id,
             'admission_seq': admission['seq'], 'admission_sha256': fingerprint(admission),
             'receipt_seq': receipt['seq'], 'receipt_sha256': fingerprint(receipt),
             'terminal_seq': terminal['seq'] if terminal else None, 'terminal_sha256': fingerprint(terminal) if terminal else None,
             'raw_reply_sha256': sha256(raw.encode()).hexdigest(), 'manifest_sha256': fingerprint(manifest),
             'schema_sha256': manifest['schema_sha256'], 'admitted_schema': manifest['schema'],
             'parser_error': parsed_error, 'reviewed_host': review,
             'source_result_sha256': storage.digest(Path(case) / 'RESULT.json') if result is not None else None,
             'event_kind': EVENT_TERMINAL if terminal else EVENT_PAUSED}
    proof['authorization_id'] = fingerprint(proof)
    return proof


def validate_descriptor(descriptor):
    proof = descriptor.get('response_schema_recovery') or {}
    if set(proof) != PROOF_KEYS or proof.get('version') != VERSION:
        raise ValueError('Unsupported response schema recovery descriptor')
    core = {key: value for key, value in proof.items() if key != 'authorization_id'}
    if proof.get('authorization_id') != fingerprint(core):
        raise ValueError('Response recovery authorization identity differs')
    if (proof.get('source_prefix_count') != descriptor.get('event_count')
            or proof.get('source_prefix_sha256') != descriptor.get('source_events_sha256')):
        raise ValueError('Response recovery source prefix differs from the continuation')
    if (set(proof['reviewed_host']) != set(HOST_FILES)
            or any(descriptor.get('original_case_code', {}).get(name) != pin for name, pin in proof['reviewed_host'].items())
            or set(proof['parser_error']) != {'exception', 'detail'}
            or proof['event_kind'] != (EVENT_TERMINAL if proof['terminal_seq'] is not None else EVENT_PAUSED)):
        raise ValueError('Response recovery reviewed rule or source code binding differs')
    validate_host(proof['reviewed_host'], descriptor['compatibility'], descriptor['reviewed_code'],
                  terminal=proof.get('terminal_seq') is not None)
    return proof


def validate_event(state, event):
    """Pure append transition gate shared by cold and cached state replay."""
    required = {'kind', 'seq', 'authorization_id', 'descriptor_sha256'}
    if not required <= set(event) or set(event) - required - {'at_utc'}:
        raise HarnessError('Response schema recovery event has unsupported fields')
    binding = ((state.config or {}).get('cm23') or {}).get('run_binding') or {}
    root_descriptor = (binding.get('local_plan') or {}).get('history_source') or {}
    descriptor = root_descriptor
    descriptor_identity = fingerprint(root_descriptor)
    if event.get('descriptor_sha256') != fingerprint(root_descriptor):
        authority = root_descriptor.get('inherited_recovery_authorities', {}).get(event.get('descriptor_sha256'))
        if (not isinstance(authority, dict) or set(authority) != {'version', 'contract', 'contract_sha256', 'event_seq', 'event_sha256'}
                or authority['version'] != AUTHORITY_VERSION
                or authority['contract_sha256'] != fingerprint(authority['contract'])
                or authority['event_seq'] != event.get('seq') or authority['event_sha256'] != fingerprint(event)):
            raise HarnessError('Recovery event has no immutable inherited descriptor authority')
        descriptor = authority['contract']
        if set(descriptor) != {'event_count', 'source_events_sha256', 'response_schema_recovery',
                              'original_case_code', 'reviewed_code', 'compatibility'}:
            raise HarnessError('Recovery authority contract has unsupported fields')
        if (set(descriptor['original_case_code']) != set(HOST_FILES) or set(descriptor['reviewed_code']) != set(HOST_FILES)
                or set(descriptor['compatibility']) != {'version', 'changes'}
                or descriptor['compatibility']['version'] != 'cm4-continuation-compatibility-v1'
                or set(descriptor['compatibility']['changes']) != set(HOST_FILES)):
            raise HarnessError('Recovery authority host contract has unsupported fields')
        descriptor_identity = event['descriptor_sha256']
    proof = validate_descriptor(descriptor)
    receipt = state.last_receipt or {}
    terminal = state.final_event
    suffix = state._response_recovery_suffix.copy()
    suffix.update(b']')
    if (fingerprint(proof.get('admitted_schema')) != proof.get('schema_sha256')
            or parser_error(receipt.get('raw_model_reply'), proof['admitted_schema']) != proof.get('parser_error')):
        raise HarnessError('Response schema recovery reparsed proof differs')
    if (event.get('kind') != proof['event_kind'] or event.get('authorization_id') != proof['authorization_id']
            or event.get('descriptor_sha256') != descriptor_identity
            or event.get('seq') != proof['source_prefix_count'] + 1
            or state.last_event_seq != proof['source_prefix_count']
            or proof['authorization_id'] in state.response_schema_authorizations
            or suffix.hexdigest() != proof['source_suffix_sha256']
            or not rejected(receipt) or fingerprint(receipt) != proof['receipt_sha256']
            or receipt.get('request_id') != proof['request_id'] or receipt.get('seq') != proof['receipt_seq']
            or fingerprint(state.requests.get(proof['request_id'])) != proof['admission_sha256']
            or state.requests[proof['request_id']].get('seq') != proof['admission_seq']
            or proof['receipt_seq'] != proof['admission_seq'] + 1
            or state.requests[proof['request_id']].get('cm_manifest_sha256') != proof['manifest_sha256']
            or proof['request_id'] in state.action_request_ids
            or state.in_flight or state.pending_action or state.active_action
            or sha256(receipt.get('raw_model_reply', '').encode()).hexdigest() != proof['raw_reply_sha256']):
        raise HarnessError('Invalid response schema recovery event or checkpoint proof')
    if proof['terminal_seq'] is not None:
        if (event['kind'] != EVENT_TERMINAL or terminal is None or fingerprint(terminal) != proof['terminal_sha256']
                or terminal['seq'] != proof['terminal_seq'] or terminal['seq'] != receipt['seq'] + 1 or state.final.get('stop_reason') != 'failure'
                or state.final.get('stop_detail') not in ('response_rejected', 'scripted_response_rejected')
                or state.final.get('workflow_complete') is True or proof['parser_error']['exception'] != 'ResponseSchemaError'):
            raise HarnessError('Response schema recovery cannot reopen this terminal outcome')
    elif state.final is not None or event['kind'] != EVENT_PAUSED or state.last_event_seq != receipt['seq']:
        raise HarnessError('Response schema retry authorization is not at a paused receipt')
    return proof


def inherited_authorities(parent, native):
    """Carry only authorities attached to verified events in the source ledger."""
    history = parent.get('migration') or {}
    inherited = history.get('inherited_recovery_authorities', {})
    result = {}
    for event in native:
        if event['kind'] not in EVENTS:
            continue
        identity = event['descriptor_sha256']
        if identity == fingerprint(history) and history.get('response_schema_recovery'):
            contract = authority_contract(history)
        else:
            previous = inherited.get(identity)
            if (not isinstance(previous, dict) or set(previous) != {'version', 'contract', 'contract_sha256', 'event_seq', 'event_sha256'}
                    or previous['version'] != AUTHORITY_VERSION
                    or previous['contract_sha256'] != fingerprint(previous['contract'])
                    or previous['event_seq'] != event['seq'] or previous['event_sha256'] != fingerprint(event)):
                raise ValueError('Source recovery event has no validated descriptor authority')
            contract = deepcopy(previous['contract'])
        if identity in result:
            raise ValueError('Source recovery descriptor authority repeats')
        validate_descriptor(contract)
        result[identity] = {'version': AUTHORITY_VERSION, 'contract': contract, 'contract_sha256': fingerprint(contract),
                            'event_seq': event['seq'], 'event_sha256': fingerprint(event)}
    return result


def authority_contract(descriptor):
    validate_descriptor(descriptor)
    return {'event_count': descriptor['event_count'], 'source_events_sha256': descriptor['source_events_sha256'],
            'response_schema_recovery': deepcopy(descriptor['response_schema_recovery']),
            'original_case_code': {name: descriptor['original_case_code'][name] for name in HOST_FILES},
            'reviewed_code': {name: descriptor['reviewed_code'][name] for name in HOST_FILES},
            'compatibility': {'version': descriptor['compatibility']['version'],
                'changes': {name: deepcopy(descriptor['compatibility']['changes'].get(name, [])) for name in HOST_FILES}}}


def append_recovery(ledger, db, descriptor):
    from pipeline_v2.agent_harness.ledger import RunState
    proof = validate_descriptor(descriptor)
    native = ledger.read(db)
    count = proof['source_prefix_count']
    expected = {'kind': proof['event_kind'], 'authorization_id': proof['authorization_id'],
                'descriptor_sha256': fingerprint(descriptor)}
    if len(native) == count:
        candidate = {'seq': count + 1, **expected}
        state = RunState(native)
        validate_event(state, candidate)
        ledger.append(db, expected['kind'], **{key: value for key, value in expected.items() if key != 'kind'})
        native = ledger.read(db)
    if len(native) != count + 1 or any(native[-1].get(key) != value for key, value in expected.items()):
        raise ValueError('Response recovery target has conflicting or new effects')
    RunState(native)
    return native


def audit_recovery(descriptor, source_events, child_events):
    """Small offline acceptance facts; never emit raw replies or payloads."""
    from pipeline_v2.agent_harness.ledger import RunState
    proof = validate_descriptor(descriptor)
    count = proof['source_prefix_count']
    source_state, recovered = RunState(source_events), RunState(child_events[:count + 1])
    if child_events[1:count] != source_events[1:] or source_state.usage() != recovered.usage():
        raise ValueError('Response recovery audit lost source prefix or accounting')
    def context(native):
        value = {}
        for event in native:
            if event.get('cm_context'):
                value = event['cm_context']
            for key in ('cm_auto_query_view', 'cm_auto_candidate_view'):
                if event.get(key):
                    value = {**value, **event[key]}
        return value
    before, after = context(source_events), context(child_events[:count + 1])
    if before != after:
        raise ValueError('Response recovery changed inherited context')
    return {'version': VERSION, 'source_prefix_count': count, 'source_prefix_sha256': fingerprint(source_events),
            'recovered_head_count': count + 1, 'recovered_head_sha256': fingerprint(child_events[:count + 1]),
            'recovery_event_sha256': fingerprint(child_events[count]), 'authorization_id': proof['authorization_id'],
            'rejected_request_id': proof['request_id'], 'native_usage_before': source_state.usage(),
            'native_usage_after': recovered.usage(), 'context_before_sha256': fingerprint(before),
            'context_after_sha256': fingerprint(after), 'next_request_ordinal': len(recovered.requests) + 1,
            'original_terminal_retained': proof['terminal_seq'] is not None,
            'effective_final': recovered.final, 'provider_calls': 0, 'modal_calls': 0}


def continuation_allowed(state, descriptor):
    candidates = []
    if descriptor.get('response_schema_recovery'):
        candidates.append((descriptor, None))
    for authority in descriptor.get('inherited_recovery_authorities', {}).values():
        if (isinstance(authority, dict) and authority.get('version') == AUTHORITY_VERSION
                and authority.get('contract_sha256') == fingerprint(authority.get('contract'))):
            candidates.append((authority['contract'], authority))
    for contract, authority in candidates:
        proof = validate_descriptor(contract)
        authorization = state.response_schema_authorizations.get(proof.get('authorization_id'))
        if (authorization and not authorization['consumed'] and state.final is None
                and state.last_event_seq == proof.get('source_prefix_count', -2) + 1
                and (state.last_receipt or {}).get('request_id') == proof.get('request_id')
                and not (state.in_flight or state.pending_action or state.active_action)
                and (authority is None or (authority['event_seq'] == state.last_event_seq
                     and authority['event_sha256'] == authorization['event_sha256']))):
            return True
    return False
