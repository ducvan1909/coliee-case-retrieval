"""Offline immutable handoff pins for one 8B campaign; never remote calls."""
import argparse
from hashlib import sha256
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
OLD = ROOT / 'pipeline_v2/reviews/cm4_reranker_compare_20261206'


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--seal', action='store_true')
    args = parser.parse_args()
    old_ready = json.loads((OLD / 'READY.json').read_bytes())
    files = list((ROOT / 'pipeline_v2/experiments/cm4_reranker_compare_8b').glob('*.py'))
    files += list(HERE.glob('*.py')) + list(HERE.glob('*.md'))
    files += [HERE / 'MODEL_METADATA.json', HERE / 'BASELINE.json', HERE / 'VALIDATION.json',
              ROOT / 'pipeline_v2/docs/CM4_AG_MONITORING.md']
    files += [ROOT / name for name in old_ready['pins']]
    files += [OLD / 'READY.json', OLD / 'labels.json']
    files += list((OLD / 'execution').glob('*.json'))
    files += list((OLD / 'evaluation').glob('*.json'))
    files += list((OLD / 'evaluation-labeled').glob('*.json'))
    pins = {str(p.relative_to(ROOT)).replace('\\','/'): sha256(p.read_bytes()).hexdigest()
            for p in sorted(set(files))}
    for name, pin in old_ready['pins'].items():
        if pins[name] != pin:
            raise ValueError('Historical 4B source drift: ' + name)
    validation = json.loads((HERE / 'VALIDATION.json').read_bytes())
    if validation['status'] != 'PASS_LOCAL' or validation['new_provider_calls'] != 0:
        raise ValueError('Local validation must pass')
    if args.seal:
        if (HERE/'execution').exists() or (ROOT/'cache/cm4-reranker-compare-8b-20261206-campaign').exists():
            raise ValueError('Existing campaign/execution; do not seal or reset')
        ready = {'status':'READY_FOR_AG_PREFLIGHT','input_binding':old_ready['input_binding'],
            'allowance':{'inspect_calls':1,'8b_score_calls':22,'baseline_score_calls':0,'automatic_retries':0},
            'deploy_module':'pipeline_v2.experiments.cm4_reranker_compare_8b.modal_app',
            'model_revision':'77d193c791ed757ca307ee72715aa132723da912',
            'remote_gpu_verified':False,'pins':pins}
        with (HERE/'READY.json').open('x',encoding='utf-8') as stream:
            json.dump(ready,stream,ensure_ascii=False,indent=2)
    else:
        ready = json.loads((HERE/'READY.json').read_bytes())
        if ready['pins'] != pins or ready['input_binding'] != old_ready['input_binding']:
            raise ValueError('Pinned package/source changed; stop')
    print(json.dumps({'status':'PASS_LOCAL_PINS','pins':len(pins),'requests':22,'pairs':1643,'new_rpc':0}))


if __name__=='__main__':
    main()
