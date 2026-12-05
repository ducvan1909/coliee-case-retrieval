"""Finite operational diagnostics, explicitly distinct from native survey replay."""
from copy import deepcopy
from hashlib import sha256
import json
import math
from pathlib import Path
import re
from time import perf_counter
import uuid

from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.configuration import validate_snapshot
from pipeline_v2.experiments.cm4_modal_runtime import controller_smoke as smoke
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once
from pipeline_v2.experiments.context_manager_v2 import source_gate

VERSION = 'cm4-need-diagnostic-v1'
FENCE = 'cm4-need-diagnostic:'
ROLES = ('proposition', 'citation', 'attribution', 'group_member')
ROOT = Path(__file__).resolve().parents[3]
LIMITATIONS = [
    'Operational diagnostic schema/prompt, not native historical survey replay.',
    'N/C differ in visible context and available selectors; no claim that context and catalog effects are separated.',
    'S injects a reviewer hypothesis, not gold semantic truth.',
    'Temperature-zero repetitions measure observed stability, not independent stochastic trials.',
    'Protocol/source-binding validity does not establish legal or citation correctness.',
]


def require(ok, message):
    if not ok:
        raise ValueError('Need diagnostic: ' + message)


def contained(root, name):
    root = Path(root).resolve()
    path = (root / name).resolve()
    require(path.is_relative_to(root), 'path escapes root')
    require(not any(p.is_symlink() for p in (path, *path.parents)), 'symlinks forbidden')
    return path


def slice_text(raw, span):
    require(isinstance(span, list) and len(span) == 2 and all(type(x) is int for x in span)
            and 0 <= span[0] < span[1] <= len(raw), 'invalid source byte interval')
    text = raw[span[0]:span[1]].decode('utf-8')
    require(bool(text.strip()), 'empty source interval')
    return text


def validate_packets(packets, root):
    require(isinstance(packets, list) and len(packets) == 4, 'exactly four frozen packets required')
    ids = set()
    for p in packets:
        require(re.fullmatch(r'[A-Za-z0-9_-]{1,24}', p['id']) and p['id'] not in ids, 'unique safe packet IDs required')
        ids.add(p['id'])
        require(re.fullmatch(r'\d{6}\.txt', p['query_case_id']), 'query case ID required')
        raw = contained(root, p['source_path']).read_bytes()
        require(sha256(raw).hexdigest() == p['source_sha256'], 'source hash changed')
        slice_text(raw, p['task_scope']['span_bytes'])
        provenance = p['provenance']
        for name, pin in (('audit_path', 'audit_sha256'), ('historical_manifest', 'historical_manifest_sha256')):
            require(digest(contained(root, provenance[name])) == provenance[pin], 'packet provenance changed: ' + name)
        for view in ('original', 'expanded'):
            spans = p[view + '_spans']
            require(isinstance(spans, list) and bool(spans), 'visible source spans required')
            for span in spans:
                slice_text(raw, span)
            choices = p[view + '_choices']
            require(isinstance(choices, list) and bool(choices), 'source choices required')
            seen = set()
            for choice in choices:
                require(isinstance(choice['id'], str) and choice['id'] not in seen, 'unique selector IDs required')
                seen.add(choice['id'])
                slice_text(raw, choice['span_bytes'])
                require(any(s[0] <= choice['span_bytes'][0] < choice['span_bytes'][1] <= s[1] for s in spans),
                        'selector is outside visible source intervals')
                require(bool(choice['roles']) and set(choice['roles']) <= set(ROLES), 'unknown selector role')
            require(any('proposition' in c['roles'] for c in choices), 'no selectable proposition')
        for span in p['original_spans']:
            require(any(s[0] <= span[0] < span[1] <= s[1] for s in p['expanded_spans']),
                    'expanded view must retain original visible intervals')
        ref = p['reference']
        require(ref['review_status'] in ('reviewed', 'draft'), 'reference review status required')
        bind_selection(p, {'decision': 'search_needed', 'proposition_ref': ref['proposition_ref'],
                          'supports': ref['supports'], 'retrieval_query': 'reference binding check'}, 'S', root,
                       check_budget=False)
        require(isinstance(ref['search_queries'], list) and len(ref['search_queries']) <= 2
                and all(isinstance(q, str) and q.strip() for q in ref['search_queries']), 'at most two reference search texts')
        require(isinstance(p['target_case_ids'], list) and all(re.fullmatch(r'\d{6}\.txt', q)
                and q != p['query_case_id'] for q in p['target_case_ids']), 'invalid evaluation candidate case IDs')
    return deepcopy(packets)


