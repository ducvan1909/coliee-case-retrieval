"""Read-only M2b.2 provenance audit; no exclusion inference or runtime projection."""
from collections import Counter, defaultdict
from hashlib import sha256
import argparse
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.context_manager_v2.shared_query_source_context import validate

HISTORY = Path('C:/Users/ducva/.codex/worktrees/compact-survey/coliee-case-retrieval')
CASES = (('compact-survey-e1-2cases-v2-20261214', '024310.txt'),
         ('compact-survey-e1-053591-v4-20261215', '053591.txt'))
DELIMITER = '\n\nM4 payload (JSON):\n'


def audit(history_root=HISTORY):
    started_cpu, started_wall = time.process_time(), time.perf_counter()
    counts, row_fields, provenance_fields = Counter(), Counter(), Counter()
    snapshots, manifests, review_manifests, provenance = {}, set(), set(), []
    source_rows, writer_groups = {}, defaultdict(set)
    named, examples = {}, []
    for run, query_case in CASES:
        native = history_root / 'cache/cm4-runs' / run / 'cases' / ('0001-' + query_case[:-4]) / 'work/native'
        attempts = sorted((native / 'openrouter_requests').glob('*/attempt.json'))
        if not attempts:
            raise FileNotFoundError(f'Historical attempts unavailable: {native}')
        for path in attempts:
            attempt = json.loads(path.read_bytes())
            request_id = attempt.get('request_id', path.parent.name)
            manifest_path = native / 'session/manifests' / (request_id + '.json')
            raw_manifest = manifest_path.read_bytes()
            manifest = json.loads(raw_manifest)
            context = manifest.get('context', {})
            manifests.add((run, request_id))
            counts['physical_attempts'] += 1
            if context.get('mode') not in ('assessment', 'identity_check'):
                continue
            counts['review_physical_attempts'] += 1
            review_manifests.add((run, request_id))
            candidate = context.get('passage_session', {}).get('candidate_id')
            pair = (query_case, candidate)
            if pair in (('053591.txt', '030760.txt'), ('053591.txt', '086229.txt'),
                        ('053591.txt', '045501.txt'), ('024310.txt', '064454.txt')):
                key = ' / '.join(pair)
                named.setdefault(key, {'attempts': 0, 'rows_removed': 0})['attempts'] += 1
            for collection in ('source_gate', 'source_gate_searches'):
                for decision in context.get(collection, {}).values():
                    value = decision.get('query_source_context')
                    if value is None:
                        continue
                    validate(value)
                    context_id = value['context_id']
                    counts[collection + '_snapshot_occurrences'] += 1
                    if context_id in snapshots:
                        assert snapshots[context_id] == value, context_id
                        continue
                    snapshots[context_id] = value
                    writer_groups[(value['writer_request_id'], fingerprint(value['rows']))].add(value['origin_need_id'])
                    for row in value['rows']:
                        row_fields.update(row.keys())
                        provenance_fields.update(row.get('provenance', {}).keys())
                        source_rows[row['ref']] = {k: v for k, v in row.items() if k != 'text'}
                    provenance.append({'context_id': context_id, 'writer_request_id': value['writer_request_id'],
                        'origin_need_id': value['origin_need_id'], 'rows_sha256': fingerprint(value['rows']),
                        'row_refs': [r['ref'] for r in value['rows']]})
                    if len(examples) < 3:
                        examples.append({'query_case': query_case, 'candidate_case': candidate,
                            'review_request_id': request_id, 'attempt_directory': path.parent.name,
                            'manifest_path': str(manifest_path), 'manifest_sha256': sha256(raw_manifest).hexdigest(),
                            'writer_context_id': context_id, 'writer_request_id': value['writer_request_id'],
                            'origin_need_id': value['origin_need_id'], 'target_span': value['target_span'],
                            'writer_row_count': len(value['rows']), 'row_refs': [r['ref'] for r in value['rows']]})
    expected_rows = {'case_id', 'provenance', 'ref', 'source_hash', 'span_bytes', 'text', 'text_sha256'}
    expected_provenance = {'extraction_method', 'readonly', 'source_unit_id'}
    if set(row_fields) != expected_rows or set(provenance_fields) != expected_provenance:
        raise AssertionError('Source field inventory changed; independent dependency review required')
    if (counts['physical_attempts'], counts['review_physical_attempts'], len(manifests), len(review_manifests)) != (704, 406, 701, 404):
        raise AssertionError('Historical attempt/manifest scope incomplete or changed')
    counts['unique_logical_manifests'] = len(manifests)
    counts['review_unique_logical_manifests'] = len(review_manifests)
    counts['unique_writer_snapshots'] = len(snapshots)
    counts['writer_rows_across_unique_snapshots'] = sum(len(v['rows']) for v in snapshots.values())
    counts['unique_writer_source_refs'] = len(source_rows)
    counts['writer_batches_shared_by_multiple_origins'] = sum(len(v) > 1 for v in writer_groups.values())
    return {'status': 'BLOCKED_PROVENANCE', 'base': 'def38da9ae3e5ec0726c24ac782bd14f8cb54710',
        'method': 'MEASURED contemporaneous review manifests; source_gate and source_gate_searches, dedup context_id',
        'counts': dict(counts), 'writer_row_fields': dict(sorted(row_fields.items())),
        'writer_provenance_fields': dict(sorted(provenance_fields.items())),
        'source_snapshot_inventory_sha256': fingerprint(sorted(provenance, key=lambda r: r['context_id'])),
        'writer_batches_origin_counts': sorted(len(v) for v in writer_groups.values()),
        'named_pairs': named, 'examples': examples,
        'exclusion_result': {'decision_basis': 'Independent producer-contract review plus measured field inventory, not a semantic classifier',
            'proven_exclusive_other_need_rows': 0, 'rows_removed': 0,
            'new_runtime_projection': False, 'm2b2_token_savings': 0,
            'reason': 'Producer records positive source membership and complete writer visibility, not an exhaustive dependency relation. Keep unknown relations.'},
        'cpu_seconds': time.process_time() - started_cpu, 'wall_seconds': time.perf_counter() - started_wall,
        'operations': {'new_provider_calls': 0, 'new_helper_calls': 0, 'campaign_preparation': False,
                       'migration_or_resume': False, 'historical_artifact_writes': False}}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--history-root', type=Path, default=HISTORY)
    args = parser.parse_args()
    print(json.dumps(audit(args.history_root), indent=2, ensure_ascii=False))
