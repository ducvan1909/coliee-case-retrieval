"""Compare base/final Engine fixtures without modifying historical campaigns."""
from collections import Counter
from copy import deepcopy
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import statistics
import subprocess
import sys
from tempfile import TemporaryDirectory
from time import perf_counter, process_time
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from tokenizers import Tokenizer
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.context_manager_v2 import prompt_profiles as profiles, passage_review
from pipeline_v2.experiments.context_manager_v2.tests.test_quality_review_routing import QualityReviewRoutingTests
from pipeline_v2.experiments.context_manager_v2.tests.test_review_evidence_lifecycle import opened_pending, complete_compiler

BASE = 'f9c1ce48657b69310db10ee5475dcdac61e7fac2'


def main():
    root = Path(__file__).resolve().parents[3]
    source = subprocess.run(['git', 'show', BASE + ':pipeline_v2/experiments/context_manager_v2/prompt_profiles.py'],
        cwd=root, check=True, capture_output=True, text=True, encoding='utf-8').stdout
    old = dict(vars(profiles))
    exec(compile(source, '<base-prompt-profiles>', 'exec'), old)
    native = Path('C:/Users/ducva/.codex/worktrees/compact-survey/coliee-case-retrieval/cache/cm4-runs/compact-survey-e1-053591-v4-20261215/cases/0001-053591/work/native')
    full = None
    for path in (native / 'session/manifests').glob('*.json'):
        manifest = json.loads(path.read_bytes()); spec = manifest.get('cm_prompt_spec', {})
        if spec.get('profile_id') == 'full' and manifest.get('context', {}).get('mode') == 'assessment':
            full = spec['instructions']; break
    if full is None:
        raise ValueError('Historical final full instructions unavailable')
    tokenizer_path = Path('E:/Git/coliee-case-retrieval/cache/tokenizers/qwen38_27b_fp8/tokenizer.json')
    assert sha256(tokenizer_path.read_bytes()).hexdigest() == '0997f410c57a1f4e53b09e4be8f4a172d90edd9564368fb0847030937229b9f3'
    tokenizer = Tokenizer.from_file(str(tokenizer_path))
    samples = []
    routing, registry = profiles.phase_for, profiles.registry
    for scenario in ('partial', 'covered', 'forced_full'):
        for version in ('base', 'final'):
            for repeat in range(3):
                with TemporaryDirectory() as directory:
                    _, engine, _ = opened_pending(directory)
                    with patch.object(profiles, 'phase_for', old['phase_for'] if version == 'base' else routing), patch.object(
                            profiles, 'registry', old['registry'] if version == 'base' else registry):
                        engine.input_policy = QualityReviewRoutingTests().policy(directory,
                            'full' if scenario == 'forced_full' else 'phase_instructions_v1')
                        transport = engine.input_policy.transport
                        transport._instructions = full
                        transport._tokenizer = tokenizer
                        # Character-count fixture used by harness; isolate policy
                        # rendering under an ample identical cap for invariants.
                        engine.harness.budget = replace(engine.harness.budget, max_payload_tokens=100000)
                        transport.max_context_tokens = 200000
                        before = deepcopy(engine.context()); seq = engine._runtime.last_seq
                        start, cpu = perf_counter(), process_time()
                        if scenario == 'covered':
                            with patch.object(passage_review, 'compile_view', side_effect=complete_compiler()):
                                result = engine.prepare(admit=False)
                        else:
                            result = engine.prepare(admit=False)
                        wall, elapsed = perf_counter()-start, process_time()-cpu
                        assert engine.context() == before and seq == engine._runtime.last_seq
                        spec = result['manifest']['cm_prompt_spec']; proof = result['manifest']['review_evidence_visibility']
                        samples.append(dict(scenario=scenario, version=version, repeat=repeat,
                            profile=spec['profile_id'], input_tokens=spec['input_tokens'], wall_ms=wall*1000,
                            cpu_ms=elapsed*1000, instructions_sha256=spec['instructions_sha256'],
                            schema=fingerprint(result['manifest']['schema']), payload=fingerprint(result['payload']),
                            visible_refs=proof['visible_refs'], covered_keys=proof['covered_keys'],
                            pending=before['passage_session']['review_evidence']['read_requests'],
                            tools=[t['name'] for t in result['payload']['available_tools']]))
    summary = []
    for scenario in ('partial', 'covered', 'forced_full'):
        groups = {version: [s for s in samples if s['scenario']==scenario and s['version']==version]
                  for version in ('base', 'final')}
        before, after = groups['base'][0], groups['final'][0]
        for key in ('payload', 'schema', 'visible_refs', 'covered_keys', 'pending', 'tools'):
            assert before[key] == after[key], (scenario, key)
        summary.append(dict(scenario=scenario, profiles=[before['profile'], after['profile']],
            tokens=[before['input_tokens'], after['input_tokens']],
            cpu_median_ms=[statistics.median(s['cpu_ms'] for s in groups[v]) for v in groups],
            wall_median_ms=[statistics.median(s['wall_ms'] for s in groups[v]) for v in groups],
            invariant_fields=['payload', 'schema', 'visible_refs', 'covered_keys', 'pending', 'tools']))
    output = dict(base=BASE, summary=summary, samples=samples, remote_calls=0,
        note='Real pinned Qwen tokenizer, synthetic chat template and small Engine fixture; repeated preview only, no production inference or realized savings.')
    (Path(__file__).parent / 'FIXTURE_RESULTS.json').write_text(json.dumps(output, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