def choices_for(packet, arm):
    return packet['original_choices' if arm == 'N' else 'expanded_choices']


def bind_selection(packet, result, arm, root, *, check_budget=True):
    if result['decision'] != 'search_needed':
        return {'decision': result['decision'], 'search_executed': False}
    raw = contained(root, packet['source_path']).read_bytes()
    require(sha256(raw).hexdigest() == packet['source_sha256'], 'source changed before selection binding')
    choices = {c['id']: c for c in choices_for(packet, arm)}
    chosen = choices.get(result['proposition_ref'])
    require(chosen is not None and 'proposition' in chosen['roles'], 'invalid proposition selector')
    scope = packet['task_scope']['span_bytes']
    require(scope[0] <= chosen['span_bytes'][0] < chosen['span_bytes'][1] <= scope[1],
            'proposition lies outside focal paragraph')
    if arm == 'S':
        require(result['proposition_ref'] == packet['reference']['proposition_ref']
                and result['supports'] == packet['reference']['supports'], 'frozen S selection changed')
    supports = []
    seen = set()
    for s in result['supports']:
        choice = choices.get(s['ref'])
        require(choice is not None and s['role'] in choice['roles'] and s['role'] != 'proposition', 'invalid support selector/role')
        require((s['ref'], s['role']) not in seen, 'duplicate support')
        seen.add((s['ref'], s['role']))
        supports.append({'role': s['role'], 'case_id': packet['query_case_id'],
                         'source_hash': packet['source_sha256'], 'span_bytes': choice['span_bytes'],
                         'text': slice_text(raw, choice['span_bytes'])})
    decision = {'source_query_contract': source_gate.QUERY_CONTRACT,
                'proposition': {'text': slice_text(raw, chosen['span_bytes'])}, 'a_supports': supports}
    source = source_gate.query_text(decision)
    query = result['retrieval_query']
    require(isinstance(query, str) and bool(query.strip()), 'nonblank retrieval_query required')
    if check_budget:
        source_gate.validate_query_budget(source)
        source_gate.validate_query_budget(query)
    return {'decision': 'search_needed', 'query_case_id': packet['query_case_id'],
            'source_sha256': packet['source_sha256'], 'proposition_span': chosen['span_bytes'],
            'supports': supports, 'source_query': source, 'source_query_sha256': sha256(source.encode()).hexdigest(),
            'retrieval_query': query, 'retrieval_query_sha256': sha256(query.encode()).hexdigest(),
            'source_query_contract': source_gate.QUERY_CONTRACT, 'semantic_review': 'PENDING_MANUAL_REVIEW'}


def schema_for(packet, arm):
    if arm == 'U':
        fields = {key: {'type': 'string'} for key in ('legal_proposition', 'speaker', 'citation_relationships',
                                                     'source_targets', 'uncertainties', 'source_evidence')}
        return {'type': 'object', 'properties': fields, 'required': list(fields), 'additionalProperties': False}
    choices = choices_for(packet, arm)
    scope = packet['task_scope']['span_bytes']
    selected = [c['id'] for c in choices if 'proposition' in c['roles']
                and scope[0] <= c['span_bytes'][0] < c['span_bytes'][1] <= scope[1]]
    require(bool(selected), 'focal paragraph has no proposition selector')
    if arm == 'S':
        selected = [packet['reference']['proposition_ref']]
    props = {'decision': {'type': 'string', 'enum': ['search_needed']},
             'proposition_ref': {'type': 'string', 'enum': selected},
             'supports': {'type': 'array', 'maxItems': 4, 'items': {'type': 'object', 'properties': {
                 'ref': {'type': 'string', 'enum': [c['id'] for c in choices]},
                 'role': {'type': 'string', 'enum': list(ROLES[1:])}}, 'required': ['ref', 'role'], 'additionalProperties': False}},
             'retrieval_query': {'type': 'string'}}
    search = {'type': 'object', 'properties': props, 'required': list(props), 'additionalProperties': False}
    if arm == 'S':
        return search
    branches = [search]
    for decision in ('no_search_needed', 'need_more_context'):
        fields = {'decision': {'type': 'string', 'enum': [decision]}, 'reason': {'type': 'string'}}
        branches.append({'type': 'object', 'properties': fields, 'required': list(fields), 'additionalProperties': False})
    return {'anyOf': branches}


