"""AG-only administrative retirement; dry-run is entirely local, zero RPC."""
import argparse
import importlib.util
import json
import os
from pathlib import Path

from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once
from . import retirement

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]


def verify_package():
    ready = read_json(OUT / 'READY.json')
    if ready.get('status') != 'LOCAL_READY_FOR_AG_FULLCASE_RETIREMENT':
        raise RuntimeError('Retirement package not sealed')
    for name, pin in ready['artifact_pins'].items():
        if digest(ROOT / name) != pin:
            raise RuntimeError('Retirement artifact changed: ' + name)
    evidence = retirement.validate_evidence(read_json(OUT / 'EVIDENCE.json'), ROOT)
    guard_path = ROOT / 'pipeline_v2/reviews/cm4_need_diagnostic_guard_20261205/run_ag.py'
    spec = importlib.util.spec_from_file_location('retirement_diagnostic_guard', guard_path)
    guard = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(guard)
    guard.verify_package()
    return evidence


def connect(evidence):
    # Auth credentials are local only; runtime configuration remains the frozen
    # evidence snapshot rather than today's potentially newer configured entry.
    from pipeline_v2.configuration import load_configuration
    cfg = load_configuration(ROOT, env_file=ROOT / 'pipeline_v2/.env')
    child = cfg.environment(os.environ)
    expected = evidence['configuration']['target']
    retirement.require(child.get('MODAL_PROFILE') == expected['workspace']
                       and child.get('MODAL_ENVIRONMENT') == expected['environment'], 'auth profile/environment differs')
    for key in ('MODAL_TOKEN_ID', 'MODAL_TOKEN_SECRET'):
        if key not in child:
            os.environ.pop(key, None)
    for key in ('MODAL_PROFILE', 'MODAL_ENVIRONMENT'):
        os.environ[key] = child[key]
    import modal
    from modal.config import _profile
    retirement.require(_profile == expected['workspace'] and modal.Workspace.from_context().hydrate().name == expected['workspace'],
                       'actual SDK workspace differs')
    owners = modal.Dict.from_name(expected['storage']['owners'], environment_name=expected['environment'], create_if_missing=False).hydrate()
    volume = modal.Volume.from_name(expected['storage']['state'], environment_name=expected['environment'], create_if_missing=False).hydrate()
    return owners, retirement.RemoteObserver(evidence, modal, volume)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument('--dry-run', action='store_true')
    mode.add_argument('--execute', action='store_true')
    args = parser.parse_args(argv)
    evidence = verify_package()
    if args.dry_run:
        print(json.dumps({'status': 'LOCAL_VALID_RETIREMENT_NO_RPC', 'run_id': evidence['run_id'],
                          'inference_calls': 0, 'remote_reads': 0, 'remote_writes': 0,
                          'diagnostic_guard_seal_valid': True}))
        return
    owners, observer = connect(evidence)
    result = retirement.retire(evidence, owners, observer, root=ROOT,
        output=ROOT / 'cache/cm4-fullcase-retirement' / evidence['run_id'] / 'archive.json')
    receipt = {**result, 'owner_before': evidence['expected_owner'], 'owner_after': owners.get('global-cpu-owner')}
    retirement.require(receipt['owner_after'] is None, 'owner changed after retirement; preserve archive and inspect')
    output = ROOT / 'cache/cm4-fullcase-retirement' / evidence['run_id'] / 'release-receipt.json'
    if output.exists():
        retirement.require(read_json(output) == receipt, 'saved release receipt differs')
    else:
        write_once(output, receipt)
    print(json.dumps({'status': result['status'], 'run_id': evidence['run_id'], 'receipt': str(output),
                      'archive_key': result['archive_key'], 'archive_sha256': result['archive_sha256'],
                      'new_inference_calls': 0, 'resume_authorized': False}), flush=True)


if __name__ == '__main__':
    main()
