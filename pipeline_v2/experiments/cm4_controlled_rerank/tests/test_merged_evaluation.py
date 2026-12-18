"""Complete merge evaluator checks before label access."""
import copy,unittest
from pathlib import Path
from unittest.mock import patch
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import read,logical_id
from pipeline_v2.experiments.cm4_controlled_rerank.evaluation import evaluate_complete_receipts
ROOT=Path(__file__).resolve().parents[4]
class MergedEvaluationTests(unittest.TestCase):
    def fixture(self):
        b=read(ROOT/'pipeline_v2/reviews/cm4_quality_r2_7c/fixtures/bundle.json');receipts={}
        for i,a in enumerate(b['arms']):
            a.update(new_mapping_status='VERIFIED_PRE_SEND',original_preparation_binding='1'*64,admission_sha256='2'*64)
            ident=logical_id(a,b['scorer'])
            receipts[ident]=dict(logical_id=ident,attempt_id=f'{i+1000:032x}',mode='mock',call_id='mock-'+str(i),model=b['scorer']['model'],revision=b['scorer']['revision'],scores=b['mock_plan'][a['variant']]['scores'],pair_tokens=a['pair_tokens'],input_tokens=sum(a['pair_tokens']),output_tokens=0)
        return b,receipts
    def test_missing_result_blocks_before_gold(self):
        b,r=self.fixture();r.pop(next(iter(r)))
        with patch('pipeline_v2.experiments.cm4_controlled_rerank.evaluation._evaluate_available',side_effect=AssertionError('gold stage')):
            with self.assertRaises(ValueError):evaluate_complete_receipts(b,r,'3'*64,{},Path('missing-gold'))
    def test_null_lineage_and_reused_call_block_before_gold(self):
        for mutation in ('lineage','call'):
            b,r=self.fixture()
            if mutation=='lineage':b['arms'][0]['original_preparation_binding']=None
            else:
                ids=list(r);r[ids[1]]['call_id']=r[ids[0]]['call_id']
            with patch('pipeline_v2.experiments.cm4_controlled_rerank.evaluation._evaluate_available',side_effect=AssertionError('gold stage')):
                with self.assertRaises(ValueError):evaluate_complete_receipts(b,r,'3'*64,{},Path('missing-gold'))
    def test_complete_mock_metrics(self):
        b,r=self.fixture()
        actual=evaluate_complete_receipts(b,r,'3'*64,{},ROOT/'pipeline_v2/reviews/cm4_quality_r2_7c/fixtures/gold.json')
        self.assertTrue(actual['merged_complete']);self.assertFalse(actual['cohorts'][0]['eligible_quality_gain'])
        self.assertAlmostEqual(actual['cohorts'][0]['variant_recall_micro'],2/3)
if __name__=='__main__':unittest.main()
