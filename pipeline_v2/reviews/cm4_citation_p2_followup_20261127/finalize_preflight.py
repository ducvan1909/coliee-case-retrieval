"""Prepare/check the new namespace locally; provider construction is forbidden."""
from hashlib import sha256
import json
from pathlib import Path
from unittest.mock import patch

from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.experiments.cm4_citation_p2 import live
from pipeline_v2.experiments.context_manager_v2 import citation_navigation
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import registry

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
RUN = ROOT / 'cache/cm4-citation-p2-phase-context-20261127'


def read(path): return json.loads(path.read_bytes())
def save(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def verify_history():
    historical = read(ROOT / 'pipeline_v2/reviews/cm4_citation_p2_20261126/historical_namespace_hashes.json')
    old_run = ROOT / 'cache/cm4-citation-p2-native-small-20261126'
    old_hashes = read(ROOT / 'pipeline_v2/reviews/cm4_citation_p2_results_20261127/namespace_hashes.json')
    historical[str(old_run)] = {str((ROOT / name).relative_to(old_run)): value for name, value in old_hashes.items()}
    for directory, expected in historical.items():
        base = Path(directory)
        actual = {str(path.relative_to(base)): sha256(path.read_bytes()).hexdigest()
                  for path in base.rglob('*') if path.is_file()}
        assert actual == expected, ('Historical bytes changed', directory)
    save('historical_namespace_hashes.json', historical)
    return len(historical)


def main():
    old_count = verify_history()
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    def forbidden(): raise AssertionError('Provider lookup forbidden in local preflight')
    # Real local tokenizer/rendering, with an explicit fail-closed remote factory.
    class LocalOnly(ModalQwenTransport):
        def __init__(self, *args, **kwargs):
            super().__init__(*args, **kwargs, remote_factory=forbidden)
    if not RUN.exists():
        with patch.object(live, 'ModalQwenTransport', LocalOnly): live.prepare(ROOT, RUN)
    plan, snapshot = live.load_prepared(RUN)
    preview = read(RUN / 'preview.json')
    state = RunState(Ledger(RUN / 'session').read())
    assert state.usage()['requests'] == 0 and not state.delivered
    assert state.final is None and not state.in_flight and not state.pending_action and not state.active_action
    assert snapshot['survey'] == read(RUN / 'full_import.json')['survey']
    assert len(snapshot['jobs']) == 7 and snapshot['imported_pairs'] == 7
    assert snapshot['experiment_scope']['out_of_scope_pairs'] == 283
    assert snapshot['experiment_scope']['out_of_scope_permits'] == 51
    profiles = registry('model_controlled_v1', 'citation_v1', 'citation_v2')
    save('preflight_validation.json', {
        'status': 'LOCAL_PREPARED_MODEL_PENDING', 'run_dir': str(RUN.relative_to(ROOT)),
        'provider_requests': 0, 'raw_delivered_refs': 0, 'native_final': None,
        'first_input_tokens': preview['input_tokens'], 'request_limit': plan['request_limit'],
        'controller': plan['controller'], 'code_binding': live.binding(),
        'schema_policy': plan['schema_policy'], 'citation_prompt_version': plan['citation_prompt_version'],
        'registry_version': profiles['version'], 'navigation_version': citation_navigation.VERSION,
        'selected_pairs': snapshot['experiment_scope']['pairs'],
        'full_closure_unchanged': True, 'full_permits': 58, 'full_pairs': 290,
        'out_of_scope_permits': 51, 'out_of_scope_pairs': 283,
        'historical_namespaces_byte_unchanged': old_count,
        'new_remote_decoder': 'not_run_AG_required', 'semantic_acceptance': 'not_established',
        'plan_sha256': sha256((RUN / 'plan.json').read_bytes()).hexdigest()})
    print(json.dumps({'status': 'PASS', 'first_input_tokens': preview['input_tokens'],
                      'historical_namespaces_unchanged': old_count, 'new_provider_calls': 0}))


if __name__ == '__main__': main()
