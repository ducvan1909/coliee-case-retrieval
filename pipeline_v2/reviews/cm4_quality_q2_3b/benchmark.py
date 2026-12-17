"""Synthetic actual Engine/fit/freeze/provider measurements; never sends a request."""
import argparse
from collections import Counter
from contextlib import nullcontext
from copy import deepcopy
import csv
import ctypes
from dataclasses import replace
from hashlib import sha256
import json
from pathlib import Path
import platform
import sys
from tempfile import TemporaryDirectory
from time import perf_counter_ns, process_time_ns
import tracemalloc
from unittest.mock import patch

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from pipeline_v2.agent_harness.contracts import encode, fingerprint
from pipeline_v2.experiments.context_manager_v2 import case_identity_profile as identity, case_profile_projection as projection, passage_review
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy, PromptBudgetExceeded
from pipeline_v2.reviews.cm4_quality_q2_3b.engine_fixture import make_engine, open_review, FixtureTools, QUERY
from pipeline_v2.reviews.cm4_quality_q2_3b.fixture_transport import transport, provider_body

PRODUCTION_FILES = tuple(ROOT/'pipeline_v2/experiments/context_manager_v2'/name for name in
    ('case_profile_projection.py','engine.py','model_view.py','prompt_profiles.py'))
LOADED_HASHES = {p.relative_to(ROOT).as_posix(): sha256(p.read_bytes()).hexdigest() for p in PRODUCTION_FILES}


def writecsv(path, rows):
    if not rows:
        return
    keys = list(dict.fromkeys(k for r in rows for k in r))
    with path.open('w', encoding='utf-8', newline='') as f:
        writer = csv.DictWriter(f, fieldnames=keys, lineterminator='\n')
        writer.writeheader(); writer.writerows(rows)


def percentile(values, p):
    values = sorted(values); x = (len(values)-1)*p; a = int(x); b = min(a+1, len(values)-1)
    return values[a] + (values[b]-values[a])*(x-a)


def ram():
    if sys.platform != 'win32':
        return None, None
    from ctypes import wintypes
    class PMC(ctypes.Structure):
        _fields_ = [('cb', wintypes.DWORD), ('PageFaultCount', wintypes.DWORD)] + [(n, ctypes.c_size_t) for n in (
            'PeakWorkingSetSize','WorkingSetSize','QuotaPeakPagedPoolUsage','QuotaPagedPoolUsage','QuotaPeakNonPagedPoolUsage',
            'QuotaNonPagedPoolUsage','PagefileUsage','PeakPagefileUsage')]
    p = PMC(); p.cb = ctypes.sizeof(p)
    kernel = ctypes.windll.kernel32; kernel.GetCurrentProcess.restype = wintypes.HANDLE
    call = ctypes.windll.psapi.GetProcessMemoryInfo
    call.argtypes = [wintypes.HANDLE, ctypes.POINTER(PMC), wintypes.DWORD]
    if not call(kernel.GetCurrentProcess(), ctypes.byref(p), p.cb):
        return None, None
    return p.WorkingSetSize, p.PeakWorkingSetSize


CASES = (
    ('all_fields', 'The Court compares the neutral citation, decision date and judges of the cited authority.', None),
    ('citation_only', 'The Court compares the neutral citation of the cited authority.', None),
    ('date_only', 'The Court compares the decision date of the authority.', None),
    ('judges_only', 'The Court compares the judges of the authority.', None),
    ('no_signal', 'The Court applies the notice rule.', None),
    ('inferred_date', 'The Court compares the decision date of the authority.',
        'Court: Federal Court\nMarch 14, 2024.\nJudges: Justice Ana Ruiz\n'),
    ('suppressed', 'The Court compares the neutral citation and decision date of the authority.',
        'Court: Federal Court\nNeutral citation: 2024 FC <FRAGMENT_SUPPRESSED>\nDecision date: [DATE_SUPPRESSED]\n'),
    ('conflicting', 'The Court compares the neutral citation and decision date of the authority.',
        'Court: Federal Court\nNeutral citation: 2024 FC 17\nNeutral citation: 2024 FC 99\nDecision date: 2024-03-14\nDecision date: 2024-04-15\n'),
    ('already_visible', 'The Court compares the neutral citation, decision date and judges of the cited authority.', None),
    ('tight_budget', 'The Court compares the neutral citation, decision date and judges of the cited authority.', None),
    ('profile_budget_reservation_mock', 'The Court compares the neutral citation, decision date and judges of the cited authority.', None),
    ('model_context_boundary_mock', 'The Court compares the neutral citation, decision date and judges of the cited authority.', None),
)


def header_compiler():
    original = passage_review.compile_view
    def compile_view(engine, state, context, query, byte_limit, **kwargs):
        payload, schema, handles, rows = original(engine, state, context, query, byte_limit, **kwargs)
        rows = list(rows)
        raw = engine.store.raw_reader(QUERY)
        record = passage_review._record(engine, QUERY, engine.harness.identity.query_source_hash,
            [0, raw.index(b'[1]')], 'Synthetic own-query header intentionally visible')
        rows.append(record); payload['excerpts'] = deepcopy(rows)
        return payload, schema, handles, rows
    return compile_view


