"""Pre-first-run, local-only checks for the approved one-case continuation."""
from hashlib import sha256
import json
from pathlib import Path

from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.experiments.cm4_citation_p3 import core,continuation,execution
from pipeline_v2.experiments.cm4_citation_p3.runner import _read_sealed

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
RUN=ROOT/'cache/c3c1'


def read(path):return json.loads(path.read_bytes())
def inventory(path):return {str(p.relative_to(path)):sha256(p.read_bytes()).hexdigest() for p in path.rglob('*') if p.is_file()}


def main():
    m=core.load_manifest(RUN);parent=read(ROOT/'cache/p3c3/manifest.json')
    assert m['execution_ready'] and m['query_ids']==['065831.txt'] and m['arms']==['citation_native_v2']
    assert len(m['jobs'])==1 and not m['paired_comparison_confirmed']
    job=m['jobs'][0];folder=RUN/'jobs'/job['job_id'];spec=read(folder/'spec.json');native=Path(spec['job_dir'])
    assert not (folder/'admission.json').exists() and not list((native/'raw_requests').glob('*/attempt.json'))
    continuation.verify_pins(spec['continuation']['parent_pins'])
    continuation.validate_child_inherited_artifacts(spec)
    events=Ledger(native/'session').read();state=RunState(events);seed=read(Path(spec['continuation']['seed_events_path']))
    assert len(events)==265 and events[1:]==seed[1:]
    assert events[0]['initial_result']==seed[0]['initial_result'] and events[0]['full_query']==seed[0]['full_query']
    assert not state.final and not state.in_flight and not state.pending_action and not state.active_action
    assert state.usage()['requests']==68 and state.usage()['actions']==64 and state.last_receipt['error']=='modal_incomplete_generation'
    for name in ('seed_started.json','seed_complete.json'):continuation.read_sealed(native/name)
    pre=_read_sealed(folder/'preflight.json');assert pre['status']=='prepared' and pre['error'] is None
    assert pre['preflight']['status']=='ready' and pre['preflight']['admitted'] is False
    assert pre['preflight']['input_tokens']==6717
    assert pre['cost']==execution._known_cost_floor(pre)=={'input_tokens':0,'output_tokens':0,'latency_ms':0}
    assert pre['components']['controller']['requests']==pre['components']['embedding']['model_requests']==pre['components']['reranker']['admitted']==0
    assert pre['cumulative_native_components']['controller']['requests']==68
    citation=pre['coverage']['citation_review'];survey=pre['coverage']['source_survey']['coverage']
    assert citation['citation_decisions']==5 and citation['unresolved_citation_decisions']==2 and pre['prediction']==['004268.txt']
    assert survey['assessed_bytes']==survey['total_bytes']==21403 and survey['unassessed_bytes']==0
    assert pre['coverage']['native']['queries']==1 and pre['coverage']['native']['query_candidate_pairs']==9
    context=next(e['cm_context'] for e in reversed(events) if e.get('cm_context'))
    assert context['candidate_id']=='047054.txt'
    imported_candidates={case for group in context['candidate_conclusions'].values() for case in group}
    assert imported_candidates=={'004268.txt','011512.txt','021818.txt','027878.txt','032530.txt'}
    diff=[p for p in m['solver_snapshot'] if m['solver_snapshot'][p]!=parent['solver_snapshot'].get(p)]
    assert diff==['pipeline_v2/experiments/context_manager_v2/engine.py']
    assert m['baseline_snapshot_ref']['files']==parent['baseline_snapshot_ref']['files']
    cfg=m['runtime_config'];assert cfg['controller_budget']['max_requests']==63
    assert cfg['embedding_budget']['max_requests']==14 and cfg['reranker_budget']['max_requests']==7
    assert spec['controller_budget']==continuation.CONTROLLER and spec['settings']['embedding_budget']==continuation.EMBEDDING
    assert cfg['global_budget']==execution.envelope(cfg)==m['budget_policy']==m['settings']['budget_policy']
    assert cfg==m['settings']['runtime_config']
    previous=read(ROOT/'pipeline_v2/reviews/cm4_citation_t68_probe_actual_20261128/audit.json')['aggregate']
    original=read(ROOT/'cache/cm4-citation-p3-live-citation-065831-20261127/manifest.json')['runtime_config']['global_budget']
    assert 140+cfg['global_budget']['max_requests']<=original['max_requests']
    assert previous['input_tokens']+cfg['global_budget']['max_input_tokens']<=original['max_input_tokens']
    assert previous['output_tokens']+cfg['global_budget']['max_output_tokens']<=original['max_output_tokens']
    for path,pins in [('cache/p3c3','cm4_citation_p3_actual_20261128'),('cache/t68p1','cm4_citation_t68_probe_actual_20261128')]:
        assert inventory(ROOT/path)==read(ROOT/'pipeline_v2/reviews'/pins/'run_hashes.json')
    result={'status':'PASS_CONTINUATION_PRE_FIRST_RUN','execution_ready':True,'new_provider_calls':0,
        'new_admissions':0,'inherited_controller_requests':68,'inherited_actions':64,'inherited_decisions':5,
        'inherited_survey_bytes':21403,'first_candidate':'047054.txt','first_input_tokens':6717,
        'incremental_caps':cfg,'combined_controller_caps':spec['controller_budget'],
        'fresh_cost':pre['cost'],'baseline_maps_unchanged':True,'changed_frozen_treatment_files':diff,
        'historical_namespaces_unchanged':True,'code_binding':m['code_binding'],
        'path_budget':m['filesystem_path_budget'],
        'limits':'Local-only preflight/seed checks. No provider generation, full-case completion, or semantic acceptance.'}
    (OUT/'validation.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k] for k in ('status','execution_ready','new_provider_calls','first_candidate','first_input_tokens')}))


if __name__=='__main__':main()
