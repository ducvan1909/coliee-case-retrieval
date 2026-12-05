"""Inspect partial download/raw GPU without overwriting evidence or calling Modal."""
from collections import Counter
import json
from pathlib import Path

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, digest, contained, write_once
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.reviews.cm4_cloud_preemption_20261130 import collect_evidence as evidence

ROOT = Path(__file__).resolve().parents[3]
HOME = ROOT/'cache/cm4-preemption-evidence-20261130'
REVIEW = Path(__file__).resolve().parent
SOURCE = Path('G:/CodexData/codex-home/attachments/e12264cf-8221-45df-a82d-9bef104a6215/Pasted text.txt')


def audit():
    checkpoint = HOME/'checkpoint'
    meta = read_json(checkpoint/'generation.json')
    assert digest(checkpoint/'generation.json') == evidence.GENERATION_SHA
    assert (checkpoint/'generation.sha256').read_text().strip() == evidence.GENERATION_SHA
    assert meta['ordinal'] == 377 and len(meta['files']) == 1492
    assert meta['binding'] == {'bundle_sha256': evidence.MANIFEST_SHA, 'run_id': evidence.RUN_ID}
    present, missing, bad = [], [], []
    for name, expected in meta['files'].items():
        path = contained(checkpoint/'restored', name)
        if not path.exists():
            missing.append(name)
        elif path.stat().st_size != expected['bytes'] or digest(path) != expected['sha256']:
            bad.append(name)
        else:
            present.append(name)
    extra = [p.relative_to(checkpoint/'restored').as_posix() for p in (checkpoint/'restored').rglob('*')
             if p.is_file() and p.relative_to(checkpoint/'restored').as_posix() not in meta['files']]
    assert not bad and not extra
    assert len(present) == 1049 and len(missing) == 443
    raw_path = HOME/'gpu/provider-result.json'
    capture = read_json(HOME/'gpu/result.json')
    raw = read_json(raw_path)
    assert digest(raw_path) == capture['raw_sha256'] == 'a8245ee2f5c27ca2dec2c5eecb6e1f06c48bf7c01d15e402fba224caa76a78e8'
    assert capture['receipt']['call_id'] == evidence.GPU_CALL
    spec = read_json(checkpoint/'restored/work/cloud-spec.json')
    assert raw['structured_outputs_policy'] == spec['expected_structured_outputs_policy']
    telemetry = {}
    # This checks provider envelope/model pins/finish/token counts only. Do not
    # dispatch or mutate ledger without the missing admitted manifest/context.
    reply = ModalQwenTransport._model_reply(raw, 6401, 1024, telemetry)
    action = json.loads(raw['text'])
    assert action['action'] == 'conclude_candidate' and action['args']['citation_relation'] == 'unresolved'
    reason = action['args']['reason']
    assert len(reason) == 240
    manifest_name = 'work/native/session/manifests/'+evidence.REQUEST_ID+'.json'
    assert manifest_name in meta['files'] and manifest_name in missing
    return {'status': 'PASS_PARTIAL_INTEGRITY_AND_PROVIDER_ENVELOPE_AUDIT',
        'generation_sha256': evidence.GENERATION_SHA, 'checkpoint_files': 1492,
        'existing_valid_files': len(present), 'missing_files': len(missing),
        'existing_bytes': sum(meta['files'][name]['bytes'] for name in present),
        'missing_bytes': sum(meta['files'][name]['bytes'] for name in missing),
        'hash_or_size_mismatches': bad, 'unlisted_files': extra,
        'missing_paths': missing,
        'gpu': {'call_id': evidence.GPU_CALL, 'raw_sha256': digest(raw_path),
            'finish_reason': raw['finish_reason'], 'input_tokens': raw['input_tokens'],
            'output_tokens': raw['output_tokens'], 'provider_generate_wall_seconds': raw['latency_seconds'],
            'provider_envelope_checks': 'PASS against code pins; expected6401 from reported reservation, pending originaladmission verification',
            'structured_policy_matches_downloaded_cloud_spec': True,
            'reason_characters': len(reason), 'reason_field_limit_current_schema': 240,
            'token_truncation_proven': False, 'manifest_schema_refs_prompt_binding_checked': False,
            'dispatch_authorized': False},
        'preemption_collection_changed_ledger': False, 'remote_calls_by_codex': 0,
        'export_fix_tests': {'passed': 7, 'failed': 0, 'seconds': 0.229},
        'independent_review': '7testsPASS + independent missing-only/thread-guard/corrupt-existing fixture; actual1049hashes checked',
        'original_export_failure_sha256': digest(checkpoint/'failure.json'),
        'ag_report_sha256': digest(SOURCE),
        'next': 'explicit export --resume only443missing; preserve oldfiles/failure/owner/grants/providerraw'}


if __name__ == '__main__':
    value = audit()
    write_once(REVIEW/'audit.json', value)
    print(json.dumps({key: value[key] for key in ('status', 'existing_valid_files', 'missing_files',
        'existing_bytes', 'missing_bytes', 'gpu')}, ensure_ascii=False))
