"""Read-only production/status audit; local temporary specs, zero network."""
from hashlib import sha256
import json
from pathlib import Path
import socket
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))


def main():
    from pipeline_v2.experiments.cm4_modal_runtime import historical_fresh_case
    from pipeline_v2.experiments.cm4_modal_runtime.native import prepare_native_spec, validate_native_spec

    out = Path(__file__).resolve().parent
    prepared = json.loads((ROOT / 'pipeline_v2/reviews/cm4_allowance_20261203/prepared.json').read_bytes())
    package = Path(prepared['package'])
    manifest = json.loads((package / 'bundle/manifest.json').read_bytes())
    code_drift = [name for name, pin in manifest['code'].items()
                  if sha256((ROOT / name).read_bytes()).hexdigest() != pin]
    artifacts = json.loads((package / 'complete.json').read_bytes())['artifacts']
    artifact_drift = [name for name, pin in artifacts.items()
                      if (package / name).stat().st_size != pin['bytes'] or
                      sha256((package / name).read_bytes()).hexdigest() != pin['sha256']]
    probes = []
    with patch.object(socket.socket, 'connect', side_effect=AssertionError('Network forbidden')), \
            patch.object(socket.socket, 'connect_ex', side_effect=AssertionError('Network forbidden')):
        with TemporaryDirectory(prefix='cm4-plan-status-', dir=ROOT / 'cache') as temporary:
            folder = Path(temporary).resolve()
            assert folder.is_relative_to((ROOT / 'cache').resolve())
            native = prepare_native_spec(ROOT, package / 'bundle/manifest.json',
                                         folder / 'native', folder / 'spec.json', authorized=False)
            historical = historical_fresh_case.make_spec(
                ROOT, package / 'bundle/manifest.json', folder / 'historical', authorized=False)
            validate_native_spec(historical, manifest, ROOT, folder / 'historical')
            for name, spec in [('prepare_native_spec', native),
                               ('historical_fresh_case.make_spec + validate_native_spec', historical)]:
                probes.append({'path': name, 'new_namespace_accepted': True,
                               'version': spec['version'], 'query_id': spec['query_id'],
                               'runtime_profile_present': 'runtime_profile' in spec,
                               'historical_checkpoint_provided': False,
                               'allow_provider_execution': spec['allow_provider_execution']})
    proof = json.loads((ROOT / 'pipeline_v2/reviews/cm4_allowance_20261203/actual-fresh-preflight.json').read_bytes())
    result = {'scope': 'local plan implementation status, not remote runtime verification',
              'bundle_id': prepared['plan']['bundle_id'], 'source_pins_checked': len(manifest['code']),
              'source_drift': code_drift, 'sealed_artifacts_checked': len(artifacts),
              'sealed_artifact_drift': artifact_drift, 'legacy_creation_probes': probes,
              'actual_preflight_matches_package': proof['manifest_sha256'] == prepared['plan']['manifest_sha256'],
              'local_execution_receipts_present': (package / 'execution').exists(),
              'new_provider_calls': 0, 'remote_calls': 0, 'production_edits': False}
    assert not code_drift and not artifact_drift
    (out / 'verification.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(result, indent=2))


if __name__ == '__main__':
    main()
