"""Data-bound reuse of verified Qdrant snapshots across code-only bundles.

The input and state roots are mounted by the CPU coordinator. This module never
calls a provider or copies a snapshot; adoption writes only a small reference.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
from time import perf_counter

from .bundle import contained, digest, read_json, safe_relative, write_once

VERSION = 'cm4-qdrant-data-binding-v1'
REFERENCE_VERSION = 'cm4-qdrant-snapshot-reference-v1'
METHOD = 'all_expected_unique_ids_payload_vectors_plus_exact_count_batched64'
QDRANT_VERSION = '1.20.0'
SPARSE_ROOT = 'pipeline_v2/artifacts/m3_sparse_20261110_v1/'
DATA_ROOTS = (
    'data/task1_train_files_2026/cases/',
    'pipeline_v2/configs/',
    'pipeline_v2/vendor/qwen3_embedding_4b_tokenizer/',
    'pipeline_v2/artifacts/m0_20261105_v2/',
    'pipeline_v2/artifacts/m1_20261105_v2/',
    'pipeline_v2/artifacts/m2_navigation_20261106_v3/',
    'pipeline_v2/artifacts/m2_passages_20261106_v1/',
    SPARSE_ROOT,
    'pipeline_v2/artifacts/m3_opt_v2_index_20261108_v1/',
)
EXTRA_DATA = {
    'pipeline_v2/artifacts/m3_opt_v2_compat_20261108_v1/compatibility.json',
    'pipeline_v2/artifacts/m3_opt_v2_compat_20261108_v1/compatibility.sha256.json',
    'pipeline_v2/artifacts/m3_opt_v2_index_20261108_v1_runtime/compatibility_current.json',
    'pipeline_v2/artifacts/m3_pilot_20261106_l4_v1/pilot_manifest.json',
    'pipeline_v2/artifacts/m3_pilot_20261106_l4_v1/manifest.sha256.json',
}


class SnapshotReuseError(RuntimeError):
    pass


def _sha(value):
    if not isinstance(value, str) or re.fullmatch('[0-9a-f]{64}', value) is None:
        raise SnapshotReuseError('Expected a lowercase SHA256 digest')
    return value


def _integer(value, *, positive=False):
    if type(value) is not int or value < int(positive):
        raise SnapshotReuseError('Expected a nonnegative integer snapshot descriptor')
    return value


def _bundle_id(value):
    if not isinstance(value, str) or re.fullmatch('[0-9a-f]{24}', value) is None:
        raise SnapshotReuseError('Expected a manifest-derived bundle ID')
    return value


def data_binding(manifest):
    """Only immutable data/config records influence this key, never CPU code.

    Runtime history, usage journals, campaign budgets and Python sources are
    deliberately excluded. Full vector shard bytes and their committed metadata
    remain included, as do the corpus/source, tokenizer and accepted index files.
    """
    if manifest.get('version') != 'cm4-modal-bundle-v1':
        raise SnapshotReuseError('Unsupported snapshot source manifest')
    retrieval = manifest['retrieval']
    full_run = retrieval['full_run']
    safe_relative(full_run)
    if not full_run.startswith('pipeline_v2/artifacts/'):
        raise SnapshotReuseError('Full corpus root is outside the artifact namespace')
    prefix = full_run+'/'
    expected = retrieval['expected_snapshot']
    if (not isinstance(retrieval['collection'], str)
            or re.fullmatch('[A-Za-z0-9_-]+', retrieval['collection']) is None
            or expected['collection'] != retrieval['collection']
            or expected['embedding_fingerprint'] != retrieval['embedding_fingerprint']):
        raise SnapshotReuseError('Inconsistent snapshot collection or embedding identity')
    _integer(retrieval['points'], positive=True)
    _sha(retrieval['embedding_fingerprint'])
    _sha(expected['full_manifest_sha256'])
    _sha(expected['sparse_manifest_sha256'])
    selected = {}
    for name, record in manifest['files'].items():
        safe_relative(name)
        full_static = name.startswith(prefix) and (
            name[len(prefix):] in {'manifest.json', 'seal.json', 'lexical.sqlite3', 'execution_state.json'}
            or name.startswith(prefix+'vectors/'))
        if name.endswith(('.py', '.pyc', '.pyo')):
            continue
        if not (full_static or name.startswith(DATA_ROOTS) or name in EXTRA_DATA):
            continue
        if Path(name).name in {'ledger.sqlite3', 'run_lock.sqlite3', 'worker_lock.sqlite3'}:
            continue
        selected[name] = {'sha256': _sha(record['sha256']), 'bytes': _integer(record['bytes'])}
    required = {prefix+name for name in ('manifest.json', 'seal.json', 'lexical.sqlite3', 'execution_state.json')}
    required.add(SPARSE_ROOT+'manifest.json')
    if (not required <= selected.keys() or not any(n.startswith(prefix+'vectors/') for n in selected)
            or not any(n.startswith(DATA_ROOTS[0]) for n in selected)):
        raise SnapshotReuseError('Snapshot data inventory lacks corpus/vector/index identity')
    if (selected[prefix+'manifest.json']['sha256'] != expected['full_manifest_sha256']
            or selected[SPARSE_ROOT+'manifest.json']['sha256'] != expected['sparse_manifest_sha256']):
        raise SnapshotReuseError('Data inventory differs from accepted snapshot pins')
    descriptor = {'version': VERSION, 'qdrant_version': QDRANT_VERSION, 'dimensions': 2560,
                  'distance': 'Cosine', 'on_disk': True, 'retrieval': deepcopy(retrieval),
                  'files': dict(sorted(selected.items()))}
    raw = json.dumps(descriptor, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()
    return {'version': VERSION, 'data_key': sha256(raw).hexdigest(), 'descriptor': descriptor}


def _legacy_candidate(manifest, binding, inputs_root, state_root, source_id):
    source_id = _bundle_id(source_id)
    proof_path = contained(state_root, 'verified-snapshots/'+source_id+'/verified.json')
    snapshot = contained(state_root, 'verified-snapshots/'+source_id+'/collection.snapshot')
    source_path = contained(inputs_root, 'bundles/'+source_id+'/manifest.json')
    if not proof_path.is_file() or not snapshot.is_file() or not source_path.is_file():
        raise SnapshotReuseError('Incomplete verified snapshot candidate; do not silently ingest again')
    proof = read_json(proof_path)
    source_hash = digest(source_path)
    if proof.get('manifest_sha256') != source_hash or source_hash[:24] != source_id:
        raise SnapshotReuseError('Verified snapshot source manifest changed')
    old_manifest = read_json(source_path)
    if data_binding(old_manifest)['data_key'] != binding['data_key']:
        return None
    verification = proof.get('verification', {})
    p = manifest['retrieval']
    required = {'status': 'PASS', 'method': METHOD, 'qdrant_version': QDRANT_VERSION,
                'points': p['points'], 'collection': p['collection'],
                'embedding_fingerprint': p['embedding_fingerprint'],
                'source_manifest_sha256': p['expected_snapshot']['full_manifest_sha256'],
                'new_embedding_calls': 0, 'new_provider_calls': 0}
    if any(verification.get(key) != value for key, value in required.items()):
        raise SnapshotReuseError('Snapshot lacks matching full cloud data verification')
    for key in ('points', 'new_embedding_calls', 'new_provider_calls'):
        _integer(verification[key], positive=key == 'points')
    size = _integer(proof.get('bytes'), positive=True)
    expected_hash = _sha(proof.get('snapshot_sha256'))
    if snapshot.stat().st_size != size:
        raise SnapshotReuseError('Verified snapshot size changed')
    started = perf_counter()
    if digest(snapshot) != expected_hash:
        raise SnapshotReuseError('Verified snapshot content changed')
    return {'path': snapshot, 'data_key': binding['data_key'], 'source_bundle_id': source_id,
            'source_manifest_sha256': source_hash, 'source_receipt_sha256': digest(proof_path),
            'snapshot_sha256': expected_hash, 'snapshot_bytes': size,
            'snapshot_relative_path': snapshot.relative_to(Path(state_root).resolve()).as_posix(),
            'receipt_relative_path': proof_path.relative_to(Path(state_root).resolve()).as_posix(),
            'snapshot_hash_seconds': perf_counter()-started}


def _reference(hit):
    return {'version': REFERENCE_VERSION, **{key: hit[key] for key in (
        'data_key', 'source_bundle_id', 'source_manifest_sha256', 'source_receipt_sha256',
        'snapshot_sha256', 'snapshot_bytes', 'snapshot_relative_path', 'receipt_relative_path')}}


def find_verified_snapshot(manifest, inputs_root, state_root, *, commit=None):
    """Find a matching snapshot or None; corrupt candidates always fail closed.

    inputs_root is the mount root containing ``bundles/`` (normally /inputs),
    state_root contains ``verified-snapshots/`` (normally /state). With a commit
    callback, a legacy match is adopted by a tiny data-key reference, never copied.
    Without it this function is read-only, useful for independent local checks.
    """
    started = perf_counter()
    # These roots are supplied by the coordinator's Volume configuration, not
    # by a manifest. Modal may expose the mount itself through a symlink. Trust
    # its canonical directory as the boundary; contained() still rejects links
    # in every untrusted manifest/index/proof/snapshot path below that boundary.
    inputs_root, state_root = Path(inputs_root).resolve(), Path(state_root).resolve()
    if not inputs_root.is_dir() or not state_root.is_dir():
        raise SnapshotReuseError('Snapshot mount roots must resolve to directories')
    binding = data_binding(manifest)
    index_path = contained(state_root, 'snapshot-data-index/'+binding['data_key']+'.json')
    if index_path.exists():
        reference = read_json(index_path)
        if (reference.get('version') != REFERENCE_VERSION or reference.get('data_key') != binding['data_key']):
            raise SnapshotReuseError('Snapshot data-key reference identity changed')
        hit = _legacy_candidate(manifest, binding, inputs_root, state_root, reference.get('source_bundle_id'))
        if hit is None or reference != _reference(hit):
            raise SnapshotReuseError('Snapshot data-key reference differs from its original proof')
        hit.update(lookup_kind='data_key_reference', lookup_seconds=perf_counter()-started)
        return hit
    legacy = contained(state_root, 'verified-snapshots')
    if not legacy.exists():
        return None
    for folder in sorted(legacy.iterdir()):
        if folder.is_symlink():
            raise SnapshotReuseError('Snapshot catalog cannot contain symlinks')
        if not folder.is_dir():
            continue
        _bundle_id(folder.name)
        hit = _legacy_candidate(manifest, binding, inputs_root, state_root, folder.name)
        if hit is None:
            continue
        if commit is not None:
            if not callable(commit):
                raise SnapshotReuseError('Snapshot adoption requires a durable commit callback')
            write_once(index_path, _reference(hit))
            commit()
        hit.update(lookup_kind='legacy_data_match', lookup_seconds=perf_counter()-started)
        return hit
    return None
