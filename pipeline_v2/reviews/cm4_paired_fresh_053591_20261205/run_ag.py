"""AG-only deploy/start, exact-call monitoring, collection and explicit stopping."""
import argparse
import json
import os
from pathlib import Path

from pipeline_v2.configuration import load_configuration
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, digest
from . import package

OUT, ROOT = package.OUT, package.ROOT


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument('--dry-run', action='store_true')
    group.add_argument('--submit-only', action='store_true')
    group.add_argument('--collect-only', action='store_true')
    group.add_argument('--monitor-once', action='store_true')
    group.add_argument('--trace-only', action='store_true')
    group.add_argument('--stop', action='store_true')
    parser.add_argument('--reason')
    args = parser.parse_args(argv)
    if args.stop and not args.reason:
        parser.error('--stop requires --reason with observed evidence')
    if args.reason and not args.stop:
        parser.error('--reason is only for --stop')
    ready = read_json(OUT / 'READY.json')
    if ready.get('status') != 'LOCAL_READY_FOR_AG_PAIRED_FRESH_CASE':
        raise RuntimeError('Fresh paired-source package has not passed local acceptance')
    saved = (OUT / 'execution/submission.json').exists()
    reading_saved = saved or args.collect_only or args.monitor_once or args.trace_only or args.stop
    if not reading_saved:
        for name, pin in ready['artifact_pins'].items():
            if digest(ROOT / name) != pin:
                raise RuntimeError('Frozen fresh package changed: ' + name)
        cfg = load_configuration(ROOT, env_file=ROOT / 'pipeline_v2/.env')
        plan = package.inspect(OUT, ROOT)
        if cfg.snapshot() != plan['configuration']:
            raise RuntimeError('Current config differs from prepared fresh scope')
    # Saved-call operations use the frozen profile, never a changed .env target.
    for name in ('MODAL_TOKEN_ID', 'MODAL_TOKEN_SECRET'):
        os.environ.pop(name, None)
    os.environ['MODAL_PROFILE'] = 'ducvan122006'
    os.environ['MODAL_ENVIRONMENT'] = 'main'
    if args.dry_run or args.submit_only:
        result = package.start(OUT, ROOT, dry_run=args.dry_run)
    elif args.collect_only:
        result = package.collect(OUT, ROOT)
    else:
        from . import monitoring
        if args.stop:
            result = monitoring.stop(OUT, ROOT, reason=args.reason)
        elif args.trace_only:
            result = monitoring.trace_only(OUT, ROOT)
        else:
            result = monitoring.once(OUT, ROOT)
    print(json.dumps(result, ensure_ascii=False), flush=True)
    return result


if __name__ == '__main__':
    main()
