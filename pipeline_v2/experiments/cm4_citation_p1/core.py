"""Frozen offline evidence ablation; prepare is local and run is explicit."""
from copy import deepcopy
import json
from pathlib import Path
from time import perf_counter

from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import HarnessError, TransportError, encode, fingerprint
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport, MODEL, MODEL_REVISION, VLLM_VERSION
from pipeline_v2.retrieval.cache import run_lock
from pipeline_v2.experiments.cm4_citation_probe import core as probe
from pipeline_v2.experiments.cm4_citation_probe.prompts import CITATION_V2
from . import evidence

read, digest, write_once = probe.read, probe.digest, probe.write_once
VERSION = 'cm4-citation-p1-evidence-v1'
ARM = 'citation_v2_context_p1'
DEDUP_POLICY = 'stable_role_ref_dedup_v1'


def source_binding():
    from pipeline_v2.agent_harness import modal_qwen, contracts
    from pipeline_v2.retrieval import cache
    return {**probe.source_binding(), **{str(p.resolve()): digest(p.read_bytes()) for p in
        (Path(__file__), Path(__file__).with_name('evidence.py'), Path(__file__).with_name('cli.py'),
         Path(__file__).with_name('__init__.py'),Path(modal_qwen.__file__),
         Path(contracts.__file__),Path(cache.__file__))}}


def reference(run_dir, expected_count):
    directory = Path(run_dir).resolve()
    plan = probe._load_prepared(directory, allow_code_drift=True)
    summary = probe.summarize(directory, allow_code_drift=True)
    if (not summary['all_success'] or summary['unresolved_admissions']
            or len(plan['jobs']) != expected_count or plan.get('completed_decisions') != expected_count
            or len({j['case_id'] for j in plan['jobs']}) != expected_count
            or plan.get('citation_prompt_version') != 'citation_v2'
            or {j['arm'] for j in plan['jobs']} != {'citation_v2'}):
        raise HarnessError('P1 requires the completed citation_v2 reference cohort')
    files = {**plan['input_files'], **plan.get('reference_files', {})}
    for name in ('plan.json', 'plan.sha256.json'):
        path = directory / name
        files[str(path)] = digest(path.read_bytes())
    for job in plan['jobs']:
        folder = directory / 'requests' / job['job_id']
        probe._verify_completed_receipt(read(folder/'result.json'), job, plan['controller_pin'])
        for name in ('payload.json','schema.json','spec.json','admission.json','result.json','result.sha256.json'):
            path = folder / name
            files[str(path)] = digest(path.read_bytes())
    return plan, summary, files


def _sources(root, reference_plan, job, payload):
    request = Path(reference_plan['diagnostic']) / 'requests' / job['historical_request_id']
    admission = read(request / 'admission.json')
    original = {(r['case_id'],tuple(r['span_bytes']),r['text']): r for r in admission['excerpts']}
    sources, pins = {}, {}
    for canonical in admission['excerpts']:
        path = (root / 'data/task1_train_files_2026/cases' / canonical['case_id']).resolve()
        raw = path.read_bytes()
        piece = raw[slice(*canonical['span_bytes'])]
        if digest(raw) != canonical['source_hash'] or digest(piece) != canonical['text_sha256'] or piece.decode('utf-8') != canonical['text']:
            raise HarnessError('Historical admission raw source changed')
        sources[canonical['case_id']] = raw
        pins[str(path)] = digest(raw)
    for row in payload['excerpts']:
        canonical = original.get((row['case_id'],tuple(row['span_bytes']),row['text']))
        if canonical is None or any(row[k] != canonical[k] for k in ('case_id','span_bytes','text')):
            raise HarnessError('Reference excerpt does not match historical source record')
        path = (root / 'data/task1_train_files_2026/cases' / row['case_id']).resolve()
        raw = path.read_bytes()
        if (digest(raw) != canonical['source_hash'] or raw[slice(*row['span_bytes'])].decode('utf-8') != row['text']
                or digest(raw[slice(*row['span_bytes'])]) != canonical['text_sha256']):
            raise HarnessError('Historical raw source changed')
        sources[row['case_id']] = raw
        pins[str(path)] = digest(raw)
    return sources, pins


