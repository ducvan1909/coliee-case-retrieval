"""Reuse Q2.3b offline audits, writing only new Q2.3c evidence artifacts."""
import argparse
from pathlib import Path
import sys
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--main-root', type=Path, required=True)
    args = parser.parse_args()
    from pipeline_v2.reviews.cm4_quality_q2_3b import recovery_audit, shared_text_audit
    for module in (recovery_audit, shared_text_audit):
        with patch.object(module, 'HERE', HERE), patch.object(sys, 'argv', [module.__name__, '--main-root', str(args.main_root)]):
            module.main()


if __name__ == '__main__':
    main()
