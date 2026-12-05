"""Prepare the requested single-citation live namespace, never invoke providers."""
import json
from pathlib import Path
from pipeline_v2.experiments.cm4_citation_p3 import core,runner
from pipeline_v2.experiments.cm4_citation_p3.execution import stage_runtime,envelope

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
ORIGIN=ROOT/'cache/cm4-citation-p3-budgetfix-draft-local-v2-20261127'
RUN=ROOT/'cache/cm4-citation-p3-live-citation-065831-20261127'


def main():
    config=core.read(OUT/'runtime_config.json')
    assert config['global_budget']==envelope(config)
    m=stage_runtime(ROOT,ORIGIN,RUN,config,arms=['citation_native_v2'])
    assert m['query_ids']==['065831.txt'] and m['arms']==['citation_native_v2']
    assert len(m['jobs'])==1 and m['execution_ready'] and not m['paired_comparison_confirmed']
    old=core.load_manifest(ROOT/'cache/cm4-citation-p3-runtime-preflight-20261127',allow_infrastructure_drift=True)
    assert m['solver_snapshot']==old['solver_snapshot']
    assert m['baseline_snapshot_ref']['files']==old['baseline_snapshot_ref']['files']
    job=m['jobs'][0];folder=RUN/'jobs'/job['job_id'];value=runner._read_sealed(folder/'preflight.json')
    assert value['components']['controller']['requests']==0
    assert value['components']['embedding']['embedding_reservations']==value['components']['reranker']['admitted']==0
    assert not list((RUN/'jobs').rglob('admission.json'))
    result={'status':'PREPARED_FOR_AG_NOT_SENT','run_dir':str(RUN.relative_to(ROOT)),
        'query_ids':m['query_ids'],'arms':m['arms'],'jobs':1,'prepared':1,'execution_ready':True,
        'paired_comparison_confirmed':False,'new_provider_calls':0,
        'input_tokens':value['preflight']['input_tokens'],'controller_enforcement':value['controller_enforcement'],
        'baseline_and_solver_files_unchanged':True,'code_binding':m['code_binding'],
        'budget':config,'authorization':'User accepted P2 reasoning limitations and requested actual run commands; one query/citation arm only. Codex prepares, AG executes.',
        'limits':'Bounded provider smoke. May terminate partial at a cap; no automatic budget extension, retries or F1 claim.'}
    (OUT/'preparation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('status','jobs','execution_ready','input_tokens','new_provider_calls')}))


if __name__=='__main__':main()
