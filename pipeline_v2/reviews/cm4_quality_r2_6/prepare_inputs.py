"""Main-owned allowlist bridge, not an evaluator or selector.

Historical R2.5 pack contains labels/Review decisions. Export only neutral
locators and native search observations for baseline reconstruction; selector
process must never open the original labelled pack. No label joins or metrics.
"""
import argparse
from hashlib import sha256
import json
from pathlib import Path

FIELDS = ('run_id','query_case','search_query_id','need_id','db_path','event_seq','status','observation')
FORBIDDEN = {'gold','verdict','prediction','review_actions','citation_relation','tp','fp','fn','cost_usd','usage'}

def reject_labels(value):
    if isinstance(value,dict):
        if FORBIDDEN & set(value):
            raise ValueError('Label/Review/accounting payload in neutral search observation')
        for item in value.values(): reject_labels(item)
    elif isinstance(value,list):
        for item in value: reject_labels(item)

def run(source, manifest, output):
    if output.exists(): raise FileExistsError('Neutral bridge is immutable; choose a fresh output path')
    raw=source.read_bytes(); receipt=json.loads(manifest.read_text(encoding='utf-8'))
    source_hash=sha256(raw).hexdigest()
    if source_hash != receipt['evidence_pack_sha256']: raise ValueError('R2.5 source-pack hash mismatch')
    records=[]
    for record in json.loads(raw.decode('utf-8'))['records']:
        neutral={key:record[key] for key in FIELDS}
        reject_labels(neutral)
        records.append(neutral)
    output.parent.mkdir(parents=True,exist_ok=True)
    payload={'purpose':'NEUTRAL_LOCATORS_AND_BASELINE_SEARCH_ORACLE_ONLY',
             'source_pack_sha256':source_hash,'records':records}
    output.write_text(json.dumps(payload,ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    return {'records':len(records),'bridge_path':str(output),'bridge_sha256':sha256(output.read_bytes()).hexdigest(),
            'source_pack_sha256':source_hash,'label_join_executed':False}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--source-pack',type=Path,required=True)
    parser.add_argument('--source-manifest',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();print(json.dumps(run(args.source_pack,args.source_manifest,args.output),indent=2))
