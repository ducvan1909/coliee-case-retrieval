"""Prepare immutable retirement evidence locally; never contacts Modal."""
from hashlib import sha256
import json
import math
from pathlib import Path

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
AUDIT = Path(r'C:\Users\ducva\.gemini\antigravity\brain\98c40727-756d-4ff6-9543-01bae1ea1581\scratch\gatefix_audit')
RUN = 'cpu-qwen38-053591-gatefix-20261205-01'
RECOVERY = ROOT / 'pipeline_v2/reviews/cm4_qwen38_case_recovery_20261205'


def save(path, value):
    if path.exists():
        if read_json(path) != value:
            raise RuntimeError('Existing evidence differs: ' + str(path))
    else:
        write_once(path, value)


def main():
    audit = read_json(AUDIT / 'audit_result.json')
    proof = read_json(RECOVERY / 'PREDECESSOR.json')
    files, chain, previous = {}, [], None
    for ordinal in range(1, 2056):
        path = AUDIT / 'generations' / f'{ordinal:020d}.json'
        raw = path.read_bytes()
        pin = sha256(raw).hexdigest()
        assert path.with_suffix('.sha256').read_text().strip() == pin
        row = json.loads(raw)
        assert row['ordinal'] == ordinal and row['parent_sha256'] == previous
        assert row['binding'] == audit['checkpoint_2055']['binding']
        files.update(row['files'])
        chain.append({'ordinal': ordinal, 'sha256': pin})
        previous = pin
    assert previous == audit['checkpoint_2055_sha256'] == '693cbcfe2cb12d7deefd973eb67005b61b540df24097306453724af31f2b5bfc'
    effects, helpers = {}, {}
    for name, descriptor in files.items():
        parts = name.split('/')
        if name.startswith('work/effects/'):
            effects.setdefault(parts[2], {})[parts[-1]] = descriptor
        elif name.startswith('work/helper-rpc/calls/'):
            helpers.setdefault(parts[3], {})[parts[-1]] = descriptor
    last = '000588-9d65b15b86477354'
    assert len(effects) == 588 and len(helpers) == 66
    assert set(effects[last]) == {'attempt.json', 'submission.json'}
    assert all({'attempt.json', 'raw.json', 'returned.json', 'submission.json'} <= set(v)
               for k, v in effects.items() if k != last)
    assert all({'admission.json', 'raw.json', 'receipt.json', 'submission.json'} <= set(v) for v in helpers.values())
    evidence_dir = OUT / 'evidence'
    for name in ('attempt.json', 'submission.json'):
        descriptor = effects[last][name]
        raw = (AUDIT / 'blobs' / descriptor['sha256']).read_bytes()
        assert len(raw) == descriptor['bytes'] and sha256(raw).hexdigest() == descriptor['sha256']
        save(evidence_dir / name, json.loads(raw))
    call = audit['call_inspections']['fc-01M92EXYKD16B00NGCMYBW5EF9']
    assert call['graph'][0]['status'] == 'SUCCESS'
    save(evidence_dir / 'last-provider-raw.json', call['result'])
    save(evidence_dir / 'checkpoint-chain.json', chain)
    save(evidence_dir / 'latest-file-descriptors.json', files)
    cost_descriptors = []
    known = {'controller_raws': 0, 'controller_input_tokens': 0, 'controller_output_tokens': 0,
             'controller_generation_seconds': 0.0, 'helper_raws': 0}
    for name, desc in files.items():
        if name.endswith('/raw.json') and (name.startswith('work/effects/') or name.startswith('work/helper-rpc/calls/')):
            role = 'controller' if name.startswith('work/effects/') else 'helper'
            cost_descriptors.append({'path': name, **desc, 'component': role,
                                     'remote_path': 'runs/' + RUN + '/blobs/' + desc['sha256']})
            local = AUDIT / 'blobs' / desc['sha256']
            if local.exists():
                raw = local.read_bytes()
                assert len(raw) == desc['bytes'] and sha256(raw).hexdigest() == desc['sha256']
                result = json.loads(raw)
                if role == 'controller':
                    known['controller_raws'] += 1
                    for key, output in [('input_tokens', 'controller_input_tokens'), ('output_tokens', 'controller_output_tokens'),
                                        ('latency_seconds', 'controller_generation_seconds')]:
                        value = result.get(key)
                        assert type(value) in (int, float) and math.isfinite(value) and value >= 0
                        known[output] += value
                else:
                    known['helper_raws'] += 1
    for source, output in [('input_tokens', 'controller_input_tokens'), ('output_tokens', 'controller_output_tokens'),
                           ('latency_seconds', 'controller_generation_seconds')]:
        known[output] += call['result'][source]
    known['controller_raws'] += 1
    launch_original = 'pipeline_v2/reviews/cm4_qwen38_case_053591_20261205/LAUNCH.json'
    launch_recovery = (RECOVERY / 'LAUNCH.json').relative_to(ROOT).as_posix()
    original_key = 'configured-experiment:' + fingerprint(proof['source_launch'])
    # fingerprint uses the same canonical SHA256 serializer as configured_service.
    from pipeline_v2.deployments.modal_cm4_runtime.configured_preprovider_recovery import FENCE
    configuration = read_json(RECOVERY / 'PREPARATION.json')['configuration']
    document = {'version': 'cm4-fullcase-retirement-evidence-v1', 'run_id': RUN,
        'configuration': configuration, 'expected_owner': proof['owners']['global-cpu-owner'],
        'expected_owners': proof['owners'], 'original_launch_path': launch_original,
        'recovery_launch_path': launch_recovery,
        'checkpoint': {'prefix': 'runs/' + RUN, 'ordinal': 2055, 'sha256': previous,
                       'binding': audit['checkpoint_2055']['binding']},
        'cpu_calls': [{'call_id': proof['call_id'], 'grant_key': original_key},
                      {'call_id': read_json(RECOVERY / 'execution/submission.json')['call_id'], 'grant_key': FENCE}],
        'last_call': {'call_id': call['call_id'], 'raw_path': (evidence_dir / 'last-provider-raw.json').relative_to(ROOT).as_posix(),
                      'attempt_path': (evidence_dir / 'attempt.json').relative_to(ROOT).as_posix(),
                      'submission_path': (evidence_dir / 'submission.json').relative_to(ROOT).as_posix(),
                      'structured_outputs_policy': call['result']['structured_outputs_policy'],
                      'known_usage': {'input_tokens': call['result']['input_tokens'],
                                      'output_tokens': call['result']['output_tokens'],
                                      'provider_seconds': call['result']['latency_seconds']}},
        'history': {'effect_count': 588, 'completed_effects': 587, 'completed_helpers': 66,
                    'completion_scope': 'checkpoint file descriptors; raw usage not all downloaded locally',
                    'known_cost_floor': known, 'unknown_cost': {
                        'controller_raws_missing_locally': 588 - known['controller_raws'],
                        'helper_raws_missing_locally': 66 - known['helper_raws'],
                        'gpu_billed_seconds': None, 'cpu_billed_seconds': None, 'money_cost': None}},
        'cost_raw_descriptors': cost_descriptors,
        'chain_path': (evidence_dir / 'checkpoint-chain.json').relative_to(ROOT).as_posix(),
        'files_path': (evidence_dir / 'latest-file-descriptors.json').relative_to(ROOT).as_posix(),
        'authorization': {'decision': 'retire_interrupted_then_release_exact_owner_for_diagnostic',
                          'source': 'User explicitly authorized direction 2 in this chat on 2026-12-05',
                          'inference_or_deploy_authorized_by_this_retirement': False,
                          'resume_retired_runs_authorized': False},
        'local_artifact_pins': {}}
    paths = [ROOT / launch_original, ROOT / launch_recovery, RECOVERY / 'PREDECESSOR.json',
             RECOVERY / 'PREPARATION.json', RECOVERY / 'execution/admission.json', RECOVERY / 'execution/submission.json']
    paths.extend(p for p in evidence_dir.iterdir() if p.is_file())
    document['local_artifact_pins'] = {p.relative_to(ROOT).as_posix(): digest(p) for p in paths}
    save(OUT / 'EVIDENCE.json', document)
    print(json.dumps({'status': 'LOCAL_RETIREMENT_EVIDENCE_PREPARED', 'generations': len(chain),
                      'effects': len(effects), 'helpers': len(helpers), 'known_cost_floor': known,
                      'provider_calls': 0}))


if __name__ == '__main__':
    main()
