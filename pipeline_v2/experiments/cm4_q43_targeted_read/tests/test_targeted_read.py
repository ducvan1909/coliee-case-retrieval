import copy
from hashlib import sha256
import json
import unittest

from pipeline_v2.experiments.cm4_q43_targeted_read.core import VERSION,execute,validate_receipt


def fixture(text=None,kind='footnote',marker='[see footnote 1]'):
    text=text or '[1]\nFour principles apply [see footnote 1].\nFootnote\n1. First v Second, Court 12.\n[End of document]\n'
    raw=text.encode('utf-8');candidate=b'[1]\nCandidate original reasons.'
    left=raw.index(marker.encode('utf-8'));right=left+len(marker.encode('utf-8'))
    scope=dict(query_case_id='001001.txt',need_id='need-one',search_query_id='query-one',candidate_case_id='001002.txt',variant='FIXTURE',session_id='isolated',cutoff_seq=3)
    source=dict(case_id='001001.txt',source_hash=sha256(raw).hexdigest(),role='query_case')
    old=[dict(ref='anchor',text=marker,**source,span_bytes=[left,right]),
         dict(ref='old-candidate',text=candidate.decode(),role='candidate_case',case_id='001002.txt',source_hash=sha256(candidate).hexdigest(),span_bytes=[0,len(candidate)])]
    grant=dict(id='declared-fixture-offer',scope=copy.deepcopy(scope),source=copy.deepcopy(source),span_bytes=[0,len(raw)],
        tool='read_query_citation_context',target_ref='fixture-target',valid_from_seq=3,valid_through_seq=3)
    request=dict(version=VERSION,scope=scope,source=source,need=dict(anchor_refs=['anchor'],association='EXPLICIT'),
        marker=dict(kind=kind,span_bytes=[left,right],text=marker,ref='anchor'),grants=[grant],old_evidence=old,
        mock=dict(max_utf8_bytes=10000,drop_target=False,emit_receipt=True))
    return request,{'001001.txt':raw,'001002.txt':candidate}


