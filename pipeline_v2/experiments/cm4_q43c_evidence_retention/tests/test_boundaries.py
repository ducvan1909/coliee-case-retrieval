from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_q43_targeted_read.tests.test_targeted_read import fixture
from pipeline_v2.experiments.cm4_q43c_evidence_retention.__main__ import main
from pipeline_v2.experiments.cm4_q43c_evidence_retention.core import run


class BoundaryTests(unittest.TestCase):
    def saved_fixture(self, directory):
        request, sources = fixture('[1]\nRule [see footnote 1].\nFootnote\n1. Own note “quoted authority”.\n')
        rows = []
        for case, raw in sources.items():
            (directory / case).write_bytes(raw)
            rows.append(dict(case_id=case, path=case, sha256=sha256(raw).hexdigest()))
        (directory / 'request.json').write_text(json.dumps(request), encoding='utf-8')
        (directory / 'sources.json').write_text(json.dumps(dict(root=str(directory), files=rows)), encoding='utf-8')
        return dict(historical_revision='a4544ef', attempt_id=None, session_id=None, arm='C_RETAIN',
                    q43_request_path=str(directory / 'request.json'), q43_sources_path=str(directory / 'sources.json'))

    def test_quotation_fixture_is_structural_only_without_native_or_authority(self):
        with tempfile.TemporaryDirectory() as temporary:
            spec = self.saved_fixture(Path(temporary))
            result = run(spec)
            self.assertEqual(result['native']['status'], 'NOT_APPLICABLE_SYNTHETIC_FIXTURE')
            self.assertEqual(result['q43b_locator']['status'], 'FOUND')
            self.assertFalse(result['q43b_locator']['read_authority'])
            self.assertFalse(result['runtime_authority'])
            self.assertEqual(result['provider_inference_requests'], 0)

    def test_partial_authority_cannot_leak_the_full_body(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            spec = self.saved_fixture(directory)
            request, sources = fixture()
            request['grants'][0]['span_bytes'] = [0, request['marker']['span_bytes'][1]]
            for case, raw in sources.items():
                (directory / case).write_bytes(raw)
            inventory = dict(root=str(directory), files=[dict(case_id=case, path=case, sha256=sha256(raw).hexdigest()) for case, raw in sources.items()])
            (directory / 'sources.json').write_text(json.dumps(inventory), encoding='utf-8')
            (directory / 'request.json').write_text(json.dumps(request), encoding='utf-8')
            result = run(spec)
            self.assertEqual(result['q43_control']['stages']['AUTHORIZED'], 'NO_PERMISSION')
            self.assertIsNone(result['q43_control']['simulated_receipt'])
            self.assertNotIn('First v Second', json.dumps(result['q43_control']['model_payload']))

    def test_wrong_source_hash_fails_before_any_native_fixture(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            spec = self.saved_fixture(directory)
            (directory / '001001.txt').write_bytes(b'different bytes')
            with self.assertRaises(ValueError):
                run(spec)

    def test_cli_outside_scope_rejected_before_read(self):
        with tempfile.TemporaryDirectory() as temporary:
            output = Path(temporary) / 'result.json'
            with patch('pipeline_v2.experiments.cm4_q43c_evidence_retention.__main__.read', side_effect=AssertionError('read before guard')):
                with self.assertRaises(ValueError):
                    main(['run', '--spec', 'nonexistent.json', '--output', str(output)])
            self.assertFalse(output.exists())

    def test_unknown_arm_rejected_before_any_read(self):
        with self.assertRaises(ValueError):
            run(dict(arm='UNKNOWN'))
