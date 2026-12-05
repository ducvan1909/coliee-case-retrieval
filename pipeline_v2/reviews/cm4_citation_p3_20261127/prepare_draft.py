"""Build a development proposal from existing ID inventory, without opening gold."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from pipeline_v2.agent_harness.modal_qwen import MODEL, MODEL_REVISION, VLLM_VERSION
from pipeline_v2.experiments.cm4_citation_p3 import core
from pipeline_v2.experiments.context_manager_v2 import reranker_protocol
from pipeline_v2.experiments.cm4_citation_p2 import live as p2_live

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
RUN = ROOT / 'cache/cm4-citation-p3-infrastructure-draft-v2-20261127'
FIRST_DRAFT = ROOT / 'cache/cm4-citation-p3-infrastructure-draft-20261127'


def read(path): return json.loads(path.read_bytes())
def save(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    m0 = ROOT / 'pipeline_v2/artifacts/m0_20261105_v1'
    cohort, ledger = read(m0 / 'cohort.json'), read(m0 / 'exposure_ledger.json')
    denied = sorted(set(cohort['discovery_queries']) | set(cohort['holdout_queries']) |
                    {row['case_id'] for row in cohort['excluded_queries']} |
                    {row['case_id'] for row in ledger['entries']} | {'021095.txt'})
    recent_packets = [ROOT / 'pipeline_v2/reviews/cm4_citation_p1_results_20261126/source_packets.json',
                      ROOT / 'pipeline_v2/reviews/cm4_citation_p2_results_20261127/source_packets.json']
    # Source-ID exposure only; do not consult relation, prediction or gold fields.
    recent_sources = {excerpt['case_id'] for path in recent_packets
                      for packet in read(path).values() for excerpt in packet['excerpts']}
    denied = sorted(set(denied) | recent_sources)
    inventory = {'query_ids': cohort['eligible_query_ids']}
    save('query_ids.json', inventory)
    save('excluded_ids.json', {'query_ids': denied})
    old_retrieval = read(ROOT / 'cache/cm4-no-review-021095-reason-dual-aitestvip1-20261125/plan.json')
    p2_run = ROOT / 'cache/cm4-citation-p2-phase-context-20261127'
    p2_plan = read(p2_run / 'plan.json')
    # Read only immutable P2 plan/import; the AG may append its run ledger concurrently.
    assert p2_plan['code_binding'] == p2_live.binding(), 'P2 solver code drifted'
    template = deepcopy(read(p2_run / 'import.json')['settings'])
    for key in ('query_id', 'budget', 'embedding_budget'):
        template.pop(key, None)
    settings = {
        'model_pin': {'model': MODEL, 'revision': MODEL_REVISION, 'vllm_version': VLLM_VERSION},
        'retrieval_pin': {
            'policy': 'Same candidate universe/model/chunk/reranker/search knobs across arms; proposed pending approval',
            'expected_snapshot': old_retrieval['expected_snapshot'],
            'adaptive_config': template['adaptive_config'],
            'reranker': {'app': reranker_protocol.APP_NAME, 'model': reranker_protocol.MODEL,
                         'revision': reranker_protocol.REVISION,
                         'function_id': old_retrieval['reranker_function_id'],
                         'deployment_live_verified': False}},
        'budget_policy': {'max_jobs': None, 'max_input_tokens': None, 'max_output_tokens': None,
                          'max_latency_ms': None},
        'native_settings_template': template,
        'generation_proposal': {'controller': p2_plan['controller'], 'input_cap': 8500,
                                'output_cap': 1024, 'enable_thinking': False,
                                'worker_sampling_and_budget_confirmation': 'PENDING'},
        'arm_proposal': {
            'legacy_current_snapshot': {'decision_contract': 'legacy_identity_v1',
                                        'citation_prompt_version': 'citation_v1'},
            'citation_native_v2': {'decision_contract': 'citation_v1',
                                   'citation_prompt_version': 'citation_v2'}},
        'runtime_adapter': 'PENDING_P2_RESULT_AND_NATIVE_V2_WIRING',
    }
    save('settings_proposal.json', settings)
    if RUN.exists():
        manifest = core.load_manifest(RUN)
    else:
        manifest = core.draft_manifest(ROOT, RUN, inventory['query_ids'], 10, '20261127', settings, denied,
                                       baseline_manifest=FIRST_DRAFT if FIRST_DRAFT.exists() else None)
    state = core.inspect(RUN)
    assert not state['real_execution_ready']
    assert len(state['records']) == 20 and all(row['status'] == 'planned' for row in state['records'])
    assert all(row['prediction'] is None for row in state['records'])
    provenance = {str(path.relative_to(ROOT)): sha256(path.read_bytes()).hexdigest()
                  for path in (m0 / 'cohort.json', m0 / 'exposure_ledger.json', p2_run / 'plan.json',
                               p2_run / 'import.json', *recent_packets)}
    save('draft_validation.json', {
        'status': 'DRAFT_ONLY_NO_INFERENCE', 'run_dir': str(RUN.relative_to(ROOT)),
        'inventory_queries': len(inventory['query_ids']), 'proposed_queries': len(manifest['query_ids']),
        'proposed_count_approved': False, 'jobs': len(state['records']), 'all_jobs_planned': True,
        'candidate_universe': len(manifest['candidate_universe']),
        'solver_snapshot_files': len(manifest['solver_snapshot']),
        'cohort': manifest['query_ids'], 'selection_seed': manifest['seed'],
        'baseline_is_historical_pre_citation': False, 'clean_holdout': False,
        'exposure_audit': 'Historical ledger used; newer/linked-case exposure remains unverified',
        'recent_packet_source_ids_excluded': sorted(recent_sources),
        'superseded_preliminary_draft': str(FIRST_DRAFT.relative_to(ROOT)) if FIRST_DRAFT.exists() else None,
        'baseline_reused': manifest['baseline_snapshot_ref']['origin_manifest'],
        'gates': manifest['gates'], 'new_provider_calls': 0,
        'gold_answers_opened': False, 'p2_code_binding_unchanged': True,
        'p2_plan_sha256': provenance[str((p2_run / 'plan.json').relative_to(ROOT))],
        'source_provenance': provenance, 'p3_code_binding': core.code_binding(),
        'real_execution_ready': False, 'blocked_reason': state['blocked_reason']})
    print(json.dumps({'status': 'DRAFT_ONLY', 'queries': len(manifest['query_ids']),
                      'jobs': len(state['records']), 'new_provider_calls': 0,
                      'real_execution_ready': False}))


if __name__ == '__main__': main()
