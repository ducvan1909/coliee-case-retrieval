"""Read-only host telemetry from existing admissions, manifests and attempt proofs."""
from collections import Counter
from pathlib import Path
import json
import math
import re
from hashlib import sha256
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.modal_qwen import PAYLOAD_HEADER
from pipeline_v2.agent_harness.contracts import HarnessError

VERSION = 'cm4-compact-profile-telemetry-v1'


def collect(engine, transport=None):
    state = engine.state()
    requests = []
    invalid_requests = 0
    for request_id, admission in state.requests.items():
        if not isinstance(request_id,str) or not re.fullmatch('[a-f0-9]{64}',request_id):
            invalid_requests += 1
            continue
        manifest = {}
        try:
            manifest = engine._manifest(admission)
            observation = manifest.get('compact_case_profile_observation')
        except (OSError, ValueError, KeyError, RuntimeError, HarnessError):
            observation = None
        admitted_context = admission.get('cm_context') or {}
        admitted_revision = admitted_context.get('revision') if isinstance(admitted_context,dict) else None
        if observation is not None:
            allowed_reasons = {'off','not_applicable','binding','no_signal','empty','preservation','included','budget','projection_unavailable'}
            if (not isinstance(observation,dict) or observation.get('version') != 'cm4-compact-profile-observation-v1'
                    or (type(observation.get('revision')) is int and type(admitted_revision) is int and observation['revision'] != admitted_revision)
                    or observation.get('request_id') != request_id
                    or observation.get('mode') not in ('CORE','CORE_WITH_JUDGES')
                    or not isinstance(observation.get('reason'),str) or observation.get('reason') not in allowed_reasons
                    or type(observation.get('eligible')) is not bool or type(observation.get('included')) is not bool
                    or not isinstance(observation.get('fields'),list)
                    or any(f not in ('neutral_citation','decision_date','judges') for f in observation['fields'])
                    or any(type(observation.get(k)) not in (int,float) or not math.isfinite(observation[k]) or observation[k] < 0 for k in ('cpu_ms','wall_ms'))
                    or type(observation.get('additional_input_tokens')) is not int or observation['additional_input_tokens'] < 0):
                observation = None
        if observation is not None and not isinstance(observation.get('omissions'),dict):
            observation = dict(observation, omissions={})
        failure_category = observation.get('failure_category') if observation else None
        if failure_category not in (None,'source_unavailable','verification_or_projection_error','projection_unavailable'):
            failure_category = 'UNKNOWN'
        context = admission.get('cm_context') or {}
        if not isinstance(context,dict):context = {}
        eligible = bool(context.get('mode') in ('assessment','identity_check') and context.get('need_id') and context.get('candidate_id'))
        if 'mode' not in context or not admission.get('cm_prompt_spec'):eligible = None
        row = {'request_id':request_id, 'revision':context.get('revision') if type(context.get('revision')) is int else None,
               'eligible':observation['eligible'] if observation else eligible,
               'eligibility_basis':'validated_host_observation' if observation else 'admission_phase_and_frozen_spec' if eligible is not None else 'UNKNOWN',
               'observation_available':observation is not None,
               'mode':observation['mode'] if observation else 'OFF' if getattr(engine,'compact_case_profile',None) is None else 'UNKNOWN',
               'included':observation['included'] if observation else None,
               'fields':observation['fields'] if observation else [],
               'reason':observation['reason'] if observation else 'NOT_OBSERVED',
               'failure_category':failure_category,
               'additional_input_tokens':observation['additional_input_tokens'] if observation else None,
               'cpu_ms':observation['cpu_ms'] if observation else None,
               'wall_ms':observation['wall_ms'] if observation else None,
               'omissions':{k:v for k,v in observation.get('omissions',{}).items() if k in ('duplicate','ineligible') and type(v) is int and v >= 0} if observation else None,
               'index_reuse':None, 'retry_of':admission.get('retry_of') if isinstance(admission.get('retry_of'),str) and re.fullmatch('[a-f0-9]{64}',admission['retry_of']) else None, 'attempts':[]}
        receipt = state.receipts.get(request_id) or {}
        if not isinstance(receipt,dict):receipt = {}
        row['receipt_status'] = receipt.get('status') if receipt.get('status') in ('success','error','unknown') else 'UNKNOWN'
        row['received_response'] = receipt.get('received_response') is True
        row['outcome'] = ('received' if receipt.get('received_response') else
                          'unknown' if receipt.get('status') == 'unknown' else
                          receipt.get('status') if receipt.get('status') in ('error','success','unknown') else 'admitted_not_observed_sent')
        row['invalid_attempt_paths'] = 0
        if transport is not None:
            directory = Path(transport.directory)
            candidates = [directory/request_id] + sorted(directory.glob(request_id+'-retry*'))
            for folder in candidates:
                if not re.fullmatch(re.escape(request_id)+r'(?:-retry[1-9][0-9]*)?',folder.name):
                    row['invalid_attempt_paths'] += 1
                    continue
                if not (folder/'attempt.json').is_file():continue
                # attempt.json is persisted BEFORE POST, so alone is not proof of submission.
                response = False
                try:
                    attempt = json.loads((folder/'attempt.json').read_text(encoding='utf-8'))
                    index = 0 if folder.name == request_id else int(folder.name.split('-retry')[-1])
                    spec = manifest['cm_prompt_spec']
                    expected_prompt = spec['instructions'] + PAYLOAD_HEADER + admission['payload']
                    valid = (attempt.get('version')=='openrouter-attempt-v1' and attempt.get('request_id')==request_id
                        and attempt.get('retry_index',0)==index
                        and attempt.get('payload_sha256')==sha256(admission['payload'].encode('utf-8')).hexdigest()
                        and attempt.get('schema_sha256')==manifest['schema_sha256']
                        and attempt.get('body_sha256')==fingerprint(attempt.get('body'))
                        and attempt.get('transport_fingerprint')==fingerprint(transport.api)
                        and attempt.get('body')==transport._request_body(expected_prompt,manifest['schema'],spec['output_token_cap']))
                    if not valid:raise ValueError('Invalid attempt binding')
                    if (folder/'response.json').is_file():
                        proof = json.loads((folder/'response.json').read_text(encoding='utf-8'))
                        response = type(proof.get('status_code')) is int and 100 <= proof['status_code'] <= 599 and isinstance(proof.get('body'),str)
                except (OSError,ValueError,KeyError,TypeError,AttributeError):
                    row['attempts'].append({'attempt_id':folder.name,'retry':folder.name!=request_id,'submission':'UNKNOWN','usage':'UNKNOWN','binding':'INVALID_OR_UNAVAILABLE'})
                    continue
                usage = {}
                elapsed = None
                if response:
                    try:
                        saved = json.loads((folder/'response.json').read_text(encoding='utf-8'))
                        usage = json.loads(saved.get('body','{}')).get('usage') or {}
                        elapsed = saved.get('http_elapsed_ms')
                    except (OSError, ValueError, TypeError, AttributeError):pass
                if not isinstance(usage,dict):usage = {}
                numeric = lambda value: value if type(value) is int and value >= 0 else None
                row['attempts'].append({'attempt_id':folder.name,
                    'estimated_profile_tokens_if_submitted':row['additional_input_tokens'],
                    'provider_input_tokens':numeric(usage.get('prompt_tokens')),
                    'provider_output_tokens':numeric(usage.get('completion_tokens')),
                    'http_elapsed_ms':elapsed if type(elapsed) in (int,float) and math.isfinite(elapsed) and elapsed >= 0 else None,
                    'retry':folder.name != request_id, 'retry_index':index,
                    'http_status':proof['status_code'] if response else None,
                    'submission':'response_observed' if response else 'UNKNOWN',
                    'usage':'KNOWN' if numeric(usage.get('prompt_tokens')) is not None and numeric(usage.get('completion_tokens')) is not None else 'UNKNOWN'})
        reconciled = row['receipt_status'] in ('success','error','unknown') or row['received_response']
        has_response = any(a['submission']=='response_observed' for a in row['attempts'])
        row['physical_submission_evidence'] = 'response_observed' if has_response else 'UNKNOWN' if row['attempts'] else 'not_observed'
        row['logical_outcome'] = row['receipt_status'] if reconciled else 'UNKNOWN'
        row['stage'] = ('ledger_receipt_observed' if reconciled else
                        'response_observed_not_reconciled' if has_response else
                        'attempt_recorded_submission_unknown' if row['attempts'] else 'admitted_not_observed_sent')
        if not reconciled and row['attempts']:row['outcome'] = 'unknown'
        requests.append(row)
    return {'version':VERSION, 'denominator':'unique request_admitted request_id; prepare-only excluded',
            'preview_cpu_wall_total':'NOT_ACCUMULATED',
            'requests':requests, 'admitted_requests':len(state.requests), 'invalid_request_records':invalid_requests,
            'eligible_requests':sum(r['eligible'] is True for r in requests),
            'eligibility_unknown_requests':sum(r['eligible'] is None for r in requests),
            'included_requests':sum(r['included'] is True for r in requests),
            'unobserved_requests':sum(not r['observation_available'] for r in requests),
            'field_requests':dict(Counter(f for r in requests for f in r['fields'])),
            'failure_categories':dict(Counter(r['failure_category'] for r in requests if r['failure_category'] is not None)),
            'omission_reasons':dict(Counter(r['reason'] for r in requests if r['included'] is not True)),
            'invalid_attempt_paths':sum(r['invalid_attempt_paths'] for r in requests),
            'physical_attempt_records':sum(len(r['attempts']) for r in requests),
            'response_observed_attempts':sum(a['submission']=='response_observed' for r in requests for a in r['attempts']),
            'retry_attempt_records':sum(a['retry'] for r in requests for a in r['attempts']),
            'attempt_submission_unknown':sum(a['submission']=='UNKNOWN' for r in requests for a in r['attempts']),
            'additional_input_tokens_observed':sum(r['additional_input_tokens'] or 0 for r in requests),
            'index_reuse':'UNKNOWN'}


