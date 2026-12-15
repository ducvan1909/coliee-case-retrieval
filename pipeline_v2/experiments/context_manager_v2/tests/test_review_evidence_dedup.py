"""Offline M2b.1 byte-preservation and final-fit tests."""
from copy import deepcopy
from hashlib import sha256
import json
import time
import unittest
from unittest.mock import patch
from .test_review_evidence_lifecycle import lifecycle_fixture
from ..model_view import deduplicate_candidate_text, expand_candidate_text
from ..action_contract import visible_refs


def fixture(spans=((0, 1600), (0, 1800), (1400, 2400)), text=None):
    raw = (text or ('The candidate case states a rule. ' * 200)).encode('utf-8')
    digest = sha256(raw).hexdigest()
    rows = [{'ref': 'excerpt-' + str(i), 'case_id': 'candidate.txt', 'source_hash': digest,
             'span_bytes': list(span), 'text': raw[span[0]:span[1]].decode('utf-8'),
             'provenance': {'source_label': 'quoted court', 'components': []}}
            for i, span in enumerate(spans)]
    wire = {'m6': {'cm_context': {'candidate_id': 'candidate.txt', 'mode': 'assessment'}},
            'excerpts': [{k: deepcopy(v) for k,v in row.items() if k != 'source_hash'} for row in rows]}
    return wire, rows


def overlap_compiler():
    from .test_review_evidence_lifecycle import complete_compiler
    from .. import passage_review
    original = complete_compiler()
    def compile_view(engine,state,context,query,byte_limit,**kwargs):
        payload,schema,handles,rows = original(engine,state,context,query,byte_limit,**kwargs)
        rows = list(rows)
        candidate = context['passage_session']['candidate_id']
        digest = next(hit['source_hash'] for hit in query['hits'] if hit['case_id']==candidate)
        for span in ((0,1600),(0,1800),(1400,2400)):
            row = passage_review._record(engine,candidate,digest,span,'Offline candidate case overlap fixture')
            if row['ref'] not in {r['ref'] for r in rows}: rows.append(row)
        payload['excerpts'] = deepcopy(rows)
        return payload,schema,handles,rows
    return compile_view


