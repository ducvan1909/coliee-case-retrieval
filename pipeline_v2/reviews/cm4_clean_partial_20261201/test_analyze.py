from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase,main

from .analyze import DIRECTORY,NAMES,verify,read_json
from pipeline_v2.experiments.cm4_citation_p3.evaluator import evaluate


class PartialEvaluationTests(TestCase):
    def test_partial_prediction_is_observed_not_final_and_keeps_full_gold_denominator(self):
        value=evaluate({'query_ids':['a.txt'],'arms':['native']},[{'query_id':'a.txt','arm':'native',
            'status':'partial','prediction':['wrong.txt'],'execution_kind':'model','cost':{}}],
            {'a.txt':['g1.txt','g2.txt']},mode='absolute')['arms']['native']
        self.assertIsNone(value['final_micro'])
        self.assertEqual(value['observed_metrics_full_denominator']['gold_denominator'],2)
        self.assertEqual(value['observed_metrics_full_denominator']['tp'],0)
        self.assertEqual(value['observed_metrics_full_denominator']['fp'],1)

    def test_actual_terminal_artifacts_bind_without_requiring_complete(self):
        inputs=DIRECTORY/'inputs';raw=read_json(inputs/'call-result.json')
        events,_,result,guard,_=verify(inputs,raw)
        self.assertEqual(events[-1]['seq'],2450);self.assertEqual(result['status'],'partial')
        self.assertFalse(result['whole_case_complete']);self.assertEqual(guard['usage']['actions'],608)
        bad=deepcopy(raw);bad['receipt']['call_id']='fc-foreign'
        with self.assertRaises(ValueError):verify(inputs,bad)


if __name__=='__main__':main()
