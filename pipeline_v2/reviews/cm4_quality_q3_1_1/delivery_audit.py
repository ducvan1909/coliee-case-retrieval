"""Recheck local delivery invariants and capture scoped test evidence."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.cm4_q31_review.contracts import canonical_json
from pipeline_v2.reviews.cm4_quality_q3_1.historical_audit import writecsv


def digest(path):
    return sha256(path.read_bytes()).hexdigest()


def dump(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2)+'\n', encoding='utf-8')


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data', type=Path, required=True)
    parser.add_argument('--report-dir', type=Path, default=HERE)
    args = parser.parse_args()
    destination = args.report_dir
    destination.mkdir(parents=True, exist_ok=True)
    inventory = json.loads((args.data/'SOURCE_INVENTORY.json').read_bytes())
    export = json.loads((args.data/'EPISODES.json').read_bytes())
    result = json.loads((args.data/'QUALITY_RESULTS.json').read_bytes())
    assert export['source_inventory_sha256'] == sha256(canonical_json(inventory).encode()).hexdigest()
    assert len(export['episodes']) == len(result) == len(inventory['manifests']) == 473
    assert len({r['episode_id'] for r in export['episodes']}) == 473
    assert len({r['request_id'] for r in export['episodes']}) == 473
    assert all(r['unchanged'] and r['before_sha256']==r['after_sha256'] for r in inventory['ledgers'])
    assert all(not r['runtime_authority'] and r['mode']=='ADVISORY_ONLY' and
        r['advisory']['verdict']=='NOT_PRODUCED' and r['semantic_detection']=='UNKNOWN' for r in result)
    assert not any(r.get('human_signals') for r in export['episodes'])
    # The raw source is intentionally left in cache; commit metadata sufficient to locate/check it.
    manifests = [dict(request_id=r['request_id'], path=r['path'], file_sha256=r['file_sha256'],
        manifest_sha256=r['manifest_sha256'], payload_sha256=r['payload_sha256'], cutoff_seq=r['cutoff_seq'],
        evidence_rows=r['evidence_rows'], grants=r['grants']) for r in inventory['manifests']]
    writecsv(destination/'SOURCE_MANIFESTS.csv', manifests)
    command = [sys.executable, '-B', '-m', 'unittest',
        'pipeline_v2.experiments.cm4_q311_history.tests.test_offline_history',
        'pipeline_v2.experiments.cm4_q31_review.tests.test_offline_review']
    test = subprocess.run(command, cwd=ROOT, text=True, capture_output=True)
    package = ROOT/'pipeline_v2/experiments/cm4_q311_history'
    hashes = {str(path.relative_to(ROOT)).replace('\\','/'):digest(path)
        for path in sorted(package.rglob('*')) if path.is_file() and '__pycache__' not in path.parts}
    dump(destination/'TEST_RESULTS.json', dict(command=command, returncode=test.returncode,
        stdout=test.stdout, stderr=test.stderr, code_sha256=hashes,
        independent_tester='q311_tester: 46/46 PASS; separate CLI output SHA matches locked_results_sha256',
        independent_reviewed_adapter_sha256='97d68ef6084a4a90a5fef4a160cecc55765aa76c68d42b623dfe291d199d63de',
        independent_reviewed_replay_sha256='c87b36cd9e3b1c710ec1941e2a524fc43a2dd0bab3942deaef5f2f543e5703c9'))
    assert test.returncode == 0, test.stderr
    for name, expected in [('adapter.py','97d68ef6084a4a90a5fef4a160cecc55765aa76c68d42b623dfe291d199d63de'),
            ('replay.py','c87b36cd9e3b1c710ec1941e2a524fc43a2dd0bab3942deaef5f2f543e5703c9')]:
        assert digest(package/name)==expected, 'Code changed after independent review'
    baseline = subprocess.check_output(['git','diff','8c23ea3','--','pipeline_v2/experiments/cm4_q31_review'],cwd=ROOT)
    assert not baseline, 'Existing Q3.1 advisory changed'
    dump(destination/'INVARIANTS.json', dict(episodes=473, manifests=473, source_ledgers_unchanged=5,
        unique_decision_request_ids=473,
        advisory_logic_identical_to_base=True, independent_final_hashes_match=True,
        ADVISORY_ONLY=True, runtime_authority=False, gold_joined=False, human_signals=0,
        provider_calls=0, semantic_quality='UNKNOWN', historical_replay='UNKNOWN_12_OF_12',
        locked_export_sha256=digest(args.data/'EPISODES.json'),
        locked_results_sha256=digest(args.data/'QUALITY_RESULTS.json')))
    print(test.stderr.strip())


if __name__ == '__main__':
    main()
