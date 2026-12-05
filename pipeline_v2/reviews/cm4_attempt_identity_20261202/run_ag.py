"""AG launcher: run the prepared package once, then collect its saved call."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys


ROOT = Path(__file__).resolve().parents[3]
DEFAULT_PACKAGE = Path('cache/cm4-prepared/5f5cbbe52e01c1f669493605-a9c755ab5852')
HANDOFF = 'pipeline_v2.experiments.cm4_modal_runtime.handoff'


def plan_steps(package, root):
    """Read receipt presence and return steps without writes or remote operations."""
    root = Path(root).resolve()
    package = Path(package)
    package = (package if package.is_absolute() else root / package).resolve()

    def handoff(name):
        return (name, [sys.executable, '-m', HANDOFF, name,
                       '--package', str(package), '--root', str(root)])

    execution = package / 'execution'
    if (execution / 'submission.json').exists() or (execution / 'result.json').exists():
        return [handoff('collect')]
    if (execution / 'admission.json').exists():
        raise ValueError('Admission exists without a saved call; do not resubmit. '
                         'Preserve receipts and investigate the uncertain submission.')
    return [handoff('preflight'),
            ('deploy_cpu', [sys.executable, '-m', 'modal', 'deploy', '-m',
                            'pipeline_v2.deployments.modal_cm4_runtime.app']),
            handoff('upload'), handoff('submit'), handoff('collect')]


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, default=DEFAULT_PACKAGE)
    parser.add_argument('--dry-run', action='store_true', help='Print only; no child processes')
    args = parser.parse_args(argv)
    package = (args.package if args.package.is_absolute() else ROOT / args.package).resolve()
    try:
        steps = plan_steps(package, ROOT)
        plan = json.loads((package / 'plan.json').read_text(encoding='utf-8'))
        env = os.environ.copy()
        for key, field in [('MODAL_PROFILE', 'profile'), ('MODAL_ENVIRONMENT', 'environment')]:
            value = plan[field]
            if not isinstance(value, str) or not value.strip():
                raise ValueError(f'Invalid plan field: {field}')
            env[key] = value
        print(f"MODAL_PROFILE={env['MODAL_PROFILE']} MODAL_ENVIRONMENT={env['MODAL_ENVIRONMENT']}",
              flush=True)
        for name, command in steps:
            print(f'{name}: {subprocess.list2cmdline(command)}', flush=True)
            if not args.dry_run:
                subprocess.run(command, cwd=ROOT, env=env, check=True)
        return 0
    except KeyboardInterrupt:
        print('Interrupted; preserve receipts. Rerun this launcher to collect a saved call; '
              'an admission without a saved call blocks resubmission.', file=sys.stderr)
        return 130
    except subprocess.CalledProcessError as exc:
        print('Child failed; stopped. Preserve receipts and rerun this launcher. '
              'A saved call is only collected; uncertain admission is never resent.', file=sys.stderr)
        return exc.returncode if exc.returncode > 0 else 1
    except (OSError, ValueError, KeyError, TypeError) as exc:
        print(f'Stopped: {exc}', file=sys.stderr)
        return 1


if __name__ == '__main__':
    raise SystemExit(main())
