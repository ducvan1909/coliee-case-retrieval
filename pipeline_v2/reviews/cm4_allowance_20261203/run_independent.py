"""Run independent allowance tests and save evidence without production writes."""
from pathlib import Path
from hashlib import sha256
import importlib.util,json,time,unittest,io
OUT=Path(__file__).resolve().parent;ROOT=OUT.parents[2]
FILES=['pipeline_v2/experiments/cm4_modal_runtime/'+n+'.py' for n in ['runtime_profile','fresh_case','historical_fresh_case','handoff_prepare','worker','cloud_wave','cache_bridge']]+['pipeline_v2/deployments/modal_cm4_runtime/fresh_case_service.py']
def hashes():return {n:sha256((ROOT/n).read_bytes()).hexdigest() for n in FILES}
before=hashes();spec=importlib.util.spec_from_file_location('independent_allowance_tests',OUT/'test_independent.py');m=importlib.util.module_from_spec(spec);spec.loader.exec_module(m)
suite=unittest.defaultTestLoader.loadTestsFromModule(m);stream=io.StringIO();start=time.perf_counter();r=unittest.TextTestRunner(stream=stream,verbosity=2).run(suite);elapsed=time.perf_counter()-start
(OUT/'independent.log').write_text(stream.getvalue(),encoding='utf-8');after=hashes()
protected=json.loads((OUT/'protected-before.json').read_text(encoding='utf-8'));unchanged=all(sha256((ROOT/n).read_bytes()).hexdigest()==v['sha256'] and (ROOT/n).stat().st_size==v['bytes'] for n,v in protected.items())
receipt={'status':'PASS' if r.wasSuccessful() and before==after and unchanged else 'FAIL','tests':r.testsRun,'failures':len(r.failures),'errors':len(r.errors),'skips':len(r.skipped),'elapsed_seconds':elapsed,'new_provider_calls':0,'network_forbidden':True,'source_hashes':after,'source_hashes_unchanged_during_tests':before==after,'protected_files_unchanged':unchanged,'protected_files':len(protected),'test_script_sha256':sha256((OUT/'test_independent.py').read_bytes()).hexdigest(),'limitations':['Deterministic journal transport fixtures establish quota/admission boundaries, not model inference quality.','Actual worker prepare uses real Engine/tokenizer/manager with frozen local lexical-plan loader; Main separately owns full local snapshot gate.','Actual old sealed package inspected read-only; no remote collect or deployment performed.']}
(OUT/'independent-receipt.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8');print(stream.getvalue());print(json.dumps(receipt));raise SystemExit(0 if receipt['status']=='PASS' else 1)
