"""Disposable local Qdrant sidecar, populated only from verified vector cache."""
from contextlib import contextmanager
import json
import os
from pathlib import Path
import subprocess
from time import monotonic, sleep

import requests

from .checkpoints import digest


def sidecar_endpoint(resources=None):
    """One guarded service/address definition shared by every sidecar operation."""
    values = resources or {}
    host = values.get('sidecar_host', '127.0.0.1')
    http = values.get('sidecar_http_port', 6333)
    grpc = values.get('sidecar_grpc_port', 6334)
    if host not in ('127.0.0.1', 'localhost', '::1'):
        raise ValueError('Sidecar must use a loopback host')
    if any(type(port) is not int or not 1 <= port <= 65535 for port in (http, grpc)) or http == grpc:
        raise ValueError('Invalid sidecar ports')
    rendered = '['+host+']' if ':' in host else host
    return f'http://{rendered}:{http}', {'host': host, 'http_port': http, 'grpc_port': grpc}


@contextmanager
def sidecar(directory, *, snapshot=None, collection=None, binary=None, resources=None):
    endpoint, service = sidecar_endpoint(resources)
    binary = binary or ((resources or {}).get('qdrant_binary')) or '/qdrant/qdrant'
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    config = directory/'config.yaml'
    config.write_text(json.dumps({
        'storage': {'storage_path': str(directory/'storage'), 'snapshots_path': str(directory/'snapshots')},
        'service': service,
        'telemetry_disabled': True}), encoding='utf-8')
    command = [binary, '--config-path', str(config)]
    if snapshot is not None:
        command.extend(['--snapshot', str(snapshot)+':'+collection])
    environment = dict(os.environ)
    # A preexisting process at this address must never be mistaken for our sidecar.
    try:
        requests.get(endpoint+'/', timeout=1)
    except requests.ConnectionError:
        pass
    else:
        raise RuntimeError('Qdrant port already occupied')
    with (directory/'server.log').open('ab') as log:
        process = subprocess.Popen(command, cwd=directory, env=environment, stdout=log, stderr=subprocess.STDOUT)
        try:
            started = monotonic()
            while True:
                if process.poll() is not None:
                    raise RuntimeError('Qdrant sidecar exited; inspect server.log')
                try:
                    response = requests.get(endpoint+'/', timeout=2)
                    response.raise_for_status()
                    if response.json().get('version') != '1.20.0':
                        raise RuntimeError('Qdrant sidecar version differs')
                    break
                except requests.ConnectionError:
                    if monotonic()-started > 1800:
                        raise RuntimeError('Qdrant startup did not complete within startup allowance')
                    sleep(.5)
            yield process
        finally:
            process.terminate()
            try:
                process.wait(timeout=30)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def restore_and_verify(root, manifest, progress=None, *, resources=None):
    """No embedder import or fallback: absent/broken shard is a terminal error."""
    from pipeline_v2.full_corpus.runner import load_plan, batches, verify_batches
    from pipeline_v2.full_corpus.storage import ReadonlyCache, FullQdrant
    endpoint, _ = sidecar_endpoint(resources)
    root = Path(root)
    _, directory, corpus, reader = load_plan(root, manifest['retrieval']['full_run'])
    try:
        proof = manifest['retrieval']
        if (corpus['collection'] != proof['collection'] or corpus['passages'] != proof['points']
                or corpus['embedding_fingerprint'] != proof['embedding_fingerprint']):
            raise RuntimeError('Cloud restore corpus binding differs')
        cache = ReadonlyCache(directory, corpus['embedding_fingerprint'], corpus['profile']['embedding']['dimensions'])
        store = FullQdrant(endpoint, corpus['collection'], corpus['embedding_fingerprint'],
                          corpus['profile']['embedding']['dimensions'], timeout=600)
        try:
            if store.server_info()['version'] != '1.20.0':
                raise RuntimeError('Cloud Qdrant version differs')
            if store.info() is not None:
                raise RuntimeError('Cache-only restore requires a fresh sidecar collection')
            store.ensure()
            for number, docs in batches(reader):
                vectors = cache.get_batch([p['passage_id'] for p in docs], [p['exact_input_sha256'] for p in docs])
                if vectors is None:
                    raise RuntimeError('Missing cached vectors: no re-embedding allowed')
                store.upsert(docs, vectors)
                if progress and number % 100 == 0:
                    progress({'restored_batch': number})
            verified = verify_batches(reader, cache, store, corpus)
            return {**verified, 'qdrant_version': '1.20.0', 'embedding_fingerprint': corpus['embedding_fingerprint'],
                    'source_manifest_sha256': digest(directory/'manifest.json'),
                    'new_embedding_calls': 0, 'new_provider_calls': 0}
        finally:
            store.session.close()
    finally:
        reader.close()


def save_snapshot(collection, destination, *, resources=None):
    """Export only after all IDs, payloads and vectors passed cloud verification."""
    endpoint, _ = sidecar_endpoint(resources)
    destination = Path(destination)
    response = requests.post(endpoint+'/collections/'+collection+'/snapshots?wait=true', timeout=1800)
    response.raise_for_status()
    name = response.json()['result']['name']
    if Path(name).name != name or '\\' in name:
        raise RuntimeError('Unexpected Qdrant snapshot name')
    with requests.get(endpoint+'/collections/'+collection+'/snapshots/'+name,
                      stream=True, timeout=1800) as response:
        response.raise_for_status()
        destination.parent.mkdir(parents=True, exist_ok=True)
        with destination.open('xb') as stream:
            for chunk in response.iter_content(1024**2):
                stream.write(chunk)
    return {'sha256': digest(destination), 'bytes': destination.stat().st_size}


def verify_snapshot_database(manifest, *, resources=None):
    from pipeline_v2.full_corpus.storage import FullQdrant
    p = manifest['retrieval']
    store = FullQdrant(sidecar_endpoint(resources)[0], p['collection'], p['embedding_fingerprint'], 2560, timeout=600)
    try:
        if store.server_info()['version'] != '1.20.0' or store.count() != p['points']:
            raise RuntimeError('Restored snapshot count/version differs')
        store.check_schema()
    finally:
        store.session.close()