def prepare(root, run_dir, *, reference_run, expected_count=37, controller_function_id=None):
    root, directory = Path(root).resolve(), Path(run_dir).resolve()
    if directory.exists():
        raise HarnessError('P1 requires a fresh namespace')
    old_plan, old_summary, files = reference(reference_run, expected_count)
    function_id = controller_function_id or old_plan['controller_function_id']
    if function_id != old_plan['controller_function_id']:
        raise HarnessError('P1 controller must match reference')
    transport = ModalQwenTransport(root/'cache/tokenizers/qwen36_27b_fp8',
        remote_factory=lambda: (_ for _ in ()).throw(AssertionError('Prepare is offline')), wait_seconds=None)
    pin = {'model': MODEL, 'revision': MODEL_REVISION, 'vllm_version': VLLM_VERSION}
    if pin != old_plan['controller_pin'] or transport.tokenizer_fingerprint != old_plan['tokenizer_fingerprint']:
        raise HarnessError('P1 model/tokenizer pin differs from reference')
    prepared, raw_pins = [], {}
    for old in old_plan['jobs']:
        folder = Path(reference_run).resolve()/'requests'/old['job_id']
        original = read(folder/'payload.json')
        old_schema, old_spec = read(folder/'schema.json'), read(folder/'spec.json')
        if (old_spec.get('instructions') != CITATION_V2
                or original['available_tools'][0].get('description') != CITATION_V2):
            raise HarnessError('P1 reference instructions differ; evidence-only ablation required')
        canonical, canonical_schema, _ = probe.citation_view(original,
            original['m6']['identity_check']['roles'], citation_prompt='citation_v2')
        if canonical != original or canonical_schema != old_schema:
            raise HarnessError('P1 reference prompt/tool/schema scaffolding differs')
        # Also rejects renderer/header/tokenizer drift despite archival reference inspection.
        transport.verify_frozen_request((folder/'payload.json').read_bytes(), old_schema, old_spec)
        sources, pins = _sources(root, old_plan, old, original)
        raw_pins.update(pins)
        payload, manifest = evidence.expand(original, sources)
        # Rebuild only ref-dependent schemas. No prompt, feedback, packet metadata or other fields change.
        roles = payload['m6']['identity_check']['roles']
        rebuilt, schema, instructions = probe.citation_view(payload, roles, citation_prompt='citation_v2')
        payload['available_tools'] = rebuilt['available_tools']
        encoded = encode(payload)
        spec = transport.freeze_request(encoded, schema, instructions=CITATION_V2,
            profile_id='citation_v2', policy_fingerprint=fingerprint([VERSION,evidence.POLICY_ID]))
        transport.verify_frozen_request(encoded, schema, spec)
        if spec['output_token_cap'] != old['output_cap']:
            raise HarnessError('P1 changed output cap')
        output_samples = []
        for relation in ('cites_B','cites_other','unresolved'):
            action = {'action':'conclude_candidate','args':{'citation_relation':relation,
                'a_refs':roles['a_refs'],'identity_refs':roles['b_identity_refs'],
                'b_refs':roles['b_rule_refs'],'reason':('Literal source evidence and attribution context. '*6)[:240]}}
            Draft202012Validator(schema).validate(action)
            count = len(transport._tokenizer.encode(encode(action).decode('utf-8'), add_special_tokens=False).ids)
            output_samples.append({'relation':relation,'tokens':count})
        job_id = fingerprint([VERSION,old['case_id'],digest(encoded),fingerprint(spec)])
        job = {'job_id':job_id,'case_id':old['case_id'],'arm':ARM,'reference_job_id':old['job_id'],
            'historical_request_id':old['historical_request_id'],'payload_sha256':digest(encoded),
            'schema_sha256':fingerprint(schema),'spec_sha256':fingerprint(spec),
            'evidence_sha256':fingerprint(manifest),'input_tokens':spec['input_tokens'],
            'output_cap':spec['output_token_cap'],'output_samples':output_samples,
            'context_unfit':spec['input_tokens']>8500 or any(x['tokens']>spec['output_token_cap'] for x in output_samples)}
        prepared.append((job,encoded,schema,spec,manifest))
    # Measure every member before freezing any request; never trim or drop an unfit case.
    directory.mkdir(parents=True)
    for job,encoded,schema,spec,manifest in prepared:
        folder = directory/'requests'/job['job_id']; folder.mkdir(parents=True)
        (folder/'payload.json').write_bytes(encoded)
        for name,value in (('schema.json',schema),('spec.json',spec),('evidence.json',manifest)):
            write_once(folder/name,value)
    jobs = [x[0] for x in prepared]
    plan = {'version':VERSION,'root':str(root),'policy_id':evidence.POLICY_ID,
        'citation_prompt_version':'citation_v2','decision_contract':'citation_v1',
        'mode':'offline_evidence_ablation_no_canonical_edges','controller_function_id':function_id,
        'controller_pin':pin,'tokenizer_fingerprint':transport.tokenizer_fingerprint,
        'code_binding':source_binding(),'reference_run':str(Path(reference_run).resolve()),
        'reference_files':files,'raw_sources':raw_pins,'reference_summary':{k:v for k,v in old_summary.items() if k!='results'},
        'jobs':jobs,'completed_decisions':expected_count,'initial_submissions':len(jobs),'new_provider_calls':0,
        'context_unfit':[j['case_id'] for j in jobs if j['context_unfit']]}
    write_once(directory/'plan.json',plan)
    write_once(directory/'plan.sha256.json',{'sha256':digest((directory/'plan.json').read_bytes())})
    write_once(directory/'preflight.json',{'status':'context_unfit' if plan['context_unfit'] else 'PASS',
        'input_min':min(j['input_tokens'] for j in jobs),'input_max':max(j['input_tokens'] for j in jobs),
        'input_total':sum(j['input_tokens'] for j in jobs),'context_unfit':plan['context_unfit'],
        'jobs':jobs,'new_provider_calls':0,'semantic_acceptance':'not_run'})
    return plan


