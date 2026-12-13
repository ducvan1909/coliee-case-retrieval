"""Recompute the completed targeted replay and audit receipts locally; no RPC."""
import json
from pathlib import Path
from pipeline_v2.experiments.cm4_reranker_targeted import continuation as c, core, replay


def audit(root):
    payload, manifest = c.validate(root)
    base, execution, new = c.paths(root)
    report = c.evaluate(root)
    complete = core.read(new / 'complete.json')
    if complete != {'status': 'COMPLETE', 'manifest_sha256': c.pinned(new / 'manifest.json')}:
        raise ValueError('Completion is not bound to continuation manifest')
    submissions = {p.name.removesuffix('-submission.json'): core.read(p)
                   for p in execution.glob('*-submission.json')}
    expected = {cell['label'] for cell in replay.cells(payload)}
    if set(submissions) != expected or len({v['call_id'] for v in submissions.values()}) != 8:
        raise ValueError('Expected eight distinct calls')
    for label, call_id in c.INHERITED_CALLS.items():
        if submissions[label]['call_id'] != call_id:
            raise ValueError('Inherited call changed')
    gold = core.read(root / 'data/task1_train_files_2026/clean_task1_train_labels_2026.json')['016438.txt']
    receipts = {cell['label']: core.read(execution / (cell['label'] + '-receipt.json'))
                for cell in replay.cells(payload)}
    models = {}
    for arm in core.ARMS:
        scores = [r for label, r in receipts.items() if label.startswith(arm + '-') and r['operation'] == 'score']
        models[arm] = {
            'input_tokens': sum(r['input_tokens'] for r in scores),
            'output_tokens': sum(r['output_tokens'] for r in scores),
            'score_seconds': sum(r['score_seconds'] for r in scores),
            'load_seconds_by_container': {r['container_id']: r['load_seconds'] for r in scores},
            'peak_allocated_bytes': max(r['peak_allocated_bytes'] for r in scores),
            'peak_reserved_bytes': max(r['peak_reserved_bytes'] for r in scores),
        }
    # Union of two arms is descriptive only: its review budget exceeds top10.
    union = set(report['union']['4b']['candidate_cases']) | set(report['union']['8b']['candidate_cases'])
    paths = [base / 'input.json', base / 'owner.json', new / 'manifest.json', new / 'run-owner.json',
             new / 'complete.json', new / 'evaluation.json'] + list(execution.glob('*.json'))
    paths += list(new.glob('*-collection-*.json'))
    return {
        'status': 'PASS_LOCAL_ACCEPTANCE', 'query_case': '016438.txt',
        'input_binding': payload['binding'], 'continuation_binding': manifest['binding'],
        'calls': {label: sub['call_id'] for label, sub in sorted(submissions.items())},
        'historical_client_errors': [core.read(p) for p in sorted(execution.glob('*-error.json'))],
        'union': {arm: {'unique_candidate_cases': len(row['candidate_cases']),
                         'gold_hits': row['gold_hits'], 'gold_recall': row['gold_recall']}
                  for arm, row in report['union'].items()},
        'descriptive_two_model_union': {'candidate_cases': len(union), 'gold_hits': sorted(union & set(gold)),
                                         'note': 'Not a matched-top10 treatment; not an adopted policy'},
        'models': models, 'cost_usd': None, 'cost_note': 'Modal billing not independently verified',
        'new_remote_calls_by_codex': 0,
        'evidence_pins': {str(p.relative_to(root)).replace('\\', '/'): c.pinned(p) for p in sorted(paths)},
    }


if __name__ == '__main__':
    print(json.dumps(audit(Path(__file__).resolve().parents[3]), indent=2))
