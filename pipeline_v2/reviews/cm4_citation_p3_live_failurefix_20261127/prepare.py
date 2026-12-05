"""Prepare a fresh namespace with fixed assets and remaining original smoke budget."""
from copy import deepcopy
import json
from pathlib import Path
from pipeline_v2.experiments.cm4_citation_p3 import core,runner
from pipeline_v2.experiments.cm4_citation_p3.execution import stage_runtime,envelope

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
PARENT=ROOT/'cache/cm4-citation-p3-live-citation-065831-20261127'
RUN=ROOT/'cache/cm4-citation-p3-live-citation-065831-runtimefix-20261127'
ORIGIN=ROOT/'cache/cm4-citation-p3-budgetfix-draft-local-v2-20261127'


def main():
    audit=core.read(OUT/'failed_run_audit.json');parent=core.read(PARENT/'manifest.json')
    config=deepcopy(parent['runtime_config']);used=audit['native_usage'];budget=config['controller_budget']
    remaining=budget['max_requests']-used['requests'];assert remaining==187
    budget.update(max_requests=remaining,max_actions=budget['max_actions']-used['actions'],
        max_input_tokens=remaining*8500,max_total_tokens=remaining*(8500+1024))
    config['global_budget']=envelope(config)
    assert used['requests']+config['global_budget']['max_requests']<=parent['runtime_config']['global_budget']['max_requests']
    assert used['reported_input_tokens']+config['global_budget']['max_input_tokens']<=parent['runtime_config']['global_budget']['max_input_tokens']
    assert used['reported_output_tokens']+config['global_budget']['max_output_tokens']<=parent['runtime_config']['global_budget']['max_output_tokens']
    core.write_once(OUT/'runtime_config.json',config)
    m=stage_runtime(ROOT,ORIGIN,RUN,config,arms=['citation_native_v2'])
    assert m['execution_ready'] and len(m['jobs'])==1 and m['query_ids']==['065831.txt']
    # The dependency bundle grows by exactly six files; Python solver bytes stay unchanged.
    before={k:v for k,v in parent['solver_snapshot'].items() if k.endswith('.py')}
    after={k:v for k,v in m['solver_snapshot'].items() if k.endswith('.py')}
    assert before==after
    b_before={k:v for k,v in parent['baseline_snapshot_ref']['files'].items() if k.endswith('.py')}
    b_after={k:v for k,v in m['baseline_snapshot_ref']['files'].items() if k.endswith('.py')}
    assert b_before==b_after
    lock=core.read(ROOT/'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json')
    assets=[str(Path(lock['assets_dir'])/name).replace('\\','/') for name in lock['files']]
    for name in assets:
        assert m['solver_snapshot'][name]==m['baseline_snapshot_ref']['files'][name]==m['data_dependencies'][name]
    job=m['jobs'][0];folder=RUN/'jobs'/job['job_id'];value=runner._read_sealed(folder/'preflight.json')
    assert value['components']['controller']['requests']==0
    assert value['components']['embedding']['embedding_reservations']==value['components']['reranker']['admitted']==0
    result={'status':'PREPARED_NOT_SENT','run_dir':str(RUN.relative_to(ROOT)),'jobs':1,'execution_ready':True,
        'input_tokens':value['preflight']['input_tokens'],'new_provider_calls':0,'parent_provider_requests':13,
        'parent_known_input_tokens':71825,'parent_known_output_tokens':2516,'remaining_controller_requests':remaining,
        'parent_namespace_untouched':True,'old_action_not_resumed':True,'new_run_restarts_survey':True,
        'python_solver_unchanged':True,'baseline_python_unchanged':True,'added_assets':assets,
        'original_smoke_global_caps_not_increased':True,'code_binding':m['code_binding']}
    (OUT/'preparation.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('status','jobs','execution_ready','remaining_controller_requests','new_provider_calls')}))


if __name__=='__main__':main()
