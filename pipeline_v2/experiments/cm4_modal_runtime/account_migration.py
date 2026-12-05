"""Account-bound continuation of sealed gen300; no model calls or source mutation."""
from copy import deepcopy
from collections import Counter
from hashlib import sha256
from math import isclose
from pathlib import Path
from types import SimpleNamespace
import json
from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import fingerprint, encode
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from .bundle import contained, digest, read_json, write_once
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.experiments.cm4_modal_runtime.compute.cache import HiddenCache
from pipeline_v2.experiments.cm4_modal_runtime.compute.integration import reconcile
from pipeline_v2.experiments.cm4_modal_runtime.compute.journal import RPCJournal
from pipeline_v2.experiments.context_manager_v2 import citation_contract, query_review, passage_review, evidence_packet, source_gate, survey_policy
from pipeline_v2.experiments.context_manager_v2.model_view import restore_action

VERSION = 'cm4-account-migration-v1'
CONTRACT_VERSION = 'cm4-account-migration-source-v1'
GEN_SHA = 'b7db2c39817b0a20aed6b31fe720ac5af50b445061e600a2957cd0901dd52014'
BUNDLE_SHA = '9f6f805280ee903bdb28f204d52eb6c7649049b83a99a827e7edc8dea553304b'
OLDWAVE_SHA = 'da6553107619334162a0581726832f0da63c2da24cd272ec004e70dd0e9f41bc'
TARGET_SHA = '6c76280c64772c284cf369c920f341b474db36b494019aa468b51a1be9b49ac5'
REQUEST = '3326113e3662912520e94e043ad5218c51a53a07da3b3ae2b100f8176cd3707e'
CALL = 'fc-01M8N7R9G7FZW1P9X4TP338STQ'


def require(condition, message):
    if not condition: raise ValueError('Account migration proof failed: '+message)


def classify_last_request(events, state, request_id=REQUEST):
    starts = [e for e in events if e['kind']=='action_started' and e['request_id']==request_id]
    outcomes = [e for e in events if e['kind']=='action_result' and e['action_id'] in {s['action_id'] for s in starts}]
    if outcomes:return 'action_result_recorded'
    if starts:return 'action_started_without_result_do_not_redo'
    if state.pending_action and state.pending_action['request_id']==request_id:return 'accepted_pending_local_action'
    return 'other'