def _load_prepared(run_dir, *, allow_code_drift=False):
    directory = Path(run_dir).resolve(); raw = (directory/'plan.json').read_bytes()
    if read(directory/'plan.sha256.json') != {'sha256':digest(raw)}:
        raise HarnessError('P1 plan seal changed')
    plan = json.loads(raw)
    if plan['version'] != VERSION or (not allow_code_drift and plan['code_binding'] != source_binding()):
        raise HarnessError('P1 code changed; prepare a fresh namespace')
    for name,expected in {**plan['reference_files'],**plan['raw_sources'],**plan.get('parent_files',{})}.items():
        if digest(Path(name).read_bytes()) != expected:
            raise HarnessError('P1 frozen reference/raw source changed')
    if plan.get('decision_policy') not in (None, DEDUP_POLICY):
        raise HarnessError('Unknown P1 decision policy')
    if 'parent_run' in plan:
        inventory = sorted(str(p.relative_to(Path(plan['parent_run']))) for p in
                           (Path(plan['parent_run'])/'requests').rglob('*') if p.is_file())
        if inventory != plan['parent_request_inventory']:
            raise HarnessError('Parent request inventory changed; do not resend')
        if digest((directory/'parent_recovery.json').read_bytes()) != plan['parent_recovery_sha256']:
            raise HarnessError('Parent recovery seal changed')
    for job in plan['jobs']:
        folder = directory/'requests'/job['job_id']
        if (digest((folder/'payload.json').read_bytes()) != job['payload_sha256']
                or fingerprint(read(folder/'schema.json')) != job['schema_sha256']
                or fingerprint(read(folder/'spec.json')) != job['spec_sha256']
                or fingerprint(read(folder/'evidence.json')) != job['evidence_sha256']):
            raise HarnessError('P1 frozen request/evidence changed')
    return plan


def load_prepared(run_dir):
    return _load_prepared(run_dir)


def _admission(job):
    return {'job_id':job['job_id'],'spec_sha256':job['spec_sha256'],
            'status':'admitted_before_submission','new_submission':True}


def _validate_action(action, schema):
    Draft202012Validator(schema).validate(action)
    if any(len(action['args'][k]) != len(set(action['args'][k])) for k in ('a_refs','identity_refs','b_refs')):
        raise HarnessError('Duplicate role refs')


