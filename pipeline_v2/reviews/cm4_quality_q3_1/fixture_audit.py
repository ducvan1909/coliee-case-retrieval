"""Materialize independent synthetic controls, scores and CPU-only CLI benchmark."""
import argparse
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter_ns, process_time_ns

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.cm4_q31_review import analyze_quality, compare_traces
from pipeline_v2.experiments.cm4_q31_review.contracts import VERSION, SIGNALS, TRACE_FIELDS
from pipeline_v2.experiments.cm4_q31_review.tests.test_offline_review import episode

CONTEXT = {
    'decision_reporter_year': 'Decision: 2009. Reporter citation: [2008] FCJ 123. These are different date roles.',
    'quoted_signing_judge': 'The quotation attributes reasons to Justice Rao. The present judgment is signed by Justice Kim.',
    'citation_conflict': 'Header citation 2024 FC 7 conflicts with the printed correction 2023 FC 77.',
    'suppressed_name': '[NAME_SUPPRESSED] v Canada. The hidden name cannot be recovered from the mask.',
    'nested_quote': 'The present court quotes Court One, which quotes Court Two. The inner speaker is distinct.',
    'adopted_quote': 'We adopt and apply the following quoted rule to the present facts. Quotation alone does not exclude use.',
    'pinpoint_outside_excerpt': 'The visible opening is paragraph 1; the citation calls for paragraphs 23-24 beyond this excerpt.',
    'unresolved_paragraph': 'The citation requests paragraph 99; no matching paragraph location has been resolved.',
    'near_duplicate_id': 'Official IDs SYN-CANDIDATE-01 and SYN-CANDIDATE-02 have near-identical text but remain distinct.'}


