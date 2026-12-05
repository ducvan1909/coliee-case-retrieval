"""AG-only exact release of the terminal manifest-path failure; no model retry."""
import argparse
from pathlib import Path

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, write_once

ROOT = Path(__file__).resolve().parents[3]
FAILED = ROOT/'cache/cm4-cloud-full-resume-20261130'
EXPECTED = {'run_id': 'cpu-full-20261129-01', 'bundle_id': '6fbbc6ddbbfff9e3bd23a2ff',
            'stage': 'resume-native', 'nonce': 'd6ce501f41bc4e26bc42118a79289943'}
CALL_ID = 'fc-01M8M4YBPZBHQ699KPH7NA0CCK'
MISSING = '/tmp/cm4-runtime-runs/cpu-full-20261129-01/source-work/native/manifests/5dd82631a063f0308122b3e1df786cdc5b33143a4e4ec051357fe822427c2d60.json'
PARENT = '6d9093eb2b93dfcc9caaa9218e55c1d5ba5255d3eb593e169d7dd17bee9699ca'


def inspect_and_release(owners, state, call, *, release=False, quiescent=False, output=None):
    from pipeline_v2.agent_harness.modal_qwen import traceback_contains_remote_call
    failure, submission = read_json(FAILED/'collect-failure-0001.json'), read_json(FAILED/'submission.json')
    if (submission['call_id'] != CALL_ID or failure['receipt']['call_id'] != CALL_ID
            or failure['receipt'].get('exception_type') != 'FileNotFoundError'):
        raise RuntimeError('Recorded failure identity differs')
    if owners.get('global-cpu-owner') != EXPECTED:
        raise RuntimeError('Owner absent or different; no release')
    old_grant = read_json(FAILED/'plan-template.json')['source_native_grant']
    if owners.get('native-grant:'+PARENT) != old_grant or owners.get('native-successor:'+PARENT) is not None:
        raise RuntimeError('Original/successor grant state differs; no release')
    try:
        call.get(timeout=0)
    except FileNotFoundError as exc:
        if MISSING not in str(exc) or not traceback_contains_remote_call(exc.__traceback__):
            raise RuntimeError('Not the exact terminal remote manifest-path error') from exc
    except BaseException as exc:
        raise RuntimeError('Terminal no-provider failure cannot be confirmed; no release') from exc
    else:
        raise RuntimeError('Old call did not end at the recorded failure')
    # Listing existing runs avoids treating an arbitrary remote NotFound error
    # as proof that the failed target never created provider state.
    entries = state.listdir('runs', recursive=True)
    for entry in entries:
        name = str(entry.path).strip('/')
        if name == 'runs/'+EXPECTED['run_id'] or name.startswith('runs/'+EXPECTED['run_id']+'/'):
            raise RuntimeError('Failed target contains State entries; no release')
    report = {'status': 'CONFIRMED_TERMINAL_MANIFEST_PATH_FAILURE', 'call_id': CALL_ID,
        'owner': EXPECTED, 'target_state_entries': 0, 'successor_grant_absent': True,
        'original_native_grant': old_grant, 'provider_calls_before_failure': 0,
        'removed': False, 'quiescent_confirmed_by_operator': bool(quiescent)}
    if release:
        if not quiescent or output is None or Path(output).exists():
            raise RuntimeError('Release requires quiescence and a fresh audit directory')
        write_once(Path(output)/'admission.json', report)
        if (owners.get('global-cpu-owner') != EXPECTED
                or owners.get('native-successor:'+PARENT) is not None
                or owners.get('native-grant:'+PARENT) != old_grant):
            raise RuntimeError('Owner or grants changed before pop; no release')
        removed = owners.pop('global-cpu-owner')
        if removed != EXPECTED:
            raise RuntimeError('Unexpected owner removed; stop all work and report')
        report.update(status='RELEASED_EXACT_MANIFEST_PATH_FAILURE_OWNER', removed=True)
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
    value = inspect_and_release(modal.Dict.from_name('coliee-cm4-runtime-owners-v1'),
        modal.Volume.from_name('coliee-cm4-runtime-state-v1'), modal.FunctionCall.from_id(CALL_ID),
        release=args.release, quiescent=args.confirmed_no_active_workers, output=args.audit_dir)
    print(json.dumps(value, ensure_ascii=False, indent=2))


if __name__ == '__main__':
    main()