class SourceValidator:

    def __init__(self, root, envelope):
        self.root = Path(root).resolve()
        self.envelope = Path(envelope).resolve()
        self.work = self.envelope/'restored/work'
        self.oldwave_manifest = self.envelope/'oldwave-manifest.json'

    def validate_generation(self):
        require(digest(self.envelope / 'generation.json') == (self.envelope / 'generation.sha256').read_text().strip() == GEN_SHA, 'Generation SHA/seal differs')
        meta = read_json(self.envelope / 'generation.json')
        require(meta['version'] == 'cm4-cloud-checkpoint-v1' and meta['ordinal'] == 300, 'Generation identity differs')
        require(meta['binding'] == {'bundle_sha256': BUNDLE_SHA, 'run_id': 'cpu-recovery-20261130-01'}, 'Source binding differs')
        require(len(meta['files']) == 2870, 'Inventory count differs')
        total = 0
        for name, info in meta['files'].items():
            path = contained(self.envelope / 'restored', name)
            require(path.is_file() and path.stat().st_size == info['bytes'] and (digest(path) == info['sha256']), 'Source file differs: ' + name)
            total += info['bytes']
        actual = {p.relative_to(self.envelope / 'restored').as_posix() for p in (self.envelope / 'restored').rglob('*') if p.is_file()}
        require(actual == set(meta['files']) and total == 533013483, 'Inventory size/extra differs')
        seals = 0
        for name in meta['files']:
            path = self.envelope / 'restored' / name
            if name.endswith('.sha256.json'):
                require(read_json(path) == {'sha256': digest(path.with_name(path.name[:-12]))}, 'Artifact seal differs: ' + name)
                seals += 1
            elif name.endswith('.sha256'):
                target = path.with_name('generation.json') if path.name == 'generation.sha256' else path.with_name(path.name[:-7])
                require(path.read_text().strip() == digest(target), 'Artifact seal differs: ' + name)
                seals += 1
        return (meta, {'generation': 300, 'sha256': GEN_SHA, 'files': 2870, 'bytes': total, 'conventional_seals_verified': seals, 'missing': [], 'mismatches': [], 'extra': []})

    def source_record(self, row):
        case = row['case_id']
        require(Path(case).name == case, 'Invalid source filename')
        raw = (self.root / 'data/task1_train_files_2026/cases' / case).read_bytes()
        left, right = row['span_bytes']
        piece = raw[left:right]
        require(sha256(raw).hexdigest() == row['source_hash'] and 0 <= left < right <= len(raw), 'Source hash/span differs')
        require(piece.decode('utf-8') == row['text'] and sha256(piece).hexdigest() == row['text_sha256'], 'Source text differs')
        return row

    def raw_reader(self, case):
        require(Path(case).name == case, 'Invalid source filename')
        return (self.root / 'data/task1_train_files_2026/cases' / case).read_bytes()

    def translated_search(self, action, admission, manifest, spec):
        """Reproduce the native bound-source search translation, without execution."""
        payload = json.loads(admission['payload'])
        payload.update(m6=manifest['dispatch_m6'], excerpts=admission['excerpts'], current_payload_source_refs=admission['current_payload_source_refs'])
        payload['query_source_hash'] = spec['expected_sources'][spec['query_id']]
        key = action['args']['source_need_ref']
        from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import CacheRegistry
        legacy_path = self.root / 'cache/gw3/plan.json'
        legacy = storage.read(legacy_path)
        registry = CacheRegistry(legacy['bindings'])
        registry.add(HiddenCache(legacy_path.parent, legacy))
        carried_manifest = read_json(self.oldwave_manifest)
        require(digest(self.oldwave_manifest) == 'da6553107619334162a0581726832f0da63c2da24cd272ec004e70dd0e9f41bc', 'Historical wave manifest changed')
        carried_cloud = {n: h for n, h in carried_manifest['code'].items() if n.startswith(('pipeline_v2/experiments/cm4_modal_runtime/', 'pipeline_v2/deployments/modal_cm4_runtime/')) or n == 'pipeline_v2/full_search/local_fast.py'}
        historical_binding = {**deepcopy(legacy['bindings']), 'cloud_runtime': carried_cloud}
        registry.accept(historical_binding)
        for path in sorted((self.work / 'waves').glob('*/plan.json')):
            registry.add(HiddenCache(path.parent, storage.read(path)))
        context = manifest['context']
        ready = registry.ready(context)
        gates = context['source_gate']
        view = {**context, 'source_gate': {**{k: v for k, v in gates.items() if k in ready}, **{k: v for k, v in gates.items() if k not in ready}}}
        permits = {k: v for k, v in source_gate.visible_permits(payload, view).items() if k in ready}
        permit = permits[key]
        decision = permit['decision']
        anchor = {**decision['proposition'], 'source_ref': decision['source_ref']}
        text = source_gate.query_text(decision)
        need = {'a_refs': [anchor['source_ref']], 'intent': text, 'route': 'issue', 'a_paragraph': {'handle': permit['paragraph_ref'], **deepcopy(decision['paragraph'])}, 'a_sources': [{'case_id': spec['query_id'], 'source_hash': decision['source_hash'], 'span_bytes': anchor['span_bytes']}], 'a_anchor': anchor, 'source_proposition': decision['proposition']['text'], 'source_bound': True, 'a_supports': deepcopy(decision.get('a_supports', [])), 'source_query_text': text, 'source_query_sha256': sha256(text.encode()).hexdigest()}
        if decision.get('group_members'):
            need.update(group_members=deepcopy(decision['group_members']), group_kind=decision['group_kind'])
        need['source_need_id'] = 'need-' + fingerprint([source_gate.BOUND_VERSION, decision['source_hash'], anchor['span_bytes'], [(r['role'], r['source_hash'], r['span_bytes']) for r in need['a_supports']]])[:24]
        need['source_gate_ref'] = key
        if survey_policy.enabled(manifest['context']):
            need['survey_closure_id'] = manifest['context']['survey']['completion']
        cfg = spec['settings']['adaptive_config']
        return {'action': 'search_corpus', 'args': {'text': text, 'channel': cfg['channel'], 'limit': cfg['search_limit'], '_m6_need': need}}

    def validate_controller_effects(self, events, state, spec):
        admissions = {e['request_id']: e for e in events if e['kind'] == 'request_admitted'}
        receipts = state.receipts
        raw_folders = {p.name: p for p in (self.work / 'native/raw_requests').iterdir() if p.is_dir()}
        folders = sorted((self.work / 'effects').iterdir())
        require(len(folders) == 98 and len(raw_folders) == 98, 'Expected exactly98 new effects/captures')
        seen = set()
        requests = set()
        rows = []
        counts = Counter()
        relations = Counter()
        for folder in folders:
            effect = {n: read_json(folder / (n + '.json')) for n in ('attempt', 'submission', 'raw', 'returned')}
            attempt, submission, raw, returned = [effect[n] for n in ('attempt', 'submission', 'raw', 'returned')]
            call = submission['call_id']
            require(call not in seen and attempt['component'] == 'controller' and (attempt['method'] == 'spawn'), 'Duplicate/foreign controller effect')
            seen.add(call)
            require(fingerprint(attempt['payload']) == attempt['payload_sha256'] and returned['raw_sha256'] == digest(folder / 'raw.json'), 'Effect payload/raw differs')
            matching = [e for e in receipts.values() if e.get('transport_metadata', {}).get('call_id') == call]
            require(len(matching) == 1, 'Effect has no unique effective receipt')
            receipt = matching[0]
            request = receipt['request_id']
            requests.add(request)
            admitted = admissions[request]
            captured = raw_folders[request]
            capture = {n: read_json(captured / (n + '.json')) for n in ('attempt', 'submission', 'provider_result', 'capture')}
            manifest_path = contained(self.work / 'native/session', admitted['cm_manifest_path'])
            manifest = read_json(manifest_path)
            require(fingerprint(manifest) == admitted['cm_manifest_sha256'], 'Frozen manifest fingerprint differs')
            require(manifest['payload_sha256'] == sha256(admitted['payload'].encode()).hexdigest() == capture['attempt']['payload_sha256'], 'Payload fingerprint differs')
            require(manifest['schema_sha256'] == fingerprint(manifest['schema']) == capture['attempt']['schema_sha256'], 'Schema fingerprint differs')
            require(manifest['excerpts'] == admitted['excerpts'] and manifest['excerpts_sha256'] == fingerprint(admitted['excerpts']), 'Canonical excerpts differ')
            require(manifest['cm_prompt_spec'] == admitted['cm_prompt_spec'], 'Frozen prompt packet differs')
            require(capture['submission']['request_id'] == capture['attempt']['request_id'] == request and capture['submission']['call_id'] == call, 'Raw request/call binding differs')
            require(capture['provider_result'] == raw and capture['capture']['provider_result_sha256'] == digest(captured / 'provider_result.json'), 'Captured raw differs')
            require(capture['capture']['text_sha256'] == digest(captured / 'text.txt') and capture['capture']['text_utf8_bytes'] == (captured / 'text.txt').stat().st_size, 'Captured text differs')
            require((captured / 'text.txt').read_text(encoding='utf-8') == raw['text'] == receipt['raw_model_reply'], 'Receipt/raw text differs')
            require(raw['structured_outputs_policy'] == spec['expected_structured_outputs_policy'] == capture['attempt']['expected_structured_outputs_policy'], 'Output policy differs')
            reply = ModalQwenTransport._model_reply(raw, admitted['admitted_input_tokens'], admitted['output_token_cap'], {})
            wire = json.loads(reply.action)
            Draft202012Validator(manifest['schema']).validate(wire)
            canonical = restore_action(wire, manifest['wire_aliases'])
            expected_internal = self.translated_search(canonical, admitted, manifest, spec) if canonical['action'] == 'search_cases_by_issue' else canonical
            require(expected_internal == receipt['action'] and receipt['status'] == 'success' and receipt['received_response'] and (receipt['schema_validation'] == 'passed'), 'Accepted action differs: ' + request)
            require(receipt['input_tokens'] == raw['input_tokens'] and receipt['output_tokens'] == raw['output_tokens'] and isclose(receipt['provider_latency_ms'], raw['latency_seconds'] * 1000, abs_tol=1e-06), 'Receipt usage differs')
            args = attempt['payload']['args']
            require(attempt['payload']['kwargs'] == {} and len(args) == 3 and (args[1] == manifest['schema']) and (args[2] == admitted['output_token_cap']), 'Submitted schema/cap differs')
            rendered_sha = sha256(args[0].encode()).hexdigest()
            require(rendered_sha == receipt['transport_metadata']['rendered_prompt_sha256'], 'Rendered prompt hash differs')
            metadata = receipt['transport_metadata']['raw_capture']
            require(metadata['directory'] == 'raw_requests/' + request and metadata['provider_result_sha256'] == digest(captured / 'provider_result.json') and (metadata['capture_sha256'] == digest(captured / 'capture.json')) and (metadata['text_sha256'] == digest(captured / 'text.txt')), 'Receipt capture provenance differs')
            counts[canonical['action']] += 1
            if canonical['action'] == 'conclude_candidate':
                relations[canonical['args']['citation_relation']] += 1
            rows.append({'request_id': request, 'call_id': call, 'effect': folder.name, 'receipt_seq': receipt['seq'], 'input_tokens': raw['input_tokens'], 'output_tokens': raw['output_tokens'], 'provider_latency_ms': raw['latency_seconds'] * 1000, 'manifest_sha256': digest(manifest_path), 'raw_sha256': digest(captured / 'provider_result.json'), 'rendered_prompt_sha256': rendered_sha, 'action': canonical['action']})
        require(requests == set(raw_folders), 'Additional or missing raw request folders')
        starts = [e for e in events if e['kind'] == 'action_started' and e['request_id'] in requests]
        outcomes = [e for e in events if e['kind'] == 'action_result' and e['action_id'] in {s['action_id'] for s in starts}]
        require(len(starts) == len(outcomes) == 97 and all((e['status'] == 'success' for e in outcomes)), 'Unexpected committed new action counts')
        totals = {'input_tokens': sum((r['input_tokens'] for r in rows)), 'output_tokens': sum((r['output_tokens'] for r in rows)), 'provider_latency_ms': sum((r['provider_latency_ms'] for r in rows))}
        require(totals['input_tokens'] == 424864 and totals['output_tokens'] == 8422, 'New controller token totals differ')
        return {'effects': 98, 'accepted_receipts': 98, 'committed_actions': 97, 'unknown_provider_effects': 0, 'totals': totals, 'action_counts': dict(counts), 'raw_conclusion_relations': dict(relations), 'requests': rows, 'schema_alias_policy_usage_all98_verified': True, 'tokenizer_recount_scope': 'lastrequest98 only'}

    def validate_last_action(self, events, state, spec):
        require(classify_last_request(events, state) == 'accepted_pending_local_action', 'Last request is not accepted pending local action')
        admission = state.requests[REQUEST]
        receipt = state.receipts[REQUEST]
        require(admission['seq'] == 1582 and receipt['seq'] == 1583 and (receipt['transport_metadata']['call_id'] == CALL), 'Last request sequence/call differs')
        manifest_path = contained(self.work / 'native/session', admission['cm_manifest_path'])
        manifest = read_json(manifest_path)
        transport = ModalQwenTransport(self.root / spec['settings']['tokenizer_dir'], instructions=admission['cm_prompt_spec']['instructions'], remote_factory=lambda: (_ for _ in ()).throw(AssertionError('No provider')), wait_seconds=None)
        rendered, tokens = transport.verify_frozen_request(admission['payload'].encode(), manifest['schema'], admission['cm_prompt_spec'])
        require(tokens == admission['admitted_input_tokens'] == 6959, 'Actual final tokenizer parity differs')
        require(sha256(rendered.encode()).hexdigest() == receipt['transport_metadata']['rendered_prompt_sha256'], 'Actual final rendered prompt differs')
        action = receipt['action']
        args = action['args']
        require(action['action'] == 'conclude_candidate' and args['citation_relation'] == 'cites_other', 'Actual last action differs')
        for key in ('a_refs', 'identity_refs', 'b_refs'):
            require(len(args[key]) == len(set(args[key])) and set(args[key]) <= set(admission['current_payload_source_refs']), 'Duplicate/foreign final refs')
        current = state.current_records
        verified = {ref: self.source_record(current[ref]) for ref in set(args['a_refs'] + args['identity_refs'] + args['b_refs'])}
        context = deepcopy(manifest['context'])
        durable = next((e['cm_context'] for e in reversed(events) if 'cm_context' in e))
        pair = fingerprint([context['need_id'], context['candidate_id']])
        default = {'active_roots': {}, 'completed_roots': [], 'next_offsets': {}, 'window_offsets': {}}
        normalized = deepcopy(context)
        require(pair not in durable['pair_progress'] and normalized['pair_progress'].pop(pair) == default, 'Unexpected prepare-only progress difference')
        require(normalized == durable, 'Other admitted/durable context differences')
        query = query_review.active(events, context)
        case = context['candidate_id']
        require(case == '043919.txt' and case in query['candidate_ids'] and (not passage_review.case_done(context, query, case)), 'Final candidate already done/foreign')
        require(context['passage_session'].get('identity_packet') is None, 'Final action is not direct conclusion')
        engine = SimpleNamespace(identity_check_enabled=True, decision_contract=citation_contract.VERSION, survey_first=True, harness=SimpleNamespace(identity=SimpleNamespace(query_id=spec['query_id'], query_source_hash=context['passage_session']['review_evidence']['binding']['query_source_hash'])), raw_reader=self.raw_reader, _events=lambda: events, store=SimpleNamespace(verify=self.source_record))
        value = evidence_packet.draft(engine, context['passage_session'], query, case)
        evidence_packet.refresh(value, lambda c, h: passage_review.delivered(engine, c, h))
        evidence_packet.require_ready(value, ready=args.get('ready', True), missing_reason=args.get('missing_reason', ''))
        permitted = passage_review._review_role_refs(current.values(), query, spec['query_id'], case, passage_review._self_identity_spans(self.raw_reader(case)), value, True)
        roles = {'a_refs': args['a_refs'], 'b_identity_refs': args['identity_refs'], 'b_rule_refs': args['b_refs']}
        require(all((set(refs) <= set(permitted[role]) for role, refs in roles.items())) and case in query['raw_exposed'], 'Final role/evidence exposure differs')
        packet = {'query_id': query['query_id'], 'case_id': case, 'contract_version': citation_contract.VERSION, 'binding': value['binding'], **roles, 'source_hypothesis': citation_contract.hypothesis(query, engine.harness.identity.query_source_hash, [current[r] for r in args['a_refs']], 'bound'), 'direct_received_evidence': True, 'missing_reason': value.get('model_readiness', {}).get('missing_reason', '')}
        packet['packet_id'] = fingerprint(packet)
        decision = citation_contract.validate(args, packet, query, case, current, state.delivered, spec['query_id'])
        return {'classification': 'accepted_pending_local_action', 'admission_seq': 1582, 'receipt_seq': 1583, 'request_id': REQUEST, 'call_id': CALL, 'request_already_received': True, 'action_already_started': False, 'event_reconciliation_required': False, 'next_step': 'import accepted pending action; execute normal local conclude exactlyonce before newmodel; do not resubmit/reconcile already successful receipt', 'canonical_action': action, 'host_validation_only_not_semantic_truth': decision, 'manifest_sha256': digest(manifest_path), 'manifest_context_sha256': fingerprint(context), 'durable_context_sha256': fingerprint(durable), 'allowed_prepare_projection_only': {'pair_progress_key': pair, 'default': default}, 'exact_tokenizer_input_tokens': tokens, 'refs': {ref: {k: row[k] for k in ('case_id', 'source_hash', 'span_bytes', 'text_sha256')} for ref, row in verified.items()}, 'dispatch_performed': False, 'received_exposure_already_counted': True}

    def helpers_and_cache(self, events, meta):
        original = read_json(self.work / 'recovery-evidence' / 'generation.json')
        names = [n for n in meta['files'] if n.startswith(('work/helper-rpc/', 'work/waves/')) or n.startswith('work/helper-allowance.json')]
        original_names = [n for n in original['files'] if n.startswith(('work/helper-rpc/', 'work/waves/')) or n.startswith('work/helper-allowance.json')]
        require(set(names) == set(original_names) and all((meta['files'][n] == original['files'][n] for n in names)), 'Carried helper/cache inventory changed')
        limits = storage.read(self.work / 'helper-allowance.json')
        journal = RPCJournal(self.work / 'helper-rpc', limits)
        usage = journal.usage()
        require(len(journal.admissions()) == 32 and usage['embedding']['physical_requests'] == usage['reranker']['physical_requests'] == 16, 'Helper request counts differ')
        require(all((x['unknown_calls'] == x['invalid_calls'] == 0 for x in usage.values())), 'Unknown/invalid helpers')
        records = []
        for path in [self.root / 'cache/gw3/plan.json', *sorted((self.work / 'waves').glob('*/plan.json'))]:
            plan = storage.read(path)
            cache = HiddenCache(path.parent, plan)
            for item in plan['items']:
                if not cache.path(item['item_id']).exists():
                    continue
                result = storage.read(cache.path(item['item_id']))
                require(result['plan_sha256'] == fingerprint(plan) and result['binding'] == item['binding'], 'Cache binding differs')
                for row in result['observation']['dual_retrieval']['scored_passages']:
                    raw = self.raw_reader(row['case_id'])
                    left, right = row['span_bytes']
                    require(sha256(raw).hexdigest() == row['source_hash'] and 0 <= left < right <= len(raw), 'Cache source differs')
            records.append({'kind': 'legacy_gw3' if path.parent == self.root / 'cache/gw3' else 'carried_wave', 'plan_sha256': fingerprint(plan), 'reconciliation': reconcile(cache, events)})
        return {'source377_byte_exact_descriptors': len(names), 'journal_records': 32, 'new_helper_requests': 0, 'components': usage, 'limits': limits, 'remaining': {'embedding_requests': limits['embedding']['max_requests'] - usage['embedding']['physical_requests'], 'reranker_requests': limits['reranker']['max_requests'] - usage['reranker']['physical_requests'], 'embedding_input_tokens': limits['embedding']['max_input_tokens'] - usage['embedding']['reserved_input_tokens'], 'reranker_reserved_tokens': limits['reranker']['max_reserved_tokens'] - usage['reranker']['reserved_pair_tokens']}, 'caches': records}



