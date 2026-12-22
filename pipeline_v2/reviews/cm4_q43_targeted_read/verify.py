"""Verify saved isolated Q4.3 cases and read-only pilot input digests."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.cm4_q312_review.__main__ import load_sources
from pipeline_v2.experiments.cm4_q43_targeted_read.core import execute, validate_receipt


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input-dir', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args(argv)
    root = args.input_dir.resolve()
    output = args.output.resolve()
    if output.exists() or output.is_relative_to(root) or not output.is_relative_to(Path(__file__).resolve().parent):
        raise ValueError('Verification output must be new, within the Q4.3 report directory, and outside the saved inputs')
    hashes = read(root / 'INPUT_HASHES.json')
    for filename, expected in hashes.items():
        assert sha256(Path(filename).read_bytes()).hexdigest() == expected, filename
    cases = []
    for path in sorted(root.glob('*/REQUEST.json')):
        directory = path.parent
        request = read(path)
        sources = load_sources(str(directory / 'SOURCES.json'))
        saved = read(directory / 'RESULT.json')
        result = execute(request, sources)
        assert result == saved, directory.name
        dto = result['model_payload']
        assert set(dto) == {'excerpts'}
        assert all(set(row) == {'ref', 'text'} for row in dto['excerpts'])
        old = [{key: row[key] for key in ('ref', 'text')} for row in request['old_evidence']]
        assert dto['excerpts'][:len(old)] == old
        added = dto['excerpts'][len(old):]
        assert len(added) <= 1
        if added:
            target = result['host_target']
            assert result['stages']['FITTED'] == 'FITTED_MOCK_ONLY'
            assert result['stages']['AUTHORIZED'] == 'AUTHORIZED_CONTEXT_WINDOW_ONLY'
            lo, hi = target['actual_delivery_span']
            assert added[0]['text'].encode('utf-8') == sources[request['source']['case_id']][lo:hi]
        if result['simulated_receipt']:
            assert added and validate_receipt(result, result['simulated_receipt'])
        else:
            assert result['stages']['SIMULATED_DELIVERED'] is False
        assert result['runtime_authority'] is False and result['exact_runtime_fitter'] == 'UNKNOWN'
        cases.append(dict(case=directory.name, replay='EXACT', old_refs_preserved=True,
                          dto_keys='REF_TEXT_ONLY', receipt_checked=bool(result['simulated_receipt'])))
    assert len(cases) == read(root / 'SUMMARY.json')['cases']
    report = dict(cases=cases, input_files_unchanged=len(hashes),
                  core_sha256=sha256((ROOT / 'pipeline_v2/experiments/cm4_q43_targeted_read/core.py').read_bytes()).hexdigest(),
                  scope='ISOLATED_MOCK_REPLAY_NOT_RUNTIME_OR_SEMANTIC_ACCURACY')
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(report, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(cases=len(cases), input_files_unchanged=len(hashes), status='PASS')))


if __name__ == '__main__':
    main()
