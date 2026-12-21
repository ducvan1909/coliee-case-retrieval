"""Verify scoped handoff, immutable independent findings and final local checks."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]


def readcsv(name):
    with (HERE/name).open(encoding='utf-8-sig',newline='') as file:return list(csv.DictReader(file))


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--report-dir',type=Path,default=HERE);args=p.parse_args()
    destination=args.report_dir.resolve()
    if not destination.is_relative_to(HERE.resolve()):raise ValueError('Reports must remain in audit scope')
    destination.mkdir(parents=True,exist_ok=True)
    lock=json.loads((HERE/'INDEPENDENT_LOCK.json').read_bytes())
    assert all(sha256((HERE/name).read_bytes()).hexdigest()==expected for name,expected in lock['findings_sha256'].items())
    pairs=readcsv('PAIR_ROWS.csv');assert len(pairs)==94
    assert len({r['pair_id'] for r in pairs})==94
    assert sum(r['decision']=='PENDING' for r in pairs)==17
    assert len(readcsv('DECISION_ROWS.csv'))==77 and len(readcsv('EVIDENCE_ROWS.csv'))==477
    assert len(readcsv('RESPONSE_SCHEMA_AUTHORITY.csv'))==77
    assert all(r['status']=='MATCH_FROZEN_RESPONSE_SCHEMA' for r in readcsv('RESPONSE_SCHEMA_AUTHORITY.csv'))
    assert len(readcsv('SOURCE_BYTE_CHECKS.csv'))==477
    assert all(r['literal_bytes']=='MATCH' and r['source_pin']=='MATCH_SEALED_MANIFEST' for r in readcsv('SOURCE_BYTE_CHECKS.csv'))
    assert len(readcsv('POST_LOCK_EVALUATION.csv'))==94
    inventory=json.loads((HERE/'SOURCE_INVENTORY.json').read_bytes())
    assert all(sha256(Path(path).read_bytes()).hexdigest()==expected for path,expected in inventory.items()),'Pilot input changed'
    changed=subprocess.check_output(['git','diff','c039e3c','--name-only'],cwd=ROOT,text=True).splitlines()
    assert all(path.startswith('pipeline_v2/reviews/cm4_q41_citation_audit/') for path in changed),changed
    command=[sys.executable,'-B','-m','unittest','discover','-s','pipeline_v2/reviews/cm4_q41_citation_audit','-p','test_*.py','-v']
    run=subprocess.run(command,cwd=ROOT,capture_output=True,text=True)
    result=dict(command=command,returncode=run.returncode,stdout=run.stdout,stderr=run.stderr,
        code_sha256={p.name:sha256(p.read_bytes()).hexdigest() for p in sorted(HERE.glob('*.py'))})
    (destination/'TEST_RESULTS.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    assert run.returncode==0,run.stderr
    (destination/'FINAL_CHECKS.json').write_text(json.dumps(dict(pairs=94,conclusions=77,pending=17,
        exact_source_evidence_rows=477,authoritative_schema_actions=77,
        independent_findings_lock_unchanged=True,pilot_source_hashes_unchanged=True,
        changes_confined_to_audit_directory=True,runtime_changed=False,Case_Profile_in_pilot='OFF',
        Q42_R33_results_read=False,new_provider_requests=0,new_tokens=0,new_provider_cost_usd=0,
        semantic_accuracy='NOT_ESTABLISHED_BY_PROTOCOL_CHECKS'),indent=2)+'\n',encoding='utf-8')
    print(run.stderr.strip())


if __name__=='__main__':main()