def dump(name, value):
    (HERE / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def quality_fixtures():
    values, labels, sources = [], [], []
    for signal in SIGNALS:
        role = 'query_case' if signal in ('nested_quote', 'adopted_quote') else 'candidate_case'
        prefix = ('Synthetic source Ω. ' + CONTEXT[signal] + '\n').encode('utf-8')
        tail = b'TARGET: additional court context, antecedent, attribution and pinpoint text.'
        raw = prefix + tail
        target = [len(prefix), len(raw)]
        for verified in (False, True):
            status = 'verified' if verified else ('conflicting' if signal == 'citation_conflict' else 'suppressed' if signal == 'suppressed_name' else 'missing')
            value = episode(signal, status, role=role, permission='grant-query' if role == 'query_case' else 'grant-candidate',
                            target=None if signal == 'unresolved_paragraph' else target, subject=CONTEXT[signal])
            obs = value['evidence'][0]
            obs.update(source_hash=sha256(raw).hexdigest(), span_bytes=[0, len(prefix)], covered_spans=[[0, len(prefix)]])
            for grant in value['permissions']:
                grant.update(source_hash=sha256(raw).hexdigest(), span_bytes=[0, len(raw)])
            values.append(value)
            action = 'NO_READ_REQUIRED' if verified else 'UNRESOLVED_TARGET' if signal == 'unresolved_paragraph' else 'TARGETED_READ_SUGGESTED'
            labels.append(dict(episode_id=value['episode_id'], label_kind='FIXTURE_EXPECTATION_NOT_GOLD',
                               expected_warning_action=action, expected_read_count=int(action == 'TARGETED_READ_SUGGESTED')))
            sources.append(dict(episode_id=value['episode_id'], role=role, source_hash=sha256(raw).hexdigest(),
                                source_text=raw.decode('utf-8'), evidence_span=obs['span_bytes'], target_span=obs['target_span']))
    original = deepcopy(values[0])
    for name in ('missing-permission', 'covered-target', 'duplicate-target'):
        value = deepcopy(original)
        value['episode_id'] = 'edge-' + name
        for grant in value['permissions']: grant['episode_id'] = value['episode_id']
        obs = value['evidence'][0]
        if name == 'missing-permission':
            value['permissions'] = []
            action, count = 'MISSING_PERMISSION', 0
        elif name == 'covered-target':
            obs['covered_spans'].append(obs['target_span'])
            action, count = 'ALREADY_COVERED', 0
        else:
            value['evidence'].append(deepcopy(obs))
            action, count = 'TARGETED_READ_SUGGESTED', 1
        values.append(value)
        labels.append(dict(episode_id=value['episode_id'], label_kind='FIXTURE_EXPECTATION_NOT_GOLD',
                           expected_warning_action=action, expected_read_count=count))
    return values, labels, sources


def efficiency_fixtures():
    projected = dict(need={'need_id': 'synthetic-need-1'}, source={'case_id': 'SYN-CANDIDATE-01', 'hash': 'b' * 64},
        attribution={'speaker': 'present court', 'scope': 'direct'}, state={'mode': 'assessment', 'new_bytes': 0},
        read_permissions={'observed_grants': []}, release={'pending_keys': []}, receipt={'status': 'received'},
        aggregation={'candidate_outcomes': []}, next_action={'name': 'inspect'}, model_input={'body': 'same synthetic body'})
    complete = {field: {'observed': True, 'value': value} for field, value in projected.items()}
    rows = []
    for field in TRACE_FIELDS:
        keep, omit = deepcopy(complete), deepcopy(complete)
        omit[field]['value'] = {'omitted_operation_changed': field}
        rows.append(dict(version=VERSION, episode_id='effect-' + field, query_case_id='SYN-QUERY',
            candidate_case_id='SYN-CANDIDATE-01', need_id='synthetic-need-1', operation_request_id='synthetic-operation-' + field,
            classification='SIMULATED', kept_trace=[keep], omitted_trace=[omit]))
    base = deepcopy(rows[0])
    base.update(episode_id='true-semantic-noop', operation_request_id='synthetic-noop', kept_trace=[deepcopy(complete)], omitted_trace=[deepcopy(complete)])
    rows.append(base)
    missing = deepcopy(base)
    missing.update(episode_id='missing-counterfactual', omitted_trace=[])
    rows.append(missing)
    labels = [dict(episode_id=row['episode_id'], label_kind='SIMULATED_EXPECTATION_NOT_HISTORICAL',
                   expected_outcome='UNKNOWN' if not row['omitted_trace'] else 'SIMULATED_TRACE_EQUIVALENT' if row['episode_id'] == 'true-semantic-noop' else 'DIFFERENT') for row in rows]
    return rows, labels


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repeats', type=int, default=5)
    args = parser.parse_args()
    quality, labels, sources = quality_fixtures()
    paired, trace_labels = efficiency_fixtures()
    qout, eout = [analyze_quality(row) for row in quality], [compare_traces(row) for row in paired]
    misses = sum(result['warnings'][0]['action'] != label['expected_warning_action'] or len(result['suggested_reads']) != label['expected_read_count'] for result, label in zip(qout, labels))
    false_reads = sum(bool(result['suggested_reads']) for result, label in zip(qout, labels) if label['expected_warning_action'] == 'NO_READ_REQUIRED')
    assert misses == 0 and false_reads == 0
    assert all(result['outcome'] == label['expected_outcome'] for result, label in zip(eout, trace_labels))
    dump('QUALITY_INPUT.json', quality)
    dump('QUALITY_FIXTURE_EXPECTATIONS.json', labels)
    dump('FIXTURE_SOURCE_CONTEXT.json', sources)
    dump('QUALITY_PROPOSALS.json', qout)
    dump('EFFICIENCY_FIXTURE_INPUT.json', paired)
    dump('EFFICIENCY_FIXTURE_EXPECTATIONS.json', trace_labels)
    dump('EFFICIENCY_FIXTURE_RESULTS.json', eout)
    dump('QUALITY_FIXTURE_METRICS.json', dict(fixture_episodes=len(quality), verified_negative_controls=9,
        expected_warning_action_misses=misses, unintended_read_suggestions_on_verified_controls=false_reads,
        duplicate_intents_suppressed=sum(row['redundant_read_proposals'] for row in qout),
        emitted_reads=sum(len(row['suggested_reads']) for row in qout),
        semantic_citation_precision='UNKNOWN', historical_tp_preservation='UNKNOWN', gold_used_in_policy=False))
    # CLI checks preserve input bytes and use separate new output files.
    for command, source, output in (('quality', 'QUALITY_INPUT.json', 'QUALITY_CLI.json'), ('efficiency', 'EFFICIENCY_FIXTURE_INPUT.json', 'EFFICIENCY_CLI.json')):
        before = sha256((HERE / source).read_bytes()).hexdigest()
        subprocess.check_call([sys.executable, '-B', '-m', 'pipeline_v2.experiments.cm4_q31_review', command,
                               '--input', str(HERE / source), '--output', str(HERE / output)], cwd=ROOT)
        assert before == sha256((HERE / source).read_bytes()).hexdigest()
    from pipeline_v2.reviews.cm4_quality_q2_3c.configuration_probe import writecsv
    from pipeline_v2.reviews.cm4_quality_q2_3b.benchmark import ram
    from pipeline_v2.reviews.cm4_quality_q2_3d.benchmark import percentile
    measurements = []
    for operation, data, function in (('quality', quality, analyze_quality), ('efficiency', paired, compare_traces)):
        for size in (1, 100, 1000):
            batch = [data[index % len(data)] for index in range(size)]
            samples = []
            for _ in range(args.repeats):
                cpu, wall = process_time_ns(), perf_counter_ns()
                for value in batch: function(value)
                samples.append(((process_time_ns() - cpu) / 1e6, (perf_counter_ns() - wall) / 1e6))
            working, peak = ram()
            measurements.append(dict(operation=operation, episodes=size, samples=args.repeats,
                cpu_p50_ms=percentile([value[0] for value in samples], .5), cpu_p95_ms=percentile([value[0] for value in samples], .95),
                wall_p50_ms=percentile([value[1] for value in samples], .5), wall_p95_ms=percentile([value[1] for value in samples], .95),
                working_set_bytes=working, process_peak_bytes=peak, provider_calls=0))
    writecsv(HERE / 'PERFORMANCE.csv', measurements)
    print(json.dumps(dict(quality_fixtures=len(quality), efficiency_fixtures=len(paired), fixture_misses=misses, provider_calls=0)))


if __name__ == '__main__': main()
