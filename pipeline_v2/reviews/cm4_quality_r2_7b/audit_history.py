"""Main-owned neutral history locators: no gold, verdict or scores in output.

The R2.5 host pack is only a locator source. R2.6 RAW_CHANNEL_AUDIT identifies
B0 preparations without reading any experimental pool/document selection.
"""
import argparse
from collections import Counter,defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.reviews.cm4_quality_r2_5.audit_data import raw_bytes

def read(path):
    return json.loads(raw_bytes(path).decode('utf-8'))

def run(source_pack,r26_dir,output):
    if output.exists():raise FileExistsError('Refusing to overwrite historical locators')
    manifest=read(Path(__file__).parent.parent/'cm4_quality_r2_5/DATA_MANIFEST.json')
    source=raw_bytes(source_pack)
    if sha256(source).hexdigest()!=manifest['evidence_pack_sha256']:raise ValueError('R2.5 source-pack mismatch')
    audit=r26_dir/'RAW_CHANNEL_AUDIT.csv';validation=read(r26_dir/'VALIDATION.json')
    if sha256(raw_bytes(audit)).hexdigest()!=validation['artifact_sha256']['RAW_CHANNEL_AUDIT.csv']:
        raise ValueError('R2.6 B0 locator audit changed')
    baseline=r26_dir/'BASELINE_DIFF.csv'
    if sha256(raw_bytes(baseline)).hexdigest()!=validation['artifact_sha256']['BASELINE_DIFF.csv']:
        raise ValueError('R2.6 preparation binding audit changed')
    with baseline.open(encoding='utf-8',newline='') as stream:
        expected_bindings={tuple(row[k] for k in ('run_id','query_case','search_query_id')):row['prepared_binding']
                           for row in csv.DictReader(stream)}
    paths=defaultdict(set)
    with audit.open(encoding='utf-8',newline='') as stream:
        for row in csv.DictReader(stream):
            key=tuple(row[k] for k in ('run_id','query_case','search_query_id'))
            paths[key].add(str(Path(row['lexical_receipt']).parents[2]/'prepared.json'))
    neutral=[];seen=set();mappings=Counter();cohorts=Counter();document_count=0
    for record in json.loads(source.decode('utf-8'))['records']:
        key=tuple(record[k] for k in ('run_id','query_case','search_query_id'))
        if key in seen or len(paths[key])!=1:raise ValueError('Duplicate scope or ambiguous B0 preparation')
        seen.add(key);helper=record['helper']
        admission_path=helper['admission_path'];admission_hash=helper['admission_sha256']
        if sha256(raw_bytes(admission_path)).hexdigest()!=admission_hash:raise ValueError('Admission changed')
        mapping='EXACT' if helper.get('ordered_mapping_status')=='EXACT' else 'UNKNOWN'
        neutral.append({'run_id':record['run_id'],'query_case_id':record['query_case'],
            'search_query_id':record['search_query_id'],'need_id':record['need_id'],
            'prepared_path':next(iter(paths[key])),'admission_path':admission_path,
            'prepared_binding':expected_bindings[key],
            'admission_sha256':admission_hash,'request_id':helper['request_id'],'mapping_status':mapping})
        mappings[mapping]+=1;cohorts[record['cohort']]+=1
        document_count+=len(record['observation']['dual_retrieval']['scored_passages'])
    if len(neutral)!=86 or document_count!=6354:raise ValueError('Historical denominator changed')
    output.parent.mkdir(parents=True,exist_ok=True)
    with output.open('x',encoding='utf-8',newline='\n') as stream:
        for record in neutral:stream.write(json.dumps(record,ensure_ascii=False,separators=(',',':'))+'\n')
    return {'records':len(neutral),'baseline_document_count':document_count,'cohorts':dict(cohorts),
            'mapping_status':dict(mappings),'source_pack_sha256':sha256(source).hexdigest(),
            'locators_sha256':sha256(raw_bytes(output)).hexdigest(),'output':str(output),
            'labels_verdict_scores_exported':False,'r26_nonbaseline_data_used':False}

if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--source-pack',type=Path,required=True)
    parser.add_argument('--r26-dir',type=Path,required=True);parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();print(json.dumps(run(args.source_pack,args.r26_dir,args.output),indent=2))
