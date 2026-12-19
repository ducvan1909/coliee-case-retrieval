"""Synthetic R31 parent fixture shared by observation tests and Main rehearsal."""
from pathlib import Path
import hashlib, json
from pipeline_v2.experiments.cm4_r31_shortlist.tests.fixture import make_tree

def dump(path, value):
    Path(path).write_text(json.dumps(value, ensure_ascii=False, sort_keys=True, indent=2)+'\n', encoding='utf-8')

def create_fixture(root):
    """Create a valid 51-scope mock R31 package and an empty R3.1.2 capture set.

    Empty captures intentionally exercise per-ref missing-producer reporting.
    """
    root=Path(root).resolve();root.mkdir(parents=True,exist_ok=True)
    source=root/'source';source.mkdir()
    parent=make_tree(source/'r31', evaluation=False)
    files={p.relative_to(source).as_posix():hashlib.sha256(p.read_bytes()).hexdigest() for p in source.rglob('*') if p.is_file()}
    outer={'schema':'cm4-r312-v1','source_root':str(source),'files':files,
           'shortlist_manifest':parent.relative_to(source).as_posix(),'captures':[]}
    manifest=root/'inspect.json';dump(manifest,outer)
    return manifest
