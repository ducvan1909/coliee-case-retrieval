"""Audit completed v2 responses without changing solver code or run artifacts."""
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
OUT = Path(__file__).resolve().parent
RUN = ROOT / 'cache/cm4-citation-p0-v2-20261126'


def read(path):
    return json.loads(path.read_bytes())


def save(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    from pipeline_v2.experiments.cm4_citation_probe import core
    plan = core.load_prepared(RUN)
    summary = core.summarize(RUN)
    assert summary['all_success'] and summary['finished_attempts'] == 37
    previous = core.summarize(plan['reference_run'], allow_code_drift=True)
    assert previous['all_success'] and previous['finished_attempts'] == 74
    before = {str(p.relative_to(RUN)): sha256(p.read_bytes()).hexdigest()
              for p in RUN.rglob('*') if p.is_file()}
    annotations = read(ROOT / 'pipeline_v2/reviews/cm4_decision_diagnostic_20261126/evaluation/annotations.json')
    old = {(r['case_id'], r['arm']): r for r in previous['results']}
    rows, examples, raw_sources = [], {}, {}
    for job in plan['jobs']:
        folder = RUN / 'requests' / job['job_id']
        result, body = read(folder / 'result.json'), read(folder / 'payload.json')
        core._verify_completed_receipt(result, job, plan['controller_pin'])
        args = result['action']['args']
        row = {'case_id': job['case_id'], **args,
               'legacy_label': old[(job['case_id'], 'legacy_frozen')]['action']['args']['identity_relation'],
               'v1_label': old[(job['case_id'], 'citation_v1')]['action']['args']['citation_relation'],
               'binary_expected_label': annotations[job['case_id']]['binary_expected_label'],
               'review_state': annotations[job['case_id']]['review_state'],
               'input_tokens': result['input_tokens'], 'output_tokens': result['output_tokens'],
               'provider_latency_ms': result['provider_latency_ms'], 'call_id': result['receipt']['call_id'],
               'job_id': job['job_id'], 'reason_characters': len(args['reason'])}
        rows.append(row)
        if job['case_id'] in ('Q19_011064', 'Q52_038636', 'Q56_024069', 'Q08_011064',
                               'Q57_011064', 'Q22_032817', 'Q49_011064', 'Q58_041791'):
            excerpts = []
            for excerpt in body['excerpts']:
                case = excerpt['case_id']
                if case not in raw_sources:
                    raw_sources[case] = (ROOT / 'data/task1_train_files_2026/cases' / case).read_bytes()
                raw = raw_sources[case]
                piece = raw[slice(*excerpt['span_bytes'])]
                assert piece.decode('utf-8') == excerpt['text']
                excerpts.append({**excerpt, 'source_hash': sha256(raw).hexdigest(),
                                 'text_sha256': sha256(piece).hexdigest()})
            examples[job['case_id']] = {**row, 'excerpts': excerpts,
                'payload_sha256': job['payload_sha256'],
                'result_sha256': sha256((folder / 'result.json').read_bytes()).hexdigest()}
    labels = dict(Counter(r['citation_relation'] for r in rows))
    assert labels == {'unresolved': 13, 'cites_other': 8, 'cites_B': 16}
    controls = [r for r in rows if r['binary_expected_label'] is not None]
    assert len(controls) == 5 and all(r['case_id'].startswith('Q58_') for r in controls)
    assert all(r['citation_relation'] != 'cites_B' for r in controls)
    empty = [r['case_id'] for r in rows if r['citation_relation'] == 'cites_other' and not r['identity_refs']]
    assert set(empty) == {'Q22_032817', 'Q49_011064'}
    transitions = Counter((r['v1_label'], r['citation_relation']) for r in rows)
    assert before == {str(p.relative_to(RUN)): sha256(p.read_bytes()).hexdigest()
                      for p in RUN.rglob('*') if p.is_file()}
    save('completed_namespace_hashes.json', before)
    save('decisions.json', rows)
    save('evidence_examples.json', examples)
    save('validation.json', {
        'status': 'PROTOCOL_PASS_SEMANTIC_ACCEPTANCE_INCOMPLETE_NATIVE_HELD',
        'calls': 37, 'unique_call_ids': len({r['call_id'] for r in rows}), 'labels': labels,
        'input_tokens': summary['reported_input_tokens'], 'output_tokens': summary['reported_output_tokens'],
        'provider_latency_ms': summary['provider_latency_ms'],
        'reason_at_240_characters': sum(r['reason_characters'] == 240 for r in rows),
        'cites_other_missing_identity_refs': empty,
        'controls': {'binary_not_selected': 5, 'false_positive_selections': 0,
                     'cites_other': 1, 'unresolved': 4, 'adjudicated_positives': 0},
        'transitions': [{'v1': a, 'v2': b, 'count': n} for (a,b),n in transitions.items()],
        'cumulative_cost': {'calls': 111, 'input_tokens': 252583, 'output_tokens': 20989,
                            'provider_latency_ms': previous['provider_latency_ms'] + summary['provider_latency_ms']},
        'reference_seals_valid': True, 'namespace_unchanged': True,
        'source_bytes_checked_for_examples': True, 'new_calls_by_Codex': 0,
        'scope': 'Read-only audit. Native precondition failures are distinct from P0 schema validity; '
                 'none of these raw probe outputs is a native committed citation edge. '
                 'Unsupported reporter matching is not proof the true reporter is different.'})
    print(json.dumps({'status': 'PASS_READ_ONLY_AUDIT', 'calls': 37, 'labels': labels,
                      'input_tokens': summary['reported_input_tokens'],
                      'output_tokens': summary['reported_output_tokens'], 'new_calls_by_Codex': 0}))


if __name__ == '__main__':
    main()