def normalize_role_refs(raw_action, schema):
    """Validate complete original JSON first, then remove identical role strings only."""
    def unique_object(pairs):
        value = {}
        for key, item in pairs:
            if key in value: raise HarnessError('Duplicate JSON object key is not ref duplication')
            value[key] = item
        return value
    parsed = (json.loads(raw_action,object_pairs_hook=unique_object) if isinstance(raw_action,str)
              else deepcopy(raw_action))
    Draft202012Validator(schema).validate(parsed)
    action, removed, occurrences = deepcopy(parsed), {}, {}
    for role in ('a_refs','identity_refs','b_refs'):
        seen, duplicate = set(), []
        kept = []
        indexes = []
        for index, ref in enumerate(parsed['args'][role]):
            if ref in seen: duplicate.append(ref); indexes.append(index)
            else: kept.append(ref); seen.add(ref)
        action['args'][role] = kept
        if duplicate: removed[role] = duplicate; occurrences[role] = indexes
    _validate_action(action,schema)
    return action, {'policy':DEDUP_POLICY,'removed_refs':removed,
                    'removed_indexes':occurrences,
                    'removed_count':sum(len(v) for v in removed.values())}


def prepare_continuation(root, run_dir, *, parent_run):
    """Audit immutable received work and copy only never-admitted frozen requests."""
    root, directory, parent = Path(root).resolve(), Path(run_dir).resolve(), Path(parent_run).resolve()
    if directory.exists(): raise HarnessError('Continuation requires a fresh namespace')
    plan = _load_prepared(parent,allow_code_drift=True)
    historical = summarize(parent,allow_code_drift=True)
    if (plan.get('parent_run') or root != Path(plan['root']).resolve() or historical['unresolved_admissions']
            or historical['status_counts']['unknown'] or historical['status_counts']['failure']):
        raise HarnessError('Parent has unsupported/uncertain work; continuation forbidden')
    if (plan['controller_pin'] != {'model':MODEL,'revision':MODEL_REVISION,'vllm_version':VLLM_VERSION}
            or len({j['job_id'] for j in plan['jobs']}) != len(plan['jobs'])
            or len({j['case_id'] for j in plan['jobs']}) != len(plan['jobs'])):
        raise HarnessError('Parent model/cohort pin differs')
    transport = ModalQwenTransport(root/'cache/tokenizers/qwen36_27b_fp8',
        remote_factory=lambda: (_ for _ in ()).throw(AssertionError('Continuation prepare is offline')),wait_seconds=None)
    if transport.tokenizer_fingerprint != plan['tokenizer_fingerprint']:
        raise HarnessError('Parent tokenizer pin differs')
    files = {}
    for name in ('plan.json','plan.sha256.json','preflight.json'):
        path = parent/name
        files[str(path)] = digest(path.read_bytes())
    inventory = sorted(str(p.relative_to(parent)) for p in (parent/'requests').rglob('*') if p.is_file())
    files.update({str(parent/p):digest((parent/p).read_bytes()) for p in inventory})
    remaining, recovery, unused_seen = [], [], False
    for job in plan['jobs']:
        folder = parent/'requests'/job['job_id']; done = folder/'result.json'
        transport.verify_frozen_request((folder/'payload.json').read_bytes(),read(folder/'schema.json'),read(folder/'spec.json'))
        if not done.exists():
            if (folder/'admission.json').exists(): raise HarnessError('Unresolved parent admission')
            unused_seen = True
            remaining.append(job)
            continue
        if unused_seen:
            raise HarnessError('Parent received work is not a contiguous prefix')
        result = read(done)
        # Also verify received-model pins for invalid responses; invalid is not a receipt exemption.
        probe._verify_completed_receipt(result,job,plan['controller_pin'])
        action, normalization = normalize_role_refs(result.get('raw_reply'),read(folder/'schema.json'))
        if result['status']=='invalid':
            if not normalization['removed_count']:
                raise HarnessError('Parent invalid response is not duplicate-only')
            recovery.append({'case_id':job['case_id'],'job_id':job['job_id'],
                'parent_result_sha256':digest(done.read_bytes()),'raw_reply':result['raw_reply'],
                'raw_action':json.loads(result['raw_reply']) if isinstance(result['raw_reply'],str) else result['raw_reply'],
                'normalized_action':action,'normalization':normalization,
                'status':'offline_derived_from_parent_invalid','canonical_edges_written':0})
        elif result['status']!='success' or normalization['removed_count'] or action != result['action']:
            raise HarnessError('Parent response cannot be skipped or silently normalized')
    if not remaining: raise HarnessError('No unadmitted parent requests remain')
    # No re-rendering: all four frozen request files are copied byte for byte.
    directory.mkdir(parents=True)
    for job in remaining:
        folder = directory/'requests'/job['job_id']; folder.mkdir(parents=True)
        for name in ('payload.json','schema.json','spec.json','evidence.json'):
            with (folder/name).open('xb') as stream:
                stream.write((parent/'requests'/job['job_id']/name).read_bytes())
    remaining = [{**job,'parent_job_id':job['job_id']} for job in remaining]
    write_once(directory/'parent_recovery.json',{'policy':DEDUP_POLICY,'records':recovery,
        'limits':'Formatting recovery only; parent invalid status unchanged; no semantic/gold validation.'})
    new = deepcopy(plan)
    new.update(code_binding=source_binding(),decision_policy=DEDUP_POLICY,parent_run=str(parent),
        parent_files=files,parent_request_inventory=inventory,
        parent_recovery_sha256=digest((directory/'parent_recovery.json').read_bytes()),
        parent_summary={k:v for k,v in historical.items() if k!='results'},
        parent_recovered_decisions=len(recovery),
        parent_raw_duplicate_ref_count=sum(r['normalization']['removed_count'] for r in recovery),
        jobs=remaining,initial_submissions=len(remaining),
        new_provider_calls=0,continuation_mode='only_never_admitted_parent_jobs')
    write_once(directory/'plan.json',new)
    write_once(directory/'plan.sha256.json',{'sha256':digest((directory/'plan.json').read_bytes())})
    write_once(directory/'preflight.json',{'status':'context_unfit' if new['context_unfit'] else 'PASS',
        'remaining_jobs':len(remaining),'parent_attempts':historical['finished_attempts'],
        'recovered_offline':len(recovery),'new_provider_calls':0})
    load_prepared(directory)
    return new


