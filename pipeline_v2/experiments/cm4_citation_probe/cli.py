"""Local paired prepare; run is an explicit provider action for user/AG."""
import argparse
import json
from pathlib import Path

from .core import prepare, run, summarize


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'run', 'inspect'))
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--run-dir', type=Path, required=True)
    parser.add_argument('--diagnostic', type=Path)
    parser.add_argument('--controller-function-id')
    parser.add_argument('--limit', type=int)
    parser.add_argument('--citation-prompt', choices=('citation_v1', 'citation_v2'))
    parser.add_argument('--reference-run', type=Path)
    parser.add_argument('--allow-code-drift', action='store_true',
                        help='Read-only archived inspect; seals and frozen results are still verified')
    args = parser.parse_args()
    if args.command == 'prepare':
        if args.limit is not None:
            parser.error('--limit belongs to explicit run')
        if args.allow_code_drift:
            parser.error('--allow-code-drift belongs only to read-only inspect')
        options = {'diagnostic': args.diagnostic}
        if args.citation_prompt is not None:
            options['citation_prompt'] = args.citation_prompt
        if args.reference_run is not None:
            options['reference_run'] = args.reference_run
        if args.controller_function_id is not None:
            options['controller_function_id'] = args.controller_function_id
        plan = prepare(args.root, args.run_dir, **options)
        result = {key: plan[key] for key in ('version', 'completed_decisions', 'initial_submissions',
                                            'new_provider_calls', 'mode', 'controller_function_id')}
    else:
        if (args.diagnostic is not None or args.controller_function_id is not None
                or args.citation_prompt is not None or args.reference_run is not None):
            parser.error('Diagnostic and controller are frozen during prepare')
        if args.command == 'run' and args.allow_code_drift:
            parser.error('--allow-code-drift never permits execution with changed code')
        if args.command == 'inspect' and args.limit is not None:
            parser.error('--limit belongs to explicit run')
        result = (run(args.run_dir, limit=args.limit) if args.command == 'run' else
                  summarize(args.run_dir, allow_code_drift=args.allow_code_drift))
        result = {key: value for key, value in result.items() if key != 'results'}
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
