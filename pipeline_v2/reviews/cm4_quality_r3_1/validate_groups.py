"""Extra pure synthetic integration: ties, repeated hits, shared need and cross-run IDs."""
import csv,json,pathlib,sys
from collections import Counter
from unittest.mock import patch
ROOT=pathlib.Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import read,logical_id
from pipeline_v2.experiments.cm4_r31_shortlist import core
from pipeline_v2.experiments.cm4_r31_shortlist.tests.fixture import make_tree,sha,ordered_refs

def run(root):
    root=pathlib.Path(root).resolve()
    if root.exists():raise ValueError('Fresh synthetic root required')
    manifest_path=make_tree(root/'source');manifest=read(manifest_path);source=root/'source'
    bundle=read(source/'bundle.json');old_ids=[logical_id(a,bundle['scorer']) for a in bundle['arms']]
    fields=('run_id','query_case_id','search_query_id','need_id')
    scopes=list(dict.fromkeys(tuple(a[k] for k in fields) for a in bundle['arms']))
    first=scopes[0]
    second=next(s for s in scopes if s[:2]==first[:2] and s!=first)
    third=next(s for s in scopes if s[0]!=first[0])
    positions={scope:index for index,scope in enumerate(scopes)}
    changed={}
    for arm in bundle['arms']:
        old_scope=tuple(arm[k] for k in fields);arm['need_id']='unique-need-'+str(positions[old_scope])
        if old_scope in (first,second,third):arm['need_id']='shared-need'
        if old_scope in (first,third):
            arm['query_case_id']=first[1];arm['search_query_id']='same-search-id'
        changed[old_scope]=tuple(arm[k] for k in fields)
    new_ids=[logical_id(a,bundle['scorer']) for a in bundle['arms']];ids=dict(zip(old_ids,new_ids))
    def dump(path,value):path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    dump(source/'bundle.json',bundle)
    for path in source.glob('receipt-*.json'):
        raw=read(path);raw['logical_id']=ids[raw['logical_id']];raw['scores']=[0.0]*len(raw['scores']);dump(path,raw)
    for row in manifest['selections']:
        row['logical_id']=ids[row['logical_id']]
        if row.get('alias_of'):row['alias_of']=ids[row['alias_of']]
    selections={r['logical_id']:r for r in manifest['selections']}
    results={key:dict(receipt=read(source/r['receipt']),origin=r['origin'],attempt_id=r['attempt_id']) for key,r in selections.items()}
    binding=fingerprint(results);lock=read(source/'results_lock.json');lock['binding']=binding;dump(source/'results_lock.json',lock)
    groups={}
    for arm in bundle['arms']:groups.setdefault(tuple(arm[k] for k in fields),{})[arm['variant']]=arm
    expected_rows=[];cases={}
    for key,variants in groups.items():
        refs={}
        for variant in ('BASELINE','CONTEXT'):
            arm=variants[variant];raw=results[logical_id(arm,bundle['scorer'])]['receipt'];refs[variant]=ordered_refs(arm,raw)
            passages={p['hit_ref']:p for p in arm['passages']}
            cases[key,variant]=[passages[ref]['case_id'] for ref in refs[variant]]
        expected_rows.append(dict(zip(fields[:3],key[:3]),variant='CONTEXT',baseline_refs=refs['BASELINE'],variant_refs=refs['CONTEXT']))
    dump(source/'evaluation.json',dict(merged_complete=True,continuation_result_binding=binding,results_binding=fingerprint(dict(continuation_result_binding=binding,bundle=fingerprint(bundle),receipts={k:v['receipt'] for k,v in results.items()})),per_search_query=expected_rows))
    manifest['files']={p.relative_to(source).as_posix():sha(p) for p in source.iterdir() if p.is_file()};dump(manifest_path,manifest)
    with patch('socket.socket.connect',side_effect=AssertionError('Network forbidden')),patch('sqlite3.connect',side_effect=AssertionError('Database forbidden')):
        summary=core.reconstruct(manifest_path,root/'out')
    assert summary['groups']==51 and summary['ordered_refs_status']=='MATCH'
    for variant in ('BASELINE','CONTEXT'):
        total_cases=sum(len(set(cases[key,variant])) for key in groups)
        overlap=len(set(cases[changed[first],variant]) & set(cases[changed[second],variant]))
        assert overlap>0
        cross_run_overlap=len(set(cases[changed[first],variant]) & set(cases[changed[third],variant]))
        assert cross_run_overlap>0
        assert summary['totals'][variant]['candidate_cases_per_search_query']==total_cases
        assert summary['totals'][variant]['unique_need_candidate_pairs']==total_cases-overlap
        assert summary['totals'][variant]['hits']==510
    duplicate_hits=max(Counter(cases[changed[first],'BASELINE']).values());assert duplicate_hits>1
    with (root/'out/HITS.csv').open(encoding='utf-8',newline='') as f:rows=list(csv.DictReader(f))
    for original in (first,third):
        key=changed[original];actual=[r['hit_ref'] for r in rows if tuple(r[k] for k in fields)==key and r['variant']=='BASELINE']
        assert len(actual)==10
    result=dict(status='SYNTHETIC_GROUP_SCENARIOS_PASS',groups=51,hits_per_variant=510,max_selected_hits_same_candidate=duplicate_hits,shared_need_dedup_only_within_run=True,cross_run_identical_query_case_search_and_need_kept_separate=True,tie_oracle_refs_match=True,totals=summary['totals'],network_calls=0,database_calls=0)
    dump(root/'VALIDATION.json',result);return result

if __name__=='__main__':print(json.dumps(run(sys.argv[1]),indent=2))
