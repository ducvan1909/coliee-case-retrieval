"""Validate exact recorded actions against frozen response schemas, without a host."""
import argparse
from collections import Counter
from hashlib import sha256
import csv
import json
from pathlib import Path
import sys
import jsonschema

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode('utf-8')


def contains_key(value,key):
    if isinstance(value,dict):return key in value or any(contains_key(v,key) for v in value.values())
    if isinstance(value,list):return any(contains_key(v,key) for v in value)
    return False


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--audit',type=Path,required=True);p.add_argument('--pilot-root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    if not args.output.resolve().is_relative_to(HERE.resolve()) or args.output.exists():raise ValueError('Fresh output in audit scope required')
    audit=json.loads(args.audit.read_bytes());rows=[]
    for attempt in audit['attempt_rows']:
        directory=(args.pilot_root/'attempts'/attempt['attempt_id']).resolve()
        if not directory.is_relative_to(args.pilot_root.resolve()):raise ValueError('Attempt outside pilot')
        prepared_raw=(directory/'prepared.json').read_bytes();receipt_raw=(directory/'receipt.json').read_bytes()
        assert sha256(prepared_raw).hexdigest()==attempt['prepared_sha256']
        assert sha256(receipt_raw).hexdigest()==attempt['receipt_sha256']
        prepared=json.loads(prepared_raw);receipt=json.loads(receipt_raw)
        schema=prepared['manifest']['schema'];action=json.loads(receipt['action']) if isinstance(receipt['action'],str) else receipt['action']
        assert sha256(canonical(schema)).hexdigest()==prepared['manifest']['schema_sha256']
        unresolved=contains_key(schema,'spec_ref')
        errors=list(jsonschema.Draft202012Validator(schema).iter_errors(action))
        status='UNKNOWN_UNRESOLVED_SPEC' if unresolved else 'MATCH_FROZEN_RESPONSE_SCHEMA' if not errors else 'UNKNOWN_RESPONSE_SCHEMA_MISMATCH'
        rows.append(dict(pair_id=attempt['pair_id'],attempt_id=attempt['attempt_id'],session_id=attempt['session_id'],
            native_request_id=attempt['native_request_id'],response_schema_sha256=prepared['manifest']['schema_sha256'],
            exact_receipt_action=True,action_modified=False,status=status,error_count=len(errors),
            errors=json.dumps([e.message for e in errors]),semantic_citation_authority='NOT_ESTABLISHED',
            readiness_and_gate_replayed=False))
        assert (directory/'prepared.json').read_bytes()==prepared_raw and (directory/'receipt.json').read_bytes()==receipt_raw
    args.output.mkdir(parents=True)
    with (args.output/'RESPONSE_SCHEMA_AUTHORITY.csv').open('w',encoding='utf-8',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    summary=dict(rows=len(rows),statuses=dict(Counter(r['status'] for r in rows)),
        proof='FROZEN_SCHEMA_MEMBERSHIP_NOT_SEMANTIC_OR_DYNAMIC_GATE_REPLAY',provider_calls=0)
    (args.output/'SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8');print(json.dumps(summary))


if __name__=='__main__':main()