def source_contract(source_envelope):
    envelope = Path(source_envelope).resolve()
    paths = {'source_checkpoint_sha256':'generation.json', 'source_manifest_sha256':'source-manifest.json',
        'historical_wave_manifest_sha256':'oldwave-manifest.json', 'target_runtime_sha256':'target-runtime.json'}
    values = {key:digest(envelope/name) for key,name in paths.items()}
    require(values == {'source_checkpoint_sha256':GEN_SHA, 'source_manifest_sha256':BUNDLE_SHA,
        'historical_wave_manifest_sha256':OLDWAVE_SHA, 'target_runtime_sha256':TARGET_SHA}, 'source/target exact pins')
    return {'version':CONTRACT_VERSION, 'source_profile':'aitestvip1', 'source_workspace':'aitestvip1',
        'source_run_id':'cpu-recovery-20261130-01', 'source_generation':300, 'source_event_count':1583,
        'source_bundle_id':BUNDLE_SHA[:24], 'request_id':REQUEST, 'call_id':CALL,
        'source_cpu_call_id':'fc-01M8N28TZ6B67MDT50NG2YKYSP', **values}


def validate_target(root, target):
    require(target.get('version')=='cm4-account-execution-target-v1' and target.get('profile')=='vanmmm400'
        and target.get('workspace')=='vanmmm400' and target.get('environment')=='main', 'target account/environment')
    expected = {'controller':'fu-1QPlhn7RNgezFIPcsmp2Mh', 'embedding':'fu-5YJMAIEtHPiXsplVULkwWM',
        'reranker':'fu-BX3QmPnUofV0hu90kKKeNh', 'cpu':'fu-jFvyrwfnzo3v2gMypEmJzj'}
    require(target.get('function_ids')==expected and target.get('model_configuration_changed') is False,
            'four new target execution pins')
    # The CPU migration coordinator is intentionally updated by this feature.
    # Model deployments and embedding fingerprint config must remain unchanged.
    for name, expected_hash in target['deployment_source_hashes'].items():
        if name != 'pipeline_v2/deployments/modal_cm4_runtime/app.py':
            require(digest(contained(root,name))==expected_hash, 'unchanged target model/config source: '+name)
    return target


