"""Read-only audit of completed P0; labels/annotations stay outside model payloads."""
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
OUT = Path(__file__).resolve().parent
RUN = ROOT / 'cache/cm4-citation-p0-loaderfix-20261126'
DIAG = ROOT / 'pipeline_v2/reviews/cm4_decision_diagnostic_20261126'


def read(path):
    return json.loads(path.read_bytes())


def save(name, value):
    (OUT / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def main():
    from jsonschema import Draft202012Validator
    from pipeline_v2.agent_harness.contracts import fingerprint
    plan = read(RUN / 'plan.json')
    assert read(RUN / 'plan.sha256.json')['sha256'] == sha256((RUN / 'plan.json').read_bytes()).hexdigest()
    frozen = {str(p.relative_to(RUN)): sha256(p.read_bytes()).hexdigest()
              for p in RUN.rglob('*') if p.is_file()}
    annotations = read(DIAG / 'evaluation/annotations.json')
    by_arm, by_case, records = defaultdict(list), defaultdict(dict), []
    details = {}
    for job in plan['jobs']:
        folder = RUN / 'requests' / job['job_id']
        result = read(folder / 'result.json')
        assert read(folder / 'result.sha256.json')['sha256'] == sha256((folder / 'result.json').read_bytes()).hexdigest()
        assert sha256((folder / 'payload.json').read_bytes()).hexdigest() == job['payload_sha256']
        schema, spec, body = read(folder / 'schema.json'), read(folder / 'spec.json'), read(folder / 'payload.json')
        assert fingerprint(schema) == job['schema_sha256'] and fingerprint(spec) == job['spec_sha256']
        action = result['action']
        assert json.loads(result['raw_reply']) == action
        Draft202012Validator(schema).validate(action)
        assert result['job_id'] == job['job_id'] and result['arm'] == job['arm']
        receipt = result['receipt']
        assert result['status'] == 'success' and receipt['status'] == 'received'
        assert receipt['finish_reason'] == 'stop' and receipt['submission_attempted']
        assert result['input_tokens'] == receipt['input_tokens'] == receipt['expected_input_tokens'] == spec['input_tokens']
        assert result['output_tokens'] == receipt['output_tokens'] <= spec['output_token_cap']
        assert receipt['model'] == plan['controller_pin']['model']
        assert receipt['revision'] == plan['controller_pin']['revision']
        assert receipt['vllm_version'] == plan['controller_pin']['vllm_version']
        assert receipt['gpu'] == 'NVIDIA L40S'
        args = action['args']
        for field in ('a_refs', 'identity_refs', 'b_refs'):
            assert len(args[field]) == len(set(args[field]))
        label = args.get('citation_relation', args.get('identity_relation'))
        item = {'case_id': job['case_id'], 'arm': job['arm'], 'label': label,
                'reason': args['reason'], 'refs': {key: args[key] for key in ('a_refs', 'identity_refs', 'b_refs')},
                'input_tokens': result['input_tokens'], 'output_tokens': result['output_tokens'],
                'provider_latency_ms': result['provider_latency_ms'],
                'call_id': receipt['call_id'], 'job_id': job['job_id'],
                'review_state': annotations[job['case_id']]['review_state'],
                'binary_expected_label': annotations[job['case_id']]['binary_expected_label']}
        by_arm[job['arm']].append(item)
        by_case[job['case_id']][job['arm']] = label
        records.append(item)
        if job['case_id'] in ('Q52_038636', 'Q47_018712', 'Q19_011064', 'Q22_032817', 'Q49_087624'):
            admission = read(DIAG / 'requests' / job['historical_request_id'] / 'admission.json')
            excerpts = []
            for excerpt in body['excerpts']:
                # Payload wire refs can be aliases of the canonical admission refs.
                source = next(r for r in admission['excerpts'] if r['case_id'] == excerpt['case_id']
                              and r['span_bytes'] == excerpt['span_bytes'] and r['text'] == excerpt['text'])
                raw = (ROOT / 'data/task1_train_files_2026/cases' / source['case_id']).read_bytes()
                assert sha256(raw).hexdigest() == source['source_hash']
                assert raw[slice(*source['span_bytes'])].decode('utf-8') == excerpt['text']
                excerpts.append({**excerpt, 'source_hash': source['source_hash'],
                                 'text_sha256': sha256(excerpt['text'].encode('utf-8')).hexdigest()})
            details.setdefault(job['case_id'], []).append({**item, 'excerpts': excerpts,
                'payload_sha256': job['payload_sha256'], 'result_sha256': sha256((folder / 'result.json').read_bytes()).hexdigest()})
    assert len(records) == 74 and len({row['call_id'] for row in records}) == 74
    controls = [r for r in records if r['binary_expected_label'] is not None]
    assert len(controls) == 10 and all(r['case_id'].startswith('Q58_') for r in controls)
    assert all(r['label'] == 'cites_other' for r in controls if r['arm'] == 'citation_v1')
    transitions = Counter((r['legacy_frozen'], r['citation_v1']) for r in by_case.values())
    summary = {'status': 'PROTOCOL_PASS_NATIVE_HELD_FOR_SEMANTIC_REVIEW', 'completed_calls': 74,
        'unique_call_ids': 74, 'new_provider_calls_by_this_audit': 0, 'canonical_edges_written': 0,
        'arms': {arm: {'calls': len(rows), 'labels': dict(Counter(r['label'] for r in rows)),
                        'input_tokens': sum(r['input_tokens'] for r in rows),
                        'output_tokens': sum(r['output_tokens'] for r in rows),
                        'provider_latency_ms': sum(r['provider_latency_ms'] for r in rows)}
                 for arm, rows in by_arm.items()},
        'transitions': [{'legacy': a, 'citation_v1': b, 'count': n} for (a,b),n in transitions.items()],
        'adjudicated_binary_controls': {'unique_cases': 5, 'citation_v1_negative_controls_pass': 5,
                                        'adjudicated_positive_controls': 0, 'remaining_cases': 32},
        'limits': 'Selection-rate shift is not an FP metric. Reasons contain observed factual/attribution errors; '
                  'binary labels remain null where annotation is disputed. Prompt causality is unproven.'}
    save('v1_namespace_hashes.json', frozen)
    save('v1_audit.json', summary)
    save('v1_decisions.json', records)
    save('v1_evidence_examples.json', details)
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    main()
