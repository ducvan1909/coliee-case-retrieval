"""Verify the local files used by the pinned dense and sparse readers."""
from contextlib import closing
from functools import lru_cache
from hashlib import file_digest
from itertools import groupby
import json
import sqlite3

from pipeline_v2.source.core import canonical, digest


@lru_cache(maxsize=32768)
def _digest(path, identity):
    with path.open('rb') as stream:
        return file_digest(stream, 'sha256').hexdigest()


def _check(path, expected):
    stat = path.stat()
    identity = (stat.st_dev, stat.st_ino, stat.st_size, stat.st_mtime_ns, stat.st_ctime_ns)
    if _digest(path, identity) != expected:
        raise ValueError(f'Retrieval asset checksum mismatch: {path}')


def verify_assets(root, retrieval):
    full = root / retrieval['full_run']
    sparse = root / retrieval['sparse_run']
    snapshot = retrieval['expected_snapshot']
    for directory, key in ((full, 'full_manifest_sha256'), (sparse, 'sparse_manifest_sha256')):
        _check(directory / 'manifest.json', snapshot[key])
    sparse_manifest = json.loads((sparse / 'manifest.json').read_bytes())
    lexical = full / 'lexical.sqlite3'
    _check(lexical, sparse_manifest['database_sha256'])
    seal = json.loads((sparse / 'seal.json').read_bytes())
    for channel in ('case', 'passage'):
        for suffix in ('cases.npy', 'catalog.json', 'indices.npy', 'indptr.npy', 'values.npy'):
            name = f'{channel}.{suffix}'
            _check(sparse / name, seal[name]['sha256'])

    fp = retrieval['embedding_fingerprint']
    count = 0
    with closing(sqlite3.connect(lexical.resolve().as_uri() + '?mode=ro', uri=True)) as db:
        rows = db.execute('SELECT batch, passage_id FROM schedule ORDER BY batch, ordinal')
        for _, group in groupby(rows, key=lambda row: row[0]):
            ids = [row[1] for row in group]
            base = full / 'vectors' / digest(canonical([fp, ids]))
            meta = json.loads(base.with_suffix('.json').read_bytes())
            if meta['fingerprint'] != fp or meta['ids'] != ids:
                raise ValueError(f'Vector shard schedule mismatch: {base}')
            _check(base.with_suffix('.npz'), meta['array_sha256'])
            count += len(ids)
    if count != retrieval['points']:
        raise ValueError('Vector schedule differs from snapshot point count')