def summarize(run_dir, *, allow_code_drift=False):
    directory = Path(run_dir).resolve(); plan = _load_prepared(directory,allow_code_drift=allow_code_drift)
    results, pending, missing_refs = [], [], []
    raw_duplicates, normalized_decisions = 0, 0
    for job in plan['jobs']:
        folder = directory/'requests'/job['job_id']; done = folder/'result.json'
        if not done.exists():
            if (folder/'admission.json').exists(): pending.append(job['job_id'])
            continue
        if read(folder/'result.sha256.json') != {'sha256':digest(done.read_bytes())}:
            raise HarnessError('P1 result seal changed; do not resend')
        result = read(done)
        if (any(result.get(k)!=job[k] for k in ('job_id','case_id','arm'))
                or result.get('status') not in ('success','invalid','unknown','failure')
                or result.get('canonical_edges_written')!=0 or result.get('response_probe_only') is not True
                or read(folder/'admission.json') != _admission(job)):
            raise HarnessError('P1 result/admission binding invalid')
        if result['status']=='success':
            parsed = json.loads(result['raw_reply']) if isinstance(result['raw_reply'],str) else result['raw_reply']
            if plan.get('decision_policy') == DEDUP_POLICY:
                parsed, normalization = normalize_role_refs(result['raw_reply'],read(folder/'schema.json'))
                if result.get('normalization') != normalization:
                    raise HarnessError('Normalization provenance differs from complete raw response')
                raw_duplicates += normalization['removed_count']
                normalized_decisions += bool(normalization['removed_count'])
            if parsed != result['action']: raise HarnessError('Raw reply/action differs')
            _validate_action(result['action'],read(folder/'schema.json'))
            probe._verify_completed_receipt(result,job,plan['controller_pin'])
            args = result['action']['args']
            if args['citation_relation']!='unresolved' and not args['identity_refs']:
                missing_refs.append(job['case_id'])
        results.append(result)
    return {'version':VERSION,'planned_initial_submissions':len(plan['jobs']),'finished_attempts':len(results),
        'status_counts':{s:sum(r['status']==s for r in results) for s in ('success','invalid','failure','unknown')},
        'all_success':len(results)==len(plan['jobs']) and all(r['status']=='success' for r in results),
        'unresolved_admissions':pending,'reported_input_tokens':sum(r.get('input_tokens') or 0 for r in results),
        'reported_output_tokens':sum(r.get('output_tokens') or 0 for r in results),
        'provider_latency_ms':sum(r.get('provider_latency_ms') or 0 for r in results),
        'unknown_input_token_attempts':sum(r.get('input_tokens') is None for r in results),
        'unknown_output_token_attempts':sum(r.get('output_tokens') is None for r in results),
        'missing_native_required_B_refs':missing_refs,'native_bound_scope_readiness':'not_assessed',
        'context_unfit':plan['context_unfit'],'canonical_edges_written':0,'results':results,
        'decision_policy':plan.get('decision_policy','strict_role_refs'),
        'raw_duplicate_ref_count':raw_duplicates,'normalized_decision_count':normalized_decisions,
        'parent_summary':plan.get('parent_summary'),
        'parent_recovered_decisions':plan.get('parent_recovered_decisions',0),
        'parent_raw_duplicate_ref_count':plan.get('parent_raw_duplicate_ref_count',0),
        'diagnostic_decision_records':sum(r['status']=='success' for r in results)
            + (plan.get('parent_summary') or {}).get('status_counts',{}).get('success',0)
            + plan.get('parent_recovered_decisions',0),
        'code_binding_matches':plan['code_binding']==source_binding(),
        'read_only_code_drift_allowed':allow_code_drift}


