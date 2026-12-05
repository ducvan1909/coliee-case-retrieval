"""Multi-window selection must stay within its deterministic priority group."""
import unittest

from pipeline_v2.experiments.context_manager_v2.survey_packet import eligible_followers


class SurveyPacketTests(unittest.TestCase):
    def row(self, name, score, group):
        return {'unit_handle': name, 'score': score, 'group_ordinal': group, 'span_bytes': [0, 1]}

    def test_packet_caps_followers_and_keeps_same_mechanical_score(self):
        first = self.row('p1', 4, 0)
        ordered = [first, self.row('p2', 4, 0), self.row('p3', 4, 1), self.row('p4', 3, 0)]
        self.assertEqual([row['unit_handle'] for row in eligible_followers(
            ordered, first, mode='mechanical_priority_v1', max_windows=2)], ['p2'])

    def test_local_mode_also_respects_group_membership(self):
        first = self.row('p1', 4, 0)
        ordered = [first, self.row('p2', 4, 0), self.row('p3', 4, 1), self.row('p4', 4, 0)]
        self.assertEqual([row['unit_handle'] for row in eligible_followers(
            ordered, first, mode='mechanical_need_local_v1', max_windows=4)], ['p2'])

    def test_single_window_mode_does_not_look_ahead(self):
        first = self.row('p1', 4, 0)
        self.assertEqual(eligible_followers([first, self.row('p2', 4, 0)], first,
                                            mode='mechanical_priority_v1', max_windows=1), [])


if __name__ == '__main__':
    unittest.main()
