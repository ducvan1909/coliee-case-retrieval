"""Explicit local harness CLI. Default operations never submit."""
import argparse, json
from pathlib import Path
from .contracts import read, validate, costs, UNSUPPORTED
from .engine import execute, collect, status, physical_forecast
from .evaluation import evaluate
from .transport import durable

def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('operation', choices=('validate', 'dry-run', 'status', 'execute', 'collect', 'evaluate', 'resume', 'import-inputs'))
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--run-dir', type=Path)
    parser.add_argument('--allow-real', action='store_true')
    parser.add_argument('--retry-safe', action='store_true')
    parser.add_argument('--gold', type=Path)
    parser.add_argument('--history', type=Path)
    parser.add_argument('--inputs', type=Path)
    parser.add_argument('--sidecar', type=Path)
    parser.add_argument('--bindings', type=Path)
    parser.add_argument('--source-root', type=Path)
    parser.add_argument('--output', type=Path)
    args = parser.parse_args(argv)
    try:
        bundle = read(args.bundle)
        if args.operation == 'import-inputs':
            from .importer import load
            if not all((args.history, args.inputs, args.sidecar, args.bindings, args.source_root, args.output)):
                raise ValueError('Import requires all input paths/output')
            value = load(args.history, args.inputs, args.sidecar, args.bindings, args.source_root, bundle)
            durable(args.output, value)
            result = {'status': 'IMPORTED', 'arms': len(value['arms'])}
        else:
            validate(bundle)
            if args.operation in ('validate', 'dry-run'):
                result = {'status': 'VALIDATED_OFFLINE', 'mode': bundle['mode'], 'arms': len(bundle['arms']), 'proposed_reservations': {k: sum((costs(a)[k] for a in bundle['arms'])) for k in ('requests', 'pairs', 'batches', 'tokens', 'attempts')}, 'physical_forecast': physical_forecast(bundle), 'unsupported_limits': list(UNSUPPORTED), 'new_calls': 0, 'real_execution_eligible': 'NOT_CHECKED'}
            else:
                if not args.run_dir:
                    raise ValueError('--run-dir required')
                if args.operation == 'status':
                    result = status(bundle, args.run_dir)
                elif args.operation in ('execute', 'resume'):
                    result = execute(bundle, args.run_dir, allow_real=args.allow_real, retry_safe=args.retry_safe)
                elif args.operation == 'collect':
                    result = collect(bundle, args.run_dir, allow_real=args.allow_real)
                else:
                    if not args.gold:
                        raise ValueError('--gold required only for evaluator')
                    result = evaluate(bundle, args.run_dir, args.gold)
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return 0
    except Exception as error:
        print(json.dumps({'status': 'STOP', 'error_type': type(error).__name__, 'reason': str(error)}))
        return 2
if __name__ == '__main__':
    raise SystemExit(main())
