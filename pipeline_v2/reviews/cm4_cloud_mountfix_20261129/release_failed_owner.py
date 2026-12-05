"""Explicit AG operation for one terminal pre-Qdrant failure, never automatic recovery.

Codex tests this with fake clients only. AG must first confirm no running apps or
containers. Preview is read-only; --release removes only the exact recorded lease.
"""
import argparse
from pathlib import Path

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, write_once

ROOT = Path(__file__).resolve().parents[3]
LAUNCH = ROOT/'cache/cm4-modal-launch-cont-20261129-192937'
EXPECTED = {'run_id': 'cpu-cont-20261129-192937', 'bundle_id': '61edec936aeced3ff9aad1c9',
            'stage': 'continuation-preflight', 'nonce': 'cbce9955f8ef4853a1e57bcc7ab4e121'}
CALL_ID = 'fc-01M8KMGJTV3V0HEYNP7Y3R2JN1'
ERROR = 'Snapshot mount roots cannot be symlinks'


def inspect_and_release(owners, state, call, *, release=False, quiescent=False, output=None):
    from pipeline_v2.agent_harness.modal_qwen import traceback_contains_remote_call
    from pipeline_v2.experiments.cm4_modal_runtime.snapshots import SnapshotReuseError
    failure = read_json(LAUNCH/'collect-failure-0001.json')
    submission = read_json(LAUNCH/'submission.json')
    if (submission['call_id'] != CALL_ID or failure['receipt']['call_id'] != CALL_ID
            or failure['receipt'].get('exception_type') != 'SnapshotReuseError'
            or failure.get('gpu_model_calls_authorized') != 0):
        raise RuntimeError('Historical terminal receipt differs; owner not released')
    observed = owners.get('global-cpu-owner')
    if observed != EXPECTED:
        raise RuntimeError('Current owner differs or is absent; owner not released')
    try:
        call.get(timeout=0)
    except SnapshotReuseError as exc:
        if str(exc) != ERROR or not traceback_contains_remote_call(exc.__traceback__):
            raise RuntimeError('Failure is not the exact persisted remote mount error') from exc
    except BaseException as exc:
        # Pending, expired, timeout, connection problems or another error are
        # not evidence that this old worker ended at the known failure site.
        raise RuntimeError('Cannot confirm terminal mount failure; owner not released') from exc
    else:
        raise RuntimeError('Old call did not fail as expected; owner not released')
    entries = state.listdir('runs/'+EXPECTED['run_id'], recursive=True)
    if entries:
        raise RuntimeError('Old run has checkpoint/state entries; owner not released')
    report = {'status': 'CONFIRMED_TERMINAL_MOUNT_FAILURE', 'call_id': CALL_ID,
              'owner': EXPECTED, 'checkpoint_entries': 0, 'model_calls': 0,
              'removed': False, 'quiescent_confirmed_by_operator': bool(quiescent)}
    if release:
        if not quiescent or output is None or Path(output).exists():
            raise RuntimeError('Release needs a fresh audit path and explicit quiescent confirmation')
        write_once(Path(output)/'admission.json', report)
        if owners.get('global-cpu-owner') != EXPECTED:
            raise RuntimeError('Owner changed before release; no pop performed')
        removed = owners.pop('global-cpu-owner')
        if removed != EXPECTED:
            raise RuntimeError('Unexpected owner removed; stop all work and report')
        report.update(status='RELEASED_EXACT_TERMINAL_FAILURE_OWNER', removed=True)
        write_once(Path(output)/'result.json', report)
    return report


def main():
    import json
    import modal
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--release', action='store_true')
    parser.add_argument('--confirmed-no-active-workers', action='store_true')
    parser.add_argument('--audit-dir', type=Path)
    args = parser.parse_args()
    owners = modal.Dict.from_name('coliee-cm4-runtime-owners-v1')
    state = modal.Volume.from_name('coliee-cm4-runtime-state-v1')
    call = modal.FunctionCall.from_id(CALL_ID)
    print(json.dumps(inspect_and_release(owners, state, call, release=args.release,
                     quiescent=args.confirmed_no_active_workers, output=args.audit_dir), ensure_ascii=False))


if __name__ == '__main__':
    main()
