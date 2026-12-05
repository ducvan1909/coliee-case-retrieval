"""Prepare locally; explicit run sends paired probes with durable no-resend receipts."""
from copy import deepcopy
from hashlib import sha256
import json
from math import isclose, isfinite
from pathlib import Path
import re
from time import perf_counter

from jsonschema import Draft202012Validator

from pipeline_v2.agent_harness.contracts import HarnessError, TransportError, encode, fingerprint
from pipeline_v2.agent_harness.modal_qwen import (
    ModalQwenTransport, APP_NAME, MODAL_FUNCTION_ID, MODEL, MODEL_REVISION, VLLM_VERSION)
from pipeline_v2.retrieval.cache import run_lock
from .prompts import CITATION_V2, PROMPTS

VERSION = 'cm4-citation-response-probe-v1'
ARMS = ('legacy_frozen', 'citation_v1')
DEFAULT_DIAGNOSTIC = 'pipeline_v2/reviews/cm4_decision_diagnostic_20261126'


def read(path):
    return json.loads(Path(path).read_bytes())


def digest(raw):
    return sha256(raw).hexdigest()


def write_once(path, value):
    with Path(path).open('xb') as stream:
        stream.write(encode(value) + b'\n')


def source_binding():
    from pipeline_v2.experiments.context_manager_v2 import citation_contract, prompt_profiles
    modules = (Path(__file__), Path(__file__).with_name('cli.py'), Path(__file__).with_name('prompts.py'),
               Path(citation_contract.__file__), Path(prompt_profiles.__file__))
    return {path.as_posix(): digest(path.read_bytes()) for path in modules}


def citation_view(payload, roles, *, citation_prompt='citation_v1'):
    """Change the decision contract only; keep all original evidence bytes/refs."""
    from pipeline_v2.experiments.context_manager_v2 import citation_contract
    value = deepcopy(payload)
    fields = citation_contract.final_fields(roles['a_refs'], roles['b_identity_refs'], roles['b_rule_refs'])
    parameters = {'type': 'object', 'properties': fields,
                  'required': list(fields), 'additionalProperties': False}
    schema = {'type': 'object', 'anyOf': [{'type': 'object', 'properties': {
        'action': {'type': 'string', 'const': 'conclude_candidate'}, 'args': parameters},
        'required': ['action', 'args'], 'additionalProperties': False}]}
    if citation_prompt not in PROMPTS:
        raise HarnessError('Unknown citation probe prompt')
    instructions = CITATION_V2 if citation_prompt == 'citation_v2' else citation_contract.INSTRUCTIONS
    value['available_tools'] = [{'name': 'conclude_candidate',
                                'description': instructions, 'parameters': parameters}]
    if 'last_action_feedback' in value:
        value['last_action_feedback'] = {'guidance': instructions, 'next_options': ['conclude_candidate']}
    value['m6']['identity_check']['decision_contract'] = 'citation_v1'
    if citation_prompt != 'citation_v1':
        value['m6']['identity_check']['citation_prompt_version'] = citation_prompt
    # This is a probe, not a false declaration that the legacy source target
    # was bound under the new runtime's source-scope/readiness semantics.
    value['m6']['identity_check']['probe_only'] = True
    assert value.get('excerpts') == payload.get('excerpts')
    assert value.get('current_payload_source_refs') == payload.get('current_payload_source_refs')
    return value, schema, instructions


