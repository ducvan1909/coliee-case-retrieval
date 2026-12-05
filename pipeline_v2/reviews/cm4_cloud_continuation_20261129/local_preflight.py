"""Real archived state + native compiler, with network/provider entrypoints denied."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
import traceback
from time import perf_counter
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, digest, write_once
from pipeline_v2.experiments.cm4_modal_runtime.native import prepare_continuation_spec
from pipeline_v2.experiments.cm4_modal_runtime.worker import execute


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--bundle', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists():
        raise ValueError('Use a new local diagnostic directory')
    manifest_path = args.bundle.resolve()/'manifest.json'
    manifest = read_json(manifest_path)
    tracked = [p for p in (ROOT/'cache/gw3').rglob('*') if p.is_file()]
    parent = ROOT/Path(manifest['parent_spec']).parent/'native/session/events.sqlite3'
    tracked.append(parent)
    before = {p.relative_to(ROOT).as_posix(): digest(p) for p in tracked}
    start = perf_counter()
    spec = prepare_continuation_spec(ROOT, manifest_path, output, output/'preview-spec.json')
    denied, checkpoints = [], []
    def forbid(*args, **kwargs):
        denied.append('unexpected network/provider entry')
        raise AssertionError('Network/provider effects forbidden in local preparation')
    with ExitStack() as stack:
        for target in ('modal.Cls.from_name', 'modal.Function.from_name',
                       'requests.sessions.Session.request', 'socket.socket.connect', 'socket.socket.connect_ex'):
            stack.enter_context(patch(target, side_effect=forbid))
        try:
            result = execute(spec, ROOT, output, lambda reason: checkpoints.append(reason),
                             mode='prepare', manifest=manifest, allow_materialization=False)
        except BaseException as exc:
            write_once(output/'local-preflight-failure.json', {
                'status': 'LOCAL_PREPARATION_FAILED', 'manifest_sha256': digest(manifest_path),
                'error_type': type(exc).__name__, 'message': str(exc), 'traceback': traceback.format_exc(),
                'elapsed_seconds': perf_counter()-start, 'provider_calls': 0,
                'unexpected_entry_attempts': denied, 'safe_to_resubmit_provider': False})
            raise
    after = {p.relative_to(ROOT).as_posix(): digest(p) for p in tracked}
    assert before == after, 'Historical input changed'
    assert not denied, 'A forbidden provider/network path was attempted'
    assert result['status'] == 'PASS_CLOUD_CONTINUATION_PREFLIGHT'
    assert result['controller_baseline']['requests'] == 220
    assert result['controller_baseline']['actions'] == 215
    assert result['controller_ceiling']['max_requests'] == 1329
    assert result['controller_ceiling']['max_actions'] == 1324
    assert result['cache']['ready_items'] == 4
    assert result['cache']['current_missing_items'] == 16
    assert result['cache']['blocked_items'] == 1
    assert result['cache']['cache_reads'] == 0
    assert result['prediction'] == ['004268.txt']
    assert 0 < result['prepared_input_tokens'] <= 8500
    report = {'status': 'PASS_LOCAL_REAL_CONTINUATION_PREPARATION',
              'manifest_sha256': digest(manifest_path), 'elapsed_seconds': perf_counter()-start,
              'provider_calls': 0, 'network_calls': 0, 'unexpected_entry_attempts': denied,
              'original_hashes_unchanged': True, 'tracked_files': before,
              'checkpoint_reasons': checkpoints, 'native_result': result,
              'scope': 'Real local compile/cache preparation; not remote deployment, inference or quality evaluation.'}
    write_once(output/'local-preflight.json', report)
    print(json.dumps({k: v for k, v in report.items() if k not in ('tracked_files', 'native_result')}, ensure_ascii=False))
    print(json.dumps({'cache': result['cache'], 'tokens': result['prepared_input_tokens'],
                      'prediction': result['prediction']}, ensure_ascii=False))


if __name__ == '__main__':
    main()