class TargetedReadTests(unittest.TestCase):
    def test_footnote_body_is_found_not_heading_and_pipeline_executes(self):
        req,sources=fixture();out=execute(req,sources)
        self.assertEqual(out['locator']['status'],'FOUND')
        self.assertEqual(len(out['locator']['targets']),1)
        body=sources['001001.txt'][slice(*out['locator']['targets'][0])].decode()
        self.assertIn('First v Second',body)
        self.assertNotIn('End of document',body)
        self.assertNotEqual(body.strip(),'Footnote')
        self.assertTrue(out['stages']['SIMULATED_DELIVERED'])
        self.assertTrue(validate_receipt(out,out['simulated_receipt']))
        self.assertFalse(out['runtime_authority'])
        self.assertEqual(out['exact_runtime_fitter'],'UNKNOWN')

    def test_missing_permission_keeps_literal_target_host_only(self):
        req,sources=fixture();req['grants']=[];out=execute(req,sources)
        self.assertEqual(out['locator']['status'],'FOUND')
        self.assertEqual(out['stages']['AUTHORIZED'],'NO_PERMISSION')
        self.assertIsNone(out['simulated_receipt'])
        self.assertNotIn('First v Second',json.dumps(out['model_payload']))
        self.assertIn('read_request_needed',out)

    def test_partial_window_does_not_grant_whole_footnote(self):
        req,sources=fixture();at=sources['001001.txt'].index(b'First v Second')
        req['grants'][0]['span_bytes']=[at,at+5]
        out=execute(req,sources)
        self.assertEqual(out['stages']['AUTHORIZED'],'NO_PERMISSION')
        self.assertIsNone(out['simulated_receipt'])

    def test_wrong_source_hash_rejected(self):
        req,sources=fixture();req['source']['source_hash']='f'*64
        with self.assertRaises(ValueError):execute(req,sources)

    def test_cross_need_and_stale_or_other_tool_grants_do_not_authorize(self):
        for change in ('need','candidate','expired','tool'):
            req,sources=fixture()
            if change=='need':req['grants'][0]['scope']['need_id']='another-need'
            if change=='candidate':req['grants'][0]['scope']['candidate_case_id']='001003.txt'
            if change=='expired':req['grants'][0]['valid_through_seq']=2
            if change=='tool':req['grants'][0]['tool']='read_case_passages'
            out=execute(req,sources)
            self.assertEqual(out['stages']['AUTHORIZED'],'NO_PERMISSION',change)

    def test_duplicate_footnote_sections_are_not_keyword_ranked(self):
        req,sources=fixture('[1]\nRelevant [see footnote 1].\nFootnote\n1. Relevant first.\nFootnote\n1. Other second.\n')
        out=execute(req,sources)
        self.assertEqual(out['locator']['status'],'UNKNOWN')
        self.assertIsNone(out['simulated_receipt'])

    def test_heading_only_and_missing_number_are_unknown(self):
        for text in ('[1]\nSee [see footnote 1].\nFootnote 1\n','[1]\nSee [see footnote 1].\nFootnote\n2. Another entry.\n'):
            req,sources=fixture(text);out=execute(req,sources)
            self.assertEqual(out['locator']['status'],'UNKNOWN')
            self.assertFalse(out['stages']['SIMULATED_DELIVERED'])

    def test_quoted_other_case_marker_cannot_bind_own_footnote(self):
        req,sources=fixture('[1]\nOther court wrote "Rule [see footnote 1]".\nFootnote\n1. Own unrelated note.\n')
        out=execute(req,sources)
        self.assertEqual(out['locator']['status'],'UNKNOWN')

    def test_own_marker_does_not_bind_body_inside_quoted_other_case(self):
        req,sources=fixture('[1] See [see footnote 1].\n[2] Quoted other judgment:\n“Other court text:\nFootnote 1: This note belongs to the other judgment.\n”\n')
        out=execute(req,sources)
        self.assertEqual(out['locator']['status'],'UNKNOWN')
        self.assertIsNone(out['simulated_receipt'])
        self.assertNotIn('This note belongs',json.dumps(out['model_payload']))

    def test_same_quote_in_different_candidate_cases_does_not_transfer_rights(self):
        req,sources=fixture('[1]\nJustice Other cites Case Two.','citation_introduction','Case Two')
        raw=sources['001001.txt']
        first=copy.deepcopy(req);first['source']=dict(case_id='001002.txt',role='candidate_case',source_hash=sha256(raw).hexdigest())
        first['old_evidence']=[{**first['old_evidence'][0],**first['source']}]
        first['grants'][0]['source']=copy.deepcopy(first['source']);first['grants'][0]['tool']='read_passage_attribution'
        one=execute(first,{'001002.txt':raw})
        self.assertTrue(one['stages']['SIMULATED_DELIVERED'])
        second=copy.deepcopy(first);second['scope']['candidate_case_id']='001003.txt';second['source']['case_id']='001003.txt';second['old_evidence'][0]['case_id']='001003.txt'
        two=execute(second,{'001003.txt':raw})
        self.assertEqual(two['stages']['AUTHORIZED'],'NO_PERMISSION')
        self.assertIsNone(two['simulated_receipt'])
        self.assertNotIn('verdict',one)
        self.assertFalse(one['runtime_authority'])

    def test_inferred_need_binding_does_not_resolve_target(self):
        req,sources=fixture();req['need']['association']='INFERRED';out=execute(req,sources)
        self.assertEqual(out['locator']['status'],'UNKNOWN')

    def test_marker_must_be_visible_bound_need_evidence(self):
        req,sources=fixture();req['need']['anchor_refs']=[]
        with self.assertRaises(ValueError):execute(req,sources)
        req,sources=fixture();req['marker']['ref']='hidden-future-ref'
        with self.assertRaises(ValueError):execute(req,sources)

    def test_utf8_offsets_roundtrip_and_mid_codepoint_rejected(self):
        req,sources=fixture('[1]\nÉlève [see footnote 1].\nFootnote\n1. Décision québécoise.\n')
        out=execute(req,sources)
        self.assertEqual(out['locator']['status'],'FOUND')
        for a,b in out['locator']['targets']:sources['001001.txt'][:a].decode();sources['001001.txt'][:b].decode()
        req,sources=fixture('[1]\nÉlève [see footnote 1].\nFootnote\n1. Note.\n')
        req['marker']['span_bytes'][0]=sources['001001.txt'].index('É'.encode())+1
        with self.assertRaises(ValueError):execute(req,sources)

    def test_fit_drop_and_budget_never_receipt_removed_target(self):
        for reason in ('drop','budget'):
            req,sources=fixture()
            if reason=='drop':req['mock']['drop_target']=True
            else:req['mock']['max_utf8_bytes']=1
            out=execute(req,sources)
            self.assertIsNone(out['simulated_receipt'])
            self.assertFalse(out['stages']['SIMULATED_DELIVERED'])
            self.assertNotIn('First v Second',json.dumps(out['model_payload']))
            self.assertEqual(out['model_payload']['excerpts'],[{k:r[k] for k in ('ref','text')} for r in req['old_evidence']])

    def test_no_receipt_no_mock_cite_even_when_fitted(self):
        req,sources=fixture();req['mock']['emit_receipt']=False;out=execute(req,sources)
        self.assertIsNone(out['simulated_receipt'])
        self.assertNotIn('MOCK_CITABLE',out['stages']['CITABLE'])

    def test_overbudget_protected_old_is_explicitly_unfit_not_fitted(self):
        req,sources=fixture();req['mock']['max_utf8_bytes']=1
        out=execute(req,sources)
        self.assertEqual(out['stages']['FITTED'],'UNFIT_OLD_EVIDENCE_MOCK')
        self.assertIsNone(out['simulated_receipt'])
        self.assertEqual(len(out['model_payload']['excerpts']),len(req['old_evidence']))

    def test_receipt_mutated_text_scope_or_other_old_ref_rejected(self):
        req,sources=fixture();out=execute(req,sources)
        for change in ('text','scope','ref'):
            clone=copy.deepcopy(out);receipt=copy.deepcopy(out['simulated_receipt'])
            if change=='text':clone['model_payload']['excerpts'][-1]['text']=clone['model_payload']['excerpts'][-1]['text'].replace('First','Other')
            elif change=='scope':receipt['scope']['need_id']='future-need'
            else:receipt['ref']='old-candidate'
            with self.assertRaises(ValueError):validate_receipt(clone,receipt)

    def test_model_dto_has_only_ref_and_text_and_preserves_old(self):
        req,sources=fixture();req['old_evidence'][0]['ref']='targeted_context';req['marker']['ref']='targeted_context';req['need']['anchor_refs']=['targeted_context']
        out=execute(req,sources)
        self.assertEqual(set(out['model_payload']),{'excerpts'})
        self.assertTrue(all(set(r)=={'ref','text'} for r in out['model_payload']['excerpts']))
        self.assertEqual(out['model_payload']['excerpts'][:2],[{k:r[k] for k in ('ref','text')} for r in req['old_evidence']])
        self.assertEqual(len({r['ref'] for r in out['model_payload']['excerpts']}),3)
        self.assertNotIn(req['source']['source_hash'],json.dumps(out['model_payload']))

    def test_intro_and_antecedent_are_structural_context_not_identity(self):
        for kind,raw,marker,expected in (
            ('citation_introduction','[1]\nJustice Smith cites Case One.','Case One','Justice Smith'),
            ('antecedent','[1]\nJustice Smith wrote:\nThe legal rule follows.','The legal rule follows.','Justice Smith')):
            req,sources=fixture(raw,kind,marker);out=execute(req,sources)
            self.assertEqual(out['locator']['status'],'FOUND')
            text=sources['001001.txt'][slice(*out['locator']['targets'][0])].decode()
            self.assertIn(expected,text)
            self.assertFalse(out['runtime_authority'])

    def test_citation_intro_uses_source_boundary_across_wrapped_line(self):
        req,sources=fixture('[27]\nJustice Smith of this Court explained the principle in\n <FRAGMENT_SUPPRESSED> [2009] FCJ No 12:\nReasons follow.','citation_introduction','[2009] FCJ No 12')
        out=execute(req,sources)
        self.assertEqual(out['locator']['status'],'FOUND')
        prefix=sources['001001.txt'][slice(*out['locator']['targets'][0])].decode()
        self.assertIn('Justice Smith',prefix)
        self.assertNotIn('Reasons follow',prefix)


if __name__=='__main__':unittest.main()
