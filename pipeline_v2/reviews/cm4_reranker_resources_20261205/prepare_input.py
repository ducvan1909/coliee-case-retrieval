"""Extract two hash-verified real reranker requests locally; no provider calls."""
import argparse
import hashlib
import json
from pathlib import Path


def build(root):
    inventory_path = root / 'inventory.json'
    inventory_bytes = inventory_path.read_bytes()
    inventory = json.loads(inventory_bytes)
    rows = []
    for name, desc in sorted(inventory['files'].items()):
        if not name.endswith('/prepared.json'):
            continue
        source = (root / name).resolve()
        if not source.is_relative_to(root.resolve()):
            raise ValueError('Inventory path escapes artifact root')
        raw = source.read_bytes()
        if len(raw) != desc['bytes'] or hashlib.sha256(raw).hexdigest() != desc['sha256']:
            raise ValueError(f'Source hash/size mismatch: {name}')
        prepared = json.loads(raw)
        unsigned = {k: v for k, v in prepared.items() if k != 'binding'}
        binding = hashlib.sha256(json.dumps(unsigned, ensure_ascii=False, sort_keys=True,
                                            separators=(',', ':')).encode()).hexdigest()
        if binding != prepared['binding']:
            raise ValueError(f'Prepared binding mismatch: {name}')
        documents, query = prepared['documents'], prepared['query']
        if not isinstance(query, str) or not query.strip() or not 1 <= len(documents) <= 200:
            raise ValueError('Invalid saved request')
        if not all(isinstance(text, str) and text.strip() for text in documents):
            raise ValueError('Invalid saved document')
        lengths = [len((query + text).encode('utf-8')) for text in documents]
        rows.append({'id': source.parent.name, 'query': query, 'documents': documents,
                     'provenance': {'artifact_path': name, 'sha256': desc['sha256'],
                                    'binding': binding, 'query_case': prepared['query_case']},
                     'selection_max_pair_utf8_bytes': max(lengths)})
    if len(rows) < 2:
        raise ValueError('At least two verified requests required')
    ranked = sorted(rows, key=lambda row: (row['selection_max_pair_utf8_bytes'], row['id']))
    typical, longest = ranked[(len(ranked) - 1) // 2], ranked[-1]
    typical['selection_role'] = 'median_max_pair_bytes'
    longest['selection_role'] = 'largest_max_pair_bytes'
    return {'metadata': {'source_run_id': inventory['run_id'],
                         'inventory_sha256': hashlib.sha256(inventory_bytes).hexdigest(),
                         'verified_request_count': len(rows),
                         'selection_note': 'UTF-8 bytes are a selection proxy, not token lengths. '
                                           'This does not test the 8192-token ceiling.'},
            'requests': [typical, longest]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--artifact-root', type=Path,
                        default=Path('cache/cm4-replay-postrun-audit-20261204'))
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    data = build(args.artifact_root)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open('x', encoding='utf-8') as stream:
        json.dump(data, stream, ensure_ascii=False, indent=2)
    print(json.dumps({'output': str(args.output), 'verified_requests': data['metadata']['verified_request_count'],
                      'selected': [{'id': row['id'], 'pairs': len(row['documents']),
                                    'role': row['selection_role']} for row in data['requests']]}))


if __name__ == '__main__':
    main()
