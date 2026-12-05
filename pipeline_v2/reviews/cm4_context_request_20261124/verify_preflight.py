"""Verify prepared local packets without executing any provider call."""
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))

from pipeline_v2.agent_harness.contracts import encode
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.experiments.context_manager_v2.live import binding


def verify(directory):
    directory = ROOT / directory
    plan = json.loads((directory / 'plan.json').read_bytes())
    packet = json.loads((directory / 'preview.json').read_bytes())
    assert plan['code_binding'] == binding(), 'Stale prepare code binding'
    assert packet['status'] == 'ready' and packet['admitted'] is False
    manifest = packet['manifest']
    spec = manifest['cm_prompt_spec']
    transport = ModalQwenTransport(ROOT / plan['settings']['tokenizer_dir'],
                                   instructions=spec['instructions'], wait_seconds=None)
    _, counted = transport.verify_frozen_request(encode(packet['payload']), manifest['schema'], spec)
    assert counted == packet['input_tokens'] == spec['input_tokens']
    for row in manifest['excerpts']:
        raw = (ROOT / 'data/task1_train_files_2026/cases' / row['case_id']).read_bytes()
        left, right = row['span_bytes']
        assert sha256(raw).hexdigest() == row['source_hash']
        assert raw[left:right].decode('utf-8') == row['text']
    state = RunState(Ledger(directory / 'session').read())
    assert not state.requests and state.actions == 0
    assert not (directory / 'embedding_events.sqlite3').exists()
    assert not (directory / 'reranker').exists()
    survey = packet['payload']['m6']['source_survey']
    if plan['options']['survey_completion_policy'] == 'model_controlled_v1':
        assert survey['phase'] == 'survey' and not survey['survey_completed_by_model']
        assert 'unassessed_spans' not in survey['coverage']
        assert survey['coverage']['unassessed_interval_count'] > 0
    return {'run_dir': str(directory.relative_to(ROOT)), 'input_tokens': counted,
            'source_spans': [row['span_bytes'] for row in packet['payload']['excerpts']],
            'source_hashes': sorted({row['source_hash'] for row in manifest['excerpts']}),
            'policy': plan['options']['survey_completion_policy'],
            'profile': spec['profile_id'], 'code_binding_verified': True,
            'source_bytes_verified': True, 'exact_frozen_count_verified': True,
            'controller_requests': 0, 'embedding_requests': 0, 'reranker_requests': 0}


if __name__ == '__main__':
    result = {'preflights': [verify(path) for path in sys.argv[1:]], 'code_binding': binding(),
              'limitations': 'Local packet verification only; no inference or semantic quality measurement.'}
    target = Path(__file__).with_name('preflight_final.json')
    target.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps(result['preflights'], ensure_ascii=False))
