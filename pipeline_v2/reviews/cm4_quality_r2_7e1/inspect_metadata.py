"""Read filtered capture metadata and four identity columns; never open retrieval data."""
import argparse,csv,json
from pathlib import Path
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import read
from pipeline_v2.experiments.cm4_controlled_rerank.legacy_snapshot import digest
from pipeline_v2.experiments.cm4_controlled_rerank.replacement import APPROVED,DECISION_COMMIT,REAL_REGISTRY_ROOT

def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--snapshot-manifest',type=Path,required=True)
    parser.add_argument('--inventory-csv',type=Path,required=True)
    parser.add_argument('--inventory-output',type=Path,required=True)
    args=parser.parse_args()
    if digest(args.snapshot_manifest)!=APPROVED['manifest_sha256']:
        raise ValueError('Approved manifest hash required')
    manifest=read(args.snapshot_manifest)
    entries=manifest['files']; files={item['relpath']:item['sha256'] for item in entries}
    if len(files)!=len(entries) or len(files)!=726:
        raise ValueError('Duplicate or incomplete capture metadata')
    scopes=[]
    with args.inventory_csv.open(encoding='utf-8-sig',newline='') as stream:
        for row in csv.DictReader(stream):
            if row['run_id'] in ('PROD_SELECTED10_EVFIX','PROD_CONTINUE_C74BFD'):
                scopes.append(dict(run_id=row['run_id'],query_case_id=row['query_case'],search_query_id=row['search_query_id'],need_id=row['need_id']))
    fields=('run_id','query_case_id','search_query_id','need_id')
    scopes.sort(key=lambda row:tuple(row[key] for key in fields))
    inventory={'scopes':scopes}
    if len(scopes)!=51 or fingerprint(inventory)!='2554255173f3bafddd47558c88e9d2f1132f6cdd07111dbee4adca3918159f61':
        raise ValueError('Independent inventory identity mismatch')
    # Exclusive output never overwrites a prior operator artifact.
    with args.inventory_output.open('x',encoding='utf-8',newline='\n') as stream:
        json.dump(inventory,stream,ensure_ascii=False,indent=2);stream.write('\n')
    print(json.dumps(dict(status='METADATA_ONLY_NOT_DISPATCH_AUTHORIZATION',decision_commit=DECISION_COMMIT,parent_digest=fingerprint(files),inventory_fingerprint=fingerprint(inventory),scopes=len(scopes),registry_root=str(REAL_REGISTRY_ROOT.resolve())),indent=2))
if __name__=='__main__':main()
