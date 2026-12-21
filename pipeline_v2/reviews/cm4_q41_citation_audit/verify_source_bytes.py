"""Verify every post-fit evidence slice against independently pinned pilot source bytes."""
import argparse
from hashlib import sha256
import csv
import json
from pathlib import Path
import subprocess

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--audit',type=Path,required=True);p.add_argument('--pilot-root',type=Path,required=True);p.add_argument('--output',type=Path,required=True);args=p.parse_args()
    if not args.output.resolve().is_relative_to(HERE.resolve()) or args.output.exists():raise ValueError('Fresh output in audit scope required')
    locked_raw=subprocess.check_output(['git','show','0d1d5b4:pipeline_v2/reviews/cm4_r32b3b_pilot_evaluation_20261221/LOCKED_OUTPUTS.json'],cwd=ROOT)
    assert sha256(locked_raw).hexdigest()=='878bc044b7eb1e62d4bad3be04308128f40ea60e6b28c53dabc1056a7f527004'
    manifest_raw=(args.pilot_root/'MANIFEST.json').read_bytes();assert sha256(manifest_raw).hexdigest()==json.loads(locked_raw)['manifest_sha256']
    manifest={s['session_id']:s for s in json.loads(manifest_raw)['sessions']}
    audit=json.loads(args.audit.read_bytes());cache={};rows=[];checks={}
    for attempt in audit['attempt_rows']:
        path=args.pilot_root/'attempts'/attempt['attempt_id']/'prepared.json';raw=path.read_bytes()
        assert sha256(raw).hexdigest()==attempt['prepared_sha256'];checks[str(path)]=sha256(raw).hexdigest()
        prepared=json.loads(raw);canonical={r['ref']:r for r in prepared['manifest']['excerpts']}
        root=args.pilot_root/'sessions'/attempt['session_id'];pins=manifest[attempt['session_id']]['files']
        mapping_raw=(root/'sources.json').read_bytes();assert sha256(mapping_raw).hexdigest()==pins['sources.json'];checks[str(root/'sources.json')]=pins['sources.json']
        mapping=json.loads(mapping_raw)
        for evidence in (r for r in audit['evidence_rows'] if r['attempt_id']==attempt['attempt_id'] and r['session_id']==attempt['session_id']):
            source_path=(root/'sources'/mapping[evidence['case_id']]).resolve()
            if not source_path.is_relative_to((root/'sources').resolve()):raise ValueError('Foreign source path')
            key=str(source_path)
            if key not in cache:cache[key]=source_path.read_bytes()
            source=cache[key];expected=pins['sources/'+mapping[evidence['case_id']]]
            assert sha256(source).hexdigest()==expected==evidence['source_hash']
            checks[key]=expected;lo,hi=evidence['span_bytes'];text=canonical[evidence['ref']]['text'].encode('utf-8')
            assert source[lo:hi]==text and sha256(text).hexdigest()==evidence['text_sha256']
            source[:lo].decode('utf-8');source[:hi].decode('utf-8')
            rows.append(dict(pair_id=evidence['pair_id'],attempt_id=attempt['attempt_id'],session_id=attempt['session_id'],
                ref=evidence['ref'],case_id=evidence['case_id'],source_hash=expected,span_bytes=json.dumps([lo,hi]),
                source_pin='MATCH_SEALED_MANIFEST',literal_bytes='MATCH',UTF8_boundaries=True,
                semantic_citation_identity='NOT_ESTABLISHED'))
    assert len(rows)==477
    assert all(sha256(Path(path).read_bytes()).hexdigest()==expected for path,expected in checks.items())
    args.output.mkdir(parents=True)
    with (args.output/'SOURCE_BYTE_CHECKS.csv').open('w',encoding='utf-8',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    summary=dict(evidence_rows=len(rows),distinct_source_files=len(cache),all_literal_bytes_match=True,all_pins_match=True,
        source_before_after_unchanged=True,network_capture=False,semantic_identity='UNKNOWN',provider_calls=0)
    (args.output/'SUMMARY.json').write_text(json.dumps(summary,indent=2)+'\n',encoding='utf-8');print(json.dumps(summary))


if __name__=='__main__':main()
