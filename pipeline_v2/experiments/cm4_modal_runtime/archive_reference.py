"""Small code uploads may reference an already uploaded, verified base archive."""
from pathlib import Path
import re

from .bundle import digest, read_json


def reference(manifest, source_bundle_id):
    if not isinstance(source_bundle_id, str) or not re.fullmatch('[0-9a-f]{24}', source_bundle_id):
        raise ValueError('Archive source must be a manifest-derived bundle ID')
    layer = manifest.get('layer')
    if not layer:
        raise ValueError('Archive reuse requires a code overlay')
    return {'version': 'cm4-archive-reference-v1', 'source_bundle_id': source_bundle_id,
            'base_manifest_sha256': layer['base_manifest_sha256'],
            'base_archive_bytes': layer['base_archive_bytes']}


def resolve_archive(source, inputs_root):
    source, inputs_root = Path(source).resolve(), Path(inputs_root).resolve()
    manifest = read_json(source/'manifest.json')
    pointer = source/'archive-reference.json'
    if not pointer.exists():
        return source/'bundle.tar'
    if pointer.is_symlink() or (source/'bundle.tar').exists():
        raise ValueError('Ambiguous archive reference')
    value = read_json(pointer)
    if value != reference(manifest, value.get('source_bundle_id')):
        raise ValueError('Archive reference differs from the overlay binding')
    origin = inputs_root/'bundles'/value['source_bundle_id']
    if not origin.resolve().is_relative_to(inputs_root):
        raise ValueError('Archive reference escaped Input Volume')
    origin_manifest = read_json(origin/'manifest.json')
    if digest(origin/'manifest.json')[:24] != value['source_bundle_id']:
        raise ValueError('Archive source manifest ID differs')
    base = origin/'base-manifest.json' if origin_manifest.get('layer') else origin/'manifest.json'
    if digest(base) != value['base_manifest_sha256']:
        raise ValueError('Archive source base manifest differs')
    # No recursive pointers: the explicitly named old upload must hold the tar.
    archive = origin/'bundle.tar'
    if (archive.is_symlink() or not archive.is_file()
            or archive.stat().st_size != value['base_archive_bytes']):
        raise ValueError('Uploaded base archive missing or changed size')
    return archive
