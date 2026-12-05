"""AG-only successor: verify failed prefix, deploy CPU, reuse archive, submit once."""
import argparse
import json
import os
from pathlib import Path

from pipeline_v2.configuration import load_configuration
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, digest

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--collect-only', action='store_true')
    args = parser.parse_args(argv)
    if args.dry_run and args.collect_only:
        parser.error('Choose dry-run or collect-only')
    ready = read_json(OUT / 'READY.json')
    if ready.get('status') != 'LOCAL_READY_FOR_AG_GUARDED_PREPROVIDER_SUCCESSOR':
        raise RuntimeError('Successor local acceptance incomplete')
    saved = (OUT / 'execution/submission.json').exists()
    if not saved and not args.collect_only:
        for name, pin in ready['artifact_pins'].items():
            if digest(ROOT / name) != pin:
                raise RuntimeError('Successor frozen artifact changed: ' + name)
    cfg = load_configuration(ROOT, env_file=ROOT / 'pipeline_v2/.env')
    child = cfg.environment(os.environ)
    if child.get('MODAL_PROFILE') != 'ducvan122006' or child.get('MODAL_ENVIRONMENT') != 'main':
        raise RuntimeError('Select the frozen account and environment')
    for key in ('MODAL_TOKEN_ID', 'MODAL_TOKEN_SECRET'):
        if key not in child:
            os.environ.pop(key, None)
    for key in ('MODAL_PROFILE', 'MODAL_ENVIRONMENT'):
        os.environ[key] = child[key]
    from pipeline_v2.experiments.cm4_modal_runtime import configured_recovery_operator as operator
    from pipeline_v2.experiments.cm4_modal_runtime import configured_operator as base
    result = operator.run(OUT, ROOT, dry_run=args.dry_run, collect_only=args.collect_only)
    print(json.dumps(result, ensure_ascii=False), flush=True)
    if not args.dry_run:
        print(json.dumps(base.export_review(OUT, ROOT), ensure_ascii=False), flush=True)
        if result['result']['status'] != 'complete':
            raise RuntimeError('Successor incomplete; preserve call, grants, checkpoint and costs; never resend')


if __name__ == '__main__':
    main()
