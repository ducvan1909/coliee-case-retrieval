"""Scripted real-engine reply/action/next-request regression, without providers."""
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.experiments.context_manager_v2.tests import test_engine


class MigrationEngineSequenceTests(unittest.TestCase):
    def test_successful_action_then_nonadmitting_preview_survives_reopen(self):
        fixture = test_engine.EngineTests()
        with TemporaryDirectory(dir='cache') as directory:
            engine, _ = fixture.make(Path(directory))
            engine.step(lambda packet: fixture.action(packet, 'search_cases_by_issue'))
            state = engine.state()
            self.assertEqual(state.last_receipt['status'], 'success')
            self.assertEqual(state.usage()['requests'], 1)
            self.assertEqual(state.usage()['actions'], 1)
            before = state.usage()
            preview = engine.prepare(admit=False)
            count = len(engine.events())
            reopened, _ = fixture.make(Path(directory))
            again = reopened.prepare(admit=False)
            self.assertEqual(preview['manifest']['request_id'], again['manifest']['request_id'])
            self.assertEqual(preview['payload'], again['payload'])
            self.assertEqual(reopened.state().usage(), before)
            self.assertEqual(len(reopened.events()), count)
            self.assertFalse(reopened.state().in_flight)


if __name__ == '__main__':
    unittest.main()
