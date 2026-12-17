"""Run unchanged response recovery tests under a short synthetic temp root."""
import argparse
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory as RealTemporaryDirectory
import unittest
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.cm4_local_runtime.tests import test_response_schema_recovery as target
from pipeline_v2.experiments.cm4_local_runtime.tests import test_migration as migration_fixtures


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--temp-root', type=Path, required=True,
                        help='Dedicated empty short directory for synthetic fixtures only')
    args = parser.parse_args()
    SHORT = args.temp_root.resolve()
    existed = SHORT.exists()
    SHORT.mkdir(exist_ok=True)
    if any(SHORT.iterdir()):
        raise RuntimeError('Short temp root must be empty before test')
    factory = lambda *a, **kw: RealTemporaryDirectory(*a, dir=SHORT, **{k:v for k,v in kw.items() if k != 'dir'})
    suite = unittest.defaultTestLoader.loadTestsFromModule(target)
    with patch.object(target, 'TemporaryDirectory', factory), patch.object(migration_fixtures, 'TemporaryDirectory', factory):
        result = unittest.TextTestRunner(verbosity=2).run(suite)
    leftovers = [p.name for p in SHORT.iterdir()]
    if not leftovers and not existed:
        SHORT.rmdir()
    Path(__file__).with_name('RECOVERY_FIXTURE_RESULTS.json').write_text(json.dumps({
        'tests_run': result.testsRun,
        'failures': [str(x[0]) + '\n' + x[1] for x in result.failures],
        'errors': [str(x[0]) + '\n' + x[1] for x in result.errors],
        'skipped': [str(x[0]) + ': ' + x[1] for x in result.skipped],
        'success': result.wasSuccessful(),
        'temp_root': str(SHORT),
        'leftover_fixture_directories': leftovers,
        'old_tests_modified': False,
    }, indent=2) + '\n', encoding='utf-8')
    return 0 if result.wasSuccessful() and not leftovers else 1


if __name__ == '__main__':
    raise SystemExit(main())
