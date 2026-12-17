import unittest
from copy import deepcopy
from pipeline_v2.reviews.cm4_quality_r2_6.fusion import bind,select

def row(case,score=1.):
    return {'case_id':case,'score':score,'channels':{'dense_passage':{'case_id':case,'rank':1,'score':score,'source_hash':'f'*64,'span_bytes':[0,2]}}}

class FusionTests(unittest.TestCase):
    def test_empty(self):
        for method in ('baseline','rrf_k20','quota10','protect5_agreement'):self.assertEqual(select(bind({}),method),[])
    def test_single_and_caps(self):
        for n in (0,1,49,50):
            data=bind({'one':[row(str(i)) for i in range(n)]})
            for method in ('baseline','rrf_k20','quota10','protect5_agreement'):self.assertEqual(len(select(data,method)),n)
    def test_union_51(self):
        self.assertEqual(len(select(bind({'one':[row(str(i)) for i in range(50)],'two':[row('new')]}),'quota10')),50)
    def test_duplicates_rejected(self):
        with self.assertRaises(ValueError):select(bind({'one':[row('x'),row('x')]}))
    def test_overlap_returns_slots(self):
        rows=[row(str(i)) for i in range(50)]
        self.assertEqual(len(select(bind({'one':rows,'two':rows}),'quota10')),50)
    def test_binding(self):
        data=bind({'one':[row('x')]});data['branches']['one'][0]['case_id']='bad'
        with self.assertRaises(ValueError):select(data)
    def test_contamination(self):
        r=row('x');r['gold']=True
        with self.assertRaises(ValueError):select(bind({'one':[r]}))
    def test_invalid_scores(self):
        for score in (True,float('nan'),float('inf'),'1'):
            with self.assertRaises(ValueError):select(bind({'one':[row('x',score)]}))
    def test_lead_binding(self):
        r=row('x');r['channels']['dense_passage']['case_id']='other'
        with self.assertRaises(ValueError):select(bind({'one':[r]}))
    def test_unknown_channel(self):
        r=row('x');r['channels']['verdict']={}
        with self.assertRaises(ValueError):select(bind({'one':[r]}))
    def test_missing(self):
        with self.assertRaises(ValueError):select(bind({'one':None}))
    def test_determinism_no_mutation(self):
        data=bind({'one':[row('z'),row('a')],'two':[row('a'),row('z')]});before=deepcopy(data)
        self.assertEqual(select(data),['a','z']);self.assertEqual(select(data),select(data));self.assertEqual(data,before)
    def test_all_methods_deterministic_and_immutable(self):
        data=bind({'one':[row(str(i)) for i in range(30)],'two':[row(str(i)) for i in range(20,50)]});before=deepcopy(data)
        for method in ('baseline','rrf_k20','quota10','protect5_agreement'):
            self.assertEqual(select(data,method),select(data,method));self.assertEqual(data,before)
    def test_nested_labels_and_usage_rejected(self):
        for key in ('gold','verdict','cost_usd','review_result'):
            r=row('x');r['channels']['dense_passage'][key]=1
            with self.assertRaises(ValueError):select(bind({'one':[r]}))
    def test_invalid_rank_and_span(self):
        for key,value in [('rank',0),('rank',True),('span_bytes',[3,2]),('source_hash','invalid')]:
            r=row('x');r['channels']['dense_passage'][key]=value
            with self.assertRaises(ValueError):select(bind({'one':[r]}))
    def test_lead_dedup_preserves_distinct_sources(self):
        from pipeline_v2.experiments.context_manager_v2.dual_search import _add_lead
        leads={}
        def add(case,span,channel):
            lead={'case_id':case,'source_hash':'f'*64,'span_bytes':span,'rank':1,'score':1.,'open_ref':{'case_id':case,'source_hash':'f'*64,'passage_ids':['same-text']}}
            _add_lead(leads,case,lead,'one',channel)
        add('first',[0,2],'passage_bm25');add('first',[0,2],'dense_passage')
        self.assertEqual(len(leads),1);self.assertEqual(len(next(iter(leads.values()))['origins']),2)
        add('other',[0,2],'dense_passage');add('first',[2,4],'dense_passage')
        self.assertEqual(len(leads),3)
