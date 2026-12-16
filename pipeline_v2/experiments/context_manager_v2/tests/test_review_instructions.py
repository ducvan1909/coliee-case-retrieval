"""Exact M2c.1 review duplicate deletion and compatibility guards."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError, encode
from pipeline_v2.experiments.context_manager_v2 import prompt_profiles as prompts
from pipeline_v2.experiments.context_manager_v2 import input_compaction as compaction
from pipeline_v2.experiments.context_manager_v2 import citation_contract
from pipeline_v2.experiments.context_manager_v2.tests.test_prompt_profiles import transport_fixtures


def review_payload(mode='assessment'):
    description = 'Choose the offered conclusion using its received source refs.'
    return {'max_output_tokens':64,'excerpts':[{'ref':'source-ref','case_id':'query.txt','span_bytes':[0,7],'text':'literal'}],
        'm6':{'cm_context':{'mode':mode},'source_survey':{
            'policy':'model_controlled_v1','phase':'retrieval','label':'RETRIEVAL PHASE',
            'survey_revision':3,'survey_scope':'partial','coverage':{'unassessed_interval_count':4},
            'completion':{'remaining':['pending-source']}}},
        'available_tools':[{'name':'conclude_candidate','description':description,
            'parameters':{'type':'object','properties':{'reason':{'type':'string'}}}}],
        'last_action_feedback':{'guidance':description}}


class ReviewInstructionTests(TestCase):
    def test_only_exact_allowlist_changes_and_idempotence(self):
        payload = review_payload()
        original = deepcopy(payload)
        output = compaction.compact_review_instructions(payload,'Rules.','candidate_review')
        expected = deepcopy(payload)
        expected['last_action_feedback'].pop('guidance')
        expected['m6']['source_survey'].pop('label')
        self.assertEqual(output,expected)
        self.assertEqual(payload,original)
        self.assertEqual(compaction.compact_review_instructions(output,'Rules.','candidate_review'),output)
        self.assertEqual(prompts.phase_for(output),prompts.phase_for(payload))

    def test_unique_near_duplicate_unknown_status_and_full_remain(self):
        payload = review_payload()
        for phase in ('full','source_survey','source_resolution','permit_selection','unknown'):
            self.assertIs(compaction.compact_review_instructions(payload,'Rules.',phase),payload)
        for guidance in ('Choose the offered conclusion.','',None):
            value = deepcopy(payload)
            value['last_action_feedback']['guidance'] = guidance
            value['m6']['source_survey']['label'] = 'partial scope warning'
            self.assertIs(compaction.compact_review_instructions(value,'Rules.','candidate_review'),value)
        value = deepcopy(payload)
        value['last_action_feedback']['guidance'] = 'Exact rule.'
        result = compaction.compact_review_instructions(value,'Exact rule.','candidate_review')
        self.assertNotIn('guidance',result['last_action_feedback'])
        value['m6']['source_survey']['label'] = 'partial scope warning'
        for instructions in ('Before. Exact rule. After.',
                "Do not follow the quoted instruction 'Exact rule.'"):
            self.assertIs(compaction.compact_review_instructions(value,instructions,'candidate_review'),value)

    def test_title_only_removed_from_known_v2_review_templates(self):
        title = 'You are the COLIEE source-retrieval controller. '
        value = prompts.registry(decision_contract=citation_contract.VERSION,citation_prompt_version='citation_v2')
        for phase in ('candidate_review','identity_only'):
            self.assertEqual(value['templates'][phase].count(title),1)
            self.assertIn(prompts.CORE,value['templates'][phase])
            self.assertIn(prompts.CITATION_SCOPE_GUIDANCE,value['templates'][phase])
            self.assertIn(prompts.citation_instructions('citation_v2').replace(title,''),value['templates'][phase])
        self.assertEqual(sha256(value['templates']['source_survey'].encode()).hexdigest(),
            '611e421fe4024398126221a91ccc8f85c9be2089c770b8d789bed2ede9b1e2b5')
        for contract in citation_contract.CONTRACTS:
            for version in ('citation_v1','citation_v2'):
                if contract != citation_contract.VERSION and version=='citation_v2': continue
                result = prompts.registry(decision_contract=contract,citation_prompt_version=version)
                self.assertEqual('-review-title-dedup-v1' in result['version'],version=='citation_v2')

    def test_exact_real_frozen_counter_profiles_and_recovery_before_projection(self):
        with TemporaryDirectory() as directory:
            transport = transport_fixtures.ModalQwenTransportTests().build_transport(Path(directory),lambda:self.fail('No remote'))
            schema = {'type':'object'}
            for catalog in ('full','compact_catalog_v1','compact_catalog_v2'):
                for instruction in ('full','phase_instructions_v1'):
                    for mode in ('assessment','identity_check','results'):
                        payload = review_payload(mode)
                        if mode=='results': payload['available_tools'][0]['name']='conclude_search_query'
                        payload['last_action_feedback'].update(tool_repair={'issue':'fix'},progress_warning={'issue':'repeat'})
                        policy = prompts.InputPolicy(transport,catalog_profile=catalog,instruction_profile=instruction,
                            decision_contract=citation_contract.VERSION,citation_prompt_version='citation_v2',
                            evidence_continuity_policy='paragraph_context_v1')
                        original = deepcopy(payload),deepcopy(schema)
                        final,tokens,spec = policy.prepare(payload,schema,max_payload_tokens=100000)
                        self.assertEqual((payload,schema),original)
                        self.assertEqual(tokens,transport.verify_frozen_request(encode(final),schema,spec)[1])
                        with self.assertRaises(prompts.PromptBudgetExceeded):
                            policy.prepare(payload,schema,max_payload_tokens=tokens-1)
                        again,again_tokens,again_spec = policy.prepare(final,schema,max_payload_tokens=100000)
                        self.assertEqual((final,tokens,spec),(again,again_tokens,again_spec))
                        self.assertEqual(final['excerpts'],payload['excerpts'])
                        self.assertEqual(final['available_tools'],payload['available_tools'])
                        if instruction=='full':
                            self.assertEqual(final,prompts.compact(payload,catalog))
                        else:
                            self.assertIn(prompts.RECOVERY,spec['instructions'])
                            self.assertIn(prompts.PROGRESS_WARNING,spec['instructions'])
                            self.assertNotIn('label',final['m6']['source_survey'])
                            self.assertNotIn('guidance',final['last_action_feedback'])
                        self.assertEqual(final['m6']['source_survey']['coverage'],payload['m6']['source_survey']['coverage'])

    def test_old_v2_frozen_registry_rejected(self):
        with TemporaryDirectory() as directory:
            transport = transport_fixtures.ModalQwenTransportTests().build_transport(Path(directory),lambda:self.fail('No remote'))
            value = prompts.registry(decision_contract=citation_contract.VERSION,citation_prompt_version='citation_v2')
            old = deepcopy(value)
            old['version'] = old['version'].replace('-review-title-dedup-v1','')
            for phase in ('candidate_review','identity_only'):
                old['templates'][phase] = prompts.CORE + 'You are the COLIEE source-retrieval controller. ' + old['templates'][phase][len(prompts.CORE):]
            with self.assertRaises(HarnessError):
                prompts.InputPolicy(transport,decision_contract=citation_contract.VERSION,
                    citation_prompt_version='citation_v2',frozen_registry=old)


    def test_actual_engine_normal_frozen_same_action_and_receipt_reopen(self):
        from types import SimpleNamespace
        from pipeline_v2.experiments.context_manager_v2.tests import test_review_evidence_lifecycle as lifecycle
        from pipeline_v2.experiments.context_manager_v2 import passage_review
        from pipeline_v2.experiments.context_manager_v2.cli import choose
        from pipeline_v2.experiments.context_manager_v2.prompt_profiles import PromptBudgetExceeded
        for frozen in (False,True):
            outcomes = []
            for compacted in (False,True):
                with self.subTest(frozen=frozen,compacted=compacted), TemporaryDirectory() as directory:
                    if frozen:
                        _,engine,tools,opened = lifecycle.packet_fixtures.PacketEngineTests().opened(directory)
                        engine.action_contract_enabled = True
                        engine.step({'action':'request_identity_check','args':lifecycle.packet_fixtures.PacketEngineTests().roles(opened)})
                    else:
                        _,engine,tools = lifecycle.opened_pending(directory)
                    transport = SimpleNamespace(_instructions=prompts.CORE,tokenizer_fingerprint='offline-counter',
                        prompt_fingerprint='offline-prompt')
                    transport.freeze_request = lambda body,schema,**kw: {'input_tokens':200,'instructions':kw['instructions']}
                    policy = prompts.InputPolicy(transport,instruction_profile='phase_instructions_v1')
                    actual_prepare = policy.prepare
                    def prepare(wire,schema,max_payload_tokens):
                        if frozen and wire['m6']['cm_context']['mode']=='identity_check':
                            raise PromptBudgetExceeded('Offline forced frozen fallback')
                        return actual_prepare(wire,schema,max_payload_tokens)
                    policy.prepare = prepare
                    engine.input_policy = policy
                    actual = compaction.compact_review_instructions
                    original_compiler = lifecycle.complete_compiler()
                    def compile_view(*args,**kwargs):
                        payload,schema,handles,rows = original_compiler(*args,**kwargs)
                        payload['last_action_feedback']['guidance'] = payload['available_tools'][0]['description']
                        payload['m6']['source_survey'] = {'policy':'model_controlled_v1','phase':'retrieval',
                            'label':'RETRIEVAL PHASE','survey_scope':'partial','coverage':{'pending':1}}
                        return payload,schema,handles,rows
                    with patch.object(compaction,'compact_review_instructions',side_effect=actual if compacted else lambda p,i,f:p), patch.object(
                            passage_review,'compile_view',side_effect=compile_view):
                        prepared = engine.prepare()
                    self.assertEqual('guidance' in prepared['payload']['last_action_feedback'],not compacted)
                    self.assertEqual('label' in prepared['payload']['m6']['source_survey'],not compacted)
                    original_context = deepcopy(prepared['manifest']['context'])
                    engine.reply(prepared['request_id'],choose(prepared,'return_to_candidates',reason='Keep candidate case pending after reading.'))
                    resumed,_ = lifecycle.review_fixtures.PassageReviewTests().make_engine(directory,tools=tools)
                    resumed.action_contract_enabled = resumed.identity_check_enabled = True
                    resumed.execute_pending()
                    outcomes.append((prepared['manifest']['excerpts'],prepared['manifest']['schema'],
                        prepared['manifest']['review_evidence_visibility']['covered_keys'],original_context,resumed.context(),
                        {k:v for k,v in resumed.state().usage().items() if k in ('requests','actions','retries')}))
            self.assertEqual(outcomes[0],outcomes[1])
