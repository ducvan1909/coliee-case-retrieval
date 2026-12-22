"""Read locked Q4.3b specs and bind new, isolated Q4.3c comparison arms."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.cm4_q43b_native_read.core import probe


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def write(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, indent=2) + '\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--q43b-specs', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() or not output.is_relative_to(HERE):
        raise ValueError('Fresh Q4.3c report output required')
    old = ROOT / 'pipeline_v2/reviews/cm4_q43b_native_read'
    inputs = {}
    for line in (old / 'OUTPUT_CHECKSUMS.sha256').read_text().splitlines():
        expected, filename = line.split('  ', 1)
        assert sha256((ROOT / filename).read_bytes()).hexdigest() == expected, filename
        inputs[str(ROOT / filename)] = expected
    records = read(args.q43b_specs)
    assert len(records) == 20
    # Bind raw inputs to the independently sealed historical ledger through the
    # unchanged Q4.3b probe, not through a newly generated hash alone.
    original_hashes = read(args.q43b_specs.parent / 'INPUT_HASHES.json')
    for name, expected in original_hashes.items():
        assert sha256(Path(name).read_bytes()).hexdigest() == expected, name
    inputs.update(original_hashes)
    output.mkdir(parents=True)
    specifications = []
    for record in records:
        original_path = Path(record['specification'])
        spec = read(original_path)
        inputs[str(original_path)] = sha256(original_path.read_bytes()).hexdigest()
        original = read(Path(spec['q43_request_path']))
        historical = bool(record['historical'])
        # This chooses experimental lanes by already declared authority, never
        # by gold, verdict, an ID condition or a future outcome.
        from pipeline_v2.experiments.cm4_q43_targeted_read.core import execute
        from pipeline_v2.experiments.cm4_q312_review.__main__ import load_sources
        control = execute(original, load_sources(spec['q43_sources_path']))
        eligible = historical and control['stages']['AUTHORIZED'] == 'AUTHORIZED_CONTEXT_WINDOW_ONLY'
        if historical:
            checked = probe(spec)
            assert not checked['blockers'], checked['blockers']
            inputs.update(checked['input_hashes'])
        for arm in (('A_ORIGINAL', 'B_Q43B', 'C_RETAIN', 'D_REUSE') if eligible else ('C_RETAIN',)):
            name = record['case'] + '__' + arm
            bound = dict(spec, arm=arm, fixture_root=str(ROOT / 'pipeline_v2/experiments/cm4_q43c_evidence_retention/local' /
                                                       sha256((str(output) + name).encode()).hexdigest()[:8]))
            path = output / name / 'SPEC.json'
            write(path, bound)
            specifications.append(dict(case=record['case'], arm=arm, key=name, historical=historical,
                                       specification=str(path), eligible=eligible))
    assert len(specifications) == 26
    assert all(sha256(Path(name).read_bytes()).hexdigest() == digest for name, digest in inputs.items())
    write(output / 'SPECS.json', specifications)
    write(output / 'INPUT_HASHES.json', inputs)
    print(json.dumps(dict(rows=len(specifications), historical_rows=sum(r['historical'] for r in specifications), inputs=len(inputs))))


if __name__ == '__main__':
    main()
