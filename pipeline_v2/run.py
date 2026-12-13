"""One-command local CM4 execution for arbitrary train query cases."""
import argparse
import json
from pathlib import Path
import sys

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from pipeline_v2.experiments.cm4_local_runtime import train_run


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest='command', required=True)
    train = commands.add_parser('train')
    selection = train.add_mutually_exclusive_group(required=True)
    selection.add_argument('--query')
    selection.add_argument('--queries', nargs='+')
    selection.add_argument('--query-file', type=Path)
    selection.add_argument('--all', action='store_true', dest='all_queries')
    train.add_argument('--name', default='auto')
    train.add_argument('--config', default=train_run.plans.RECOVERY_ENTRY)
    train.add_argument('--helper-bindings', type=Path)
    train.add_argument('--dry-run', action='store_true')
    migrate = commands.add_parser('migrate', help='Prepare a reviewed continuation offline; never run inference')
    migrate.add_argument('--run', required=True)
    migrate.add_argument('--compatibility', type=Path)
    migrate.add_argument('--storage-mode', choices=('copy', 'reference'), default='copy')
    for command in ('status', 'resume', 'pause', 'evaluate'):
        child = commands.add_parser(command)
        child.add_argument('--run', required=True)
        if command == 'evaluate':
            child.add_argument('--labels', type=Path, default=Path('data/task1_train_files_2026/clean_task1_train_labels_2026.json'))
    parser.add_argument('--root', type=Path, default=Path.cwd())
    for child in commands.choices.values():
        child.add_argument('--root', type=Path, default=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    root = args.root.resolve()
    if args.command == 'train':
        bindings = None
        if args.helper_bindings is not None:
            path = args.helper_bindings if args.helper_bindings.is_absolute() else root / args.helper_bindings
            bindings = json.loads(path.read_bytes())
        value = train_run.train(root, name=args.name, query=args.query, queries=args.queries,
                                query_file=args.query_file, all_queries=args.all_queries,
                                config=args.config, bindings=bindings, dry_run=args.dry_run)
    elif args.command == 'migrate':
        from pipeline_v2.experiments.cm4_local_runtime.migration import migrate
        value = migrate(root, args.run, compatibility=args.compatibility, storage_mode=args.storage_mode)
    elif args.command == 'evaluate':
        from pipeline_v2.experiments.evaluate_local_campaign import evaluate_run
        labels = args.labels if args.labels.is_absolute() else root / args.labels
        value = evaluate_run(train_run.run_path(root, args.run), labels)
    else:
        operation = {'status': train_run.status_run, 'resume': train_run.resume_run, 'pause': train_run.pause_run}[args.command]
        value = operation(root, args.run)
    print(json.dumps(value, ensure_ascii=False, indent=2))
    return 2 if value.get('status') in ('PAUSED', 'BLOCKED', 'WAITING_RECONCILIATION') else 0


if __name__ == '__main__':
    raise SystemExit(main())
