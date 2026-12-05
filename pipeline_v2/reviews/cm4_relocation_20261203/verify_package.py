"""Final sealed retry campaign plus actual relocated T1/T3 gates, no network."""
import io
import json
from hashlib import sha256
from pathlib import Path
import sys
from time import perf_counter
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))


def main():
    from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest,verified_source_digest
    from pipeline_v2.experiments.cm4_modal_runtime.handoff_prepare import inspect_package
    from pipeline_v2.experiments.cm4_modal_runtime.tests import test_relocated_bindings as relocated
    out=Path(__file__).resolve().parent
    prepared=read_json(out/'prepared-campaign.json');campaign=read_json(prepared['campaign'])
    assert campaign['order']==['retrieval-compare-retry','fresh-case']
    plans=[inspect_package(ROOT/row['package'],root=ROOT,require_worktree=True)for row in campaign['packages']]
    assert plans[0]['manifest_sha256']==plans[1]['manifest_sha256']
    assert plans[0]['provider_request_caps']=={'controller':0,'embedding':46,'reranker':24}
    assert plans[1]['provider_request_caps']=={'controller':1109,'embedding':46,'reranker':24}
    manifest=read_json(ROOT/campaign['packages'][0]['package']/'bundle/manifest.json')
    assert all(verified_source_digest(ROOT,n,h,manifest)==h for n,h in manifest['code'].items())
    # The regression fixture copies the final bundle's exact source/config/raw
    # files to a different root; original immutable indices are opened read-only.
    # It never mocks fresh_compute_bindings in either T1 or T3.
    started=perf_counter()
    receipt=read_json(out/'actual-final-manifest-tests.json')
    assert receipt['manifest_sha256']==digest(ROOT/campaign['packages'][0]['package']/'bundle/manifest.json')
    assert receipt['status']=='PASS' and receipt['provider_calls']==0 and receipt['network_forbidden']
    protected=read_json(out/'protected-before.json')
    unchanged=all((ROOT/n).stat().st_size==v['bytes'] and digest(ROOT/n)==v['sha256']
                  for n,v in protected.items())
    frozen=read_json(out/'source-freeze.json')
    stable=all(digest(ROOT/n)==h for n,h in frozen.items())
    proof={'status':'PASS' if unchanged and stable else 'FAIL',
           'campaign':prepared['campaign'],'plans':plans,'tests':receipt['tests'],
           'errors':receipt['errors'],'failures':receipt['failures'],'skips':receipt['skips'],
           'seconds':perf_counter()-started,'relocated_tests_seconds':receipt['seconds'],'source_pins':len(manifest['code']),
           'active_sources':len(frozen),'source_hashes_stable':stable,
           'old_admission_and_sealed_files_unchanged':unchanged,'provider_calls':0,'network_forbidden':True,
           'limits':'Windows runtime with different copied root and Windows origin; not an actual Linux/Modal execution. T1 checkpoint fixture is real recorded065831, not actual053591semanticrun.'}
    (out/'exact-package-proof.json').write_text(json.dumps(proof,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:v for k,v in proof.items()if k!='plans'},indent=2))
    if proof['status']!='PASS':raise SystemExit(1)


if __name__=='__main__':main()