def prepare(root, run_dir, *, diagnostic=None, controller_function_id=MODAL_FUNCTION_ID,
            expected_count=37, citation_prompt='citation_v1', reference_run=None):
    root, directory = Path(root).resolve(), Path(run_dir).resolve()
    source = Path(diagnostic or root / DEFAULT_DIAGNOSTIC).resolve()
    if directory.exists():
        raise HarnessError('Probe prepare requires a fresh namespace')
    if not re.fullmatch(r'fu-[A-Za-z0-9]+', controller_function_id):
        raise HarnessError('Invalid controller function ID')
    if citation_prompt not in PROMPTS:
        raise HarnessError('Unknown citation probe prompt')
    if (citation_prompt == 'citation_v2') != (reference_run is not None):
        raise HarnessError('citation_v2 requires a completed reference run; v1 uses its original paired design')
    reference = (_reference(reference_run, expected_count=expected_count)
                 if reference_run is not None else None)
    if reference is not None and reference['controller_function_id'] != controller_function_id:
        raise HarnessError('Reference controller method pin differs')
    transport = ModalQwenTransport(root / 'cache/tokenizers/qwen36_27b_fp8',
        remote_factory=lambda: (_ for _ in ()).throw(AssertionError('Provider forbidden in prepare')),
        wait_seconds=None)
    pin = {'model': MODEL, 'revision': MODEL_REVISION, 'vllm_version': VLLM_VERSION}
    if reference is not None and (reference['controller_pin'] != pin
            or reference['tokenizer_fingerprint'] != transport.tokenizer_fingerprint):
        raise HarnessError('Reference model/runtime/tokenizer pin differs; this would not isolate prompt changes')
    index = read(source / 'index.json')
    decisions = [row for row in index if row.get('decision_request_id')]
    if len(decisions) != expected_count:
        raise HarnessError('Unexpected frozen decision count; do not fabricate the pending case')
    directory.mkdir(parents=True)
    jobs, input_files, output_counts = [], {}, []
    for number, row in enumerate(decisions):
        request = source / 'requests' / row['decision_request_id']
        body_raw = (request / 'payload.json').read_bytes()
        admission, manifest = read(request / 'admission.json'), read(request / 'manifest.json')
        if (body_raw != admission['payload'].encode('utf-8')
                or digest(body_raw) != manifest['payload_sha256']
                or digest((request / 'manifest.json').read_bytes()) != admission['cm_manifest_sha256']):
            raise HarnessError('Historical payload/admission/manifest differs')
        for excerpt in admission['excerpts']:
            raw = (root / 'data/task1_train_files_2026/cases' / excerpt['case_id']).read_bytes()
            piece = raw[slice(*excerpt['span_bytes'])]
            if (digest(raw) != excerpt['source_hash'] or piece.decode('utf-8') != excerpt['text']
                    or digest(piece) != excerpt['text_sha256']):
                raise HarnessError('Frozen evidence source drift')
        body = json.loads(body_raw)
        roles = body['m6']['identity_check']['roles']
        arms = (('citation_v2',) if reference is not None else
                ARMS if number % 2 == 0 else tuple(reversed(ARMS)))
        for arm in arms:
            if arm == 'legacy_frozen':
                payload, schema = deepcopy(body), manifest['schema']
                # The manifest schema is canonical; use the original projected
                # schema from the offered tool, whose enum refs the model saw.
                params = payload['available_tools'][0]['parameters']
                schema = {'type': 'object', 'anyOf': [{'type': 'object', 'properties': {
                    'action': {'type': 'string', 'const': 'conclude_candidate'}, 'args': params},
                    'required': ['action', 'args'], 'additionalProperties': False}]}
                instructions = admission['cm_prompt_spec']['instructions']
            else:
                payload, schema, instructions = citation_view(body, roles, citation_prompt=citation_prompt)
                if reference is not None:
                    old = reference['citation_jobs'].get(row['case_id'])
                    if old is None or old['historical_request_id'] != row['decision_request_id']:
                        raise HarnessError('Reference cases do not match frozen historical decisions')
                    old_folder = Path(reference['run_dir']) / 'requests' / old['job_id']
                    old_payload, old_schema = read(old_folder / 'payload.json'), read(old_folder / 'schema.json')
                    if (schema != old_schema or payload.get('excerpts') != old_payload.get('excerpts')
                            or payload.get('current_payload_source_refs') != old_payload.get('current_payload_source_refs')
                            or payload['m6']['identity_check']['roles'] != old_payload['m6']['identity_check']['roles']):
                        raise HarnessError('v2 must retain the exact reference evidence, role choices and schema')
            encoded = body_raw if arm == 'legacy_frozen' else encode(payload)
            spec = transport.freeze_request(encoded, schema, instructions=instructions,
                profile_id=arm, policy_fingerprint=fingerprint([VERSION, arm]))
            if spec['input_tokens'] > 8500:
                raise HarnessError('Probe rendered input exceeds the existing input budget')
            spec_check = transport.verify_frozen_request(encoded, schema, spec)
            assert spec_check[1] == spec['input_tokens']
            if arm != 'legacy_frozen':
                for relation in ('cites_B', 'cites_other', 'unresolved'):
                    action = {'action': 'conclude_candidate', 'args': {
                        'citation_relation': relation, 'a_refs': roles['a_refs'],
                        'identity_refs': roles['b_identity_refs'], 'b_refs': roles['b_rule_refs'],
                        'reason': ('Citation and attribution evidence identifies the referenced decision. ' * 4)[:240]}}
                    Draft202012Validator(schema).validate(action)
                    count = len(transport._tokenizer.encode(encode(action).decode(), add_special_tokens=False).ids)
                    output_counts.append({'case_id': row['case_id'], 'relation': relation,
                                          'sample_output_tokens': count})
                    if count > spec['output_token_cap']:
                        raise HarnessError('Sample output does not fit output cap')
            job_id = fingerprint([VERSION, row['case_id'], arm, digest(encoded), fingerprint(spec)])
            folder = directory / 'requests' / job_id
            folder.mkdir(parents=True)
            (folder / 'payload.json').write_bytes(encoded)
            write_once(folder / 'schema.json', schema)
            write_once(folder / 'spec.json', spec)
            jobs.append({'job_id': job_id, 'case_id': row['case_id'], 'arm': arm,
                         'historical_request_id': row['decision_request_id'],
                         'payload_sha256': digest(encoded), 'schema_sha256': fingerprint(schema),
                         'spec_sha256': fingerprint(spec), 'input_tokens': spec['input_tokens'],
                         'output_cap': spec['output_token_cap']})
            if reference is not None:
                jobs[-1].update(citation_prompt_version=citation_prompt, decision_contract='citation_v1',
                                reference_job_id=old['job_id'])
                if jobs[-1]['schema_sha256'] != old['schema_sha256'] or spec['output_token_cap'] != old['output_cap']:
                    raise HarnessError('v2 changes schema or output cap')
        for name in ('payload.json', 'admission.json', 'manifest.json'):
            path = request / name
            input_files[str(path)] = digest(path.read_bytes())
    plan = {'version': VERSION, 'root': str(root), 'diagnostic': str(source),
            'controller_function_id': controller_function_id,
            'controller_pin': {'model': MODEL, 'revision': MODEL_REVISION, 'vllm_version': VLLM_VERSION},
            'tokenizer_fingerprint': transport.tokenizer_fingerprint, 'code_binding': source_binding(),
            'input_files': input_files, 'jobs': jobs, 'completed_decisions': len(decisions),
            'initial_submissions': len(jobs), 'new_provider_calls': 0,
            'mode': 'response_probe_only_no_canonical_citation_edges',
            'baseline': 'historical frozen instructions and evidence; generated again under current runtime pin',
            'limits': 'No gold/adjudication is included in model input. Feasible sample output is not evidence of model completion or semantic quality.'}
    if reference is not None:
        plan.update(citation_prompt_version=citation_prompt, decision_contract='citation_v1',
                    experiment='new_prompt_only_reuses_completed_v1_and_legacy_comparators',
                    reference_run=reference['run_dir'], reference_files=reference['files'],
                    reference_summary=reference['summary'],
                    reference_plan_sha256=reference['plan_sha256'])
    write_once(directory / 'plan.json', plan)
    write_once(directory / 'plan.sha256.json', {'sha256': digest((directory / 'plan.json').read_bytes())})
    write_once(directory / 'preflight.json', {'status': 'PASS', 'decisions': len(decisions),
        'initial_submissions': len(jobs), 'input_min': min(j['input_tokens'] for j in jobs),
        'input_max': max(j['input_tokens'] for j in jobs), 'sample_output_counts': output_counts,
        'new_provider_calls': 0, 'semantic_acceptance': 'not_run'})
    return plan


