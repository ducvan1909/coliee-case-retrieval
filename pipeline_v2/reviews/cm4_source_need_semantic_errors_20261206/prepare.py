"""Prepare bounded native Qwen3.8 probes; no model calls."""
from pathlib import Path
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from pipeline_v2.experiments.cm4_source_need_decision import experiment

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    experiment.prepare(ROOT,read_json(OUT/'packets.json'),
        read_json(ROOT/'pipeline_v2/reviews/cm4_need_diagnostic_20261205/CONFIGURATION.json'),
        'source-need-semantic-errors-qwen38-20261206-01',OUT)
    print('LOCAL_PREPARED_NO_RPC',flush=True)


if __name__=='__main__':main()
