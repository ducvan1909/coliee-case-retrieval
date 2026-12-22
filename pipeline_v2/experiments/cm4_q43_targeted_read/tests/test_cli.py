"""Exercise the offline file boundary without provider or runtime state."""
import json
from pathlib import Path
import tempfile
import unittest

from pipeline_v2.experiments.cm4_q43_targeted_read.__main__ import main
from pipeline_v2.experiments.cm4_q43_targeted_read.core import execute
from .test_targeted_read import fixture


class CliTests(unittest.TestCase):
    def inventory(self, directory):
        request, sources = fixture()
        rows = []
        from hashlib import sha256
        for case, raw in sources.items():
            (directory / case).write_bytes(raw)
            rows.append(dict(case_id=case, path=case, sha256=sha256(raw).hexdigest()))
        (directory / 'request.json').write_text(json.dumps(request), encoding='utf-8')
        (directory / 'sources.json').write_text(json.dumps(dict(root=str(directory), files=rows)), encoding='utf-8')
        return request, sources

    def test_cli_result_matches_api_and_cannot_overwrite_inputs_or_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            request, sources = self.inventory(directory)
            args = ['--input', str(directory / 'request.json'), '--sources', str(directory / 'sources.json'), '--output']
            output = directory / 'result.json'
            self.assertEqual(main(args + [str(output)]), 0)
            self.assertEqual(json.loads(output.read_text(encoding='utf-8')), execute(request, sources))
            for protected in [output, directory / 'request.json', directory / 'sources.json', directory / '001001.txt']:
                original = protected.read_bytes()
                with self.assertRaises(ValueError):
                    main(args + [str(protected)])
                self.assertEqual(protected.read_bytes(), original)

    def test_cli_rejects_wrong_source_hash_without_creating_output(self):
        with tempfile.TemporaryDirectory() as temporary:
            directory = Path(temporary)
            self.inventory(directory)
            (directory / '001001.txt').write_bytes(b'changed source')
            output = directory / 'result.json'
            with self.assertRaises(ValueError):
                main(['--input', str(directory / 'request.json'), '--sources', str(directory / 'sources.json'), '--output', str(output)])
            self.assertFalse(output.exists())