INSTRUCTIONS = '''Read only the visible query case source below. Identify a source need: a legal proposition and the authority/source relationship for which candidate cases should be retrieved. Select an offered proposition and any necessary citation, attribution or group_member support refs. Keep speaker and nested quotation relationships distinct. Do not assume multiple reporter strings necessarily identify independent sources. Use need_more_context when necessary evidence is missing; no_search_needed when no source search is warranted. For search_needed write a self-contained English retrieval_query stating the specific legal content and useful source identifiers actually present in the visible source. Do not guess suppressed names or invent source facts. Return only the requested JSON. This is an operational diagnostic, not a final citation decision.'''


def prompt_for(packet, arm, root):
    raw = contained(root, packet['source_path']).read_bytes()
    view = 'original' if arm == 'N' else 'expanded'
    public = {'query_case_id': packet['query_case_id'], 'task_scope': deepcopy(packet['task_scope']), 'visible_source': [
        {'span_bytes': s, 'text': slice_text(raw, s)} for s in packet[view + '_spans']],
        'choices': [{'ref': c['id'], 'span_bytes': c['span_bytes'], 'roles': c['roles'],
                     'text': slice_text(raw, c['span_bytes'])} for c in choices_for(packet, arm)]}
    instructions = INSTRUCTIONS + '\nAssess the source need in the focal task_scope paragraph only. Other visible excerpts are context and support, not alternative focal tasks.'
    if arm == 'S':
        public['fixed_selection'] = {k: deepcopy(packet['reference'][k]) for k in ('proposition_ref', 'supports')}
        instructions += '\nUse the supplied fixed selection exactly. Only formulate the retrieval_query; selection is a reviewer hypothesis supplied for this intervention.'
    if arm == 'U':
        public.pop('choices')
        instructions = ('Explain the legal proposition, speaker, each literal citation relationship and the source targets in the focal task_scope paragraph of this visible query case text. Other excerpts are context only. '
                        'Distinguish outer source from authorities quoted within it. State uncertainties; do not guess suppressed identities. '
                        'Quote source evidence. Return the requested JSON only. Do not write search queries or candidate case IDs.')
    return instructions + '\nSOURCE_PACKET\n' + json.dumps(public, ensure_ascii=False, sort_keys=True)


def code_pins(root):
    names = ['pipeline_v2/experiments/context_manager_v2/source_gate.py',
             'pipeline_v2/experiments/cm4_modal_runtime/controller_smoke.py',
             'pipeline_v2/agent_harness/modal_qwen.py', 'pipeline_v2/configuration/core.py',
             'pipeline_v2/retrieval/runtime.py', 'pipeline_v2/full_search/hybrid.py',
             'pipeline_v2/sparse_bm25/index.py', 'pipeline_v2/optimization_v2/runtime.py',
             'pipeline_v2/deployments/modal_opt_v2/engine.py',
             'pipeline_v2/deployments/modal_opt_v2/qwen3_embed.py']
    names += [p.relative_to(root).as_posix() for p in sorted((root / 'pipeline_v2/experiments/cm4_need_diagnostic').glob('*.py'))]
    names += [p.relative_to(root).as_posix() for p in sorted((root / 'pipeline_v2/configuration').glob('*.py'))]
    names = sorted(set(names))
    return {name: digest(root / name) for name in names}


