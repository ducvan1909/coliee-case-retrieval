"""Bind all twenty locked Q4.3 cases to isolated Q4.3b fixture specifications."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
import sqlite3
from contextlib import closing

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')


def validate_prefix(ledger, expected_digest, prior, admission):
    """Anchor predecision state to an immutable, independently pinned ledger."""
    ledger = ledger.resolve()
    assert sha256(ledger.read_bytes()).hexdigest() == expected_digest, 'Pilot ledger no longer matches locked evaluation'
    with closing(sqlite3.connect(ledger.as_uri() + '?mode=ro&immutable=1', uri=True)) as db:
        prefix_records = [dict(json.loads(record), seq=seq) for seq, record in
                          db.execute('SELECT seq, record FROM events WHERE seq < ? ORDER BY seq', (admission['seq'],))]
        admitted = db.execute('SELECT record FROM events WHERE seq = ?', (admission['seq'],)).fetchone()
    assert prefix_records == prior['events'], 'Pre-admission prefix differs from locked native ledger'
    assert admitted and dict(json.loads(admitted[0]), seq=admission['seq']) == admission, 'Admission differs from locked native ledger'
    assert sha256(ledger.read_bytes()).hexdigest() == expected_digest, 'Ledger changed while being read'


def build(args):
    output = args.output.resolve()
    if output.exists() or not output.is_relative_to(HERE):
        raise ValueError('Fresh output within Q4.3b report directory required')
    old = ROOT / 'pipeline_v2/reviews/cm4_q43_targeted_read'
    for line in (old / 'OUTPUT_CHECKSUMS.sha256').read_text().splitlines():
        expected, filename = line.split('  ', 1)
        assert sha256((ROOT / filename).read_bytes()).hexdigest() == expected, filename
    locked_raw = subprocess.check_output(['git', 'show', '0d1d5b4:pipeline_v2/reviews/cm4_r32b3b_pilot_evaluation_20261221/LOCKED_OUTPUTS.json'], cwd=ROOT)
    assert sha256(locked_raw).hexdigest() == '878bc044b7eb1e62d4bad3be04308128f40ea60e6b28c53dabc1056a7f527004'
    locked = json.loads(locked_raw)
    sealed_input_hashes = {str(Path(name).resolve()): digest for name, digest in locked['input_hashes'].items()}
    inputs = {}
    def tracked(path):
        path = path.resolve()
        inputs[str(path)] = sha256(path.read_bytes()).hexdigest()
        return read(path)
    manifest = tracked(args.pilot_root / 'MANIFEST.json')
    assert inputs[str((args.pilot_root / 'MANIFEST.json').resolve())] == locked['manifest_sha256']
    records = []
    for path in sorted(args.q43_input_dir.glob('*/REQUEST.json')):
        directory = path.parent
        request = tracked(path)
        inventory = tracked(directory / 'SOURCES.json')
        metadata = tracked(directory / 'PROVENANCE.json')
        tracked(directory / 'RESULT.json')
        for row in inventory['files']:
            source = (Path(inventory['root']) / row['path']).resolve()
            assert source.is_relative_to(Path(inventory['root']).resolve())
            inputs[str(source)] = sha256(source.read_bytes()).hexdigest()
            assert inputs[str(source)] == row['sha256']
        spec = dict(historical_revision='a4544ef', pilot_root=str(args.pilot_root.resolve()),
                    q43_request_path=str(path.resolve()), q43_sources_path=str((directory / 'SOURCES.json').resolve()),
                    tokenizer_dir=str(args.tokenizer_dir.resolve()), runtime_code_root=str(args.runtime_code_root[0].resolve()),
                    assets_root=str(args.assets_root[0].resolve()),
                    fixture_root=str(ROOT / 'pipeline_v2/experiments/cm4_q43b_native_read/local' /
                                     sha256((str(output) + '/' + directory.name).encode()).hexdigest()[:8]))
        historical = metadata['classification'].startswith('HISTORICAL')
        if historical:
            scope = metadata['scope']
            session = next(s for s in locked['sessions'] if s['session_id'] == scope['session_id'])
            assert all(session['scope'][key] == scope[key] for key in ('query_case_id', 'need_id', 'search_query_id'))
            assert scope['candidate_case_id'] in session['conclusions']
            spec.update(attempt_id=metadata['attempt_id'], session_id=scope['session_id'])
            attempt = args.pilot_root / 'attempts' / spec['attempt_id']
            admission = tracked(attempt / 'admission.json')
            prepared = tracked(attempt / 'prepared.json')
            bindings = prepared['manifest']['code_binding']
            compatible = [candidate.resolve() for candidate in args.runtime_code_root
                          if all((candidate / name).is_file() and sha256((candidate / name).read_bytes()).hexdigest() == expected
                                 for name, expected in bindings.items())]
            if not compatible:
                raise ValueError('No supplied historical code view matches the snapshot code binding')
            spec['runtime_code_root'] = str(compatible[0])
            compatible_assets = [candidate.resolve() for candidate in args.assets_root
                                 if all((candidate / name).is_file() and sha256((candidate / name).read_bytes()).hexdigest() == expected
                                        for name, expected in bindings.items())]
            if not compatible_assets:
                raise ValueError('No supplied assets code view matches the snapshot code binding')
            spec['assets_root'] = str(compatible_assets[0])
            for name, expected in bindings.items():
                inputs[str(compatible[0] / name)] = expected
                inputs[str(compatible_assets[0] / name)] = expected
            prior = tracked(attempt / 'prior_events.json')
            assert admission['request_id'] == metadata['native_request_id'] == prepared['manifest']['request_id']
            assert admission['seq'] == scope['cutoff_seq']
            assert len(prior['events']) + 1 == admission['seq']
            session_root = args.pilot_root / 'sessions' / scope['session_id']
            ledger = (session_root / 'native/events.sqlite3').resolve()
            inputs[str(ledger)] = sha256(ledger.read_bytes()).hexdigest()
            validate_prefix(ledger, sealed_input_hashes[str(ledger)], prior, admission)
            sealed = next(s for s in manifest['sessions'] if s['session_id'] == scope['session_id'])
            for filename in ('PLAN.json', 'sources.json', 'mapping.json', 'observation.json', 'prefix.jsonl'):
                source = (session_root / filename).resolve()
                inputs[str(source)] = sha256(source.read_bytes()).hexdigest()
                assert inputs[str(source)] == sealed['files'][filename], filename
        else:
            spec.update(attempt_id=None, session_id=None)
        spec_path = output / directory.name / 'SPEC.json'
        write(spec_path, spec)
        records.append(dict(case=directory.name, historical=historical, specification=str(spec_path),
                            q43_locator=read(directory / 'RESULT.json')['locator']['status']))
    assert len(records) == tracked(args.q43_input_dir / 'SUMMARY.json')['cases'] == 20
    assert all(sha256(Path(name).read_bytes()).hexdigest() == expected for name, expected in inputs.items())
    write(output / 'SPECS.json', records)
    write(output / 'INPUT_HASHES.json', inputs)
    print(json.dumps(dict(cases=len(records), historical=sum(r['historical'] for r in records), inputs=len(inputs))))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ('pilot-root', 'q43-input-dir', 'tokenizer-dir', 'output'):
        parser.add_argument('--' + name, type=Path, required=True)
    parser.add_argument('--runtime-code-root', type=Path, nargs='+', required=True)
    parser.add_argument('--assets-root', type=Path, nargs='+', required=True)
    build(parser.parse_args())


if __name__ == '__main__':
    main()