def _load_prepared(run_dir, *, allow_code_drift=False):
    directory = Path(run_dir).resolve()
    raw = (directory / 'plan.json').read_bytes()
    if read(directory / 'plan.sha256.json') != {'sha256': digest(raw)}:
        raise HarnessError('Probe plan seal changed')
    plan = json.loads(raw)
    if plan['version'] != VERSION or (not allow_code_drift and plan['code_binding'] != source_binding()):
        raise HarnessError('Probe code changed; prepare a fresh namespace')
    for name, expected in plan['input_files'].items():
        if digest(Path(name).read_bytes()) != expected:
            raise HarnessError('Historical probe input changed')
    for job in plan['jobs']:
        folder = directory / 'requests' / job['job_id']
        if (digest((folder / 'payload.json').read_bytes()) != job['payload_sha256']
                or fingerprint(read(folder / 'schema.json')) != job['schema_sha256']
                or fingerprint(read(folder / 'spec.json')) != job['spec_sha256']):
            raise HarnessError('Frozen probe request changed')
    for name, expected in plan.get('reference_files', {}).items():
        if digest(Path(name).read_bytes()) != expected:
            raise HarnessError('Frozen reference comparison run changed')
    return plan


def load_prepared(run_dir):
    """Execution loader: a changed implementation must never resume a namespace."""
    return _load_prepared(run_dir)


