"""Local-only package preparation using already bound Qwen3.8 deployment pins."""
from pathlib import Path
import json

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from pipeline_v2.experiments.cm4_source_need_decision import experiment

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    configuration=read_json(ROOT/'pipeline_v2/reviews/cm4_need_diagnostic_20261205/CONFIGURATION.json')
    packets=read_json(OUT/'packets.json')
    plan=experiment.prepare(ROOT,packets,configuration,'source-need-qwen38-policy-20261206-01',OUT)
    print(json.dumps({'status':'LOCAL_PREPARED','run_id':plan['run_id'],'provider_calls':0}))


if __name__=='__main__':main()
