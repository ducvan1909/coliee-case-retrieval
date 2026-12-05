"""Pinned-tokenizer offline prepare benchmark; no provider or historical writes."""
import argparse
from copy import deepcopy
from copy import copy
from dataclasses import replace
import json
import math
from pathlib import Path
import sqlite3
import statistics
import sys
import importlib.util
from types import MethodType
from tempfile import TemporaryDirectory
from time import perf_counter

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--variant', choices=('baseline', 'current'), required=True)
    parser.add_argument('--labels', nargs='+', default=['minimal', 'early', 'middle', 'late'])
    parser.add_argument('--repeats', type=int, default=10)
    parser.add_argument('--tag', default='benchmark')
    parser.add_argument('--paired', action='store_true', help='Alternate captured baseline prepare and current prepare on the same immutable state')
    args = parser.parse_args()
    if args.paired and args.variant != 'current':
        parser.error('--paired uses current runtime with captured baseline methods')
    if args.variant == 'baseline':
        import pipeline_v2.experiments.context_manager_v2 as package
        package.__path__.insert(0, str(OUT / 'baseline_sources/pipeline_v2/experiments/context_manager_v2'))

    from pipeline_v2.agent_harness import RunIdentity, Budget
    from pipeline_v2.agent_harness.ledger import Ledger
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    from pipeline_v2.agent_harness.contracts import encode, fingerprint
    from pipeline_v2.experiments.context_manager_v2 import query_review, passage_review
    from pipeline_v2.experiments.context_manager_v2 import source_gate
    from pipeline_v2.passages import PinnedTokenizer
    from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot
    from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy, registry, survey_instructions
    from pipeline_v2.experiments.context_manager_v2.live import SURVEY_FIRST_INSTRUCTIONS
    from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fixtures

    transport = ModalQwenTransport(ROOT / 'cache/tokenizers/qwen36_27b_fp8',
        instructions=survey_instructions(SURVEY_FIRST_INSTRUCTIONS, 'model_controlled_v1'),
        remote_factory=lambda: (_ for _ in ()).throw(AssertionError('Provider forbidden')))
    policy = InputPolicy(transport, catalog_profile='compact_catalog_v1',
        instruction_profile='phase_instructions_v1', frozen_registry=registry('model_controlled_v1'),
        survey_completion_policy='model_controlled_v1')
    # Relocated baseline modules must use the same real embedding assets during
    # fixture bootstrap. This does not alter the timed review/prepare path.
    embedding = PinnedTokenizer(ROOT, 'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json')
    source_gate._embedding_tokenizer = lambda: embedding
    embedding_profile = json.loads((ROOT / 'pipeline_v2/configs/m3_full.json').read_text('utf-8'))
    targets = {'early': 345, 'middle': 1721, 'late': 3435}
    results = []
    def baseline_module(name):
        fullname = 'pipeline_v2.experiments.context_manager_v2._paired_baseline_' + name
        path = OUT / 'baseline_sources/pipeline_v2/experiments/context_manager_v2' / (name + '.py')
        spec = importlib.util.spec_from_file_location(fullname, path)
        module = importlib.util.module_from_spec(spec)
        sys.modules[fullname] = module
        spec.loader.exec_module(module)
        return module
    old_engine = None
    if args.paired:
        old_engine = baseline_module('engine')
        old_engine.passage_review = baseline_module('passage_review')
        old_engine.project = baseline_module('model_view').project
    for label in args.labels:
        with TemporaryDirectory(prefix='cm4-packet-bench-') as temp:
            helper = fixtures.PassageReviewTests()
            engine, _ = helper.make_engine(Path(temp) / 'fixture')
            engine.embedding_profile = embedding_profile
            if label == 'minimal':
                helper.start(engine)
                engine.identity_check_enabled = True
                helper.survey_then_open(engine, 'B_A')
            else:
                seq = targets[label]
                source = ROOT / 'cache/cm4-dual-review-replay-021095-final-20261125/session/events.sqlite3'
                with sqlite3.connect(source.as_uri() + '?mode=ro', uri=True) as db:
                    records = db.execute('SELECT seq,record FROM events WHERE seq<=? ORDER BY seq', (seq,)).fetchall()
                ledger = Ledger(Path(temp) / 'historical-prefix')
                with ledger.writer() as db:
                    with db:
                        db.executemany('INSERT INTO events(seq,record) VALUES (?,?)', records)
                engine.directory = ledger.path
                engine.harness.ledger = ledger
                engine._runtime = RuntimeSnapshot(ledger)
                engine.harness._committed_event = engine._runtime.committed
                engine.harness._invalidate_runtime = engine._runtime.invalidate
                started = perf_counter()
                engine._runtime.sync()
                cold_ms = (perf_counter() - started) * 1000
                config = engine._runtime.state.config
                engine.harness.identity = RunIdentity(**config['identity'])
                engine.harness.budget = Budget(**config['budget'])
                engine.harness.config = deepcopy(config)
                engine.identity_check_enabled = True
                engine.survey_first = True
                engine.store.raw_reader = lambda case: (ROOT / 'data/task1_train_files_2026/cases' / case).read_bytes()
                from hashlib import sha256
                engine.harness.verify_source = lambda case, digest: sha256(engine.store.raw_reader(case)).hexdigest() == digest
            engine.harness.transport.count_tokens = transport.count_tokens
            engine.harness.count_tokens = transport.count_tokens
            engine.input_policy = policy
            engine.counter_binding = fingerprint([transport.tokenizer_fingerprint, transport.prompt_fingerprint])
            baseline_engine = None
            if args.paired:
                baseline_engine = copy(engine)
                baseline_engine.prepare = MethodType(old_engine.Engine.prepare, baseline_engine)
                baseline_engine._pack_payload = MethodType(old_engine.Engine._pack_payload, baseline_engine)
            before_seq = engine._runtime.last_seq
            before_context = encode(engine.context())
            timings, token_counts, row_sizes = [], [], []
            tokenizer_calls = []
            paired_samples = []
            original_count = transport._count_prompt
            for rep in range(args.repeats + 2):
                before_prepared, before_elapsed = None, None
                if baseline_engine is not None and rep % 2 == 0:
                    started = perf_counter()
                    before_prepared = baseline_engine.prepare(admit=False)
                    before_elapsed = (perf_counter() - started) * 1000
                calls = []
                def counted(prompt):
                    calls.append(1)
                    return original_count(prompt)
                transport._count_prompt = counted
                started = perf_counter()
                prepared = engine.prepare(admit=False)
                elapsed = (perf_counter() - started) * 1000
                transport._count_prompt = original_count
                if prepared['status'] != 'ready':
                    raise RuntimeError(f'{label}: not ready: {prepared}')
                assert prepared['input_tokens'] <= engine.harness.budget.max_payload_tokens
                spec = prepared['manifest'].get('cm_prompt_spec')
                if spec:
                    assert prepared['input_tokens'] == transport.verify_frozen_request(
                        encode(prepared['payload']), prepared['manifest']['schema'], spec)[1]
                assert encode(engine.context()) == before_context
                assert engine._runtime.last_seq == before_seq
                if rep >= 2:
                    timings.append(elapsed)
                    token_counts.append(prepared['input_tokens'])
                    row_sizes.append(sum(len(row['text'].encode('utf-8')) for row in prepared['manifest']['excerpts']))
                    tokenizer_calls.append(len(calls))
                if baseline_engine is not None:
                    if before_prepared is None:
                        started = perf_counter()
                        before_prepared = baseline_engine.prepare(admit=False)
                        before_elapsed = (perf_counter() - started) * 1000
                    assert before_prepared['status'] == 'ready'
                    assert encode(engine.context()) == before_context
                    assert engine._runtime.last_seq == before_seq
                    before_rows = [(r['case_id'], list(r['span_bytes']), r['text']) for r in before_prepared['manifest']['excerpts']]
                    after_rows = [(r['case_id'], list(r['span_bytes']), r['text']) for r in prepared['manifest']['excerpts']]
                    assert before_rows == after_rows, 'Comparison changed visible raw evidence'
                    if rep >= 2:
                        paired_samples.append({'baseline_ms': before_elapsed, 'current_ms': elapsed,
                            'baseline_tokens': before_prepared['input_tokens'], 'current_tokens': prepared['input_tokens']})
            ordered = sorted(timings)
            result = {'label': label, 'historical_prefix_seq': targets.get(label),
                'prepare_ms_samples': timings, 'median_ms': statistics.median(timings),
                'p95_ms': ordered[math.ceil(.95 * len(ordered)) - 1],
                'exact_input_tokens': token_counts, 'raw_excerpt_bytes': row_sizes,
                'tokenizer_calls': tokenizer_calls,
                'catalog_records': len(engine._runtime.state.catalog),
                'draft_bytes': len(encode(engine.context().get('passage_session', {}).get('review_evidence', {}))),
                'cold_replay_ms': cold_ms if label != 'minimal' else None,
                'prepare_pure': True, 'provider_calls': 0}
            if paired_samples:
                bm = [r['baseline_ms'] for r in paired_samples]
                bp95 = sorted(bm)[math.ceil(.95 * len(bm)) - 1]
                bmedian = statistics.median(bm)
                result['paired'] = {'samples': paired_samples, 'baseline_median_ms': bmedian,
                    'baseline_p95_ms': bp95,
                    'median_gate_pass': result['median_ms'] <= bmedian + max(.10 * bmedian, 5),
                    'p95_gate_pass': result['p95_ms'] <= bp95 + max(.10 * bp95, 5),
                    'token_gate_pass': all(r['current_tokens'] - r['baseline_tokens'] <= 128 for r in paired_samples),
                    'same_raw_evidence': True,
                    'method': 'Captured baseline Engine.prepare/_pack_payload and passage_review/model_view modules, current unchanged shared dependencies, same immutable current runtime and SQLite prefix. Order alternates per repetition. No provider; byte/text parity asserted.'}
            results.append(result)
            (OUT / (args.variant + '_' + args.tag + '.json')).write_text(json.dumps({
                'variant': args.variant, 'tokenizer_fingerprint': transport.tokenizer_fingerprint,
                'policy_fingerprint': policy.fingerprint, 'warmups': 2, 'repeats': args.repeats,
                'preliminary_and_final_counters': 'Both real pinned ModalQwenTransport counters',
                'results': results, 'limits': 'Actual prepare with pinned local tokenizer. Historical prefixes copied to temporary ledgers; no provider or semantic evaluation. Timings exclude prefix copy/cold replay; cold replay reported separately.'}, indent=2) + '\n', encoding='utf-8')
            print(args.variant, label, round(result['median_ms'], 3), round(result['p95_ms'], 3), token_counts[0], flush=True)


if __name__ == '__main__':
    main()