def _verify_completed_receipt(result, job, controller_pin):
    """Comparator completion must be backed by a consistent received-model receipt."""
    receipt = result.get('receipt') or {}
    count = result.get('output_tokens')
    latency, receipt_latency = result.get('provider_latency_ms'), receipt.get('latency_ms')
    if (receipt.get('request_id') != job['job_id'] or receipt.get('finish_reason') != 'stop'
            or receipt.get('status') != 'received'
            or receipt.get('gpu') not in ('NVIDIA L40S', 'L40S')
            or receipt.get('submission_attempted') is not True
            or any(receipt.get(key) != value for key, value in controller_pin.items())
            or type(result.get('input_tokens')) is not int or result['input_tokens'] != job['input_tokens']
            or type(receipt.get('input_tokens')) is not int
            or receipt.get('input_tokens') != job['input_tokens']
            or type(receipt.get('expected_input_tokens')) is not int
            or receipt.get('expected_input_tokens') != job['input_tokens']
            or type(count) is not int or not 1 <= count <= job['output_cap']
            or type(receipt.get('output_tokens')) is not int or receipt['output_tokens'] != count
            or type(latency) not in (int, float) or not isfinite(latency) or latency < 0
            or type(receipt_latency) not in (int, float) or not isfinite(receipt_latency) or receipt_latency < 0
            or not isclose(latency, receipt_latency, rel_tol=1e-9, abs_tol=1e-3)):
        raise HarnessError('Completed receipt does not match frozen model/input/output/runtime pins')


def _reference(run_dir, *, expected_count):
    """Audit completed comparator bytes, without loading providers or trusting new code binding."""
    directory = Path(run_dir).resolve()
    plan = _load_prepared(directory, allow_code_drift=True)
    summary = summarize(directory, allow_code_drift=True)
    if (not summary['all_success'] or summary['unresolved_admissions']
            or len(plan['jobs']) != expected_count * 2
            or plan['completed_decisions'] != expected_count
            or {job['arm'] for job in plan['jobs']} != set(ARMS)):
        raise HarnessError('Reference must be the completed paired legacy/v1 experiment')
    by_case, files = {}, {}
    for name in ('plan.json', 'plan.sha256.json'):
        path = directory / name
        files[str(path)] = digest(path.read_bytes())
    for name, expected in plan['input_files'].items():
        files[name] = expected
    for job in plan['jobs']:
        folder = directory / 'requests' / job['job_id']
        result, admission = read(folder / 'result.json'), read(folder / 'admission.json')
        expected_admission = {'job_id': job['job_id'], 'spec_sha256': job['spec_sha256'],
                              'status': 'admitted_before_submission', 'new_submission': True}
        if admission != expected_admission:
            raise HarnessError('Reference admission differs from frozen job')
        _verify_completed_receipt(result, job, plan['controller_pin'])
        by_case.setdefault(job['case_id'], {})[job['arm']] = job
        for name in ('payload.json', 'schema.json', 'spec.json', 'admission.json',
                     'result.json', 'result.sha256.json'):
            path = folder / name
            files[str(path)] = digest(path.read_bytes())
    if len(by_case) != expected_count or any(set(arms) != set(ARMS) for arms in by_case.values()):
        raise HarnessError('Reference must have exactly one completed job per case and arm')
    return {'run_dir': str(directory), 'plan_sha256': digest((directory / 'plan.json').read_bytes()),
            'controller_function_id': plan['controller_function_id'], 'controller_pin': plan['controller_pin'],
            'tokenizer_fingerprint': plan['tokenizer_fingerprint'], 'files': files,
            'citation_jobs': {case: arms['citation_v1'] for case, arms in by_case.items()},
            'summary': {key: summary[key] for key in (
                'finished_attempts', 'reported_input_tokens', 'reported_output_tokens',
                'provider_latency_ms', 'canonical_edges_written')}}


