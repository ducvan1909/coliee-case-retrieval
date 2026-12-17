"""Local commands; prepare/preflight never dispatch model calls."""
import argparse
from contextlib import contextmanager
import json
import os
from pathlib import Path

from . import plan
from .runner import execute
from pipeline_v2.configuration import load_configuration
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage


@contextmanager
def credentials(root, configuration):
    """Resolve local .env/process authentication only at run, never write secrets."""
    cfg = load_configuration(root, config=configuration)
    old = dict(os.environ)
    try:
        os.environ.clear()
        os.environ.update(cfg.environment(old))
        yield
    finally:
        os.environ.clear()
        os.environ.update(old)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'preflight', 'run', 'resume', 'inspect'))
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--run-dir', type=Path, required=True)
    parser.add_argument('--query-id')
    parser.add_argument('--config', default=plan.RECOVERY_ENTRY)
    parser.add_argument('--helper-bindings', type=Path)
    parser.add_argument('--check-qdrant', action='store_true')
    args = parser.parse_args(argv)
    root = args.root.resolve()
    directory = args.run_dir.resolve()
    if args.command == 'prepare':
        if not args.query_id:
            parser.error('prepare requires --query-id')
        records = json.loads(args.helper_bindings.read_bytes()) if args.helper_bindings else None
        plan.prepare(root, directory, args.query_id, config=args.config, bindings=records)
        value = execute(root, directory, mode='preflight', check_qdrant=args.check_qdrant)
    elif args.command == 'inspect':
        p = plan.inspect(root, directory)
        value = {'status': 'LOCAL_PLAN_VALID', 'query_id': p['query_id'], 'helpers_bound': p['helpers_bound'],
                 'operational_limits': p['operational_limits'], 'cpu_backend': 'local',
                 'compact_case_profile': plan.profile_status(p.get('entry') or {})}
        if (directory / 'RESULT.json').exists():
            value['result'] = storage.read(directory / 'RESULT.json')
        if (directory / 'STATUS.json').exists():
            value['runtime_status'] = json.loads((directory / 'STATUS.json').read_bytes())
    elif args.command == 'preflight':
        value = execute(root, directory, mode='preflight', check_qdrant=args.check_qdrant)
    else:
        p = plan.inspect(root, directory)
        with credentials(root, p['entry']['configuration']):
            value = execute(root, directory, mode=args.command)
    print(json.dumps({k: value[k] for k in ('status', 'detail', 'runtime_status_persisted', 'query_id',
                                            'prepared_input_tokens', 'provider_calls', 'helpers_bound',
                                            'cpu_backend', 'runtime_status', 'compact_case_profile') if k in value}, ensure_ascii=False))
    incomplete = value.get('status') in ('PAUSED', 'WAITING_PROVIDER', 'WAITING_RECONCILIATION', 'BLOCKED')
    return 2 if incomplete or value.get('runtime_status_persisted') is False else 0


if __name__ == '__main__':
    raise SystemExit(main())
