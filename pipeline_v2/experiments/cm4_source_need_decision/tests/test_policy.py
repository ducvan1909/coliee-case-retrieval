from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import encode
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from pipeline_v2.experiments.context_manager_v2 import citation_contract,source_gate
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy,registry
from pipeline_v2.agent_harness.modal_qwen import ProfiledQwenTransport
from pipeline_v2.experiments.cm4_source_need_decision import native,policy

ROOT=Path(__file__).resolve().parents[4]


class PolicyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cfg=read_json(ROOT/'pipeline_v2/reviews/cm4_need_diagnostic_20261205/CONFIGURATION.json')
        cls.packets=read_json(ROOT/'pipeline_v2/reviews/cm4_source_need_decision_20261206/packets.json')

    def transport(self):
        model=self.cfg['models']['controller']
        return ProfiledQwenTransport(ROOT/model['tokenizer_dir'],model_profile=model,resources=self.cfg['resources'],
                                     remote_factory=lambda:(_ for _ in()).throw(AssertionError('No provider')),wait_seconds=None)

    def test_legacy_registry_default_and_explicit_identical(self):
        self.assertEqual(registry(),registry(source_need_decision_policy=policy.LEGACY))
        for mode in('full_coverage','model_controlled_v1'):
            for contract in(source_gate.BOUND_VERSION,source_gate.QUERY_CONTRACT):
                base=registry(mode,citation_contract.VERSION,'citation_v2',contract)
                new=registry(mode,citation_contract.VERSION,'citation_v2',contract,policy.VERSION)
                self.assertNotIn(policy.GUIDANCE,str(base))
                self.assertIn(policy.GUIDANCE,new['templates']['source_survey'])
                for phase in set(base['templates'])-{'source_survey','source_resolution'}:
                    self.assertEqual(base['templates'][phase],new['templates'][phase])

    def test_full_phase_recovery_default_rendering_identical_explicit_legacy(self):
        for profile in('full','phase_instructions_v1'):
            for feedback in({}, {'tool_repair':True}):
                packet={'max_output_tokens':1024,'available_tools':[{'name':'assess_source_need','description':'Native assessment',
                    'parameters':{'type':'object','properties':{},'required':[]}}],
                    'm6':{'source_survey':{'policy':'model_controlled_v1','phase':'survey'}},'last_action_feedback':feedback}
                options={'instruction_profile':profile,'survey_completion_policy':'model_controlled_v1',
                         'source_query_contract':source_gate.QUERY_CONTRACT}
                a=InputPolicy(self.transport(),**options).prepare(packet,{'type':'object'})
                b=InputPolicy(self.transport(),source_need_decision_policy=policy.LEGACY,**options).prepare(packet,{'type':'object'})
                self.assertEqual(a,b)
                c=InputPolicy(self.transport(),source_need_decision_policy=policy.VERSION,**options).prepare(packet,{'type':'object'})
                self.assertIn(policy.GUIDANCE,c[2]['instructions'])
                self.assertNotEqual(a[2]['policy_fingerprint'],c[2]['policy_fingerprint'])

    def test_references_and_labels_never_enter_native_payload(self):
        packet=deepcopy(self.packets[0]);packet['reference']={'notes':'PRIVATE_REFERENCE_MARKER'};packet['category']='PRIVATE_CATEGORY_MARKER'
        with TemporaryDirectory()as tmp:
            engine,prepared=native.freeze(ROOT,packet,self.cfg,tmp,policy.VERSION)
            body=encode(prepared['payload']).decode()
            self.assertNotIn('PRIVATE_',body)
            self.assertIn('source_need_diagnostic_focus',body)
            self.assertEqual(prepared['payload']['excerpts'][0]['span_bytes'],packet['visible_spans'][0])

    def test_physical_partial_context_stays_partial(self):
        packet=next(p for p in self.packets if p['id']=='C04')
        with TemporaryDirectory()as tmp:
            engine,prepared=native.freeze(ROOT,packet,self.cfg,tmp)
            paragraphs=prepared['manifest']['dispatch_m6']['a_paragraphs']
            self.assertTrue(any(p['paragraph_coverage']=='partial'for p in paragraphs.values()))

    def test_native_explicit_sufficiency_preserves_host_fallback(self):
        packet=next(p for p in self.packets if p['id']=='C04')
        for sufficient in(None,True):
            with self.subTest(sufficient=sufficient),TemporaryDirectory()as tmp:
                engine,prepared=native.freeze(ROOT,packet,self.cfg,tmp)
                # Construct an actually offered native single-assessment branch.
                branches=[b for b in prepared['manifest']['schema']['anyOf']
                    if b['properties']['action'].get('const')=='assess_source_need'
                    and 'proposition_ref'in b['properties']['args']['properties']
                    and b['properties']['args']['properties']['decision'].get('enum')==['search_needed']]
                self.assertTrue(branches)
                fields=branches[0]['properties']['args']['properties']
                args={}
                for key in branches[0]['properties']['args']['required']:
                    spec=fields[key]
                    args[key]=spec['enum'][0]if'enum'in spec else False if spec.get('type')=='boolean'else'A source-grounded legal rule.'
                args['context_complete']=False
                if sufficient is not None:args['sufficient_for_search']=sufficient
                action={'action':'assess_source_need','args':args}
                self.assertTrue(Draft202012Validator(prepared['manifest']['schema']).is_valid(action))
                engine.step(action)
                decisions=list(engine.context()['source_gate'].values())
                self.assertEqual(decisions[-1]['proposed_decision'],'search_needed')
                self.assertEqual(decisions[-1]['decision'],'search_needed'if sufficient else'need_more_context')


if __name__=='__main__':unittest.main()
