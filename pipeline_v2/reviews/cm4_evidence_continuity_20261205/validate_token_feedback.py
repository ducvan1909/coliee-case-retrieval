"""Exact pinned-tokenizer boundary and warning checks on actual review replay wire."""
from copy import deepcopy
import argparse
from pathlib import Path
import json

from pipeline_v2.agent_harness.modal_qwen import ProfiledQwenTransport
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import (
    InputPolicy, PromptBudgetExceeded, RECOVERY, PROGRESS_WARNING)
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, write_once, digest

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--replay', type=Path, default=OUT / 'REVIEW_WIRE_REPLAY.json')
    parser.add_argument('--output', type=Path, default=OUT / 'TOKEN_FEEDBACK_VALIDATION.json')
    args = parser.parse_args()
    profile = read_json(ROOT / 'pipeline_v2/configs/models/controller-qwen38.json')
    tx = ProfiledQwenTransport(ROOT / profile['tokenizer_dir'], model_profile=profile,
        remote_factory=lambda: (_ for _ in ()).throw(AssertionError('No provider')))
    policy = InputPolicy(tx, catalog_profile='compact_catalog_v2', instruction_profile='phase_instructions_v1',
        survey_completion_policy='model_controlled_v1', decision_contract='citation_v1',
        citation_prompt_version='citation_v2', source_query_contract='cm4-source-bound-v5',
        evidence_continuity_policy='paired_source_v1')
    results = []
    for item in read_json(args.replay)['results']:
        if item['policy'] != 'paired_source_v1':
            continue
        wire, schema = deepcopy(item['wire']), deepcopy(item['schema'])
        before = deepcopy(wire)
        _, tokens, _ = policy.prepare(wire, schema)
        policy.prepare(wire, schema, max_payload_tokens=tokens)
        try:
            policy.prepare(wire, schema, max_payload_tokens=tokens - 1)
        except PromptBudgetExceeded:
            pass
        else:
            raise AssertionError('One-token overflow must be rejected')
        assert wire == before
        warning = deepcopy(wire)
        warning.setdefault('last_action_feedback', {})['progress_warning'] = {'cycles': 3, 'no_progress': 6}
        warning['last_action_feedback'].pop('tool_repair', None)
        warning['last_action_feedback'].pop('batch_length_recovery', None)
        _, warning_tokens, frozen = policy.prepare(warning, schema)
        assert PROGRESS_WARNING in frozen['instructions'] and RECOVERY not in frozen['instructions']
        warning['last_action_feedback']['tool_repair'] = {'code': 'invalid_ref'}
        _, _, both = policy.prepare(warning, schema)
        assert PROGRESS_WARNING in both['instructions'] and RECOVERY in both['instructions']
        results.append({'request_ordinal': item['request_ordinal'], 'input_tokens': tokens,
                        'exact_fit': True, 'one_token_overflow_rejected': True,
                        'context_preserved': True, 'warning_input_tokens': warning_tokens,
                        'progress_warning_not_validation_recovery': True,
                        'both_supplements_only_when_both_conditions_present': True})
    proof = {'status': 'PASS_REAL_TOKEN_BOUNDARY_AND_PROGRESS_FEEDBACK', 'results': results,
             'source_replay_sha256': digest(args.replay),
             'provider_calls': 0, 'model_output_fields_added': 0, 'automatic_candidate_actions': 0}
    write_once(args.output, proof)
    print(json.dumps(proof))


if __name__ == '__main__':
    main()