def run(run_dir, *, limit=None, transport=None):
    directory = Path(run_dir).resolve(); load_prepared(directory)
    with run_lock(directory):
        plan = load_prepared(directory); previous = summarize(directory)
        if plan['context_unfit']:
            raise HarnessError('P1 cohort context_unfit; no submissions allowed')
        if previous['unresolved_admissions'] or any(previous['status_counts'][s] for s in ('invalid','failure','unknown')):
            raise HarnessError('P1 uncertain/rejected receipt; do not resend')
        if limit is not None and (type(limit)is not int or limit<1):
            raise HarnessError('Limit must be a positive integer')
        if transport is None:
            transport = ModalQwenTransport(Path(plan['root'])/'cache/tokenizers/qwen36_27b_fp8',
                remote_factory=lambda:probe._load_controller(plan['controller_function_id']), wait_seconds=None)
        calls = 0
        for job in plan['jobs']:
            folder = directory/'requests'/job['job_id']; done = folder/'result.json'
            if done.exists(): continue
            if limit is not None and calls>=limit: break
            # Revalidate sources/reference immediately before every admission, not only run start.
            load_prepared(directory)
            body = (folder/'payload.json').read_bytes(); schema,spec = read(folder/'schema.json'),read(folder/'spec.json')
            transport.verify_frozen_request(body,schema,spec)
            write_once(folder/'admission.json',_admission(job))
            started = perf_counter(); reply = None; receipt_start = len(transport.receipts)
            try:
                reply = transport.send_frozen(body,job['job_id'],schema,spec)
                if plan.get('decision_policy') == DEDUP_POLICY:
                    action, normalization = normalize_role_refs(reply.action,schema)
                    result = {'status':'success','action':action,'normalization':normalization}
                else:
                    action = json.loads(reply.action) if isinstance(reply.action,str) else reply.action
                    _validate_action(action,schema)
                    result = {'status':'success','action':action}
            except BaseException as exc:
                result = {'status':'invalid' if reply is not None else
                    'unknown' if not isinstance(exc,TransportError) or exc.unknown else 'failure',
                    'error_type':type(exc).__name__,'input_tokens':getattr(exc,'input_tokens',None),
                    'output_tokens':getattr(exc,'output_tokens',None),'provider_latency_ms':getattr(exc,'latency_ms',None)}
            if reply is not None:
                result.update(raw_reply=reply.action,input_tokens=reply.input_tokens,
                    output_tokens=reply.output_tokens,provider_latency_ms=reply.latency_ms)
            result.update(job_id=job['job_id'],case_id=job['case_id'],arm=job['arm'],
                elapsed_ms=(perf_counter()-started)*1000,
                receipt=deepcopy(transport.receipts[-1]) if len(transport.receipts)>receipt_start else None,
                response_probe_only=True,canonical_edges_written=0)
            if result['status']=='success':
                try:
                    probe._verify_completed_receipt(result,job,plan['controller_pin'])
                except HarnessError as exc:
                    result.update(status='invalid',error_type=type(exc).__name__)
            write_once(done,result);write_once(folder/'result.sha256.json',{'sha256':digest(done.read_bytes())})
            calls += 1
            if result['status']!='success':
                raise HarnessError('P1 stopped after failed/unknown/invalid response; inspect receipt')
        return summarize(directory)
