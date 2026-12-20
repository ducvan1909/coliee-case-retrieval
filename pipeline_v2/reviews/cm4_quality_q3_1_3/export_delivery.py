"""Export admission-time reading-option flags; never read future receipts/labels."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
from time import perf_counter,process_time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from pipeline_v2.reviews.cm4_quality_q3_1.historical_audit import CASES,digest,writecsv
from pipeline_v2.reviews.cm4_quality_q3_1_1.export_history import episode_from_wire
from pipeline_v2.reviews.cm4_quality_q3_1_2.export_history import capabilities


def dump(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--main-root',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    parser.add_argument('--report-dir',type=Path,default=HERE)
    args=parser.parse_args()
    cpu,wall=process_time(),perf_counter()
    inputs=json.loads(args.input.read_bytes())
    episodes={r['request_id']:r for r in inputs['episodes']}
    proofs,ledgers,missing,seen=[],[],[],set()
    for run,query_case,relative in CASES:
        directory=args.main_root/'cache/cm4-runs'/relative/'work/native/session'
        path=directory/'events.sqlite3'
        if any(path.with_name(path.name+suffix).exists() for suffix in ('-wal','-shm')):raise ValueError('Consistent snapshot required')
        before=digest(path)
        connection=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
        try:
            for seq,record in connection.execute("SELECT seq,record FROM events WHERE json_extract(record,'$.kind')='request_admitted' ORDER BY seq"):
                request=json.loads(record);rid=request['request_id']
                if rid not in episodes:continue
                if rid in seen:raise ValueError('Duplicate native admission')
                seen.add(rid)
                episode=episodes[rid]
                base,_=episode_from_wire(run,query_case,seq,request,directory,before)
                payload=json.loads(request['payload'])
                extra,assessments=capabilities(base,payload)
                if {**base,'extra_grants':extra,'grant_assessments':assessments}!=episode:
                    raise ValueError('Q312 frozen admission/capability drift')
                menu=(payload.get('m6') or {}).get('reading_options') or {}
                for grant in episode['grants']+episode['extra_grants']:
                    origin=grant['origin_proof'];option=menu.get(origin['target_ref']) or {}
                    if (option.get('case_id')!=grant['case_id'] or option.get('span_bytes')!=grant['span_bytes']):
                        raise ValueError('Reading window differs from grant')
                    if any(type(option.get(key)) is not bool for key in ('currently_visible','previously_delivered')):
                        missing.append(dict(request_id=rid,grant_id=grant['id'],reason='FLAGS_UNEXPORTED'));continue
                    proof={key:grant[key] for key in ('episode_id','need_id','role','case_id','source_hash','span_bytes')}
                    proof.update(request_id=rid,cutoff_seq=seq,grant_id=grant['id'],proof=dict(
                        kind='FROZEN_READING_OPTION_FLAGS',target_ref=origin['target_ref'],tool=origin['tool'],
                        payload_sha256=origin['payload_sha256'],currently_visible=option['currently_visible'],
                        previously_delivered=option['previously_delivered']))
                    proofs.append(proof)
        finally:connection.close()
        if digest(path)!=before:raise ValueError('Historical ledger changed')
        ledgers.append(dict(path=str(path),sha256=before,unchanged=True))
        print(json.dumps(dict(query_case=query_case,proofs=len(proofs))),flush=True)
    if seen!=set(episodes) or len(seen)!=473:raise ValueError('Incomplete historical cohort')
    dump(args.output,proofs)
    args.report_dir.mkdir(parents=True,exist_ok=True)
    writecsv(args.report_dir/'DELIVERY_FLAGS.csv',[dict(**{k:r[k] for k in ('request_id','grant_id','role','case_id','source_hash','cutoff_seq')},
        span_bytes=json.dumps(r['span_bytes']),**r['proof']) for r in proofs])
    dump(args.report_dir/'DELIVERY_EXPORT_SUMMARY.json',dict(episodes=473,proofs=len(proofs),missing_flags=missing,
        known_revisit=sum(r['proof']['previously_delivered'] for r in proofs),
        not_fully_delivered=sum(not r['proof']['previously_delivered'] for r in proofs),
        currently_visible=sum(r['proof']['currently_visible'] for r in proofs),ledgers=ledgers,
        input_sha256=digest(args.input),delivery_file_sha256=digest(args.output),
        classification='LOG_OBSERVED_FROZEN_HOST_FLAGS_NOT_INDEPENDENT_RECEIPT_REPLAY',
        false_flag_does_not_prove_zero_prior_bytes=True,provider_calls=0,labels_parsed=False,
        wall_seconds=perf_counter()-wall,cpu_seconds=process_time()-cpu))


if __name__=='__main__':main()
