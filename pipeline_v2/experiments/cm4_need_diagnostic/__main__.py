"""AG entry point; prepare/validate/report perform no provider RPC."""
import argparse
from copy import deepcopy
import json
import os
from pathlib import Path

from .core import ROOT, prepare, read_json, require, report, run_controller, validate_plan


def configure_auth(plan, root):
    from pipeline_v2.configuration import load_configuration
    cfg = load_configuration(root, env_file=root / 'pipeline_v2/.env')
    actual, expected = cfg.snapshot(), deepcopy(plan['execution']['configuration'])
    for snap in (actual, expected):
        snap['target'].pop('function_ids')
    require(actual == expected, 'current configuration differs from frozen diagnostic configuration')
    child = cfg.environment(os.environ)
    require(child.get('MODAL_PROFILE') == plan['execution']['profile'], 'wrong SDK profile')
    for key in ('MODAL_TOKEN_ID', 'MODAL_TOKEN_SECRET'):
        if key not in child:
            os.environ.pop(key, None)
    for key in ('MODAL_PROFILE', 'MODAL_ENVIRONMENT'):
        os.environ[key] = child[key]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'validate', 'run', 'collect', 'report', 'retrieve', 'collect-retrieval'))
    parser.add_argument('--root', type=Path, default=ROOT)
    parser.add_argument('--packets', type=Path)
    parser.add_argument('--configuration', type=Path)
    parser.add_argument('--run-id')
    parser.add_argument('--output', type=Path)
    parser.add_argument('--repeats', type=int, default=2)
    parser.add_argument('--plan', type=Path)
    parser.add_argument('--journal', type=Path)
    parser.add_argument('--dry-run', action='store_true')
    parser.add_argument('--retrieval-backend', choices=('offline', 'qdrant'), default='offline')
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.command == 'prepare':
        require(all((args.packets, args.configuration, args.run_id, args.output)), 'prepare needs packets/configuration/run-id/output')
        plan = prepare(root, read_json(args.packets), read_json(args.configuration), args.run_id, args.output, args.repeats)
        print(json.dumps({'status': 'LOCAL_PREPARED', 'plan': str(args.output / 'PLAN.json'),
                          'model': plan['execution']['configuration']['models']['controller']['model'], 'provider_calls': 0}))
        return
    require(args.plan is not None, '--plan required')
    plan = validate_plan(read_json(args.plan), root)
    if args.command == 'validate' or args.dry_run:
        print(json.dumps({'status': 'LOCAL_VALID', 'run_id': plan['run_id'], 'provider_calls': 0,
                          'controller_call_cap': len(plan['effects']), 'embedding_call_cap': plan['max_embedding_calls']}))
        return
    require(args.journal is not None, '--journal required')
    if args.command == 'report':
        result = report(plan, args.journal, root=root)
    else:
        configure_auth(plan, root)
        if args.command in ('run', 'collect'):
            result = run_controller(plan, args.journal, root=root, collect_only=args.command == 'collect')
        else:
            from .retrieval import run_retrieval
            result = run_retrieval(plan, args.journal, root=root, collect_only=args.command == 'collect-retrieval',
                                   backend=args.retrieval_backend)
    if args.output:
        args.output.parent.mkdir(parents=True, exist_ok=True)
        from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once
        write_once(args.output, result)
        print(json.dumps({'status': result['status'], 'output': str(args.output)}))
    else:
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
