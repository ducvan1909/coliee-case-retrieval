"""Inherited case identity and parent execution fences must fail closed."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_local_runtime import campaign, runner
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage


ROOT = Path(__file__).resolve().parents[4]


class CampaignHistoryTests(unittest.TestCase):
    def test_only_first_query_case_inherits_bound_history(self):
        history = {'source': 'sealed-parent', 'requests': 3}
        manifest = {'entry': {'acceptance_scope': 'full_case_v1'},
                    'helper_bindings': {'embedding': 'bound', 'reranker': 'bound'},
                    'historical_state_imported': True,
                    'history_source_sha256': fingerprint(history)}
        row = {'query_id': campaign.LOCKED_TEN[0], 'source_sha256': 'literal-source'}
        case_plan = {'query_id': row['query_id'], 'source_sha256': 'literal-source',
                     'acceptance_scope': 'full_case_v1', 'entry': manifest['entry'],
                     'helper_bindings': manifest['helper_bindings'], 'helpers_bound': True,
                     'fresh': False, 'inherited_state': True, 'history_source': history}
        campaign._check_case(manifest, row, case_plan)
        for replacement in ({'fresh': True, 'inherited_state': False},
                            {'history_source': {'requests': 0}},
                            {'history_source': None}):
            with self.subTest(replacement=replacement), self.assertRaises(ValueError):
                campaign._check_case(manifest, row, {**case_plan, **replacement})
        next_row = {**row, 'query_id': campaign.LOCKED_TEN[1]}
        with self.assertRaises(ValueError):
            campaign._check_case(manifest, next_row, {**case_plan, 'query_id': next_row['query_id']})
        campaign._check_case(manifest, next_row, {**case_plan, 'query_id': next_row['query_id'],
                                                'fresh': True, 'inherited_state': False,
                                                'history_source': None})

    def test_campaign_and_direct_case_execution_reject_fenced_parent(self):
        with TemporaryDirectory(dir=ROOT / 'cache') as temporary:
            parent = Path(temporary)
            storage.write(parent / 'CONTINUATION_TARGET.json', {'target_directory': 'child'})
            # No PLAN/CAMPAIGN exists: execution must reject the fence before any
            # plan loading, runtime initialization, admission or provider call.
            for resume in (False, True):
                with self.subTest(resume=resume), self.assertRaisesRegex(ValueError, 'continuation target'):
                    campaign.run_campaign(ROOT, parent, resume=resume)
            for mode in ('run', 'resume'):
                with self.subTest(mode=mode), self.assertRaisesRegex(ValueError, 'fenced'):
                    runner.execute(ROOT, parent / 'cases' / '01-query', mode=mode)

    def test_descriptor_for_another_target_is_rejected_before_preparation(self):
        with TemporaryDirectory(dir=ROOT / 'cache') as temporary:
            target = Path(temporary).resolve()
            storage.write(target / 'HISTORY_SOURCE.json', {
                'version': 'cm4-local-survey-span-recovery-v1',
                'query_id': campaign.LOCKED_TEN[0], 'target_directory': str(target / 'different'),
            })
            with self.assertRaisesRegex(ValueError, 'history source'):
                campaign._proposal(ROOT, target, None, None, None)


if __name__ == '__main__':
    unittest.main()
