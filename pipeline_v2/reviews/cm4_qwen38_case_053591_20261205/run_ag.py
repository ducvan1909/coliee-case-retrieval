"""AG deploys CPU, uploads, submits once and collects one fresh query case."""
import argparse
import json
import os
from pathlib import Path

from pipeline_v2.configuration import load_configuration
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--collect-only', action='store_true')
    args = parser.parse_args(argv)
    if args.dry_run and args.collect_only:
        parser.error('Choose either dry-run or collect-only')
    ready = read_json(OUT / 'READY.json')
    if ready.get('status') != 'LOCAL_READY_FOR_AG_SINGLE_CASE':
        raise RuntimeError('Local handoff acceptance incomplete')
    # Collection uses frozen targets and saved call, so source drift never causes resubmit.
    if not args.collect_only and not (OUT / 'execution/submission.json').exists():
        for name, pin in ready['artifact_pins'].items():
            if digest(ROOT / name) != pin:
                raise RuntimeError('Frozen handoff source/artifact changed: ' + name)
    cfg = load_configuration(ROOT, env_file=ROOT / 'pipeline_v2/.env')
    child = cfg.environment(os.environ)
    if child.get('MODAL_PROFILE') != 'ducvan122006' or child.get('MODAL_ENVIRONMENT') != 'main':
        raise RuntimeError('Expected frozen SDK account/environment')
    for key in ('MODAL_TOKEN_ID', 'MODAL_TOKEN_SECRET'):
        if key not in child:
            os.environ.pop(key, None)
    for key in ('MODAL_PROFILE', 'MODAL_ENVIRONMENT'):
        os.environ[key] = child[key]
    from pipeline_v2.experiments.cm4_modal_runtime import configured_operator as operator
    value = operator.collect(OUT, ROOT) if args.collect_only else operator.run(OUT, ROOT, dry_run=args.dry_run)
    print(json.dumps(value, ensure_ascii=False), flush=True)
    if not args.dry_run:
        print(json.dumps(operator.export_review(OUT, ROOT), ensure_ascii=False), flush=True)
        if value['result']['status'] != 'complete':
            raise RuntimeError('Query case not complete; preserve saved call, state, grants and every cost receipt')


if __name__ == '__main__':
    main()