def _load_controller(function_id):
    """Resolve the class instance required by transport, checking the frozen method pin."""
    import modal
    remote = modal.Cls.from_name(APP_NAME, 'Qwen')()
    if remote.generate.hydrate().object_id != function_id:
        raise TransportError('modal_function_mismatch')
    return remote


def run(run_dir, *, limit=None, transport=None):
    directory = Path(run_dir).resolve()
    # Reject an incompatible archived namespace without even updating its lock
    # database. Revalidate after acquiring the lock to preserve concurrency safety.
    load_prepared(directory)
    with run_lock(directory):
        plan = load_prepared(directory)
        # Validate previous receipts before making any further submissions.
        previous = summarize(directory)
        if previous['unresolved_admissions'] or any(previous['status_counts'][s] for s in ('invalid', 'failure', 'unknown')):
            raise HarnessError('Probe has uncertain or rejected receipts; inspect them before any new submission')
        if limit is not None and (type(limit) is not int or limit < 1):
            raise HarnessError('Optional probe call limit must be positive')
        if transport is None:
            transport = ModalQwenTransport(Path(plan['root']) / 'cache/tokenizers/qwen36_27b_fp8',
                remote_factory=lambda: _load_controller(plan['controller_function_id']), wait_seconds=None)
        calls = 0
        for job in plan['jobs']:
            folder = directory / 'requests' / job['job_id']
            done, admitted = folder / 'result.json', folder / 'admission.json'
            if done.exists():
                if read(done)['status'] != 'success':
                    raise HarnessError('Probe has a failed/unknown/invalid receipt; inspect it, no automatic retry')
                continue
            if admitted.exists():
                raise HarnessError('Probe admission has no result; submission is uncertain, do not resend')
            if limit is not None and calls >= limit:
                break
            payload = (folder / 'payload.json').read_bytes()
            schema, spec = read(folder / 'schema.json'), read(folder / 'spec.json')
            transport.verify_frozen_request(payload, schema, spec)
            write_once(admitted, {'job_id': job['job_id'], 'spec_sha256': job['spec_sha256'],
                                  'status': 'admitted_before_submission', 'new_submission': True})
            started = perf_counter()
            reply = None
            try:
                reply = transport.send_frozen(payload, job['job_id'], schema, spec)
                action = json.loads(reply.action) if isinstance(reply.action, str) else reply.action
                Draft202012Validator(schema).validate(action)
                args = action['args']
                for field in ('a_refs', 'identity_refs', 'b_refs'):
                    if len(args[field]) != len(set(args[field])):
                        raise HarnessError('Probe duplicate refs; no accepted conclusion')
                result = {'status': 'success', 'action': action, 'raw_reply': reply.action,
                          'input_tokens': reply.input_tokens, 'output_tokens': reply.output_tokens,
                          'provider_latency_ms': reply.latency_ms}
            except BaseException as exc:
                result = {'status': ('invalid' if reply is not None else
                                     'unknown' if not isinstance(exc, TransportError) or exc.unknown else 'failure'),
                          'error_type': type(exc).__name__,
                          'input_tokens': getattr(exc, 'input_tokens', None),
                          'output_tokens': getattr(exc, 'output_tokens', None),
                          'provider_latency_ms': getattr(exc, 'latency_ms', None)}
                if reply is not None:
                    result['raw_reply'] = reply.action
                    result.update(input_tokens=reply.input_tokens, output_tokens=reply.output_tokens,
                                  provider_latency_ms=reply.latency_ms)
            result.update(job_id=job['job_id'], case_id=job['case_id'], arm=job['arm'],
                          elapsed_ms=(perf_counter() - started) * 1000,
                          receipt=deepcopy(transport.receipts[-1]) if transport.receipts else None,
                          response_probe_only=True, canonical_edges_written=0)
            write_once(done, result)
            write_once(folder / 'result.sha256.json', {'sha256': digest(done.read_bytes())})
            calls += 1
            if result['status'] != 'success':
                raise HarnessError('Probe stopped after failed/unknown/invalid response; inspect durable receipt')
        return summarize(directory)


