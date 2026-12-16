"""Lossless review descriptors and unchanged external schema contracts."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import encode
from pipeline_v2.experiments.context_manager_v2 import review_schema as notation
from pipeline_v2.experiments.context_manager_v2 import prompt_profiles as prompts
from pipeline_v2.experiments.context_manager_v2.input_compaction import expand_tool_descriptors
from pipeline_v2.experiments.context_manager_v2.tests.test_review_instructions import review_payload
from pipeline_v2.experiments.context_manager_v2.tests.test_prompt_profiles import transport_fixtures


def large_payload(mode='assessment'):
    value = review_payload(mode)
    if mode=='results': value['available_tools'][0]['name']='conclude_search_query'
    properties = {}
    for index in range(32):
        name = 'evidence_'+str(index)
        properties[name] = {'type':'object','properties':{
            name:{'type':'string','enum':['ref-'+str(index)],'minLength':1,'maxLength':80}},
            'required':[name],'additionalProperties':False,'description':'Preserve role '+str(index)}
    value['available_tools'][0]['parameters'] = {'type':'object','properties':properties,
        'required':list(properties),'additionalProperties':False}
    return value


class ReviewSchemaTests(TestCase):
    def test_roundtrip_complete_constraints_and_literal_objects(self):
        payload = large_payload()
        schema = payload['available_tools'][0]['parameters']
        schema.update(anyOf=[{'type':'object','properties':{},'required':[],'additionalProperties':False},
            {'not':{'type':'string'}}],allOf=[{'minProperties':1}],oneOf=[{'maxProperties':40}],
            if_unsupported_literal='keep')
        self.assertIs(notation.propose(payload),payload)
        schema.pop('if_unsupported_literal')
        schema['properties']['type'] = {'type':'array','items':{'type':'integer','minimum':0,'maximum':10,
            'exclusiveMinimum':-1,'multipleOf':1},'minItems':0,'maxItems':4,'uniqueItems':True}
        schema['properties']['enum'] = {'type':'string','enum':[{'type':'object','spec_ref':['literal']}],
            'const':{'properties':['literal']},'default':{'items':['literal']},'examples':[['object',{},[],False]],
            'pattern':'x+','format':'custom'}
        schema['additionalProperties'] = {'type':'string','minLength':1}
        packed = notation.propose(payload)
        self.assertIsNot(packed,payload)
        self.assertEqual(notation.expand(packed),payload)
        self.assertEqual(notation.propose(packed),packed)
        self.assertEqual(notation.expand(notation.expand(packed)),payload)

    def test_absent_empty_false_schema_and_optional_constraints_roundtrip(self):
        for schema in (
                {'type':'object','properties':{},'required':[],'additionalProperties':False},
                {'type':'object','properties':{},'required':[],'additionalProperties':True},
                {'type':'object','properties':{}},
                {'type':'object','properties':{},'required':[],'additionalProperties':{'type':'string'}},
                {'type':'array','items':{'type':'string'}},
                {'type':'array','items':{'type':'string'},'minItems':0,'maxItems':2,'uniqueItems':True}):
            payload=review_payload()
            payload['available_tools'][0]['parameters']=schema
            before=deepcopy(payload)
            proposal=notation.propose(payload)
            self.assertEqual(notation.expand(proposal),before)
            self.assertEqual(payload,before)
        payload=review_payload()
        payload['available_tools'][0]['parameters']={'type':'array','items':[{'type':'string'}]}
        self.assertIs(notation.propose(payload),payload)

    def test_old_shared_refs_preserved_and_unknown_keyword_fallback(self):
        payload = large_payload()
        payload['m6'].update(tool_descriptor_compaction='cm4-shared-tool-descriptors-v1',
            tool_field_specs={'s1':payload['available_tools'][0]['parameters']},tool_field_spec_guidance='original guide')
        payload['available_tools'][0]['parameters'] = {'spec_ref':'s1'}
        packed = notation.propose(payload)
        self.assertEqual(packed['available_tools'][0]['parameters'],{'spec_ref':'s1'})
        self.assertEqual(notation.expand(packed),payload)
        self.assertEqual(expand_tool_descriptors(notation.expand(packed)),expand_tool_descriptors(payload))
        for keyword in ('$ref','$defs','unevaluatedProperties','futureConstraint'):
            value = large_payload()
            value['available_tools'][0]['parameters'][keyword] = 'unknown'
            self.assertIs(notation.propose(value),value)

    def test_malformed_marker_tuple_and_constraint_collision_reject(self):
        packed = notation.propose(large_payload())
        for mutation in ('version','guide','tuple','collision','required','properties','additional'):
            value = deepcopy(packed)
            if mutation=='version': value['m6'][notation.MARKER]['version']='future'
            if mutation=='guide': value['m6'][notation.MARKER]['guidance']='changed'
            if mutation=='tuple': value['available_tools'][0]['parameters']=['object',{}]
            if mutation=='collision': value['available_tools'][0]['parameters'].append({'required':[]})
            if mutation=='required': value['available_tools'][0]['parameters'][2]=42
            if mutation=='properties': value['available_tools'][0]['parameters'][1]=[]
            if mutation=='additional': value['available_tools'][0]['parameters'][3]=42
            with self.assertRaises(ValueError): notation.expand(value)

    def test_real_frozen_gate_profile_matrix_idempotence_and_external_schema(self):
        from pipeline_v2.agent_harness.openrouter_qwen import OpenRouterQwenTransport
        with TemporaryDirectory() as directory:
            transport = transport_fixtures.ModalQwenTransportTests().build_transport(Path(directory),lambda:self.fail('No provider'))
            provider = OpenRouterQwenTransport.__new__(OpenRouterQwenTransport)
            provider.allow_unlimited = False
            provider.api = {'max_cost_usd':1,'model':'fixture','provider':'fixture','prompt_price_usd_per_million':1,
                'completion_price_usd_per_million':1}
            for catalog in ('full','compact_catalog_v1','compact_catalog_v2'):
                for instruction in ('full','phase_instructions_v1'):
                    for mode in ('assessment','identity_check','results'):
                        payload = large_payload(mode)
                        payload['last_action_feedback'].update(tool_repair={'reason':'fix'},progress_warning={'reason':'repeat'})
                        schema = deepcopy(payload['available_tools'][0]['parameters'])
                        original = deepcopy(payload),deepcopy(schema)
                        policy = prompts.InputPolicy(transport,catalog_profile=catalog,instruction_profile=instruction,
                            review_schema_compaction=catalog=='compact_catalog_v2',
                            evidence_continuity_policy='paragraph_context_v1')
                        final,tokens,spec = policy.prepare(payload,schema,max_payload_tokens=100000)
                        self.assertEqual((payload,schema),original)
                        self.assertEqual(tokens,transport.verify_frozen_request(encode(final),schema,spec)[1])
                        self.assertEqual((final,tokens,spec),policy.prepare(final,schema,max_payload_tokens=100000))
                        eligible = catalog=='compact_catalog_v2' and instruction!='full'
                        self.assertEqual(notation.MARKER in final['m6'],eligible)
                        restored = notation.expand(final)
                        self.assertEqual(expand_tool_descriptors(restored)['available_tools'],payload['available_tools'])
                        body = provider._request_body('frozen model prompt',schema,64)
                        self.assertEqual(body['response_format']['json_schema']['schema'],schema)
                        with self.assertRaises(prompts.PromptBudgetExceeded):
                            policy.prepare(payload,schema,max_payload_tokens=tokens-1)

    def test_nonpositive_tokens_and_unsupported_consumer_fallback(self):
        payload = large_payload()
        def freeze(body,schema,**kw):
            return {'input_tokens':100,'instructions':kw['instructions']}
        transport = SimpleNamespace(_instructions='Rules',tokenizer_fingerprint='fixture',
            prompt_fingerprint='fixture',freeze_request=freeze)
        policy = prompts.InputPolicy(transport,catalog_profile='compact_catalog_v2',instruction_profile='phase_instructions_v1',review_schema_compaction=True)
        final,_,_ = policy.prepare(payload,{'type':'object'})
        self.assertNotIn(notation.MARKER,final['m6'])
        def unsupported(body,schema,**kw):
            if notation.MARKER.encode() in body: raise ValueError('Consumer needs dictionary schemas')
            return freeze(body,schema,**kw)
        transport.freeze_request=unsupported
        self.assertEqual(policy.prepare(payload,{'type':'object'})[0],final)


    def test_selected_actual_normal_frozen_fallback_commit_matches_baseline(self):
        from pipeline_v2.experiments.context_manager_v2.tests import test_review_evidence_lifecycle as lifecycle
        from pipeline_v2.experiments.context_manager_v2 import passage_review
        from pipeline_v2.experiments.context_manager_v2.cli import choose
        for frozen in (False,True):
            outcomes=[]
            for selected in (False,True):
                with self.subTest(frozen=frozen,selected=selected),TemporaryDirectory() as directory:
                    if frozen:
                        _,engine,tools,opened=lifecycle.packet_fixtures.PacketEngineTests().opened(directory)
                        engine.action_contract_enabled=True
                        engine.step({'action':'request_identity_check','args':lifecycle.packet_fixtures.PacketEngineTests().roles(opened)})
                    else:
                        _,engine,tools=lifecycle.opened_pending(directory)
                    def freeze(body,schema,**kw):
                        if frozen and kw['profile_id']=='identity_only':
                            raise prompts.PromptBudgetExceeded('Offline frozen fallback')
                        return {'input_tokens':100 if notation.MARKER.encode() in body else 200,'instructions':kw['instructions']}
                    transport=SimpleNamespace(_instructions='Fixture rules',tokenizer_fingerprint='fixture',
                        prompt_fingerprint='fixture',freeze_request=freeze)
                    engine.input_policy=prompts.InputPolicy(transport,catalog_profile='compact_catalog_v2',
                        instruction_profile='phase_instructions_v1',review_schema_compaction=True)
                    actual=notation.propose
                    with patch.object(notation,'propose',side_effect=actual if selected else lambda p:p),patch.object(
                            passage_review,'compile_view',side_effect=lifecycle.complete_compiler()):
                        preview=engine.prepare(admit=False)
                        admitted=engine.prepare()
                    self.assertEqual(notation.MARKER in admitted['payload']['m6'],selected)
                    self.assertEqual(preview['payload'],admitted['payload'])
                    reopened,_=lifecycle.review_fixtures.PassageReviewTests().make_engine(directory,tools=tools)
                    self.assertTrue(reopened.state().in_flight)
                    engine.reply(admitted['request_id'],choose(admitted,'return_to_candidates',reason='Keep candidate case pending after reading.'))
                    resumed,_=lifecycle.review_fixtures.PassageReviewTests().make_engine(directory,tools=tools)
                    resumed.action_contract_enabled=resumed.identity_check_enabled=True
                    resumed.execute_pending()
                    outcomes.append((notation.expand(admitted['payload']),admitted['manifest']['schema'],
                        admitted['manifest']['excerpts'],admitted['manifest']['review_evidence_visibility']['covered_keys'],
                        resumed.context(),{k:v for k,v in resumed.state().usage().items() if k in ('requests','actions','retries')}))
            self.assertEqual(outcomes[0],outcomes[1])


    def test_argument_validation_parity_for_valid_and_invalid_choices(self):
        from jsonschema import Draft202012Validator
        schema={'type':'object','properties':{
            'relation':{'type':'string','enum':['select','unresolved']},
            'refs':{'type':'array','items':{'type':'string','enum':['ref-1','ref-2']},
                'minItems':1,'maxItems':2,'uniqueItems':True},
            'reason':{'type':'string','minLength':4,'maxLength':20},
            'optional_note':{'type':'string'}},'required':['relation','refs','reason'],'additionalProperties':False,
            'allOf':[{'anyOf':[{'properties':{'relation':{'const':'unresolved'}}},
                               {'properties':{'refs':{'minItems':2}}}]}],
            'oneOf':[{'properties':{'relation':{'const':'select'}}},
                     {'properties':{'relation':{'const':'unresolved'}}}]}
        payload=large_payload()
        payload['available_tools'][0]['parameters']=schema
        restored=notation.expand(notation.propose(payload))['available_tools'][0]['parameters']
        Draft202012Validator.check_schema(schema)
        Draft202012Validator.check_schema(restored)
        original_validator=Draft202012Validator(schema)
        restored_validator=Draft202012Validator(restored)
        valid={'relation':'select','refs':['ref-1','ref-2'],'reason':'Valid reason'}
        examples=[(valid,True),({**valid,'optional_note':'kept'},True),
            ({**valid,'relation':'unresolved','refs':['ref-1']},True),
            ({**valid,'refs':['unknown']},False),({**valid,'refs':['ref-1','ref-1']},False),
            ({k:v for k,v in valid.items() if k!='reason'},False),({**valid,'extra':True},False),
            ({**valid,'reason':'x'},False),({**valid,'reason':'x'*21},False),({**valid,'reason':7},False),
            ({**valid,'refs':['ref-1']},False),({**valid,'relation':'wrong'},False)]
        for args,expected in examples:
            self.assertEqual(original_validator.is_valid(args),expected)
            self.assertEqual(restored_validator.is_valid(args),expected)

    def test_mocked_modal_selected_send_keeps_original_external_schema(self):
        from unittest.mock import Mock
        from pipeline_v2.agent_harness.contracts import TransportError
        with TemporaryDirectory() as directory:
            call=transport_fixtures.FakeModalCall()
            spawn=Mock(return_value=call)
            helper=transport_fixtures.ModalQwenTransportTests()
            transport=helper.build_transport(Path(directory),lambda:SimpleNamespace(generate=SimpleNamespace(spawn=spawn)))
            policy=prompts.InputPolicy(transport,catalog_profile='compact_catalog_v2',instruction_profile='phase_instructions_v1',review_schema_compaction=True)
            payload=large_payload()
            schema=deepcopy(payload['available_tools'][0]['parameters'])
            rendered,tokens,spec=policy.prepare(payload,schema,max_payload_tokens=100000)
            self.assertIn(notation.MARKER,rendered['m6'])
            body=encode(rendered)
            call.result={**helper.result(transport,body),'input_tokens':tokens}
            transport.send_frozen(body,'selected-schema-request',schema,spec)
            self.assertEqual(spawn.call_args.args[1],schema)
            self.assertEqual(spawn.call_args.args[2],64)
            tampered=deepcopy(spec)
            tampered['instructions']='Changed after admission'
            with self.assertRaises(TransportError):
                transport.send_frozen(body,'tampered-schema-request',schema,tampered)
            self.assertEqual(spawn.call_count,1)

    def test_selected_positive_frozen_conclusion_preserves_original_host_checks(self):
        from pipeline_v2.experiments.context_manager_v2.tests import test_review_evidence_lifecycle as lifecycle
        from pipeline_v2.experiments.context_manager_v2 import query_review
        from pipeline_v2.experiments.context_manager_v2.cli import choose
        outcomes=[]
        for selected in (False,True):
            with TemporaryDirectory() as directory:
                _,engine,tools,opened=lifecycle.packet_fixtures.PacketEngineTests().opened(directory)
                engine.action_contract_enabled=True
                engine.step({'action':'request_identity_check','args':lifecycle.packet_fixtures.PacketEngineTests().roles(opened)})
                transport=SimpleNamespace(_instructions='Fixture rules',tokenizer_fingerprint='fixture',prompt_fingerprint='fixture',
                    freeze_request=lambda body,schema,**kw:{'input_tokens':100 if notation.MARKER.encode() in body else 200,'instructions':kw['instructions']})
                engine.input_policy=prompts.InputPolicy(transport,catalog_profile='compact_catalog_v2',instruction_profile='phase_instructions_v1',review_schema_compaction=True)
                actual=notation.propose
                with patch.object(notation,'propose',side_effect=actual if selected else lambda p:p):
                    admitted=engine.prepare()
                self.assertEqual(notation.MARKER in admitted['payload']['m6'],selected)
                roles=admitted['payload']['m6']['identity_check']['roles']
                action=choose(admitted,'conclude_candidate',decision='select',disposition='confirmed_identity',
                    reason='Offline fixture retains original identity checks.',bridge='Fixture identity comparison.',
                    a_refs=roles['a_refs'],b_refs=roles['b_rule_refs'],identity_refs=roles['b_identity_refs'])
                engine.reply(admitted['request_id'],action)
                resumed,_=lifecycle.review_fixtures.PassageReviewTests().make_engine(directory,tools=tools)
                resumed.action_contract_enabled=resumed.identity_check_enabled=True
                resumed.execute_pending()
                query=query_review.active(resumed._events(),admitted['manifest']['context'])
                final=resumed.context()['candidate_conclusions'][query['query_id']]['B_A']
                self.assertEqual(final['decision'],'select')
                outcomes.append((final,resumed.context(),admitted['manifest']['schema']))
        self.assertEqual(outcomes[0],outcomes[1])


    def test_standalone_code_binding_covers_review_schema_helper(self):
        from pipeline_v2.experiments.context_manager_v2.engine import code_binding
        from hashlib import sha256
        helper=Path(notation.__file__).resolve()
        original_read=Path.read_bytes
        original=code_binding()
        helper_key='pipeline_v2/experiments/context_manager_v2/review_schema.py'
        self.assertEqual(original[helper_key],sha256(original_read(helper)).hexdigest())
        def changed(path):
            raw=original_read(path)
            return raw+b'\n# isolated mock binding mutation\n' if path.resolve()==helper else raw
        with patch.object(Path,'read_bytes',changed):
            mutated=code_binding()
        self.assertNotEqual(original[helper_key],mutated[helper_key])
        self.assertEqual({key for key in original if original[key]!=mutated[key]},{helper_key})
        self.assertEqual(code_binding(),original)


    def test_default_disabled_is_exact_frozen_base_with_one_count_and_no_proposal(self):
        import subprocess
        source=subprocess.check_output(['git','show','6d65d1b:pipeline_v2/experiments/context_manager_v2/prompt_profiles.py'])
        namespace={'__name__':'frozen_m2c2_base','__package__':prompts.__package__}
        exec(compile(source,'<6d65d1b-prompt-profiles>','exec'),namespace)
        with TemporaryDirectory() as directory:
            transport=transport_fixtures.ModalQwenTransportTests().build_transport(Path(directory),lambda:self.fail('No provider'))
            for catalog in ('full','compact_catalog_v1','compact_catalog_v2'):
                for instruction in ('full','phase_instructions_v1'):
                    payload=large_payload()
                    schema=deepcopy(payload['available_tools'][0]['parameters'])
                    options={'catalog_profile':catalog,'instruction_profile':instruction}
                    baseline=namespace['InputPolicy'](transport,**options)
                    policy=prompts.InputPolicy(transport,**options)
                    self.assertFalse(policy.review_schema_compaction)
                    self.assertEqual(policy.fingerprint,baseline.fingerprint)
                    expected=baseline.prepare(payload,schema,max_payload_tokens=100000)
                    with patch.object(notation,'propose',side_effect=AssertionError('Default must not propose')),patch.object(
                            transport,'freeze_request',wraps=transport.freeze_request) as freeze:
                        actual=policy.prepare(payload,schema,max_payload_tokens=100000)
                    self.assertEqual(actual,expected)
                    self.assertEqual(freeze.call_count,1)
            for invalid in (None,0,1,'true'):
                with self.assertRaises(prompts.HarnessError):
                    prompts.InputPolicy(transport,review_schema_compaction=invalid)
            for catalog in ('full','compact_catalog_v1'):
                with self.assertRaises(prompts.HarnessError):
                    prompts.InputPolicy(transport,catalog_profile=catalog,review_schema_compaction=True)
