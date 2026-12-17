"""Freeze selectors before any evaluator joins labels or costs."""
import argparse,json,time
from hashlib import sha256
from pathlib import Path
import sys
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.reviews.cm4_quality_r2_5.audit_data import write_csv
from pipeline_v2.reviews.cm4_quality_r2_6.adapter import extract,leads_for,document_evidence
from pipeline_v2.reviews.cm4_quality_r2_6.fusion import select
HERE=Path(__file__).parent

def run(pack):
    dest=HERE/'RESULTS';dest.mkdir(exist_ok=True)
    if (HERE/'SELECTION_LOCK.json').exists():raise FileExistsError('Selection already frozen; no overwrite or tuning')
    wall=time.perf_counter();cpu=time.process_time();items,diff=extract(pack)
    frozen=[]
    for item in items:
        out={k:v for k,v in item.items() if k!='prepared'};out['selections']={}
        if item['status']=='RECONSTRUCTED':
            for method in ('baseline','rrf_k20','quota10','protect5_agreement'):
                pool=select(item['input'],method);passages,missing=leads_for(item['fullbranch_evidence'],pool,item['prepared'])
                out['selections'][method]={'pool':pool,'passages':passages,'documents':document_evidence(passages),'missing_passage_cases':missing}
        frozen.append(out)
    output=dest/'FROZEN_SELECTIONS.json';output.write_text(json.dumps(frozen,ensure_ascii=False),encoding='utf-8')
    inputs=[i.get('input') for i in items]
    lock={'input_sha256':fingerprint(inputs),'selection_sha256':fingerprint(frozen),'output_file_sha256':sha256(output.read_bytes()).hexdigest(),
        'scoped_input_sha256':fingerprint([{k:i.get(k) for k in ('run_id','query_case','search_query_id','input')} for i in items]),
        'bridge_sha256':sha256(pack.read_bytes()).hexdigest(),'source_pack_sha256':json.loads(pack.read_text(encoding='utf-8')).get('source_pack_sha256'),
        'config_sha256':sha256((HERE/'FUSION_CONFIG.json').read_bytes()).hexdigest(),
        'code_sha256':{name:sha256((HERE/name).read_bytes()).hexdigest() for name in ('adapter.py','fusion.py','freeze_selection.py','prepare_inputs.py')},
        'records':len(items),'unknown':sum(i['status']=='UNKNOWN' for i in items),'locked_before_evaluator':True,
        'wall_seconds':time.perf_counter()-wall,'cpu_seconds':time.process_time()-cpu,'new_requests':0}
    write_csv(HERE/'BASELINE_DIFF.csv',diff)
    (HERE/'SELECTION_LOCK.json').write_text(json.dumps(lock,indent=2),encoding='utf-8');return lock
if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--pack',type=Path,required=True);print(run(p.parse_args().pack))