class DedupTests(unittest.TestCase):
    def test_roundtrip_overlap_containment_identical_disjoint(self):
        for spans in (((0,1600),(0,1800),(1400,2400)), ((0,1800),(0,1800)), ((0,100),(200,300))):
            wire, rows = fixture(spans)
            packed = deduplicate_candidate_text(wire, rows, {})
            self.assertEqual(expand_candidate_text(packed, rows, {}), wire)
            self.assertEqual(visible_refs(packed, rows, {}), [r['ref'] for r in rows])
            self.assertEqual(rows[0]['span_bytes'], list(spans[0]))

    def test_utf8_and_roles_remain_separate(self):
        wire, rows = fixture(((0,1800),(600,2400)), '\u00e1\u6587' * 1000)
        wire['excerpts'][0]['role'] = 'identity'
        wire['excerpts'][1]['role'] = 'rule'
        packed = deduplicate_candidate_text(wire, rows, {})
        self.assertIn('candidate_text_blocks', packed)
        self.assertEqual(expand_candidate_text(packed, rows, {}), wire)

    def test_query_case_other_hash_version_and_conflicting_overlap_fallback(self):
        for mode in ('query','hash','version','text'):
            wire, rows = fixture(((0,1800),(0,1800)))
            if mode == 'query':
                for row in rows: row['case_id'] = 'query.txt'
                for row in wire['excerpts']: row['case_id'] = 'query.txt'
            if mode == 'hash': rows[1]['source_hash'] = 'other'
            if mode == 'version': rows[1]['source_version'] = 'other'
            if mode == 'text':
                rows[1]['text'] = 'x' * 1800
                wire['excerpts'][1]['text'] = rows[1]['text']
            self.assertEqual(deduplicate_candidate_text(wire, rows, {}), wire)

    def test_tamper_fails_closed(self):
        wire, rows = fixture()
        packed = deduplicate_candidate_text(wire, rows, {})
        for mode in ('text','span','hash','case','missing','bad_key','version','fake_ref'):
            value = deepcopy(packed)
            block = next(iter(value['candidate_text_blocks'].values()))
            if mode == 'text': block['text'] = 'x' + block['text'][1:]
            if mode == 'span': value['excerpts'][0]['span_bytes'] = [-1,1600]
            if mode == 'hash': block['source_hash'] = 'other'
            if mode == 'case': block['case_id'] = 'other'
            if mode == 'missing': value['candidate_text_blocks'] = {}
            if mode == 'bad_key': value['excerpts'][0]['text_block'] = []
            if mode == 'version': block['source_version'] = 'other'
            if mode == 'fake_ref': value['excerpts'][0]['ref'] = 'fake'
            self.assertEqual(visible_refs(value, rows, {}), [], mode)

    def test_actual_prepare_receipt_commit_resume_normal_and_frozen(self):
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from .test_review_evidence_lifecycle import opened_pending, complete_compiler, packet_fixtures, review_fixtures
        from .. import passage_review
        from ..cli import choose
        from ..prompt_profiles import PromptBudgetExceeded
        for frozen in (False,True):
            with self.subTest(frozen=frozen), TemporaryDirectory() as directory:
                if frozen:
                    _,engine,tools,opened = packet_fixtures.PacketEngineTests().opened(directory)
                    engine.action_contract_enabled = True
                    engine.step({'action':'request_identity_check','args':packet_fixtures.PacketEngineTests().roles(opened)})
                else:
                    _,engine,tools = opened_pending(directory)
                compile_view = overlap_compiler()
                def prepare(wire,schema,max_payload_tokens):
                    if frozen and wire['m6']['cm_context']['mode']=='identity_check':
                        raise PromptBudgetExceeded('Offline forced frozen fallback')
                    return deepcopy(wire),100 if 'candidate_text_blocks' in wire else 200,{}
                engine.input_policy = SimpleNamespace(prepare=prepare,fingerprint='offline-selected',transport=None,
                    catalog_profile=None,instruction_profile=None,_registry_bytes=b'')
                with patch.object(passage_review,'compile_view',side_effect=compile_view):
                    prepared = engine.prepare(admit=False)
                    self.assertIn('candidate_text_blocks',prepared['payload'])
                    admitted = engine.prepare()
                self.assertEqual(prepared['payload'],admitted['payload'])
                engine.reply(admitted['request_id'],choose(admitted,'return_to_candidates',reason='Keep candidate case pending after reading.'))
                resumed,_ = review_fixtures.PassageReviewTests().make_engine(directory,tools=tools)
                resumed.action_contract_enabled = resumed.identity_check_enabled = True
                resumed.execute_pending()
                reopened,_ = review_fixtures.PassageReviewTests().make_engine(directory,tools=tools)
                self.assertEqual(reopened.context(),resumed.context())
                self.assertEqual(reopened.state().usage(),resumed.state().usage())

    def test_baseline_and_selected_same_action_state(self):
        from tempfile import TemporaryDirectory
        from types import SimpleNamespace
        from .test_review_evidence_lifecycle import opened_pending, review_fixtures
        from .. import passage_review, model_view
        from ..cli import choose
        outcomes = []
        for dedup in (False,True):
            with TemporaryDirectory() as directory:
                _,engine,tools = opened_pending(directory)
                engine.input_policy = SimpleNamespace(
                    prepare=lambda w,s,max_payload_tokens: (deepcopy(w),100 if 'candidate_text_blocks' in w else 200,{}),
                    fingerprint='offline-selected',transport=None,catalog_profile=None,instruction_profile=None,_registry_bytes=b'')
                actual = model_view.deduplicate_candidate_text
                with patch.object(passage_review,'compile_view',side_effect=overlap_compiler()), patch.object(
                    model_view,'deduplicate_candidate_text',side_effect=actual if dedup else lambda w,r,a:w):
                    admitted = engine.prepare()
                pre_receipt,_ = review_fixtures.PassageReviewTests().make_engine(directory,tools=tools)
                self.assertTrue(pre_receipt.state().in_flight)
                self.assertEqual(pre_receipt.state().delivered,engine.state().delivered)
                wire = expand_candidate_text(admitted['payload'],admitted['manifest']['excerpts'],admitted['manifest']['wire_aliases'])
                engine.reply(admitted['request_id'],choose(admitted,'return_to_candidates',reason='Keep candidate case pending after reading.'))
                engine.execute_pending()
                outcomes.append((wire,admitted['manifest']['schema'],engine.context(),
                    {k:v for k,v in engine.state().usage().items() if k in ('requests','actions','retries')}))
        self.assertEqual(outcomes[0],outcomes[1])

    def test_selected_mapping_receipt_commit_rechecks_after_rebinding_hash(self):
        from .test_review_evidence_lifecycle import bound_fixture
        from .. import action_contract
        from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
        setup = lifecycle_fixture(((0,1600),(0,1800),(1400,2400)), requested=(0,2400))
        engine, context, query, compiled, calls = setup
        payload,schema,handles,rows = compiled
        for row in rows:
            row['case_id'] = 'candidate.txt'
        payload['excerpts'] = deepcopy(rows)
        payload['m6']['cm_context'] = {'candidate_id':'candidate.txt','mode':'assessment'}
        request = context['passage_session']['review_evidence']['read_requests'][0]
        request['case_id'] = 'candidate.txt'
        request['role'] = 'b_rule_refs'
        def prepare(p,s,max_payload_tokens):
            return deepcopy(p),len(json.dumps(p)),{'input_tokens':len(json.dumps(p))}
        engine.input_policy.prepare = prepare
        engine,state,context,query,manifest = bound_fixture(setup)
        request_id = manifest['request_id']
        wire = json.loads(state.requests[request_id]['payload'])
        self.assertIn('candidate_text_blocks',wire)
        valid_receipt = deepcopy(state.pending_action)
        for field,value in (('status','error'),('status','unknown'),('received_response',False),
                            ('schema_validation','failed'),('request_id','stale-request')):
            with self.subTest(field=field,value=value):
                state.pending_action[field] = value
                with self.assertRaises(HarnessError):
                    action_contract.validate_visibility(engine,state,context,query,manifest)
                state.pending_action.clear()
                state.pending_action.update(deepcopy(valid_receipt))
        context['revision'] += 1
        with self.assertRaises(HarnessError):
            action_contract.validate_visibility(engine,state,context,query,manifest)
        context['revision'] -= 1
        action_contract.validate_visibility(engine,state,context,query,manifest)
        # A separately bound retry preserves the original failed receipt.
        failed = {**deepcopy(valid_receipt),'status':'error'}
        state.receipts[request_id] = failed
        retry = deepcopy(manifest)
        retry['request_id'] = 'offline-selected-retry'
        retry['review_evidence_visibility']['request_id'] = retry['request_id']
        admission = deepcopy(state.requests[request_id])
        admission['request_id'] = retry['request_id']
        admission['cm_manifest_sha256'] = fingerprint(retry)
        state.requests[retry['request_id']] = admission
        state.pending_action = {**deepcopy(valid_receipt),'request_id':retry['request_id']}
        state.receipts[retry['request_id']] = state.pending_action
        action_contract.validate_visibility(engine,state,context,query,retry)
        with self.assertRaises(HarnessError):
            action_contract.validate_visibility(engine,state,context,query,manifest)
        self.assertEqual(state.receipts[request_id],failed)
        self.assertEqual(len(state.requests),2)
        # Restore the first request for the independent tampered-block check.
        state.pending_action = deepcopy(valid_receipt)
        state.receipts[request_id] = state.pending_action
        block = next(iter(wire['candidate_text_blocks'].values()))
        block['text'] = 'x' + block['text'][1:]
        body = json.dumps(wire)
        state.requests[request_id]['payload'] = body
        manifest['payload_sha256'] = sha256(body.encode()).hexdigest()
        manifest['review_evidence_visibility']['payload_sha256'] = manifest['payload_sha256']
        state.requests[request_id]['cm_manifest_sha256'] = fingerprint(manifest)
        with self.assertRaises(HarnessError):
            action_contract.validate_visibility(engine,state,context,query,manifest)

    def test_missing_hash_duplicate_ref_collision_truncation_and_gap(self):
        for mode in ('hash','duplicate','collision','wrong_hash'):
            wire, rows = fixture(((0,1800),(0,1800)))
            if mode == 'hash': rows[0].pop('source_hash')
            if mode == 'duplicate':
                rows[1]['ref'] = rows[0]['ref']
                wire['excerpts'][1]['ref'] = rows[0]['ref']
            if mode == 'collision': wire['reserved'] = 'candidate_text_1'
            if mode == 'wrong_hash': wire['excerpts'][0]['source_hash'] = 'other'
            self.assertEqual(deduplicate_candidate_text(wire,rows,{}),wire)
        wire,rows = fixture()
        packed = deduplicate_candidate_text(wire,rows,{})
        for mode in ('truncated','gap'):
            value = deepcopy(packed)
            block = next(iter(value['candidate_text_blocks'].values()))
            if mode == 'truncated': block['text'] = block['text'][:-1]
            else:
                block['span_bytes'][1] += 1
                block['text'] += 'x'
            self.assertIsNone(expand_candidate_text(value,rows,{}))

    def test_final_fit_token_gate_and_renderer_fallback(self):
        wire, rows = fixture()
        engine, _, _, _, _ = lifecycle_fixture()
        engine._project_model_view = lambda p,s: (deepcopy(wire),deepcopy(s),{})
        payload = {**wire, 'excerpts': rows}
        def prepare(p,s,max_payload_tokens):
            return deepcopy(p), len(json.dumps(p)), {'input_tokens':len(json.dumps(p))}
        engine.input_policy.prepare = prepare
        packed = engine._fit_review_payload(payload, {})
        self.assertIn('candidate_text_blocks', packed[0])
        self.assertEqual(expand_candidate_text(packed[0],rows,{}),wire)
        def unsupported(p,s,max_payload_tokens):
            if 'candidate_text_blocks' in p: raise KeyError('text')
            return prepare(p,s,max_payload_tokens)
        engine.input_policy.prepare = unsupported
        self.assertEqual(engine._fit_review_payload(payload,{})[0],wire)
        engine.input_policy.prepare = lambda p,s,max_payload_tokens: (deepcopy(p),10,{})
        self.assertEqual(engine._fit_review_payload(payload,{})[0],wire)


def offline_dedup_benchmark():
    wire, rows = fixture()
    from tokenizers import Tokenizer
    tokenizer = Tokenizer.from_file('E:/Git/coliee-case-retrieval/cache/tokenizers/qwen38_27b_fp8/tokenizer.json')
    def count(value): return len(tokenizer.encode(json.dumps(value,ensure_ascii=False,sort_keys=True),add_special_tokens=False).ids)
    before = count(wire)
    started = time.process_time()
    packed = deduplicate_candidate_text(wire,rows,{})
    elapsed = (time.process_time()-started)*1000
    return {'baseline_sha256':sha256(json.dumps(wire,sort_keys=True).encode()).hexdigest(),
            'tokens_before':before,'tokens_after':count(packed),'roundtrip':expand_candidate_text(packed,rows,{})==wire,
            'cpu_ms':elapsed,'refs':len(rows),'provider_requests':0}
