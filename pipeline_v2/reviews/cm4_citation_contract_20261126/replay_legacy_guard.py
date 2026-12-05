"""Run the historical differential without writing historical report files."""
import importlib.util
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
SOURCE = ROOT / 'pipeline_v2/reviews/cm4_progress_guard_20261126/benchmark_guard.py'
spec = importlib.util.spec_from_file_location('citation_legacy_guard_regression', SOURCE)
module = importlib.util.module_from_spec(spec)
spec.loader.exec_module(module)
# Resolve the baseline modules before redirecting every result path.
baseline = {name: module.old_module(name) for name in ('live', 'query_review')}
module.old_module = baseline.__getitem__
module.OUT = Path(__file__).resolve().parent
module.differential()
