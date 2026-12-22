import unittest
from pipeline_v2.experiments.cm4_q43_targeted_read.tests.test_targeted_read import fixture
from pipeline_v2.experiments.cm4_q43b_native_read.ownership import locate_owned


class OwnershipTests(unittest.TestCase):
    def test_own_note_with_balanced_child_quote_has_structural_proof_only(self):
        request, sources = fixture('[1]\nRule [see footnote 1].\nFootnote\n1. This note quotes “legal reasoning”.\n')
        out = locate_owned(request, sources)
        self.assertEqual(out['status'], 'FOUND')
        self.assertEqual(out['proof']['kind'], 'TOP_LEVEL_NUMBERED_FOOTNOTE_WITH_CLOSED_CHILD_QUOTES')
        self.assertEqual(out['semantic_author'], 'UNKNOWN')
        self.assertFalse(out['read_authority'])
        self.assertFalse(out['cite_authority'])

    def test_nested_child_quotes_stay_in_own_note_without_identity_claim(self):
        request, sources = fixture('[1]\nRule [see footnote 1].\nFootnote\n1. Own note “outer «inner» passage”.\n')
        out = locate_owned(request, sources)
        self.assertEqual(out['status'], 'FOUND')
        self.assertEqual(len(out['proof']['child_quote_spans']), 2)

    def test_target_inside_other_quoted_source_stays_unknown(self):
        request, sources = fixture('[1]\nRule [see footnote 1].\n“Quoted case:\nFootnote\n1. Other note.\n”\n')
        self.assertEqual(locate_owned(request, sources)['status'], 'UNKNOWN')

    def test_unclosed_child_quote_stays_unknown(self):
        request, sources = fixture('[1]\nRule [see footnote 1].\nFootnote\n1. Own note “unclosed legal reasoning.\n')
        self.assertEqual(locate_owned(request, sources)['status'], 'UNKNOWN')

    def test_quoted_marker_cannot_claim_top_level_note(self):
        request, sources = fixture('[1]\nOther court said “Rule [see footnote 1]”.\nFootnote\n1. Own note “quote”.\n')
        self.assertEqual(locate_owned(request, sources)['status'], 'UNKNOWN')

    def test_duplicate_bodies_and_inferred_need_are_not_resolved(self):
        request, sources = fixture('[1]\nRule [see footnote 1].\nFootnote\n1. First “quote”.\nFootnote\n1. Second “quote”.\n')
        self.assertEqual(locate_owned(request, sources)['status'], 'UNKNOWN')
        request, sources = fixture('[1]\nRule [see footnote 1].\nFootnote\n1. Own “quote”.\n')
        request['need']['association'] = 'INFERRED'
        self.assertEqual(locate_owned(request, sources)['status'], 'UNKNOWN')

    def test_missing_permission_is_still_missing_even_with_container_proof(self):
        request, sources = fixture('[1]\nRule [see footnote 1].\nFootnote\n1. Own “quote”.\n')
        request['grants'] = []
        out = locate_owned(request, sources)
        self.assertEqual(out['status'], 'FOUND')
        self.assertFalse(out['read_authority'])
