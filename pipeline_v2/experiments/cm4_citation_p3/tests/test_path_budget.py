"""Windows path budget regressions retain full SHA identifiers and avoid providers."""
import json
import os
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from pipeline_v2.experiments.cm4_citation_p3 import path_budget,native_adapter,worker

ROOT=Path(__file__).resolve().parents[4]
OLD=ROOT/'cache/cm4-citation-p3-live-citation-065831-runtimefix-20261127/jobs'/('a'*64)/'native'


class WindowsPathBudgetTests(unittest.TestCase):
    def test_actual_266_character_reservation_path_is_rejected(self):
        reservation=OLD/'reranker'/('b'*64)/'budget_reservation.json'
        self.assertEqual(path_budget.path_units(reservation),266)
        with self.assertRaisesRegex(path_budget.PathBudgetError,'266 UTF-16 units'):
            path_budget.assert_paths([reservation],enforce=True)
        # New raw diagnostics also exceed MAX_PATH under the historical long root.
        with self.assertRaises(path_budget.PathBudgetError):
            path_budget.assert_native_paths(OLD,enforce=True)

    def test_short_namespace_preserves_full_ids_and_fits_all_known_paths(self):
        report=path_budget.assert_stage_paths(ROOT/'cache/p3c3',['a'*64],data_root=ROOT,enforce=True)
        self.assertEqual(report['violations'],0)
        self.assertLess(report['longest_file_units'],260)
        self.assertIn('a'*64,report['longest_file'])
        self.assertIn(path_budget.SHA,report['longest_file'])

    def test_utf16_and_directory_limits_are_counted(self):
        self.assertEqual(path_budget.path_units('G:/probe/😀.json'),len('G:\\probe\\😀.json'.encode('utf-16-le'))//2)
        directory='G:\\'+('d'*247)
        with self.assertRaisesRegex(path_budget.PathBudgetError,'directory'):
            path_budget.assert_paths([],directories=[directory],enforce=True)

    @unittest.skipUnless(os.name=='nt','Actual Windows launch guard')
    def test_adapter_and_worker_reject_before_launch_or_source_import(self):
        with TemporaryDirectory(prefix='p3t-',dir=ROOT/'cache') as temp:
            temp=Path(temp).resolve();assert temp.is_relative_to((ROOT/'cache').resolve())
            job=temp/('x'*110)/'native';spec=temp/'spec.json';spec.write_text(json.dumps({'job_dir':str(job)}))
            with patch.object(native_adapter.subprocess,'run') as launch:
                with self.assertRaises(path_budget.PathBudgetError):native_adapter.execute_spec(spec,'run')
                launch.assert_not_called()
            self.assertFalse(job.exists())
            with patch.object(worker,'_bootstrap') as bootstrap:
                with self.assertRaises(ValueError):worker._execute_spec({'job_dir':str(job)},'run')
                bootstrap.assert_not_called()

    def test_inspect_remains_available_for_old_long_layout(self):
        self.assertIsNone(worker._path_budget({'job_dir':str(OLD)},'inspect'))


if __name__=='__main__':unittest.main()