def inspect_source(root, source_envelope, contract):
    root, envelope = Path(root).resolve(), Path(source_envelope).resolve()
    require(contract==source_contract(envelope), 'exact source contract')
    validator=SourceValidator(root,envelope)
    meta,generation=validator.validate_generation()
    source_manifest=read_json(envelope/'source-manifest.json')
    spec=read_json(validator.work/'cloud-spec.json')
    require(spec['manifest_sha256']==BUNDLE_SHA and spec['code']==source_manifest['code'], 'source code lineage')
    target=validate_target(root,read_json(envelope/'target-runtime.json'))
    db=validator.work/'native/session/events.sqlite3'; before=digest(db)
    events=Ledger(db.parent).read(); state=RunState(events)
    require(len(events)==1583 and state.pending_action and not state.final and not state.in_flight and not state.active_action,
            'accepted pending source boundary')
    require(classify_last_request(events,state)=='accepted_pending_local_action', 'last request classification')
    require(events[1190]['kind']=='request_reconciled' and events[1190]['request_id']=='ca87bd951d5ca6d700ac778c0ce2d67f9a3f70085615f1890ff21fa475b3c4e1', 'old recovery lineage')
    controller=validator.validate_controller_effects(events,state,spec)
    last=validator.validate_last_action(events,state,spec)
    helpers=validator.helpers_and_cache(events,meta)
    baseline=state.usage();caps=spec['controller_budget']
    require(baseline['requests']==398 and baseline['actions']==392 and baseline['unknown_receipts']==0,
            'source cumulative controller usage')
    campaign=deepcopy(spec['campaign'])
    for field in ('input_tokens','output_tokens'):
        campaign['known_'+field]+=controller['totals'][field]
    campaign['charged_controller_slots']+=98
    campaign['inherited_prior_allowance']=deepcopy(campaign['remaining_child_allowance'])
    campaign['remaining_child_allowance']={'controller':caps['max_requests']-baseline['requests'],
        'embedding':helpers['remaining']['embedding_requests'], 'reranker':helpers['remaining']['reranker_requests']}
    require(campaign['known_input_tokens']==2726808 and campaign['known_output_tokens']==56375,
            'campaign floor without duplicate carried helper cost')
    require(campaign['remaining_child_allowance']=={'controller':931,'embedding':7,'reranker':8}, 'remaining allowance')
    require(digest(db)==before,'source DB remains immutable')
    return {'status':'PASS_ACCOUNT_MIGRATION_SOURCE_PENDING_NOT_DISPATCHED', 'generation':generation,
        'source_events_sha256':before, 'source_prefix_sha256':fingerprint(events),
        'controller_baseline':baseline, 'controller_budget':caps, 'remaining_controller':{
            'requests':caps['max_requests']-baseline['requests'], 'actions_before_pending_dispatch':caps['max_actions']-baseline['actions'],
            'input_tokens':caps['max_input_tokens']-baseline['charged_input_tokens'],
            'total_tokens':caps['max_total_tokens']-baseline['charged_input_tokens']-baseline['charged_output_tokens']},
        'controller_new':controller,'last_request':last,'helpers':helpers,'campaign':campaign,'execution_target':target,
        'provider_calls':0,'dispatch_performed':False,'semantic_quality_assessed':False}