def summarize(run_dir, *, allow_code_drift=False):
    """Read-only audit; drift opt-in does not relax seals and is never used by run()."""
    directory = Path(run_dir).resolve()
    plan = _load_prepared(directory, allow_code_drift=allow_code_drift)
    results = []
    unresolved_admissions = []
    for job in plan['jobs']:
        folder = directory / 'requests' / job['job_id']
        result_path = folder / 'result.json'
        if result_path.exists():
            seal = folder / 'result.sha256.json'
            if not seal.exists() or read(seal) != {'sha256': digest(result_path.read_bytes())}:
                raise HarnessError('Probe result is unsealed or changed; do not resend')
            result = read(result_path)
            if any(result.get(key) != job[key] for key in ('job_id', 'case_id', 'arm')):
                raise HarnessError('Probe result belongs to a different frozen job')
            if result.get('canonical_edges_written') != 0 or result.get('response_probe_only') is not True:
                raise HarnessError('Expected a response probe with no canonical edges')
            if result.get('status') == 'success':
                action = result.get('action')
                raw_reply = result.get('raw_reply')
                parsed = json.loads(raw_reply) if isinstance(raw_reply, str) else raw_reply
                if parsed != action:
                    raise HarnessError('Probe action differs from its raw reply')
                Draft202012Validator(read(folder / 'schema.json')).validate(action)
                for field in ('a_refs', 'identity_refs', 'b_refs'):
                    refs = action['args'][field]
                    if len(refs) != len(set(refs)):
                        raise HarnessError('Probe result contains duplicate refs')
                if allow_code_drift:
                    # Archival inspection substitutes frozen content checks for
                    # current-code compatibility, not for receipt integrity.
                    _verify_completed_receipt(result, job, plan['controller_pin'])
            admission_path = folder / 'admission.json'
            if not admission_path.exists() or read(admission_path) != {
                    'job_id': job['job_id'], 'spec_sha256': job['spec_sha256'],
                    'status': 'admitted_before_submission', 'new_submission': True}:
                raise HarnessError('Probe result has no matching frozen admission')
            results.append(result)
        elif (folder / 'admission.json').exists():
            unresolved_admissions.append(job['job_id'])
    return {'version': VERSION, 'planned_initial_submissions': len(plan['jobs']),
            'finished_attempts': len(results), 'unresolved_admissions': unresolved_admissions,
            'all_success': len(results) == len(plan['jobs']) and all(r['status'] == 'success' for r in results),
            'status_counts': {status: sum(r['status'] == status for r in results)
                              for status in ('success', 'invalid', 'failure', 'unknown')},
            'reported_input_tokens': sum(r.get('input_tokens') or 0 for r in results),
            'reported_output_tokens': sum(r.get('output_tokens') or 0 for r in results),
            'unknown_input_token_attempts': sum(r.get('input_tokens') is None for r in results),
            'unknown_output_token_attempts': sum(r.get('output_tokens') is None for r in results),
            'provider_latency_ms': sum(r.get('provider_latency_ms') or 0 for r in results),
            'citation_prompt_version': plan.get('citation_prompt_version', 'citation_v1'),
            'decision_contract': plan.get('decision_contract', 'citation_v1'),
            'code_binding_matches': plan['code_binding'] == source_binding(),
            'read_only_code_drift_allowed': bool(allow_code_drift),
            'results': results, 'canonical_edges_written': 0,
            'limits': 'Response probes only. No semantic score, gold labels or production citation edges.'}
