"""Grant and exact-parent safety checks; no network or provider execution."""
from copy import deepcopy
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from pipeline_v2.experiments.cm4_citation_p3 import budget_continuation as b, continuation as c

ROOT=Path(__file__).resolve().parents[4]
GRANT=ROOT/'pipeline_v2/reviews/cm4_citation_completion_20261128/allowance.json'


class BudgetContinuationTests(unittest.TestCase):
    def test_allowance_is_finite_and_cannot_silently_expand_or_change_policy(self):
        valid=b.load_allowance(GRANT)
        with TemporaryDirectory()as temp:
            path=Path(temp)/'allowance.json'
            for group,key,value in [('controller_budget','max_requests',1201),
                    ('controller_budget','max_output_tokens',2048),('controller_budget','max_retries',1),
                    ('embedding_budget','max_requests',33),('reranker_budget','max_reserved_tokens',78643201),
                    ('controller_budget','max_actions',True)]:
                bad=deepcopy(valid);bad[group][key]=value;path.write_text(json.dumps(bad),encoding='utf-8')
                with self.subTest(group=group,key=key),self.assertRaises(RuntimeError):b.load_allowance(path)
            bad=deepcopy(valid);bad['authorization']['scope']='all queries';path.write_text(json.dumps(bad),encoding='utf-8')
            with self.assertRaises(RuntimeError):b.load_allowance(path)

    def test_parent_and_combined_caps_preserve_charged_usage(self):
        m,spec,events,inherited,pins,receipt=b.validate_parent(ROOT,ROOT/'cache/c3c2')
        profile=b.profile_from_allowance(b.load_allowance(GRANT),inherited,receipt)
        self.assertEqual(profile['controller'],{'max_requests':1329,'max_actions':1324,
            'max_input_tokens':10827749,'max_total_tokens':12076464,
            'max_payload_tokens':8500,'max_output_tokens':1024,'max_retries':0})
        self.assertEqual(profile['embedding'],{'max_requests':36,'max_input_tokens':262483})
        self.assertEqual(profile['reranker'],{'max_requests':36,'max_reserved_tokens':80748544})
        self.assertEqual(events[-2]['kind'],'action_result')
        self.assertEqual(receipt['seq'],505)
        self.assertEqual(profile['authorization_kind'],'budget_grant')
        self.assertTrue(profile['identical_snapshots'])
        self.assertIn(str(ROOT/'cache/c3c2/manifest.json'),pins)

    def test_wrong_parent_and_mutated_terminal_or_unknown_receipt_rejected(self):
        with self.assertRaises(RuntimeError):b.validate_parent(ROOT,ROOT/'cache/c3full')
        spec=c.read(next((ROOT/'cache/c3c2/jobs').glob('*/spec.json')))
        original=c.read_events(Path(spec['job_dir'])/'session/events.sqlite3')
        for mutation in ('reason','detail','unknown','pending','length'):
            events=deepcopy(original)
            if mutation=='reason':events[-1]['final']['stop_reason']='failure'
            elif mutation=='detail':events[-1]['final']['stop_detail']='other'
            elif mutation=='unknown':events[-4]['status']='unknown';events[-4]['input_tokens']=None
            elif mutation=='pending':events.pop(-2)
            else:events[-4]['status']='error';events[-4]['error']='modal_incomplete_generation'
            with self.subTest(mutation=mutation),patch.object(c,'read_events',return_value=events):
                with self.assertRaises(RuntimeError):b.validate_parent(ROOT,ROOT/'cache/c3c2')


if __name__=='__main__':unittest.main()