def prepare(root, packets, configuration, run_id, outdir, repeats=2):
    root = Path(root).resolve()
    require(re.fullmatch(r'needdiag-[A-Za-z0-9_-]{1,48}', run_id), 'diagnostic-specific run ID required')
    require(repeats in (1, 2), 'only one or two fixed repetitions')
    configuration = validate_snapshot(configuration)
    require(configuration['models']['controller']['model'] == 'Qwen/Qwen3.8-27B-FP8', 'Qwen3.8 controller required; no fallback')
    packets = validate_packets(packets, root)
    require(all(p['reference']['review_status'] == 'reviewed' for p in packets), 'reference hypotheses must be reviewed before sealing')
    from pipeline_v2.agent_harness.modal_qwen import ProfiledQwenTransport
    model = configuration['models']['controller']
    transport = ProfiledQwenTransport(root / model['tokenizer_dir'], model_profile=model,
                                     resources=configuration['resources'], remote_factory=lambda: None, wait_seconds=None)
    probes, meta = [], []
    # Interleave repetitions. Understanding is isolated and runs after operational arms.
    for repeat in range(1, repeats + 1):
        for arm in ('N', 'C', 'S', 'U'):
            for packet in packets:
                ident = f"{packet['id']}-{arm}-{repeat}"
                prompt = prompt_for(packet, arm, root)
                probes.append({'id': ident, 'rendered_prompt': prompt, 'schema': schema_for(packet, arm),
                               'expected_input_tokens': transport._count_prompt(prompt),
                               'max_output_tokens': configuration['policy']['max_output_tokens'], 'semantic_claim': False})
                meta.append({'id': ident, 'packet_id': packet['id'], 'arm': arm, 'repeat': repeat})
    execution = {'version': smoke.VERSION, 'run_id': run_id, 'profile': 'ducvan122006',
                 'configuration': configuration, 'controller_source_sha256': digest(root / 'pipeline_v2/deployments/configured_controller/app.py'),
                 'expected_xgrammar_version': '0.1.33', 'max_generation_calls': len(probes), 'max_runtime_calls': 1,
                 'allow_provider_execution': True, 'probes': probes}
    smoke.validate_plan(execution, root)
    plan = {'version': VERSION, 'run_id': run_id, 'packets': packets, 'effects': meta, 'execution': execution,
            'code_pins': code_pins(root), 'repeats': repeats, 'limitations': LIMITATIONS,
            'max_embedding_calls': 56, 'max_retries': 0, 'reranker_calls': 0,
            'reference_is_gold': False, 'native_survey_replay': False}
    from .retrieval import corpus_pins
    plan['corpus_pins'] = corpus_pins(root)
    plan['seal'] = fingerprint(plan)
    outdir = Path(outdir)
    outdir.mkdir(parents=True, exist_ok=True)
    write_once(outdir / 'PLAN.json', plan)
    write_once(outdir / 'COST_BUDGET.json', {'max_controller_calls': len(probes), 'max_runtime_inspections': 1,
        'max_controller_input_tokens': sum(p['expected_input_tokens'] for p in probes),
        'max_controller_output_tokens': sum(p['max_output_tokens'] for p in probes),
        'max_embedding_calls': 56, 'max_embedding_input_tokens': 56 * 448, 'max_retries': 0,
        'reranker_calls': 0, 'gpu_billed_seconds': None, 'money_cost': None})
    return plan


def validate_plan(plan, root=ROOT):
    require(plan.get('version') == VERSION, 'unknown plan version')
    body = deepcopy(plan)
    seal = body.pop('seal', None)
    require(seal == fingerprint(body), 'plan seal differs')
    require(plan['code_pins'] == code_pins(Path(root)), 'diagnostic or shared code changed')
    validate_packets(plan['packets'], root)
    from .retrieval import corpus_pins
    require(plan['corpus_pins'] == corpus_pins(root), 'corpus manifest/seals changed')
    smoke.validate_plan(plan['execution'], root)
    require(plan['run_id'] == plan['execution']['run_id'] and len(plan['effects']) == len(plan['execution']['probes'])
            and len(plan['effects']) == 16 * plan['repeats'] and len(plan['effects']) <= 32,
            'finite execution scope differs')
    require(plan['max_embedding_calls'] == 56 and plan['max_retries'] == 0 and plan['reranker_calls'] == 0,
            'allowance changed')
    expected_effects = {(p['id'], arm, repeat) for p in plan['packets'] for arm in ('N', 'C', 'S', 'U')
                        for repeat in range(1, plan['repeats'] + 1)}
    require({(m['packet_id'], m['arm'], m['repeat']) for m in plan['effects']} == expected_effects,
            'effect matrix differs')
    # Reconstruct every request; no unbound prompt edits or evaluator leakage.
    for meta, probe in zip(plan['effects'], plan['execution']['probes']):
        packet = next(p for p in plan['packets'] if p['id'] == meta['packet_id'])
        require(probe['id'] == meta['id'] == f"{packet['id']}-{meta['arm']}-{meta['repeat']}"
                and probe['rendered_prompt'] == prompt_for(packet, meta['arm'], root)
                and probe['schema'] == schema_for(packet, meta['arm']), 'request reconstruction differs')
    return deepcopy(plan)


