"""Offline Engine.prepare: frozen6d65d1b, default-off M2c.2 and opt-in M2c.2."""
from copy import deepcopy
from hashlib import sha256
import inspect
import json
from pathlib import Path
import subprocess
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, 'E:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_single_review_audit_20261215/SCRIPTS')
from audit_common import QwenTokenCounter
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.context_manager_v2 import prompt_profiles
from pipeline_v2.experiments.context_manager_v2.tests import test_review_evidence_lifecycle as lifecycle
from pipeline_v2.experiments.context_manager_v2.tests.test_review_evidence_dedup import overlap_compiler


def benchmark():
    frozen_source = subprocess.check_output(['git', 'show',
        '6d65d1b:pipeline_v2/experiments/context_manager_v2/prompt_profiles.py'])
    base = {'__name__': 'frozen_m2c1_base', '__package__': prompt_profiles.__package__}
    exec(compile(frozen_source, '<6d65d1b-prompt-profiles>', 'exec'), base)
    counter = QwenTokenCounter()
    def make_policy(mode, counters):
        transport = SimpleNamespace(_instructions=prompt_profiles.CORE,
            tokenizer_fingerprint=counter.tokenizer_sha256, prompt_fingerprint='offline-core-fallback')
        def freeze(body, schema, *, instructions, profile_id, policy_fingerprint):
            counters['tokenizes'] += 1
            text = instructions + '\n\nM4 payload (JSON):\n' + body.decode('utf-8')
            return {'input_tokens': counter.count_messages([{'role':'user','content':text}]),
                'version':'offline-no-provider', 'instructions':instructions, 'profile_id':profile_id,
                'policy_fingerprint':policy_fingerprint, 'payload_sha256':sha256(body).hexdigest(),
                'schema_sha256':fingerprint(schema), 'rendered_prompt_sha256':sha256(text.encode()).hexdigest()}
        transport.freeze_request = freeze
        policy = base['InputPolicy'] if mode == 'M2c1' else prompt_profiles.InputPolicy
        options = {} if mode == 'M2c1' else {'review_schema_compaction':mode == 'M2c2_optin'}
        return policy(transport, catalog_profile='compact_catalog_v2', instruction_profile='phase_instructions_v1', **options)
    def compiler():
        original = overlap_compiler()
        def compile_view(*args, **kwargs):
            payload, schema, handles, rows = original(*args, **kwargs)
            payload['last_action_feedback']['guidance'] = payload['available_tools'][0]['description']
            payload['m6']['source_survey'] = {'policy':'model_controlled_v1','phase':'retrieval',
                'label':'RETRIEVAL PHASE','survey_scope':'partial','coverage':{'pending':1}}
            return payload, schema, handles, rows
        return compile_view
    # Reuse the existing instrumentation, replacing only its baseline and policy.
    source = inspect.getsource(lifecycle.offline_prepare_benchmark)
    start, end = source.index('    base_text ='), source.index('    tokenizer_path =')
    source = source[:start] + source[end:]
    old_branch = "                    if mode == 'M1':\n                        engine.prepare = old_prepare.__get__(engine, Engine)\n"
    assert old_branch in source
    source = source.replace(old_branch, '')
    old_policy = "                    engine.input_policy = SimpleNamespace(prepare=policy_prepare, fingerprint='benchmark-fixture',\n                        transport=None, catalog_profile=None, instruction_profile=None, _registry_bytes=b'')"
    assert old_policy in source
    source = source.replace(old_policy, '                    engine.input_policy = make_policy(mode, counters)')
    source = source.replace("('M1', 'M2a')", "('M2c1', 'M2c2_default', 'M2c2_optin')")
    namespace = dict(vars(lifecycle), make_policy=make_policy, complete_compiler=compiler)
    exec(compile(source, '<M2c1-prepare-instrumentation>', 'exec'), namespace)
    result = namespace['offline_prepare_benchmark'](repeats=3)
    result['method'] = ('Actual Engine.prepare, same current host/M2b.1 helpers; frozen6d65d1b InputPolicy versus '
        'default-off and explicitly opt-in M2c.2 InputPolicy, compact_catalog_v2 and matching legacy decision contract. '
        'Pinned Qwen tokenizer/chat template via pure local freeze_request proxy. Full fixtures add the same '
        'overlap and exact duplicate guidance/label in all arms. Tiny durable fixtures plus optional535 synthetic '
        'in-memory history; no provider/campaign/operational admission. Three repeats, baseline before treatments, '
        'preview before admission, instrumentation/tracemalloc/cache/Windows timer effects included.')
    return result


if __name__ == '__main__':
    print(json.dumps(benchmark(), indent=2))