def migrated_spec(root, manifest_path, workdir, source_envelope, contract, *, authorized=False):
    from .continuation import describe
    root,workdir,envelope=[Path(p).resolve() for p in (root,workdir,source_envelope)]
    manifest=read_json(manifest_path)
    proof=inspect_source(root,envelope,contract)
    old=read_json(envelope/'restored/work/cloud-spec.json')
    value=deepcopy(old)
    value.pop('recovery',None);value.pop('migration',None)
    value.update(version=VERSION,data_root=str(root),workdir=str(workdir),job_dir=str(workdir/'native'),
        manifest_sha256=digest(manifest_path),code=manifest['code'],
        account_migration={'contract':deepcopy(contract),'source_envelope':str(envelope)},
        execution_target=deepcopy(proof['execution_target']), campaign=deepcopy(proof['campaign']),
        allow_provider_execution=bool(authorized), continuation=describe(root,manifest))
    value['options']['controller_function_id']=proof['execution_target']['function_ids']['controller']
    value['options']['reranker_function_id']=proof['execution_target']['function_ids']['reranker']
    return value


def validate_migrated_spec(spec,manifest,root,workdir,*,allow_execution=False):
    from .continuation import describe
    require(spec.get('version')==VERSION and type(spec.get('allow_provider_execution')) is bool,
            'migration spec version/authorization')
    require(not allow_execution or spec['allow_provider_execution'],'provider execution authorization')
    migration=spec['account_migration'];envelope=Path(migration['source_envelope'])
    proof=inspect_source(root,envelope,migration['contract'])
    expected=deepcopy(read_json(envelope/'restored/work/cloud-spec.json'))
    expected.pop('recovery',None);expected.pop('migration',None)
    expected.update(version=VERSION,data_root=str(Path(root).resolve()),workdir=str(Path(workdir).resolve()),
        job_dir=str(Path(workdir).resolve()/'native'),manifest_sha256=spec['manifest_sha256'],code=manifest['code'],
        account_migration=deepcopy(migration),execution_target=deepcopy(proof['execution_target']),campaign=deepcopy(proof['campaign']),
        allow_provider_execution=spec['allow_provider_execution'],continuation=describe(root,manifest))
    expected['options']['controller_function_id']=proof['execution_target']['function_ids']['controller']
    expected['options']['reranker_function_id']=proof['execution_target']['function_ids']['reranker']
    require(spec==expected,'migration cannot change behavior/caps or historical model config')
    for name,value in manifest['code'].items():require(digest(contained(root,name))==value,'current code pin: '+name)
    return spec