def claim(plan, directory, owners):
    directory = Path(directory)
    require(not any(p.is_symlink() for p in (directory, *directory.parents)), 'journal symlinks forbidden')
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / 'admission.json'
    key = FENCE + plan['run_id']
    existing = owners.get(key)
    require(existing is None or path.exists(), 'remote grant exists without local admission; never reset')
    if path.exists():
        value = read_json(path)
        require(value.get('version') == VERSION and value.get('run_id') == plan['run_id']
                and value.get('plan_sha256') == fingerprint(plan) and value.get('max_controller_calls') == len(plan['effects'])
                and value.get('max_embedding_calls') == 56 and value.get('max_retries') == 0
                and value.get('allowance_reset') is False and re.fullmatch('[a-f0-9]{32}', value.get('nonce', '')),
                'local admission changed')
    else:
        require(not any(directory.iterdir()), 'foreign journal contents')
        require(owners.get('global-cpu-owner') is None, 'active CPU owner; do not overlap')
        value = {'version': VERSION, 'run_id': plan['run_id'], 'plan_sha256': fingerprint(plan),
                 'nonce': uuid.uuid4().hex, 'max_controller_calls': len(plan['effects']),
                 'max_embedding_calls': 56, 'max_retries': 0, 'allowance_reset': False}
        write_once(path, value)
    if existing is not None:
        require(existing == value, 'remote diagnostic grant changed')
    else:
        require(not (directory / 'effects').exists(), 'grant missing after effects began')
        require(owners.put(key, value, skip_if_exists=True) or owners.get(key) == value, 'grant raced')


def effect(plan, directory, ident, role, kind, args, validator, owners, method_factory, resolve, wait, *, collect_only=False):
    """At most one spawn. An admitted effect without a durable call ID blocks forever."""
    folder = Path(directory) / 'effects' / ident
    require(re.fullmatch(r'[A-Za-z0-9_-]+', ident), 'unsafe effect ID')
    folder.mkdir(parents=True, exist_ok=True)
    request = {'plan_sha256': fingerprint(plan), 'id': ident, 'role': role, 'kind': kind, 'args': args,
               'function_id': plan['execution']['configuration']['target']['function_ids'][role]}
    request['request_id'] = fingerprint(request)
    admitted, submitted = folder / 'admission.json', folder / 'submission.json'
    key = FENCE + plan['run_id'] + ':effect:' + ident
    if admitted.exists():
        prior = read_json(admitted)
        require(all(prior.get(k) == v for k, v in request.items()), 'effect admission differs')
        request = prior
        require(owners.get(key) == request, 'remote effect fence missing or changed')
        require(submitted.exists(), 'unknown admitted spawn without durable call ID; never resend')
    else:
        require(not collect_only, 'collection cannot start a new effect')
        require(not any(folder.iterdir()), 'foreign effect artifacts')
        require(owners.get('global-cpu-owner') is None, 'active CPU owner; do not overlap')
        method = method_factory(role, kind)
        require(getattr(method, 'object_id', None) == request['function_id'], 'provider target differs')
        request['nonce'] = uuid.uuid4().hex
        write_once(admitted, request)
        require(owners.put(key, request, skip_if_exists=True) is True, 'remote effect already admitted; never resend')
        try:
            call = method.spawn(*args)
            require(isinstance(call.object_id, str) and call.object_id.startswith('fc-'), 'durable call ID missing')
            write_once(submitted, {'request_id': request['request_id'], 'call_id': call.object_id})
        except BaseException as exc:
            write_once(folder / 'spawn-error.json', {'error_type': type(exc).__name__, 'resend_authorized': False,
                                                    'usage': 'UNKNOWN'})
            raise
    submission = read_json(submitted)
    require(submission['request_id'] == request['request_id'], 'submission binding differs')
    for other in (Path(directory) / 'effects').glob('*/submission.json'):
        require(other.parent == folder or read_json(other)['call_id'] != submission['call_id'], 'call ID reused')
    receiptpath, rawpath = folder / 'receipt.json', folder / 'raw.json'
    if receiptpath.exists():
        receipt = read_json(receiptpath)
        require(receipt['request_id'] == request['request_id'] and receipt['call_id'] == submission['call_id']
                and rawpath.exists() and receipt['raw_sha256'] == fingerprint(read_json(rawpath)), 'receipt binding differs')
        require(receipt['status'] == 'success', 'previous invalid effect; no automatic retry')
        validator(read_json(rawpath))
        return read_json(rawpath)
    start = perf_counter()
    if rawpath.exists():
        raw = read_json(rawpath)
    else:
        try:
            raw = wait(resolve(submission['call_id']), {'request_id': request['request_id'], 'call_id': submission['call_id']})
            write_once(rawpath, raw)
        except BaseException as exc:
            index = len(list(folder.glob('collection-error-*.json'))) + 1
            write_once(folder / f'collection-error-{index:04d}.json', {
                'error_type': type(exc).__name__, 'elapsed_seconds': perf_counter() - start,
                'request_id': request['request_id'], 'call_id': submission['call_id'],
                'resend_authorized': False, 'usage': 'UNKNOWN'})
            raise
    receipt = {'request_id': request['request_id'], 'call_id': submission['call_id'], 'raw_sha256': fingerprint(raw),
               'elapsed_seconds': perf_counter() - start, 'semantic_claim': False}
    try:
        validator(raw)
    except Exception as exc:
        write_once(receiptpath, {**receipt, 'status': 'invalid', 'error_type': type(exc).__name__})
        raise
    write_once(receiptpath, {**receipt, 'status': 'success'})
    return raw


