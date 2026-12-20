"""Validate the vendored pool/state/setup against a donor synthetic fixture only."""
import argparse,json,subprocess,sys
from pathlib import Path
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pool import core,state
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pilot import core as pilot
p=argparse.ArgumentParser();p.add_argument('--fixture-checkout',required=True,type=Path);p.add_argument('--output',required=True,type=Path);a=p.parse_args()
commit=subprocess.check_output(['git','-C',str(a.fixture_checkout),'rev-parse','HEAD'],text=True).strip()
if commit!='2e852b48914f03f213d6a91f0f5b0da7e833cde7':raise ValueError('Reviewed fixture donor commit required')
a.output=a.output.resolve();a.output.mkdir(exist_ok=False)
script="import sys; from pathlib import Path; sys.path.insert(0,sys.argv[1]); from pipeline_v2.experiments.cm4_r32_pool.tests.full_compat_fixture import create; create(Path(sys.argv[2]))"
subprocess.run([sys.executable,'-I','-X','utf8','-B','-c',script,str(a.fixture_checkout.resolve()),str(a.output/'input')],check=True)
adapter=a.output/'input/input/adapter.json';selector=adapter.with_name('state-v2.json')
r=core.inspect(adapter,a.output/'static')
assert r['status']=='RECONSTRUCTED' and r['scopes']==1 and r['observations']==2
assert state.main(['--manifest',str(adapter),'--state-manifest',str(selector),'--output',str(a.output/'state')])==0
s=pilot.setup(adapter,selector,a.output/'setup',dict(profile='MOCK_ONLY',model='fixture-model',max_requests=3,input_token_cap=8500,output_token_cap=1024))
assert len(s['sessions'])==2 and not s['attempts'] and len(s['prefix_accounting'])==1
result=dict(status='PASS',profile='SYNTHETIC_FULL_STATIC_ADAPTER_STATE_SETUP',donor_commit=commit,scopes=1,observations=2,sessions=2,prefixes=1,new_attempts=0,permission_grants=[])
(a.output/'RESULT.json').write_text(json.dumps(result,indent=2),encoding='utf-8');print(json.dumps(result))
