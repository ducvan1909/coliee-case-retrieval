"""Repeated selector-only CPU measurement; no profile extraction extension."""
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter,process_time

HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE))
from audit_regions import select_policy,POLICIES,extractor_digest,EXPECTED_EXTRACTOR_SHA256
from pipeline_v2.experiments.context_manager_v2.whole_case_source_index import build_index

REPEATS=1000


def main():
    digests=json.loads((HERE/'FIXTURE_DIGESTS.json').read_bytes());sources=[]
    for cohort,entry in digests.items():
        if not isinstance(entry,dict):continue
        path=HERE/entry['manifest'];data=path.read_bytes()
        if sha256(data).hexdigest()!=entry['sha256']:raise ValueError('Fixed fixture changed')
        result_path=HERE/('RESULTS.json' if cohort=='primary' else 'recognized_regions/RESULTS.json')
        fixed=json.loads(result_path.read_bytes())
        for case in json.loads(data)['cases']:
            raw=case['raw_text'].encode('utf-8')
            sources.append((cohort,case['case_id'],case['source_version'],sha256(raw).hexdigest(),raw,
                            fixed['fixture_results'][case['id']]['selections']))
    primary=json.loads((HERE/'RESULTS.json').read_bytes())
    for record in primary['historical_results']:
        raw=Path(record['source_path']).read_bytes()
        sources.append(('known_historical',record['case_id'],record['source_version'],record['source_hash'],raw,record['selections']))
    rows=[]
    if extractor_digest()!=EXPECTED_EXTRACTOR_SHA256:raise ValueError('Q2.2 changed')
    for cohort,case_id,version,digest,raw,expected in sources:
        index=build_index(case_id,version,digest,raw)
        for policy in POLICIES:
            before=select_policy(index,policy)
            assert before['spans']==expected[policy]['spans']
            cpu,wall=process_time(),perf_counter()
            for _ in range(REPEATS):result=select_policy(index,policy)
            cpu_ms,wall_ms=(process_time()-cpu)*1000,(perf_counter()-wall)*1000
            assert result==before
            rows.append(dict(cohort=cohort,case_id=case_id,policy=policy,repeats=REPEATS,
                cpu_block_ms=cpu_ms,wall_block_ms=wall_ms,cpu_mean_ms=cpu_ms/REPEATS,
                wall_mean_ms=wall_ms/REPEATS,unique_bytes=result['unique_bytes'],added_bytes=result['added_bytes']))
    if extractor_digest()!=EXPECTED_EXTRACTOR_SHA256:raise ValueError('Q2.2 changed')
    output=dict(repeats=REPEATS,sources=len(sources),extractor_sha256=extractor_digest(),rows=rows,
        note='One new local index per source for this selector-only microbenchmark, reused in 1000 calls per policy; no production cache or extended field extractor. Policy order fixed, one block/sample, timer quantization and warm-up effects apply. Source/index/profile construction and byte copy are excluded.')
    (HERE/'CPU_BENCHMARK.json').write_text(json.dumps(output,indent=2),encoding='utf-8')
    with (HERE/'CPU_BENCHMARK.csv').open('w',newline='',encoding='utf-8') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    summary=[]
    for cohort in ('primary','supplemental','known_historical'):
        for policy in POLICIES:
            selected=[r for r in rows if r['cohort']==cohort and r['policy']==policy]
            summary.append(dict(cohort=cohort,policy=policy,
                cpu_mean_sum_ms=sum(r['cpu_mean_ms'] for r in selected),
                wall_mean_sum_ms=sum(r['wall_mean_ms'] for r in selected)))
    print(json.dumps(summary,indent=2))


if __name__=='__main__':main()