def verify_local_effect(plan, directory, ident, role, kind, args):
    folder = Path(directory) / 'effects' / ident
    if not (folder / 'admission.json').exists():
        require(not folder.exists() or not any(folder.iterdir()), 'effect artifacts without admission')
        return
    request = read_json(folder / 'admission.json')
    expected = {'plan_sha256': fingerprint(plan), 'id': ident, 'role': role, 'kind': kind, 'args': args,
                'function_id': plan['execution']['configuration']['target']['function_ids'][role]}
    expected['request_id'] = fingerprint(expected)
    require(set(request) == set(expected) | {'nonce'} and all(request.get(k) == v for k, v in expected.items())
            and re.fullmatch('[a-f0-9]{32}', request.get('nonce', '')), 'local effect request differs')
    if (folder / 'submission.json').exists():
        submission = read_json(folder / 'submission.json')
        require(submission.get('request_id') == request['request_id']
                and isinstance(submission.get('call_id'), str) and submission['call_id'].startswith('fc-'),
                'local saved call differs')
    if (folder / 'receipt.json').exists():
        require((folder / 'submission.json').exists() and (folder / 'raw.json').exists(), 'receipt missing raw/submission')
        receipt = read_json(folder / 'receipt.json')
        require(receipt.get('request_id') == request['request_id'] and receipt.get('call_id') == submission['call_id']
                and receipt.get('raw_sha256') == fingerprint(read_json(folder / 'raw.json')),
                'local receipt binding differs')


def default_methods(plan):
    import modal
    from pipeline_v2.experiments.cm4_modal_runtime.configured import lookup, target_of
    target = target_of(plan['execution']['configuration'])
    cache = {}
    def method(role, kind):
        if (role, kind) not in cache:
            value, instance = lookup(modal, target, role, return_instance=True)
            cache[role, kind] = instance.inspect_runtime.hydrate() if kind == 'inspect_runtime' else value
        return cache[role, kind]
    return method