def seed_engine(engine,root,manifest,contract,source_envelope):
    envelope=Path(source_envelope)
    proof=inspect_source(root,envelope,contract)
    source_work=envelope/'restored/work'
    source=Ledger(source_work/'native/session').read();ledger=engine.harness.ledger
    rows=ledger.read()
    require(rows and rows[0]['kind']=='run_created','fresh child constructor')
    binding={'version':VERSION,'source_contract_sha256':fingerprint(contract),
        'source_prefix_sha256':proof['source_prefix_sha256'],'new_run_created_sha256':fingerprint(rows[0])}
    marker=ledger.path/'account-migration-started.json'
    if marker.exists():require(read_json(marker)==binding,'child migration identity')
    else:
        require(len(rows)==1 and rows[0]['initial_result']==source[0]['initial_result'] and rows[0]['full_query']==source[0]['full_query'],
                'matching new child before import')
        write_once(marker,binding)
    # Frozen source manifests preserve old IDs and prompt/ref aliases byte-exact.
    for path in (source_work/'native/session/manifests').rglob('*'):
        if path.is_file():
            target=ledger.path/'manifests'/path.relative_to(source_work/'native/session/manifests')
            if target.exists():require(digest(target)==digest(path),'imported source manifest')
            else:
                target.parent.mkdir(parents=True,exist_ok=True)
                with target.open('xb') as stream:stream.write(path.read_bytes())
    if len(rows)==1:
        with ledger.writer() as db:
            with db:
                db.execute('BEGIN IMMEDIATE')
                db.executemany('INSERT INTO events(seq,record) VALUES (?,?)',[(i,encode({k:v for k,v in e.items() if k!='seq'}))for i,e in enumerate(source[1:],2)])
        engine._runtime.invalidate();rows=ledger.read()
    require(len(rows)>=1583 and rows[1:1583]==source[1:],'exact semantic prefix incl accepted receipt98')
    state=RunState(rows[:1583])
    require(state.usage()==proof['controller_baseline'] and state.pending_action and not state.final,'pending receipt usage/exposure untouched')
    require(state.pending_action['request_id']==REQUEST,'pending local action identity')
    result={**binding,'status':'SEEDED_ACCOUNT_MIGRATION_PENDING_LOCAL_ACTION','imported_event_count':1583,
        'controller_baseline':state.usage(),'provider_calls':0,'request_reconciliation_added':False,
        'pending_request_id':REQUEST,'execution_target_sha256':contract['target_runtime_sha256']}
    complete=ledger.path/'account-migration-complete.json'
    if complete.exists():require(read_json(complete)==result,'migration completion identity')
    else:write_once(complete,result)
    return result
