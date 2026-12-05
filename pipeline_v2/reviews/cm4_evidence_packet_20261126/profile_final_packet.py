"""Local exact final-phase stage counts; forbids any provider call."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
from pipeline_v2.agent_harness.contracts import encode, fingerprint
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy, registry
from pipeline_v2.experiments.context_manager_v2.tests.test_evidence_packet import PacketEngineTests
from pipeline_v2.runtime_timing import TimingProfile


class SmallTrace:
    def __init__(self):
        self.rows = []

    def emit(self, event, **fields):
        self.rows.append({'event': event, **fields})


def main():
    with TemporaryDirectory() as directory:
        helper = PacketEngineTests()
        _, engine, _, opened = helper.opened(directory)
        engine.step({'action': 'request_identity_check', 'args': helper.roles(opened)})
        transport = ModalQwenTransport(ROOT / 'cache/tokenizers/qwen36_27b_fp8',
            remote_factory=lambda: (_ for _ in ()).throw(AssertionError('No provider permitted')))
        engine.input_policy = InputPolicy(transport, catalog_profile='compact_catalog_v1',
            instruction_profile='phase_instructions_v1', frozen_registry=registry('model_controlled_v1'),
            survey_completion_policy='model_controlled_v1')
        engine.counter_binding = fingerprint([transport.tokenizer_fingerprint, transport.prompt_fingerprint])
        engine.harness.count_tokens = transport.count_tokens
        trace = SmallTrace()
        timing = TimingProfile(True, trace)
        counters = []
        before = encode(engine.context()), engine._runtime.last_seq
        for index in range(10):
            with timing.record('final_packet_prepare', repetition=index):
                prepared = engine.prepare(admit=False)
            counters.append(engine.last_compile_cache)
            spec = prepared['manifest']['cm_prompt_spec']
            assert transport.verify_frozen_request(encode(prepared['payload']), prepared['manifest']['schema'], spec)[1] == prepared['input_tokens']
            assert (encode(engine.context()), engine._runtime.last_seq) == before
            phases = trace.rows[-1]['parts']
            assert phases['review_exact_count']['calls'] == 1
            assert phases['review_project']['calls'] == 1
        result = {'passed': True, 'exact_input_tokens': prepared['input_tokens'],
            'profile': spec['profile_id'], 'compile_cache': counters,
            'timing_summary': timing.summary(), 'stage_samples': trace.rows,
            'provider_calls': 0, 'scripted_controller_bootstrap_only': True,
            'limits': 'Final-phase local fixture, real pinned tokenizer. Integrity verify after timing is intentionally separate. No provider, remote grammar or semantic quality check.'}
        (OUT / 'final_packet_profile.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf-8')
        print(json.dumps({'passed': True, 'exact_input_tokens': prepared['input_tokens'],
                          'profile': spec['profile_id'], 'prepare_repeats': 10,
                          'exact_count_per_prepare': 1, 'provider_calls': 0}))


if __name__ == '__main__':
    main()
