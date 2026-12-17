"""Fixture algebra and accounting; no artifact, provider or retrieval access."""
from copy import deepcopy
import unittest
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from pipeline_v2.reviews.cm4_quality_r2_5.diagnostics import aggregate,metrics,ordered,jaccard,actual_search_query
from pipeline_v2.reviews.cm4_quality_r2_5.audit_data import _helper,_raw_channels


class DiagnosticTests(unittest.TestCase):
    def test_actual_query_uses_nested_need_not_anchor(self):
        item={'action':{'args':{'text':'short anchor','retrieval_query':'fallback query',
                               '_m6_need':{'retrieval_query':'full legal retrieval query'}}}}
        self.assertEqual(actual_search_query(item),'full legal retrieval query')
    def rows(self):
        return [dict(case_id=case,score=score,case_rank=rank,hit_ref=ref)
                for case,score,rank,ref in [('candidate1',.9,1,'r1'),('candidate1',.8,1,'r2'),
                                           ('candidate2',.85,2,'r3'),('candidate3',.9,3,'r4')]]

    def test_order_and_ties(self):
        self.assertEqual([r['hit_ref'] for r in ordered(self.rows())],['r1','r4','r3','r2'])

    def test_no_mutation(self):
        rows=self.rows();before=deepcopy(rows);aggregate(rows,'mean_top2');self.assertEqual(rows,before)

    def test_insufficient_is_excluded_never_zero(self):
        result=aggregate(self.rows(),'mean_top2');self.assertEqual(len(result),1)
        self.assertAlmostEqual(result[0][1],.85)
        self.assertEqual(aggregate(self.rows(),'mean_top3'),[])

    def test_max_and_unique_agree(self):
        self.assertEqual(aggregate(self.rows(),'unique_best'),aggregate(self.rows(),'max'))

    def test_evidence_top3_keeps_actual_count(self):
        result=aggregate(self.rows(),'evidence_top3')
        self.assertEqual(sum(len(value[2]) for value in result),4)

    def test_gold_denominator_and_rr(self):
        result=metrics(['candidate1','candidate2'],{'candidate2','missing'})
        self.assertEqual(result['gold_denominator'],2);self.assertEqual(result['recall_at_5'],.5)
        self.assertEqual(result['reciprocal_rank_first_gold'],.5)
        self.assertEqual(metrics([],{'missing'})['reciprocal_rank_first_gold'],0)

    def test_invalid_scores_reject(self):
        for value in (None,True,float('nan'),float('inf'),'0.9'):
            rows=self.rows();rows[0]['score']=value
            with self.assertRaises(ValueError):aggregate(rows,'max')

    def test_jaccard_sets(self):
        self.assertEqual(jaccard(['a','a','b'],['b','c']),1/3)

    def test_helper_document_order_is_mapped_using_actual_score(self):
        with TemporaryDirectory() as temp:
            root=Path(temp);path=root/'work/helper-rpc/calls/call';path.mkdir(parents=True)
            (path/'admission.json').write_text(json.dumps({'request_id':'request','payload':{'query':'issue','documents':['second','first']}}),encoding='utf-8')
            (path/'raw.json').write_text(json.dumps({'scores':[.2,.9]}),encoding='utf-8')
            result=_helper(root,{'reranker_call':{'call_dir':'call','request_id':'request'}},['first','second'],
                           [{'hit_ref':'ref1','score':.9},{'hit_ref':'ref2','score':.2}])
            self.assertEqual(result['ordered_mapping_status'],'EXACT')
            self.assertEqual(result['ordered_input_score_mapping'][0]['matching_hit_refs'],['ref2'])

    def test_channel_list_and_exact_branch_binding(self):
        with TemporaryDirectory() as temp:
            root=Path(temp);item=root/'work/waves/w/items/i';branch=item/'branches/source';branch.mkdir(parents=True)
            (item/'prepared.json').write_text(json.dumps({'need':{'source_need_id':'need'},'branch_records':{'source':{'request_id':'req'}}}),encoding='utf-8')
            (branch/'vector.json').write_text(json.dumps({'channels':{'dense':[{'case_id':'candidate','rank':3}]}}),encoding='utf-8')
            self.assertEqual(_raw_channels(root,'need',{'source':{'request_id':'other'}}),[])
            hits=_raw_channels(root,'need',{'source':{'request_id':'req'}})
            self.assertEqual([(hit['case_id'],hit['rank']) for hit in hits],[('candidate',3)])


if __name__=='__main__':unittest.main()