def run_controller(plan, directory, *, root=ROOT, owners=None, method_factory=None, resolve=None, wait=None, collect_only=False):
    plan = validate_plan(plan, root)
    owners = smoke._default_owners(plan['execution']) if owners is None else owners
    if collect_only:
        require((Path(directory) / 'admission.json').exists(), 'no existing run to collect')
        require(owners.get(FENCE + plan['run_id']) is not None, 'collection cannot recreate a missing remote grant')
    claim(plan, directory, owners)
    method_factory = method_factory or default_methods(plan)
    resolve = resolve or smoke._resolve
    wait = wait or (lambda call, telemetry: smoke._wait(plan['execution'], call, telemetry))
    runtime_path = Path(directory) / 'effects/runtime/admission.json'
    if not collect_only or runtime_path.exists():
        effect(plan, directory, 'runtime', 'controller', 'inspect_runtime', [],
               lambda raw: smoke.validate_runtime(plan['execution'], raw), owners, method_factory, resolve, wait,
               collect_only=collect_only)
    metas = {m['id']: m for m in plan['effects']}
    for probe in plan['execution']['probes']:
        if collect_only and not (Path(directory) / 'effects' / probe['id'] / 'admission.json').exists():
            continue
        meta = metas[probe['id']]
        packet = next(p for p in plan['packets'] if p['id'] == meta['packet_id'])
        def validate(raw, p=probe, m=meta, packet=packet):
            result = smoke.validate_generation(plan['execution'], p, raw)
            if m['arm'] != 'U':
                bind_selection(packet, result, m['arm'], root)
            return result
        try:
            effect(plan, directory, probe['id'], 'controller', 'generate',
                   [probe['rendered_prompt'], probe['schema'], probe['max_output_tokens']],
                   validate, owners, method_factory, resolve, wait, collect_only=collect_only)
        except Exception:
            receipt = Path(directory) / 'effects' / probe['id'] / 'receipt.json'
            if not receipt.exists() or read_json(receipt)['status'] != 'invalid':
                raise
            # Invalid result is terminal for this cell; independent cells still run.
            continue
    return report(plan, directory, root=root)


