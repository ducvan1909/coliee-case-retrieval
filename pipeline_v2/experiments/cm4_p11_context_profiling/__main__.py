"""Offline production context profiler CLI; run --help before supplying historical inputs."""
import argparse
import json
import sys
from pathlib import Path
sys.dont_write_bytecode = True
from .fixture import make_fixture, SCENARIOS
from .measurement import profile_spec, summarize, MODES
from .replay import inspect, ReplayError

def main(argv=None):
    parser = argparse.ArgumentParser(description='Offline Engine.prepare profiler. Synthetic fixture checks only for Codex; historical audit belongs to AG. Does not profile the broader live.py compile_context stage.')
    commands = parser.add_subparsers(dest='command', required=True)
    fixture = commands.add_parser('make-fixture', help='Create a synthetic pre-turn native Engine bundle, never a campaign')
    fixture.add_argument('--output', type=Path, required=True)
    fixture.add_argument('--scenario', choices=SCENARIOS, default='query')
    fixture.add_argument('--history-events', type=int, default=0, help='Synthetic no-op action-result rows, not real request history')
    check = commands.add_parser('inspect', help='Read-only revision/hash/constructor/pre-turn boundary validation; UNKNOWN excludes historical equivalence')
    check.add_argument('--spec', type=Path, required=True)
    check.add_argument('--prefix', type=int, action='append', help='Repeat for selected captured prefix counts')
    run = commands.add_parser('profile', help='Independent baseline/profiled copies; emits report.json, samples.csv, checksums.json')
    run.add_argument('--spec', type=Path, required=True)
    run.add_argument('--output', type=Path, required=True)
    run.add_argument('--prefix', type=int, action='append')
    run.add_argument('--repeats', type=int, default=1)
    run.add_argument('--modes', default='cold', help='Comma-separated: cold,resume,sync,steady (see README for definitions)')
    run.add_argument('--admit', action='store_true', help='Include actual manifest/admission writes inside isolated copies only; never sends inference')
    run.add_argument('--allocation', action='store_true', help='Separate heavy tracemalloc replay, excluded from primary timings')
    summary = commands.add_parser('summarize', help='Group valid paired results by revision/phase/mode/prefix; JSON and CSV')
    summary.add_argument('--inputs', type=Path, nargs='+', required=True)
    summary.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    try:
        if args.command == 'make-fixture': result = make_fixture(args.output, args.scenario, args.history_events)
        elif args.command == 'inspect': result = inspect(args.spec, args.prefix)[0]
        elif args.command == 'profile':
            report = profile_spec(args.spec, args.output, args.prefix, args.repeats, tuple(args.modes.split(',')), args.admit, args.allocation)
            result = {'status': report['status'], 'samples': len(report['samples']), 'blockers': report['blockers'], 'report': str(args.output / 'report.json')}
        else: result = summarize(args.inputs, args.output)
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(json.dumps({'status': 'BLOCKED', 'reason': str(exc), 'type': type(exc).__name__}), file=sys.stderr)
        return 2
    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result.get('status') not in ('BLOCKED', 'FAIL') else 2

if __name__ == '__main__': raise SystemExit(main())
