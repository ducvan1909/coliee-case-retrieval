"""Opt-in prompt compactness without weaker schemas or altered evidence."""
from copy import deepcopy
import json
from pathlib import Path
import unittest

from jsonschema import Draft202012Validator

from pipeline_v2.agent_harness.contracts import encode
from pipeline_v2.experiments.context_manager_v2.catalog_descriptor import compact
from pipeline_v2.experiments.context_manager_v2.input_compaction import (
    compact_metadata, compact_tool_descriptors, expand_tool_descriptors, TOOL_SPEC_VERSION)
from pipeline_v2.experiments.context_manager_v2.model_view import project, restore_action
from .test_catalog_descriptor import survey_payload
from . import test_model_view


class CompactInputV2Tests(unittest.TestCase):
    def fixture(self):
        return test_model_view.ModelViewTests().fixture()

    def test_explicit_opt_in_keeps_v1_projection_and_catalog_unchanged(self):
        payload, schema, _ = self.fixture()
        self.assertEqual(project(payload, schema), project(payload, schema, compact_v2=False))
        v1 = compact(survey_payload(), 'compact_catalog_v1')
        self.assertNotIn('tool_field_specs', v1['m6'])
        self.assertEqual(compact(survey_payload(), 'compact_catalog_v1'), v1)

    def test_short_aliases_keep_literals_field_names_and_host_objects(self):
        payload, schema, refs = self.fixture()
        handle = 'target-' + '1' * 20
        payload['m6']['reading_options'] = {handle: {'target_ref': handle, 'query_id': 'q'}}
        payload['m6']['literal_probe'] = {'text': handle, 'reason': 'r1', 'preview': [handle],
                                        'source_label':handle, 'observed_text':handle,
                                        'speaker':handle, 'uncertainties':[handle],
                                        'examples': {'target_ref': handle}}
        survey_handle='survey-page-'+'2'*20
        payload['m6']['survey_choices']=[survey_handle]
        # Schema property names are literal API field names, even if ref-like.
        schema['properties']['args']['properties'][handle] = {'type': 'string'}
        schema['properties']['args']['required'].append(handle)
        before = deepcopy(payload), deepcopy(schema)
        wire, wire_schema, aliases = project(payload, schema, compact_v2=True)
        self.assertEqual((payload, schema), before)
        self.assertEqual(wire['excerpts'][0]['text'], payload['excerpts'][0]['text'])
        self.assertEqual(wire['m6']['literal_probe'], payload['m6']['literal_probe'])
        self.assertIn(handle, wire_schema['properties']['args']['properties'])
        self.assertIn(handle, wire_schema['properties']['args']['required'])
        self.assertNotIn('r1', aliases)  # literal value reserves the short spelling
        self.assertTrue(all(ref[0] == 'r' and ref[1:].isdigit() for ref in aliases))
        self.assertIn(handle, aliases.values())
        self.assertIn(survey_handle, aliases.values())
        self.assertEqual(project(payload, schema, compact_v2=True), (wire, wire_schema, aliases))

    def test_refs_in_tools_and_decoder_use_same_mapping_and_scopes(self):
        payload, schema, refs = self.fixture()
        payload['available_tools'] = [{'name': 'assess_case_link', 'parameters': deepcopy(schema)}]
        wire, decoder, aliases = project(payload, schema, compact_v2=True)
        self.assertEqual(wire['available_tools'][0]['parameters'], decoder)
        short = lambda full: next(k for k,v in aliases.items() if v == full)
        action = {'action': 'assess_case_link', 'args': {'pair_ref': short(refs['pair']),
            'identity_support_refs': [short(refs['excerpt'])], 'reason': short(refs['excerpt'])}}
        self.assertTrue(Draft202012Validator(decoder).is_valid(action))
        restored = restore_action(action, aliases, compact_v2=True)
        self.assertEqual(restored['args']['pair_ref'], refs['pair'])
        self.assertEqual(restored['args']['identity_support_refs'], [refs['excerpt']])
        self.assertEqual(restored['args']['reason'], action['args']['reason'])
        invalid = deepcopy(action);invalid['args']['identity_support_refs'] *= 2
        self.assertFalse(Draft202012Validator(decoder).is_valid(invalid))
        invalid['args']['identity_support_refs'] = [short(refs['lead'])]
        self.assertFalse(Draft202012Validator(decoder).is_valid(invalid))

    def test_nested_batch_support_and_release_restore_without_rewriting_text(self):
        alias, full = 'r2', 'a' * 64
        action = {'action':'assess_source_needs','args':{'items':[{
            'paragraph_ref':alias,'proposition_ref':alias,'reason':alias,
            'proposition_quote':alias,'a_supports':[{'role':'citation','span_ref':alias}],
            'retain_evidence':{'a_refs':[alias],'b_identity_refs':[alias],'b_rule_refs':[]},
            'counterevidence':{'b_refs':[alias],'reason':alias},
            'release_requests':[{'request_key':alias,'reason':alias}]}]}}
        restored = restore_action(action, {alias:full}, compact_v2=True)['args']['items'][0]
        self.assertEqual(restored['paragraph_ref'], full)
        self.assertEqual(restored['a_supports'][0]['span_ref'], full)
        self.assertEqual(restored['retain_evidence']['a_refs'], [full])
        self.assertEqual(restored['release_requests'][0], {'request_key':full,'reason':alias})
        self.assertEqual(restored['counterevidence'], {'b_refs':[full],'reason':alias})
        self.assertEqual(restored['reason'], alias)
        self.assertEqual(restored['proposition_quote'], alias)
        self.assertEqual(restore_action(action, {alias:full}), action)

    def test_metadata_pruning_preserves_pending_coverage_blockers_and_scope(self):
        p={'query_id':'A','candidate_count':135,'active_assessment_count':0,
           'excerpts':[{'ref':'ref'}],'current_payload_source_refs':['ref'],
           'cm_coverage':[{'pending':[2,3]}],'pending_source_count':1,
           'last_action_feedback':{'tool_repair':{'error':'must survive'},'last_action':{
               'action':'open','canonical_action':'open','model_tool':'open','action_id':'id',
               'status':'failure','reason':'identity unclear','search_executed':None}},
           'm6':{'cm_context':{'mode':'assessment'},'source_survey':{'phase':'retrieval','unresolved':4},
                 'requested_evidence':[{'request_key':'keep'}],'settled_source_spans':[[0,2]],
                 'query_review':{'query_id':'q'},'reading_options':{
                     'target':{'query_id':'q','case_id':'B','span_bytes':[1,3],'requested_span':[1,3]},
                     'gap':{'query_id':'other','span_bytes':[2,3],'requested_span':[1,3]}},
                 'query_source_regions':[{'target_ref':'target','span_bytes':[1,3],'preview':'Keep'}]}}
        before=deepcopy(p);result=compact_metadata(p)
        self.assertEqual(p,before)
        self.assertNotIn('candidate_count',result)
        self.assertNotIn('active_assessment_count',result)
        self.assertNotIn('current_payload_source_refs',result)
        self.assertEqual(result['cm_coverage'],p['cm_coverage'])
        self.assertEqual(result['pending_source_count'],1)
        for key in ('requested_evidence','source_survey','settled_source_spans'):
            self.assertEqual(result['m6'][key],p['m6'][key])
        self.assertEqual(result['last_action_feedback']['tool_repair'],p['last_action_feedback']['tool_repair'])
        self.assertEqual(result['last_action_feedback']['last_action'],{'action':'open','status':'failure','reason':'identity unclear'})
        self.assertEqual(result['m6']['reading_options']['target'],{'case_id':'B','span_bytes':[1,3]})
        self.assertEqual(result['m6']['reading_options']['gap'],p['m6']['reading_options']['gap'])
        self.assertEqual(result['m6']['query_source_regions'],[{'target_ref':'target','preview':'Keep'}])
        p['m6']['cm_context']['mode']='query'
        self.assertEqual(compact_metadata(p)['candidate_count'],135)

    def test_only_final_cards_lose_preview_and_pending_is_not_a_negative(self):
        final={'case_id':'B','preview':{'text':'old lead'},'review_complete':True,
               'conclusion_status':'final','decision':'select','selected':True,
               'accepted_conclusion':{'citation_relation':'cites_B','reason':'accepted reason'}}
        pending={'case_id':'C','preview':{'text':'new lead'},'review_complete':False,
                 'conclusion_status':'pending','decision':'not_select','selected':False}
        p={'m6':{'cm_context':{'mode':'results'},'cm_page':{'candidates':[final,pending]},
                 'candidate_progress':{'conclusion_status':'pending','decision':'not_select'}}}
        result=compact_metadata(p)
        f,c=result['m6']['cm_page']['candidates']
        self.assertNotIn('preview',f)
        self.assertEqual(f['accepted_conclusion'],final['accepted_conclusion'])
        self.assertEqual(c['preview'],pending['preview'])
        self.assertNotIn('decision',c);self.assertNotIn('selected',c)
        self.assertNotIn('decision',result['m6']['candidate_progress'])
        self.assertIn('preview',p['m6']['cm_page']['candidates'][0])

    def test_shared_tool_specs_are_lossless_idempotent_and_not_decoder_changes(self):
        refs={'type':'array','items':{'type':'string','enum':['target-'+str(i)*20 for i in range(1,8)]},'minItems':0,'maxItems':7}
        params={'type':'object','properties':{'a_refs':refs,'b_refs':deepcopy(refs)},
                'required':['a_refs'],'additionalProperties':False}
        p={'available_tools':[{'name':'conclude_candidate','parameters':params},
                             {'name':'request_identity_check','parameters':deepcopy(params)}],
           'm6':{'cm_context':{'mode':'assessment'}}}
        before=deepcopy(p);decoder=deepcopy(params)
        c=compact_tool_descriptors(p)
        self.assertEqual(p,before);self.assertEqual(decoder,params)
        self.assertEqual(expand_tool_descriptors(c),p)
        self.assertEqual(compact_tool_descriptors(c),c)
        self.assertEqual(c['m6']['tool_descriptor_compaction'],TOOL_SPEC_VERSION)
        self.assertLess(len(encode(c)),len(encode(p)))
        self.assertEqual(compact(c,'compact_catalog_v2'),c)

    def test_compact_catalog_v2_keeps_v1_survey_rules(self):
        p=survey_payload();before=deepcopy(p)
        v1=compact(p,'compact_catalog_v1');v2=compact(p,'compact_catalog_v2')
        self.assertEqual(expand_tool_descriptors(v2),v1)
        self.assertEqual(compact(v2,'compact_catalog_v2'),v2)
        self.assertEqual(p,before)

    def test_malformed_shared_defs_fail_closed(self):
        for library in ({'s1':{'spec_ref':'s1'}},{'s1':{'spec_ref':'missing'}},{}):
            p={'available_tools':[{'name':'read','parameters':{'spec_ref':'s1'}}],
               'm6':{'tool_descriptor_compaction':TOOL_SPEC_VERSION,'tool_field_specs':library}}
            with self.subTest(library=library),self.assertRaises(ValueError):compact_tool_descriptors(p)


if __name__=='__main__':unittest.main()
