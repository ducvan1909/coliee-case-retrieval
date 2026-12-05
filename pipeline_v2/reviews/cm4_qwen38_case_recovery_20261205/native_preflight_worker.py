"""Local isolated worker shim: real worker entrypoint with provider lookup forbidden."""
from pathlib import Path
import sys
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

if __name__ == '__main__':
    import modal
    from pipeline_v2.experiments.cm4_modal_runtime.worker import main
    with patch.object(modal.Cls, 'from_name', side_effect=AssertionError('Provider lookup forbidden')), \
         patch.object(modal.Function, 'from_name', side_effect=AssertionError('Provider lookup forbidden')), \
         patch.object(modal.FunctionCall, 'from_id', side_effect=AssertionError('Provider collection forbidden')):
        main()
