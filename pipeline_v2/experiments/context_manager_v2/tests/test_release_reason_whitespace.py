"""Regression for the real request 74 release-reason schema rejection."""
import unittest

from jsonschema import Draft202012Validator
from jsonschema.exceptions import ValidationError

from pipeline_v2.experiments.context_manager_v2 import evidence_packet, grammar_compat


REQUEST_KEY = '5c4d3e686969d29acd26'
REQUEST_74_ACTION = {
    'action': 'release_requested_evidence',
    'args': {
        'request_key': REQUEST_KEY,
        'reason': (
            'Visible excerpts show candidate 098353.txt discusses cross-examination principles '
            'but does not contain the specific 4-point list or Teitelbaum quote from query '
        ),
    },
}

# This is the release branch projected in request 74. The model response passed
# this schema, then the host-side grammar compatibility check rejected its
# trailing whitespace.
REQUEST_74_SCHEMA = {
    'additionalProperties': False,
    'properties': {
        'action': {'const': 'release_requested_evidence'},
        'args': {
            'additionalProperties': False,
            'properties': {
                'reason': {'maxLength': 160, 'minLength': 4, 'type': 'string'},
                'request_key': {'enum': [REQUEST_KEY], 'type': 'string'},
            },
            'required': ['request_key', 'reason'],
            'type': 'object',
        },
    },
    'required': ['action', 'args'],
    'type': 'object',
}


class ReleaseReasonWhitespaceTests(unittest.TestCase):
    def test_actual_request_74_response_passes_host_and_releases_pending_scope(self):
        action = REQUEST_74_ACTION
        raw_reason = action['args']['reason']
        self.assertEqual(len(raw_reason), 160)
        self.assertTrue(raw_reason.endswith(' '))
        Draft202012Validator(REQUEST_74_SCHEMA).validate(action)

        grammar_compat.check_reason(action)
        packet = {'revision': 1, 'read_requests': [
            {'request_key': REQUEST_KEY, 'status': 'pending'}
        ]}
        evidence_packet.release(packet, [action['args']])

        self.assertEqual(packet['read_requests'][0]['status'], 'released')
        self.assertEqual(packet['read_requests'][0]['resolution_reason'], raw_reason)
        self.assertEqual(packet['revision'], 2)

    def test_boundary_whitespace_is_allowed_when_raw_and_trimmed_lengths_fit(self):
        for reason in ('    valid reason', 'valid reason   ', '  valid reason  '):
            with self.subTest(reason=reason):
                grammar_compat.check_reason({
                    'action': 'release_requested_evidence', 'args': {'reason': reason}
                })

        grammar_compat.check_reason({
            'action': 'release_requested_evidence', 'args': {'reason': 'x' * 160}
        })
        grammar_compat.check_reason({
            'action': 'release_requested_evidence', 'args': {'reason': '  ' + 'x' * 156 + '  '}
        })

    def test_invalid_raw_or_trimmed_lengths_and_types_are_rejected(self):
        for reason in ('   ', '  abc ', 'x' * 161, '  ' + 'x' * 157 + '  ', None, 42):
            with self.subTest(reason=reason), self.assertRaises(ValidationError):
                grammar_compat.check_reason({
                    'action': 'release_requested_evidence', 'args': {'reason': reason}
                })


if __name__ == '__main__':
    unittest.main()
