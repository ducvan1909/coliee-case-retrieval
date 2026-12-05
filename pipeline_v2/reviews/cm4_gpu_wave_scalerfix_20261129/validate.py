"""Reuse read-only wave checks, writing only to this scaler-fix review."""
from pathlib import Path
import sys
from pipeline_v2.reviews.cm4_gpu_wave_20261129 import validate as original


if __name__=='__main__':
    original.OUT=Path(__file__).resolve().parent
    if '--run-dir'not in sys.argv:
        sys.argv.extend(['--run-dir',str(original.ROOT/'cache/gw3')])
    original.main()