def report(plan, directory, *, root=ROOT):
    validate_plan(plan, root)
    rows = []
    directory = Path(directory)
    require(not any(p.is_symlink() for p in (directory, *directory.parents)), 'journal symlinks forbidden')
    probes = {p['id']: p for p in plan['execution']['probes']}
    for meta in plan['effects']:
        folder = directory / 'effects' / meta['id']
        probe = probes[meta['id']]
        verify_local_effect(plan, directory, meta['id'], 'controller', 'generate',
                            [probe['rendered_prompt'], probe['schema'], probe['max_output_tokens']])
        admission = folder / 'admission.json'
        raw = read_json(folder / 'raw.json') if (folder / 'raw.json').exists() else {}
        metrics_raw = raw if isinstance(raw, dict) else {}
        receipt = read_json(folder / 'receipt.json') if (folder / 'receipt.json').exists() else {}
        def counter(value, integer=False):
            return value if type(value) in ((int,) if integer else (int, float)) and math.isfinite(value) and value >= 0 else None
        row = {**meta, 'status': receipt.get('status', 'unknown' if admission.exists() else 'not_started'),
               'input_tokens': counter(metrics_raw.get('input_tokens'), True), 'output_tokens': counter(metrics_raw.get('output_tokens'), True),
               'provider_seconds': counter(metrics_raw.get('latency_seconds')), 'manual_review': 'PENDING', 'binding': None}
        if receipt.get('status') == 'success':
            request = read_json(admission)
            submission = read_json(folder / 'submission.json')
            require(request['plan_sha256'] == fingerprint(plan) and receipt['request_id'] == request['request_id']
                    and receipt['call_id'] == submission['call_id'] and receipt['raw_sha256'] == fingerprint(raw), 'report receipt changed')
            result = smoke.validate_generation(plan['execution'], probes[meta['id']], raw)
            row['output'] = result
            if meta['arm'] != 'U':
                packet = next(p for p in plan['packets'] if p['id'] == meta['packet_id'])
                try:
                    row['binding'] = bind_selection(packet, result, meta['arm'], root)
                except Exception as exc:
                    row['status'] = 'host_binding_invalid'
                    row['binding_error_type'] = type(exc).__name__
        rows.append(row)
    admitted = [r for r in rows if r['status'] != 'not_started']
    runtime_folder = directory / 'effects/runtime'
    verify_local_effect(plan, directory, 'runtime', 'controller', 'inspect_runtime', [])
    runtime_receipt = read_json(runtime_folder / 'receipt.json') if (runtime_folder / 'receipt.json').exists() else {}
    runtime_status = runtime_receipt.get('status', 'unknown' if (runtime_folder / 'admission.json').exists() else 'not_started')
    runtime_observation = None
    if runtime_status == 'success':
        runtime_observation = smoke.validate_runtime(plan['execution'], read_json(runtime_folder / 'raw.json'))
    complete = runtime_status == 'success' and all(r['status'] == 'success' for r in rows)
    terminal = runtime_status == 'success' and all(r['status'] in ('success', 'invalid', 'failed', 'host_binding_invalid') for r in rows)
    embedding_rows = []
    inventory_path = directory / 'retrieval-inventory.json'
    inventory = read_json(inventory_path) if inventory_path.exists() else None
    if inventory:
        require(inventory['plan_sha256'] == fingerprint(plan), 'retrieval inventory belongs to another plan')
    embedding_inputs = {'emb-' + row['query_sha256'][:32]: row for row in (inventory or {}).get('inventory', [])}
    for folder in sorted((directory / 'effects').glob('emb-*')):
        if not (folder / 'admission.json').exists():
            continue
        require(folder.name in embedding_inputs, 'embedding effect outside frozen inventory')
        query = embedding_inputs[folder.name]
        require(sha256(query['text'].encode()).hexdigest() == query['query_sha256'], 'embedding query seal differs')
        verify_local_effect(plan, directory, folder.name, 'embedding', 'generate', [[query['text']], 'query'])
        receipt = read_json(folder / 'receipt.json') if (folder / 'receipt.json').exists() else {}
        raw = read_json(folder / 'raw.json') if (folder / 'raw.json').exists() else {}
        metrics_raw = raw if isinstance(raw, dict) else {}
        embedding_rows.append({'id': folder.name, 'status': receipt.get('status', 'unknown'),
                               'input_tokens': counter(metrics_raw.get('input_tokens'), True),
                               'provider_seconds': counter(metrics_raw.get('remote_elapsed_seconds'))})
    embedding_usage = {'admissions': len(embedding_rows),
        'known_input_tokens': sum(r['input_tokens'] or 0 for r in embedding_rows),
        'known_provider_seconds': sum(r['provider_seconds'] or 0 for r in embedding_rows),
        'unknown_usage_calls': sum(r['input_tokens'] is None or r['provider_seconds'] is None for r in embedding_rows),
        'unknown_calls': sum(r['status'] == 'unknown' for r in embedding_rows),
        'invalid_calls': sum(r['status'] == 'invalid' for r in embedding_rows),
        'rows': embedding_rows, 'gpu_billed_seconds': None, 'money_cost': None}
    require(len(embedding_rows) <= plan['max_embedding_calls'], 'embedding admissions exceed cap')
    call_ids = [read_json(path)['call_id'] for path in (directory / 'effects').glob('*/submission.json')]
    require(len(call_ids) == len(set(call_ids)), 'saved provider call ID reused across effects')
    return {'version': VERSION, 'run_id': plan['run_id'], 'plan_sha256': fingerprint(plan),
            'status': 'CONTROLLER_COMPLETE_REVIEW_PENDING' if complete else 'CONTROLLER_TERMINAL_REVIEW_PENDING' if terminal else 'INCOMPLETE',
            'runtime_status': runtime_status,
            'runtime_inspections': int((runtime_folder / 'admission.json').exists()),
            'runtime_observation': runtime_observation,
            'runtime_inspection_collection_seconds': counter(runtime_receipt.get('elapsed_seconds')),
            'embedding_usage': embedding_usage,
            'rows': rows, 'controller_admissions': len(admitted),
            'known_input_tokens': sum(r['input_tokens'] or 0 for r in admitted),
            'known_output_tokens': sum(r['output_tokens'] or 0 for r in admitted),
            'known_provider_seconds': sum(r['provider_seconds'] or 0 for r in admitted),
            'unknown_usage_calls': sum(any(r[k] is None for k in ('input_tokens', 'output_tokens', 'provider_seconds')) for r in admitted),
            'gpu_billed_seconds': None, 'money_cost': None, 'semantic_quality': 'NOT_ASSESSED',
            'limitations': LIMITATIONS, 'reranker_calls': 0, 'resend_authorized': False}
