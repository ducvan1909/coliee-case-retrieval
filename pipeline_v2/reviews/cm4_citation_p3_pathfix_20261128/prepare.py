"""Prepare a short-path restart using only remaining request/token bounds."""
from copy import deepcopy
import json
from pathlib import Path
from pipeline_v2.experiments.cm4_citation_p3 import core,runner
from pipeline_v2.experiments.cm4_citation_p3.execution import stage_runtime,envelope

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
PARENT=ROOT/'cache/cm4-citation-p3-live-citation-065831-runtimefix-20261127'
FIRST=ROOT/'cache/cm4-citation-p3-live-citation-065831-20261127'
ORIGIN=ROOT/'cache/cm4-citation-p3-budgetfix-draft-local-v2-20261127'
RUN=ROOT/'cache/p3c3'


def main():
    audit=core.read(OUT/'audit.json');totals=audit['aggregate'];first=core.read(FIRST/'manifest.json')
    parent=core.read(PARENT/'manifest.json');config=deepcopy(first['runtime_config'])
    remaining=200-totals['controller_requests'];assert remaining==132
    config['controller_budget'].update(max_requests=remaining,max_actions=remaining,
        max_input_tokens=remaining*8500,max_total_tokens=remaining*9524)
    config['embedding_budget'].update(max_requests=15,max_input_tokens=15*8192)
    config['global_budget']=envelope(config)
    original=first['runtime_config']['global_budget']
    assert totals['controller_requests']+totals['embedding_requests']+config['global_budget']['max_requests']<=original['max_requests']
    assert totals['input_tokens']+config['global_budget']['max_input_tokens']<=original['max_input_tokens']
    assert totals['output_tokens']+config['global_budget']['max_output_tokens']<=original['max_output_tokens']
    core.write_once(OUT/'runtime_config.json',config)
    m=stage_runtime(ROOT,ORIGIN,RUN,config,arms=['citation_native_v2'])
    assert m['execution_ready'] and len(m['jobs'])==1 and m['query_ids']==['065831.txt']
    assert m['solver_snapshot']==parent['solver_snapshot']
    assert m['baseline_snapshot_ref']['files']==parent['baseline_snapshot_ref']['files']
    paths=m['filesystem_path_budget'];assert paths['enforced'] and paths['violations']==0 and paths['longest_file_units']<260
    rows=runner.records(RUN,m);assert rows[0]['status']=='prepared' and runner.accounting(rows)['submitted_jobs']==0
    job=m['jobs'][0];value=runner._read_sealed(RUN/'jobs'/job['job_id']/'preflight.json')
    assert value['components']['controller']['requests']==0
    assert value['components']['embedding']['embedding_reservations']==value['components']['reranker']['admitted']==0
    result={'status':'PREPARED_NOT_SENT','run_dir':str(RUN.relative_to(ROOT)),'execution_ready':True,'jobs':1,
        'new_provider_calls':0,'new_controller_request_cap':132,'new_embedding_request_cap':15,
        'historical_controller_requests':68,'historical_embedding_requests':1,'historical_input_tokens':376718,
        'historical_output_tokens':13809,'request_and_token_caps_not_increased':True,
        'physical_attempts_if_executed':3,'logical_query_arm_count':1,'restarts_survey':True,
        'survey_checkpoint_imported':False,'snapshot_files_unchanged':True,'input_tokens':value['preflight']['input_tokens'],
        'path_budget':paths,'code_binding':m['code_binding'],'budget':config}
    (OUT/'preparation.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('status','execution_ready','new_controller_request_cap','new_embedding_request_cap','new_provider_calls')}))


if __name__=='__main__':main()
