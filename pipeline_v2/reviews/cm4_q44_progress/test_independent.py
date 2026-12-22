"""Independent offline acceptance tests; no runtime or provider imports."""
import copy
import dataclasses
import json
from pathlib import Path
import sys
import unittest
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_q44_progress.detector import Observation,Detector,ActionBaseline,adapt

def observation(**kw):
    values=dict(session_id='session-one',need_id='need-one',candidate_case_id='candidate-one',ordinal=1,action='read_case_passages',target='target-one',visible='source:span0-8',permissions=(),grants=(),new_bytes=0,proven_bytes=8,canonical_progress=False,missing_proof=0)
    values.update(kw)
    return Observation(**values)

def run(observations):
    detector=Detector(3)
    return [detector.update(o) for o in observations]

def warm(**kw):
    return [observation(ordinal=i,**kw) for i in range(1,5)]

class IndependentTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        path=ROOT/'pipeline_v2/reviews/cm4_q42_review_loop_audit/TIMELINE.jsonl'
        cls.rows=[json.loads(s) for s in path.read_text(encoding='utf8').splitlines()]

    def test_single_navigation_or_zero_bytes_never_enough(self):
        self.assertFalse(run([observation(action='open_candidate_passages',proven_bytes=0)])[0]['warning'])
        self.assertFalse(run([observation()])[0]['warning'])

    def test_stable_repeated_read_alerts_after_threshold(self):
        result=run(warm())
        self.assertFalse(result[2]['warning'])
        self.assertTrue(result[3]['warning'])

    def test_finite_target_rotation_eventually_detected(self):
        result=run([observation(ordinal=i,target='target-'+str(i%2)) for i in range(1,21)])
        self.assertTrue(any(r['warning'] for r in result))
        self.assertFalse(result[1]['warning'])

    def test_new_target_protected(self):
        result=run(warm()+[observation(ordinal=5,target='new-canonical-target')])
        self.assertFalse(result[-1]['warning'])

    def test_first_lost_context_reacquisition_protected(self):
        result=run(warm()+[observation(ordinal=5,visible='other-source:span40-48'),observation(ordinal=6)])
        self.assertFalse(result[-1]['warning'])
        self.assertIn('FIRST_CONTEXT_REACQUISITION',result[-1]['reason_codes'])

    def test_new_grant_protected(self):
        result=run(warm()+[observation(ordinal=5,grants=('grant:source-span',),grants_observed=True)])
        self.assertFalse(result[-1]['warning'])
        self.assertIn('NEW_GRANT',result[-1]['reason_codes'])

    def test_revoked_then_regranted_protected(self):
        obs=[observation(ordinal=1,grants=('grant',),grants_observed=True)]
        obs += [observation(ordinal=i,grants=(),grants_observed=True) for i in range(2,6)]
        obs += [observation(ordinal=6,grants=('grant',),grants_observed=True)]
        result=run(obs)
        self.assertTrue(result[-2]['warning'])
        self.assertFalse(result[-1]['warning'])

    def test_new_cite_authority_protected(self):
        result=run(warm()+[observation(ordinal=5,permissions=('cite:source-role',))])
        self.assertFalse(result[-1]['warning'])

    def test_coverage_or_conclusion_progress_protected(self):
        for change in (dict(new_bytes=1),dict(canonical_progress=True)):
            self.assertFalse(run(warm()+[observation(ordinal=5,**change)])[-1]['warning'])

    def test_unknown_exact_proof_does_not_warn(self):
        self.assertFalse(any(r['warning'] for r in run([observation(ordinal=i,proven_bytes=0,missing_proof=1) for i in range(1,12)])))

    def test_partial_proof_warning_retains_unknown(self):
        result=run(warm(missing_proof=1))[-1]
        self.assertEqual(result['assessment'],'UNKNOWN_SEMANTIC_UTILITY')
        self.assertEqual(result['missing_proof_records'],1)

    def test_session_need_candidate_isolated(self):
        for field in ('session_id','need_id','candidate_case_id'):
            update={field:'different-scope'}
            self.assertFalse(run(warm()+[observation(ordinal=5,**update)])[-1]['warning'])

    def test_order_rejected_across_candidate_scope(self):
        detector=Detector()
        detector.update(observation(ordinal=2))
        with self.assertRaises(ValueError): detector.update(observation(ordinal=1,candidate_case_id='different-candidate'))

    def test_alias_rotation_same_canonical_target(self):
        original=self.rows[0]
        for index,raw in enumerate(self.rows):
            if any(o.get('canonical_ref') for o in raw.get('reading_options',[])):
                original=raw;break
        row=copy.deepcopy(original);option=next(o for o in row['reading_options'] if o.get('canonical_ref'))
        row['action']={'action':'read_query_citation_context','args':{'target_ref':option['wire_ref']}}
        before=adapt(row)
        for item in row['reading_options']:
            if item['wire_ref']==option['wire_ref']: item['wire_ref']='wire-rotated'
        row['action']['args']['target_ref']='wire-rotated'
        self.assertEqual(before,adapt(row))

    def test_forbidden_future_fields_never_read(self):
        forbidden={'next_action','final_verdict','terminal_reason','remaining_steps','complete'}
        class Poison(dict):
            def get(self,key,default=None):
                if key in forbidden: raise AssertionError('future field read: '+key)
                return super().get(key,default)
            def __getitem__(self,key):
                if key in forbidden: raise AssertionError('future field read: '+key)
                return super().__getitem__(key)
        for row in self.rows: adapt(Poison(row))

    def test_mutated_future_and_suffix_do_not_change_prefix(self):
        expected=run([adapt(r) for r in self.rows[:25]])
        changed=copy.deepcopy(self.rows)
        for row in changed:
            row.update(next_action={'action':'future-label'},final_verdict=True,remaining_steps=-999,terminal_reason='future reason',complete=True)
        changed[25:]=list(reversed(changed[25:]))
        self.assertEqual(expected,run([adapt(r) for r in changed[:25]]))

    def test_every_session_prefix_invariant(self):
        sessions={}
        for row in self.rows: sessions.setdefault(row['session_id'],[]).append(adapt(row))
        checked=0
        for observations in sessions.values():
            full=run(observations)
            for length in range(1,len(observations)+1):
                self.assertEqual(full[:length],run(observations[:length]));checked+=1
        self.assertEqual(checked,270)

    def test_replay_deterministic_and_input_not_mutated(self):
        data=copy.deepcopy(self.rows); before=copy.deepcopy(data)
        self.assertEqual(run([adapt(r) for r in data]),run([adapt(r) for r in data]))
        self.assertEqual(data,before)

    def test_declared_baseline_counts_action_only(self):
        baseline=ActionBaseline(3)
        results=[baseline.update(observation(ordinal=i,target='different-'+str(i),new_bytes=20)) for i in range(1,4)]
        self.assertTrue(results[-1]['warning'])

if __name__=='__main__': unittest.main(verbosity=2)
