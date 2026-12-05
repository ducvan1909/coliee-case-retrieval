"""Explicit read-only historical source resolver; no automatic legacy imports."""
from pathlib import Path
from hashlib import sha256
import base64,zlib
from .cm4_source_archive import RECORDS,VERSIONS

def source_bytes(relative, expected_sha256=None):
    record=(VERSIONS.get(relative,{}).get(expected_sha256) if expected_sha256 else RECORDS.get(relative))
    if record is None:raise ValueError('Historical source is not archived: '+relative)
    raw=zlib.decompress(base64.b85decode(record['content']))
    if len(raw)!=record['bytes'] or sha256(raw).hexdigest()!=record['sha256']:
        raise ValueError('Historical source archive corrupt')
    if expected_sha256 is not None and record['sha256']!=expected_sha256:
        raise ValueError('Requested historical source revision is not archived')
    return raw

def source_digest(root,relative,expected_sha256=None):
    path=Path(root)/relative
    raw=path.read_bytes() if path.is_file() else source_bytes(relative,expected_sha256)
    return sha256(raw).hexdigest()

def restore_explicit(destination):
    """Restore a source-only compatibility tree to a NEW explicit destination.

    This is reconstruction, never authorization to execute or resume a paid run.
    """
    destination=Path(destination).resolve()
    if destination.exists():raise ValueError('Compatibility restoration requires new directory')
    for relative in sorted(RECORDS):
        path=destination/relative
        if not path.resolve().is_relative_to(destination):raise ValueError('Archive path escaped')
        path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(source_bytes(relative))
    return {'files':len(RECORDS),'execution_authorized':False}
