"""Exact-package local preparation: real Engine/index, network forbidden."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import socket
import sys
from time import perf_counter
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--package', type=Path, required=True)
    args = parser.parse_args()
    from pipeline_v2.experiments.cm4_modal_runtime import fresh_case, worker, runtime_profile
    from pipeline_v2.experiments.cm4_modal_runtime.native import validate_native_spec
    from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, write_once

    out = Path(__file__).resolve().parent
    work = out / 'actual-fresh-preflight-v2'
    work.mkdir()  # Keep any previous evidence; never overwrite/reuse state.
    manifest_path = args.package.resolve() / 'bundle/manifest.json'
    manifest = read_json(manifest_path)
    spec = fresh_case.make_spec(ROOT, manifest_path, work, authorized=False)
    validate_native_spec(spec, manifest, ROOT, work)
    started = perf_counter()
    with patch.object(socket.socket, 'connect', side_effect=AssertionError('Network forbidden')), \
            patch.object(socket.socket, 'connect_ex', side_effect=AssertionError('Network forbidden')):
        result = worker.execute(spec, ROOT, work, lambda reason: None,
                                mode='prepare', manifest=manifest)
    limits = read_json(work / 'helper-allowance.json')
    expected = {key: {**spec[key + '_budget'],
                     'max_logical_items': spec[key + '_budget']['max_requests']}
                for key in ('embedding', 'reranker')}
    assert limits == expected, (limits, expected)
    assert result['status'] == 'PASS_CLOUD_FRESH_CASE_PREFLIGHT', result
    assert result['provider_calls'] == 0
    assert result['runtime_profile'] == runtime_profile.descriptor()
    before = read_json(out / 'protected-before.json')
    assert all(Path(name).stat().st_size == value['bytes'] and
               sha256(Path(name).read_bytes()).hexdigest() == value['sha256']
               for name, value in before.items())
    assert all(digest(ROOT / name) == pin for name, pin in manifest['code'].items())
    proof = {'package': str(args.package.resolve()), 'manifest_sha256': digest(manifest_path),
             'elapsed_seconds': perf_counter() - started, 'network_forbidden': True,
             'provider_calls': 0, 'actual_helper_limits': limits,
             'protected_paths_checked': len(before), 'production_code_pins_checked': len(manifest['code']),
             'result': result}
    write_once(out / 'actual-fresh-preflight.json', proof)
    print(json.dumps({key: proof[key] for key in ('package', 'elapsed_seconds',
          'provider_calls', 'actual_helper_limits', 'protected_paths_checked')}, indent=2))


if __name__ == '__main__':
    main()