def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--main-root', type=Path, required=True)
    ap.add_argument('--repeats', type=int, default=10)
    args = ap.parse_args()
    if args.repeats < 2:
        ap.error('At least two timing samples required')
    performance = []; payloads = []; selection = []; preservation = []; fallback = Counter(); examples = []
    for scenario, proposition, header in CASES:
        for mode in ('OFF', 'CORE', 'CORE_WITH_JUDGES'):
            with TemporaryDirectory(prefix='q23b-benchmark-') as directory:
                tools = FixtureTools(proposition, query_header=header)
                engine, _, backend = make_engine(directory, mode=mode, proposition=proposition, tools=tools)
                open_review(engine, tools)
                local = transport(directory, args.main_root)
                engine.input_policy = InputPolicy(local, instruction_profile='phase_instructions_v1',
                    decision_contract='citation_v1', citation_prompt_version='citation_v2')
                cm = patch.object(passage_review, 'compile_view', side_effect=header_compiler()) if scenario == 'already_visible' else nullcontext()
                with cm:
                    option = engine.compact_case_profile
                    engine.compact_case_profile = None
                    baseline = engine.prepare(admit=False)
                    engine.compact_case_profile = option
                    if scenario == 'tight_budget':
                        engine.harness.budget = replace(engine.harness.budget, max_payload_tokens=baseline['input_tokens'])
                        engine.compact_case_profile = None
                        baseline = engine.prepare(admit=False)
                        engine.compact_case_profile = option
                    if scenario == 'profile_budget_reservation_mock':
                        original_prepare = engine.input_policy.prepare
                        def reserved(payload, schema, *, max_payload_tokens):
                            cap = baseline['input_tokens'] if 'case_profile_hint' in payload else max_payload_tokens
                            return original_prepare(payload, schema, max_payload_tokens=cap)
                        engine.input_policy.prepare = reserved
                    if scenario == 'model_context_boundary_mock':
                        local._context_tokens = baseline['input_tokens'] + baseline['payload']['max_output_tokens']
                    before = deepcopy(engine.context()), deepcopy(engine.state().usage()), engine._runtime.last_seq, backend.calls
                    actual = engine.prepare(admit=False)
                    base_body, base_tokens = provider_body(baseline, local)
                    body, tokens = provider_body(actual, local)
                    retried, retry_tokens = provider_body(actual, local)
                    hint = actual['payload'].get('case_profile_hint', '')
                    outcome = getattr(engine, 'last_case_profile_outcome', 'off') if mode != 'OFF' else 'off'
                    fallback[mode, outcome] += 1
                    restored = deepcopy(actual['payload']); restored.pop('case_profile_hint', None)
                    assert restored == baseline['payload']
                    assert before == (engine.context(), engine.state().usage(), engine._runtime.last_seq, backend.calls)
                    assert encode(retried) == encode(body) and retry_tokens == tokens
                    for key in ('schema', 'excerpts', 'coverage', 'wire_aliases', 'handles', 'dispatch_m6'):
                        assert actual['manifest'][key] == baseline['manifest'][key]
                    spec = actual['manifest']['cm_prompt_spec']; base_spec = baseline['manifest']['cm_prompt_spec']
                    payloads.append(dict(scenario=scenario, mode=mode, baseline_input_tokens=base_tokens, actual_input_tokens=tokens,
                        token_delta=tokens-base_tokens, outcome=outcome, profile_present=bool(hint),
                        provider_serialized_lexical_tokens=len(local._tokenizer.encode(encode(body).decode('utf-8'), add_special_tokens=False).ids),
                        baseline_provider_sha256=sha256(encode(base_body)).hexdigest(), provider_sha256=sha256(encode(body)).hexdigest(),
                        schema_equal=True, instructions_equal=spec['instructions']==base_spec['instructions'],
                        request_id_equal=actual['manifest']['request_id']==baseline['manifest']['request_id'],
                        admission_delta=0, provider_calls=0, simulated_serializations=2, simulated_retry_byte_identical=True))
                    payloads[-1]['budget_control'] = 'SIMULATED_PROFILE_INPUT_RESERVATION' if scenario=='profile_budget_reservation_mock' else 'ACTUAL_HARNESS_CAP'
                    if scenario == 'model_context_boundary_mock':
                        payloads[-1]['budget_control'] = 'SIMULATED_MODEL_CONTEXT_CAP_WITH_REAL_TOKENIZER'
                    for role in ('query case', 'candidate case'):
                        role_part = hint.partition(role+': ')[2].split(' | ')[0] if role+': ' in hint else ''
                        fields = [f for f in ('neutral_citation', 'decision_date', 'judges') if f+'=' in role_part]
                        selection.append(dict(scenario=scenario, mode=mode, role=role, candidate_case_id='654321.txt',
                            actual_need=proposition, selected_fields='|'.join(fields), outcome=outcome,
                            candidate_source_hash=tools.b.source_hash,
                            inferred_warning_preserved='inferred; decision versus hearing uncertain' in role_part))
                    preservation.append(dict(scenario=scenario, mode=mode, mandatory_evidence_changed=0, alias_changed=0,
                        schema_changed=0, menu_changed=0, context_changed=0, receipt_or_coverage_created=0,
                        extra_prepare_admission=0, extra_mock_search_calls=0, retry_frozen_body_changed=0))
                    examples.append(dict(scenario=scenario, mode=mode, profile_hint=hint, outcome=outcome))
                    def engine_operation():
                        return engine.prepare(admit=False)
                    def serialize_operation():
                        return provider_body(engine.prepare(admit=False), local)
                    operations = {'engine_prepare_fresh_profiles': engine_operation, 'prepare_freeze_serialize_mock': serialize_operation}
                    query_raw = tools.a.text.encode('utf-8'); query_hash = tools.a.source_hash
                    host = identity.build_profile(QUERY, 'query case', projection.SOURCE_VERSION, query_hash, query_raw)
                    fields = ('neutral_citation', 'decision_date') + (('judges',) if mode=='CORE_WITH_JUDGES' else ())
                    operations['projection_reuse_validated_host'] = lambda: projection.project(host, query_raw, fields=fields) if mode!='OFF' else None
                    operations['build_and_projection_fresh'] = lambda: projection.project(identity.build_profile(QUERY,'query case',projection.SOURCE_VERSION,query_hash,query_raw),query_raw,fields=fields) if mode!='OFF' else None
                    for operation, fn in operations.items():
                        fn(); times = []
                        for _ in range(args.repeats):
                            c,w=process_time_ns(),perf_counter_ns();fn()
                            times.append(((process_time_ns()-c)/1e6,(perf_counter_ns()-w)/1e6))
                        tracemalloc.start();fn();peak=tracemalloc.get_traced_memory()[1];tracemalloc.stop()
                        working, maximum = ram()
                        performance.append(dict(scenario=scenario, mode=mode, operation=operation, samples=len(times),
                            cpu_p50_ms=percentile([x[0] for x in times],.5),cpu_p95_ms=percentile([x[0] for x in times],.95),cpu_total_ms=sum(x[0] for x in times),
                            wall_p50_ms=percentile([x[1] for x in times],.5),wall_p95_ms=percentile([x[1] for x in times],.95),wall_total_ms=sum(x[1] for x in times),
                            peak_python_bytes=peak,process_working_set_bytes=working,process_lifetime_peak_bytes=maximum,
                            memory_scope='Python operation peak separate pass; process RAM includes tokenizer/setup/prior cells',
                            source_bytes=len(query_raw)+len(tools.b.text.encode('utf-8')), provider_calls=0))
                    # Retain completed cells even if a later fixture assertion fails.
                    writecsv(HERE/'PERFORMANCE.csv',performance);writecsv(HERE/'PAYLOAD_DIFF.csv',payloads)
                    writecsv(HERE/'FIELD_SELECTION.csv',selection);writecsv(HERE/'EVIDENCE_PRESERVATION.csv',preservation)
            print(scenario, mode, outcome, tokens-base_tokens, flush=True)
    writecsv(HERE/'PERFORMANCE.csv',performance);writecsv(HERE/'PAYLOAD_DIFF.csv',payloads)
    writecsv(HERE/'FIELD_SELECTION.csv',selection);writecsv(HERE/'EVIDENCE_PRESERVATION.csv',preservation)
    writecsv(HERE/'FALLBACK.csv',[dict(mode=k[0],reason=k[1],cases=n) for k,n in sorted(fallback.items())])
    (HERE/'RENDER_EXAMPLES.json').write_text(json.dumps(examples,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    (HERE/'BENCHMARK_META.json').write_text(json.dumps(dict(python=platform.python_version(),platform=platform.platform(),repeats=args.repeats,
        production_sha256=LOADED_HASHES,
        scenarios=len(CASES),modes=3,provider_requests=0,inference_tokens=0,historical_attempts_replayed=0,
        historical_704_status='UNKNOWN_TRANSPORT_FINGERPRINT_UNCHANGED',
        note='Actual Engine/final fit/freeze/serialize, synthetic sources and fixed mock search; no live latency/F1/savings claim. Timing excludes tracemalloc. Host-reuse operation is helper-only; Engine intentionally rebuilds per preparation.'),indent=2)+'\n',encoding='utf-8')
    if LOADED_HASHES != {p.relative_to(ROOT).as_posix(): sha256(p.read_bytes()).hexdigest() for p in PRODUCTION_FILES}:
        raise RuntimeError('Production changed during benchmark; retain draft results but rerun final frozen code')


if __name__ == '__main__':
    main()
