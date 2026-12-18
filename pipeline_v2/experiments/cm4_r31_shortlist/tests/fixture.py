"""Independent artifact fixtures and oracle for R3.1; synthetic only."""
import hashlib,json
from pathlib import Path
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import logical_id,costs,read
from pipeline_v2.experiments.cm4_controlled_rerank.engine import signature
from pipeline_v2.reviews.cm4_quality_r2_7c1.mock_b2 import create

ROOT=Path(__file__).resolve().parents[4]
BLUEPRINT=ROOT/'pipeline_v2/reviews/cm4_quality_r2_7c1/B2_BLUEPRINT.json'
ORIGINAL='4266aac9d0fc42a1aabe0a30dd512143'

def sha(path):return hashlib.sha256(Path(path).read_bytes()).hexdigest()
def dump(path,value):Path(path).write_text(json.dumps(value,ensure_ascii=False,sort_keys=True,indent=2)+'\n',encoding='utf-8')
def independent_score(arm,index):
    # Deterministic values with exact ties across some refs to test explicit tie breaks.
    return float((index//2 + (1 if arm['variant']=='CONTEXT' and index%7==0 else 0))%17)
def ordered_refs(arm,receipt):
    scored=[]
    for passage,score in zip(arm['passages'],receipt['scores']):
        scored.append((score,passage['case_rank'],passage['hit_ref']))
    return [ref for _,_,ref in sorted(scored,key=lambda x:(-x[0],x[1],x[2]))[:10]]

def make_tree(root, *, evaluation=True):
    root=Path(root);root.mkdir(parents=True)
    blueprint=read(BLUEPRINT);bundle,_=create(blueprint)
    dump(root/'bundle.json',bundle)
    arms={logical_id(a,bundle['scorer']):a for a in bundle['arms']}
    by_signature={};receipts={};selections=[]
    for logical,arm in arms.items():
        sig=signature(arm,bundle);source=by_signature.setdefault(sig,logical)
        attempt=f'{len(receipts)+1000:032x}' if source==logical else receipts[source]['attempt_id']
        if source==logical:
            scores=[independent_score(arm,i) for i in range(len(arm['passages']))]
            receipts[logical]={'logical_id':logical,'attempt_id':attempt,'mode':'mock','call_id':'mock-call-'+attempt,'model':bundle['scorer']['model'],'revision':bundle['scorer']['revision'],'scores':scores,'pair_tokens':arm['pair_tokens'],'input_tokens':sum(arm['pair_tokens']),'output_tokens':0}
            dump(root/f'receipt-{len(receipts):03}.json',receipts[logical])
            receipt_path=f'receipt-{len(receipts):03}.json'
            receipts[logical]['_path']=receipt_path
        else:
            receipts[logical]=receipts[source]
            receipt_path=receipts[source]['_path']
        selections.append({'logical_id':logical,'receipt':receipt_path,'origin':'parent' if source==logical else 'parent','attempt_id':attempt,'alias_of':None if source==logical else source})
    # Pick replacement child receipt for the approved interrupted logical arm.
    # This fixture has the exact old logical shape; mutate only the selected receipt identity.
    base=next((a for a in bundle['arms'] if a['variant']=='BASELINE'),None)
    interrupted=next((logical for logical,a in arms.items() if a['variant']=='BASELINE'),None)
    if interrupted:
        row=next(r for r in selections if r['logical_id']==interrupted and r['alias_of'] is None)
        if row['attempt_id']==ORIGINAL:
            row['attempt_id']=f'{999999:032x}'
    evaluation_rows=[]
    scopes={}
    for arm in bundle['arms']:
        scopes.setdefault(tuple(arm[k] for k in ('run_id','query_case_id','search_query_id')), {})[arm['variant']]=arm
    for key,variants in scopes.items():
        b=variants['BASELINE'];c=variants['CONTEXT'];br=receipts[logical_id(b,bundle['scorer'])];cr=receipts[logical_id(c,bundle['scorer'])]
        evaluation_rows.append({'run_id':key[0],'query_case_id':key[1],'search_query_id':key[2],'variant':'CONTEXT','baseline_refs':ordered_refs(b,br),'variant_refs':ordered_refs(c,cr)})
    results={}
    for row in selections:
        r=receipts[row['logical_id']]
        results[row['logical_id']]={'receipt':{k:v for k,v in r.items() if not k.startswith('_')},'origin':row['origin'],'attempt_id':row['attempt_id']}
    lock={'binding':fingerprint(results),'parent_digest':'a'*64};dump(root/'results_lock.json',lock)
    files={p.relative_to(root).as_posix():sha(p) for p in root.iterdir() if p.is_file() and p.name not in ('manifest.json','evaluation.json')}
    manifest={'schema':'cm4-r31-v1','profile':'synthetic','source_root':str(root),'files':files,'bundle':'bundle.json','results_lock':'results_lock.json','parent_digest':'a'*64,'selections':selections,'expected_counts':{'scopes':51,'receipts':124,'aliases':29}}
    if evaluation:
        # Bind exactly reconstructed logical results as the production contract expects.
        manifest['evaluation']='evaluation.json'
        dump(root/'evaluation.json',{'merged_complete':True,'continuation_result_binding':fingerprint(results),'results_binding':fingerprint({'continuation_result_binding':fingerprint(results),'bundle':fingerprint(bundle),'receipts':{k:v['receipt'] for k,v in results.items()}}),'per_search_query':evaluation_rows})
        files={p.relative_to(root).as_posix():sha(p) for p in root.iterdir() if p.is_file() and p.name not in ('manifest.json',)}
        manifest['files']=files
    manifest_path=root.parent/(root.name+'-manifest.json')
    dump(manifest_path,manifest)
    return manifest_path
