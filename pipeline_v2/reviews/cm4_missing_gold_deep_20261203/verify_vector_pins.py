"""Bind local vector shards to the original cloud run bundle inventory."""
from pathlib import Path
from hashlib import sha256
from concurrent.futures import ThreadPoolExecutor
import json
ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
manifest=ROOT/'cache/f053591b/manifest.json'
expected='48db6ff83182ea36c05b844b112ed612c09998ca6ba32812b3c9654a48f8bce9'
assert sha256(manifest.read_bytes()).hexdigest()==expected
m=json.loads(manifest.read_bytes())
files={n:d for n,d in m['files'].items() if n.startswith('pipeline_v2/artifacts/m3_full_train_20261108_v1/vectors/')}
assert len(files)==12992
def check(item):
    n,d=item;b=(ROOT/n).read_bytes()
    assert len(b)==d['bytes'] and sha256(b).hexdigest()==d['sha256'],n
    return len(b)
with ThreadPoolExecutor(max_workers=6) as pool:total=sum(pool.map(check,files.items()))
r={'status':'PASS_ALL_VECTOR_FILES_MATCH_ORIGINAL_RUN_BUNDLE_PINS','bundle_sha256':expected,
   'files':len(files),'npz_shards':6496,'bytes':total,'new_provider_calls':0}
(OUT/'vector-pin-verification.json').write_text(json.dumps(r,indent=2),encoding='utf-8')
print(json.dumps(r))
