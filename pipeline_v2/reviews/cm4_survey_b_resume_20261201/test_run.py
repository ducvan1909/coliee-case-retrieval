from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase,main
from unittest.mock import patch

from . import run


class OperatorTests(TestCase):
    def test_duplicate_admission_does_not_contact_rpc(self):
        with TemporaryDirectory()as d:
            path=Path(d);(path/'admission.json').write_text('{}')
            with patch.object(run,'HOME',path),patch.object(run,'client',side_effect=AssertionError('No RPC')):
                with self.assertRaisesRegex(RuntimeError,'Already admitted'):run.submit()

    def test_missing_saved_terminal_never_opens_gold_or_remote_volume(self):
        with TemporaryDirectory()as d,patch.object(run,'HOME',Path(d)),patch.object(run,'check',return_value={}),\
                patch.object(run,'client',side_effect=AssertionError('No RPC')):
            with self.assertRaises(FileNotFoundError):run.evaluate()

    def test_generation_inventory_rejects_missing_seals_or_unknown_publication(self):
        class Volume:
            def __init__(self,names):self.names=names
            def iterdir(self,path):return [SimpleNamespace(path=path+'/'+name)for name in self.names]
        valid=['00000000000000000001.json','00000000000000000001.sha256']
        self.assertEqual(run.generation_names(Volume(valid)),valid[:1])
        for names in (valid[:1],valid+['latest.json'],[v.replace('01','02')for v in valid]):
            with self.assertRaises(ValueError):run.generation_names(Volume(names))

    def test_bounded_read_refuses_truncated_or_oversized_export_without_writes(self):
        volume=SimpleNamespace(read_file=lambda path:iter((b'123',b'456')))
        with self.assertRaises(ValueError):run.read_bounded(volume,'source',5)
        self.assertEqual(run.read_bounded(volume,'source',6),b'123456')


if __name__=='__main__':main()
