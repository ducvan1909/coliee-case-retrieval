"""Independent Q4.4b fixtures; historical replay tests require explicit post-freeze opt-in."""
import copy,json,os,sys,unittest
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_q44b_cycles.detector import Observation,Detector,adapt

def obs(**changes):
    values=dict(session_id='session-one',need_id='need-one',candidate_case_id='candidate-one',ordinal=1,action='read_query_citation_context',target='sourcehash:0:8',visible='sourcehash:0:8',subjects=('query-case:sourcehash',),proven_bytes=8)
    values.update(changes);return Observation(**values)

def replay(items):
    detector=Detector();return [detector.update(item) for item in items]

def row_fixture():
    return dict(session_id='session-one',need_id='need-one',candidate_case_id='candidate-one',ordinal=1,action={'action':'read_query_citation_context','args':{'target_ref':'wire-one'}},visible_proven_intervals={json.dumps(['case-one','hash-one','excerpt']):[[0,8]]},reading_options=[dict(wire_ref='wire-one',canonical_ref='target-one',case_id='case-one',source_hash='hash-one',span_bytes=[0,8])],cite_permissions=[],content_new_bytes_ignoring_rights=0,new_visible_proven_bytes=0,missing_proof_records=0,canonical_progress={})

class FixtureTests(unittest.TestCase):
    def test_period_two_targets_with_rotating_old_menu(self):
        results=replay([obs(ordinal=i,target=str(i%2),visible='span'+str(i%2),menu=('menu'+str(i%2),)) for i in range(1,9)])
        self.assertFalse(results[2]['warning']);self.assertTrue(results[3]['warning']);self.assertEqual(results[3]['period'],2)

    def test_period_three_targets(self):
        results=replay([obs(ordinal=i,target=str(i%3),visible='span'+str(i%3),menu=('menu'+str(i%3),)) for i in range(1,10)])
        self.assertFalse(results[4]['warning']);self.assertTrue(results[5]['warning']);self.assertEqual(results[5]['period'],3)

    def test_aliases_with_same_bound_source_span(self):
        first=row_fixture();second=copy.deepcopy(first)
        second['action']['args']['target_ref']='new-wire'
        second['reading_options'][0].update(wire_ref='new-wire',canonical_ref='new-canonical-name')
        self.assertEqual(adapt(first),adapt(second))

    def test_span_segmentation_union(self):
        first=row_fixture();second=copy.deepcopy(first)
        key=next(iter(first['visible_proven_intervals']))
        second['visible_proven_intervals'][key]=[[0,4],[4,8],[1,3]]
        self.assertEqual(adapt(first),adapt(second))

    def test_unknown_rights_remain_suspicion(self):
        result=replay([obs(ordinal=1),obs(ordinal=2)])[-1]
        self.assertTrue(result['warning']);self.assertEqual(result['classification'],'SUSPECTED_CYCLE')

    def test_last_rights_proof_cannot_upgrade_earlier_unknown(self):
        result=replay([obs(ordinal=1),obs(ordinal=2,rights_proof='VERIFIED_UNCHANGED',channels_complete=True)])[-1]
        self.assertEqual(result['classification'],'SUSPECTED_CYCLE')

    def test_earlier_partial_proof_cannot_be_upgraded(self):
        result=replay([obs(ordinal=1,rights_proof='VERIFIED_UNCHANGED',channels_complete=True,missing_proof=1),obs(ordinal=2,rights_proof='VERIFIED_UNCHANGED',channels_complete=True)])[-1]
        self.assertEqual(result['classification'],'SUSPECTED_CYCLE')

    def test_complete_explicit_cycle_proof_is_bounded(self):
        result=replay([obs(ordinal=1,rights_proof='VERIFIED_UNCHANGED',channels_complete=True),obs(ordinal=2,rights_proof='VERIFIED_UNCHANGED',channels_complete=True)])[-1]
        self.assertEqual(result['classification'],'PROVEN_MEASURED_STASIS')
        self.assertEqual(result['semantic_utility'],'UNKNOWN')

    def test_verified_new_grant_breaks_cycle(self):
        result=replay([obs(ordinal=1),obs(ordinal=2),obs(ordinal=3,grant_event_id='grant-event-one',grant_proof='VERIFIED')])[-1]
        self.assertFalse(result['warning']);self.assertIn('VERIFIED_DURABLE_GRANT_EVENT',result['reasons'])

    def test_legitimate_regrant_new_event_same_authority(self):
        items=[obs(ordinal=1,grant_event_id='grant-event-one',grant_proof='VERIFIED')]
        items.extend(obs(ordinal=i) for i in range(2,5))
        items.append(obs(ordinal=5,grant_event_id='regrant-event-two',grant_proof='VERIFIED'))
        self.assertFalse(replay(items)[-1]['warning'])

    def test_duplicate_same_grant_event_not_infinite_progress(self):
        results=replay([obs(ordinal=i,grant_event_id='same-event',grant_proof='VERIFIED') for i in range(1,6)])
        self.assertTrue(results[-1]['warning'])

    def test_menu_return_is_not_durable_regrant(self):
        results=replay([obs(ordinal=i,menu=(str(i%2),)) for i in range(1,7)])
        self.assertTrue(results[-1]['warning']);self.assertEqual(results[-1]['durable_grant'],'UNKNOWN')

    def test_evidence_leaves_then_needed_reacquisition(self):
        results=replay([obs(ordinal=1),obs(ordinal=2,visible='other'),obs(ordinal=3,necessary_reacquisition=True),obs(ordinal=4)])
        self.assertFalse(results[2]['warning']);self.assertIn('NECESSARY_REACQUISITION',results[2]['reasons'])

    def test_new_content_display_and_conclusion_separate_reset(self):
        for changes in (dict(new_content_bytes=2),dict(new_display_bytes=2),dict(canonical_progress=True)):
            self.assertFalse(replay([obs(ordinal=1),obs(ordinal=2),obs(ordinal=3,**changes)])[-1]['warning'])

    def test_subject_source_and_scope_change_protect(self):
        for changes in (dict(subjects=('another-case:another-hash',)),dict(session_id='another-session'),dict(need_id='another-need'),dict(candidate_case_id='another-candidate')):
            self.assertFalse(replay([obs(ordinal=1),obs(ordinal=2),obs(ordinal=3,**changes)])[-1]['warning'])

    def test_no_single_step_or_navigation_warning(self):
        self.assertFalse(replay([obs()])[0]['warning'])
        self.assertFalse(replay([obs(ordinal=i,action='open_candidate_passages') for i in range(1,9)])[-1]['warning'])

    def test_no_exact_proof_retains_unknown(self):
        self.assertFalse(any(p['warning'] for p in replay([obs(ordinal=i,proven_bytes=0,missing_proof=1) for i in range(1,9)])))

    def test_chronology_rejected_across_subject_scope(self):
        detector=Detector();detector.update(obs(ordinal=2))
        with self.assertRaises(ValueError):detector.update(obs(ordinal=1,subjects=('different-subject',)))

    def test_future_fields_not_read_and_fake_grants_not_trusted(self):
        forbidden={'next_action','complete','final_verdict','remaining_steps','terminal_reason','grant_event_id','grant_proof','rights_proof'}
        class Poison(dict):
            def get(self,key,default=None):
                if key in forbidden:raise AssertionError('disallowed field '+key)
                return super().get(key,default)
            def __getitem__(self,key):
                if key in forbidden:raise AssertionError('disallowed field '+key)
                return super().__getitem__(key)
        self.assertEqual(adapt(row_fixture()),adapt(Poison(row_fixture())))
        self.assertEqual(adapt(row_fixture()).grant_proof,'UNKNOWN')

    def test_fixture_prefix_invariance_and_nonmutation(self):
        items=[obs(ordinal=i,target=str(i%3),visible='span'+str(i%3),menu=(str(i%3),)) for i in range(1,19)]
        before=copy.deepcopy(items);full=replay(items)
        for n in range(1,len(items)+1):self.assertEqual(full[:n],replay(items[:n]))
        self.assertEqual(items,before);self.assertEqual(full,replay(items))

@unittest.skipUnless(os.environ.get('Q44B_HISTORICAL')=='1','historical prediction is forbidden before code/config freeze')
class HistoricalTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.rows=[json.loads(s) for s in (ROOT/'pipeline_v2/reviews/cm4_q42_review_loop_audit/TIMELINE.jsonl').read_text(encoding='utf8').splitlines()]

    def test_all_270_prefixes(self):
        items=[adapt(row) for row in self.rows];full=replay(items)
        for n in range(1,len(items)+1):self.assertEqual(full[:n],replay(items[:n]))

    def test_mutate_future_and_metadata(self):
        original=replay([adapt(row) for row in self.rows]);changed=copy.deepcopy(self.rows)
        for row in changed:row.update(next_action={'action':'arbitrary-future'},complete=True,terminal_reason='future',final_verdict='future',remaining_steps=-99)
        self.assertEqual(original,replay([adapt(row) for row in changed]))
        changed[25:]=list(reversed(changed[25:]))
        self.assertEqual(original[:25],replay([adapt(row) for row in changed[:25]]))

if __name__=='__main__':unittest.main(verbosity=2)
