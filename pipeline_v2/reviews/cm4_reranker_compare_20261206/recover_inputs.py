"""Recover only sealed prepared blobs via read-only Modal volume reads (AG step)."""
import argparse
from hashlib import sha256
import json
from pathlib import Path


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fetch', action='store_true')
    args = parser.parse_args()
    from pipeline_v2.reviews.cm4_paired_fresh_audit_20261206.evidence import Evidence, CACHE, ROOT
    evidence = Evidence()
    needed = [(name, desc) for name, desc in evidence.files.items() if name.endswith('/prepared.json')]
    if len(needed) != 22:
        raise ValueError('Expected exactly 22 sealed requests')
    missing = [(name, desc) for name, desc in needed if not (CACHE / 'blobs' / desc['sha256']).exists()]
    print(json.dumps({'prepared': len(needed), 'missing': len(missing), 'provider_calls': 0}), flush=True)
    if not args.fetch:
        return
    import os
    if os.getenv('MODAL_TOKEN_ID') or os.getenv('MODAL_TOKEN_SECRET'):
        raise ValueError('Ambient credential overrides present')
    if (os.getenv('MODAL_PROFILE'), os.getenv('MODAL_ENVIRONMENT')) != ('ducvan122006', 'main'):
        raise ValueError('Set explicit ducvan122006/main process target')
    from pipeline_v2.experiments.cm4_modal_runtime.configured_operator import client
    plan = json.loads((ROOT / 'pipeline_v2/reviews/cm4_paired_fresh_053591_20261205/BOUND_PLAN.json').read_bytes())
    if plan['run_id'] != 'cpu-qwen38-053591-paired-20261205-01':
        raise ValueError('Unexpected source run')
    modal = client(plan)
    volume = modal.Volume.from_name(plan['configuration']['target']['storage']['state'], environment_name='main').hydrate()
    for name, desc in missing:
        chunks, size = [], 0
        for chunk in volume.read_file('runs/' + plan['run_id'] + '/blobs/' + desc['sha256']):
            size += len(chunk)
            if size > desc['bytes']:
                raise ValueError('Oversized sealed blob')
            chunks.append(chunk)
        raw = b''.join(chunks)
        if len(raw) != desc['bytes'] or sha256(raw).hexdigest() != desc['sha256']:
            raise ValueError('Sealed blob mismatch')
        with (CACHE / 'blobs' / desc['sha256']).open('xb') as stream:
            stream.write(raw)
        print(json.dumps({'recovered': name, 'sha256': desc['sha256'], 'bytes': len(raw)}), flush=True)
    print(json.dumps({'status': 'RECOVERED', 'remote_writes': 0, 'provider_calls': 0}), flush=True)


if __name__ == '__main__':
    main()
