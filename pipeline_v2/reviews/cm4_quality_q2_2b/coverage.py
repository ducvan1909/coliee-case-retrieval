"""Exact selected-byte accounting; full source binding is reported separately."""
import argparse
import hashlib
import json
from pathlib import Path
from replay import HERE, PACKAGE, load
from compare import readcsv, writecsv

def union_size(spans):
    total, end = 0, 0
    for a,b in sorted(spans):
        total += max(0,b-max(a,end))
        end = max(end,b)
    return total

def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--old-root', required=True, type=Path)
    ap.add_argument('--stage', required=True)
    args=ap.parse_args()
    from pipeline_v2.experiments.context_manager_v2 import whole_case_source_index as idx
    rules=load(PACKAGE+'.case_identity_rules',HERE/'stages'/args.stage/'case_identity_rules.py')
    rows=[]
    inventory=args.old_root/'pipeline_v2/reviews/cm4_profile_reference_offline_20261216/SAMPLE_INVENTORY.csv'
    for item in readcsv(inventory):
        raw=(args.old_root/'data/task1_train_files_2026/cases'/item['case_id']).read_bytes()
        assert hashlib.sha256(raw).hexdigest()==item['source_hash']
        index=idx.build_index(item['case_id'], item['source_version'], item['source_hash'], raw)
        regions=rules.profile_source_regions(raw,index)
        header=[(a,b) for kind,a,b in regions if kind=='header']
        extras=[(a,b) for kind,a,b in regions if kind!='header']
        for kind,a,b in regions:
            raw[a:b].decode('utf-8')
            assert 0<=a<b<=len(raw)
        rows.append(dict(case_id=item['case_id'],split=item['eval_split'],stage=args.stage,source_bytes=len(raw),
            header_bytes=union_size(header),first_paragraph_bytes=sum(b-a for k,a,b in regions if k=='first_paragraph'),
            ending_bytes=sum(b-a for k,a,b in regions if k=='ending'),
            extra_unique_bytes=union_size(header+extras)-union_size(header),
            selected_unique_bytes=union_size(header+extras),
            regions=json.dumps(regions),
            full_source_binding_bytes=len(raw),
            region_locator_tail_bytes=min(len(raw),rules.ENDING_SEARCH_BYTES)))
    writecsv(HERE/'SOURCE_COVERAGE.csv',rows)
    print(json.dumps(dict(cases=len(rows),source_bytes=sum(r['source_bytes'] for r in rows),
        extra_unique_bytes=sum(r['extra_unique_bytes'] for r in rows),
        selected_unique_bytes=sum(r['selected_unique_bytes'] for r in rows))))

if __name__=='__main__':
    main()
