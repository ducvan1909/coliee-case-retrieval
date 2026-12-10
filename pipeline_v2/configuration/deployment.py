"""Deployment definitions consume explicit resolved content, never profile aliases."""
from hashlib import sha256
import os
from pathlib import Path
from .core import ConfigurationError, canonical, validate_snapshot, _read

SNAPSHOT_ENV = 'COLIEE_DEPLOYMENT_SNAPSHOT'
HASH_ENV = 'COLIEE_DEPLOYMENT_SNAPSHOT_SHA256'
REMOTE_SNAPSHOT = '/root/coliee-deployment-snapshot.json'
SOURCE_MODULES = {
    'controller': 'pipeline_v2/deployments/configured_controller/app.py',
    'reranker': 'pipeline_v2/deployments/configured_reranker/app.py',
    'embedding': 'pipeline_v2/deployments/modal_opt_v2/qwen3_embed.py',
    'cpu': 'pipeline_v2/deployments/modal_cm4_runtime/app.py',
}


def optional_deployment_snapshot(*, environ=None):
    """Legacy definitions may omit a snapshot; a present invalid value never falls back."""
    environment = os.environ if environ is None else environ
    if SNAPSHOT_ENV not in environment:
        return None
    return read_deployment_snapshot(environ=environment)


def read_deployment_snapshot(path=None, *, expected_sha256=None, environ=None):
    """No SDK or network. Missing explicit snapshot is an error, never fallback."""
    environment = os.environ if environ is None else environ
    name = path or environment.get(SNAPSHOT_ENV)
    if not name:
        raise ConfigurationError('Explicit deployment snapshot is required')
    candidate = Path(name)
    if candidate.is_symlink() or any(p.is_symlink() for p in candidate.parents):
        raise ConfigurationError('Unsafe deployment snapshot path')
    value = validate_snapshot(_read(candidate))
    expected = expected_sha256 or environment.get(HASH_ENV)
    if expected is not None and sha256(canonical(value)).hexdigest() != expected:
        raise ConfigurationError('Deployment snapshot hash mismatch')
    return value


def freeze_deployment_snapshot(snapshot, directory):
    """Write-once, content-addressed file suitable for inclusion in an image."""
    raw = canonical(validate_snapshot(snapshot))
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (sha256(raw).hexdigest()+'.json')
    if path.exists():
        if path.is_symlink() or path.read_bytes() != raw:
            raise ConfigurationError('Frozen deployment snapshot differs')
    else:
        with path.open('xb') as stream:
            stream.write(raw)
    return path


def include_deployment_snapshot(image, source, snapshot, *, root):
    """Build recipe only. Exact content hash is checked again inside container."""
    frozen = read_deployment_snapshot(source, expected_sha256=sha256(canonical(snapshot)).hexdigest(), environ={})
    image = image.env({SNAPSHOT_ENV: REMOTE_SNAPSHOT, HASH_ENV: sha256(canonical(frozen)).hexdigest()})
    for relative in ('pipeline_v2/__init__.py', 'pipeline_v2/configuration/__init__.py',
                     'pipeline_v2/configuration/core.py', 'pipeline_v2/configuration/controller_api.py',
                     'pipeline_v2/configuration/deployment.py'):
        image = image.add_local_file(Path(root)/relative, '/root/'+relative)
    return image.add_local_file(source, REMOTE_SNAPSHOT)