def reject_unsupported(options):
    """Legacy Modal factories may not silently drop an explicitly enabled policy."""
    if 'compact_case_profile' not in options:return
    from pipeline_v2.experiments.context_manager_v2.case_profile_projection import validate_option
    if not isinstance(options['compact_case_profile'],dict):
        raise ValueError('Compact Case Profile policy must be a versioned object')
    if validate_option(options['compact_case_profile']) is not None:
        raise ValueError('Compact Case Profile is supported only by the local named-run factory')


def write_snapshot(path, summary):
    """Replace only this mutable host snapshot atomically, with embedded checksum.

    A single-file checksum envelope avoids publishing a torn JSON/sidecar pair.
    Sealed artifacts remain immutable; this writer refuses an existing seal.
    """
    from pipeline_v2.retrieval.common import write_json
    path = Path(path)
    if path.with_name(path.name+'.sha256').exists():
        raise ValueError('Refusing to replace a sealed telemetry artifact')
    record = dict(summary)
    record['snapshot_version'] = 'cm4-compact-profile-snapshot-v1'
    record['snapshot_sha256'] = fingerprint(summary)
    write_json(path, record, replace=True)
    return record


def read_snapshot(path):
    record = json.loads(Path(path).read_text(encoding='utf-8'))
    if not isinstance(record,dict):raise ValueError('Invalid telemetry snapshot')
    summary = dict(record)
    version = summary.pop('snapshot_version',None)
    digest = summary.pop('snapshot_sha256',None)
    if version != 'cm4-compact-profile-snapshot-v1' or digest != fingerprint(summary):
        raise ValueError('Telemetry snapshot checksum mismatch')
    return summary
