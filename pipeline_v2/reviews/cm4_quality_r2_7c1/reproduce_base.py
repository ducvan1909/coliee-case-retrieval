"""Reproduce the confirmed base defects without touching AG or importing a provider."""
import argparse,ast,copy,json,subprocess,sys,types
from pathlib import Path
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_controlled_rerank import contracts,importer,engine
BASE='015320c97da5db8afffd6f503ea78fed656d6b94'
PACKAGE='pipeline_v2.experiments.cm4_controlled_rerank'
def source(name):
    return subprocess.check_output(['git','show',BASE+':pipeline_v2/experiments/cm4_controlled_rerank/'+name+'.py'],cwd=ROOT).decode('utf-8')
def module(name):
    value=types.ModuleType(PACKAGE+'._base_'+name);value.__package__=PACKAGE
    exec(compile(source(name),'base-'+name+'.py','exec'),value.__dict__)
    return value
def main():
    p=argparse.ArgumentParser();p.add_argument('--output-dir',type=Path,required=True);out=p.parse_args().output_dir
    if out.exists():raise FileExistsError('Fresh local reproduction directory required')
    out.mkdir(parents=True)
    bundle=contracts.read(ROOT/'pipeline_v2/reviews/cm4_quality_r2_7c/fixtures/bundle.json')
    bundle['context_enabled']=True
    module('contracts').validate(bundle)
    try:contracts.validate(bundle)
    except ValueError as error:context_error=str(error)
    else:raise AssertionError('Missing CONTEXT accepted after fix')
    tree=ast.parse(source('engine'));node=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='signature')
    namespace={'fingerprint':fingerprint};exec(compile(ast.Module(body=[node],type_ignores=[]),'base-signature','exec'),namespace)
    arm=bundle['arms'][0];changed=copy.deepcopy(arm);changed['admission_sha256']='0'*64
    assert namespace['signature'](arm,bundle)==namespace['signature'](changed,bundle)
    assert engine.signature(arm,bundle)!=engine.signature(changed,bundle)
    fixture=out/'fixture'
    subprocess.run([sys.executable,'-B',str(ROOT/'pipeline_v2/reviews/cm4_quality_r2_7c/make_import_fixture.py'),'--output-dir',str(fixture)],cwd=ROOT,check=True,capture_output=True)
    records=[json.loads(line) for line in (fixture/'inputs.jsonl').read_text(encoding='utf-8').splitlines()]
    removed=records[0]['search_query_id'];filtered=[r for r in records if r['search_query_id']!=removed]
    dropped=out/'dropped-inputs.jsonl';dropped.write_bytes(''.join(json.dumps(r)+'\n' for r in filtered).encode())
    args=(fixture/'history.jsonl',dropped,fixture/'inputs.jsonl.sidecar.jsonl',fixture/'bindings.jsonl',fixture/'data/task1_train_files_2026/cases',contracts.read(fixture/'config.json'))
    before=module('importer').load(*args);assert len(before['arms'])==2
    try:importer.load(*args)
    except ValueError as error:coverage_error=str(error)
    else:raise AssertionError('Missing whole search query accepted after fix')
    result=dict(base=BASE,transport='NO_TRANSPORT_MOCK_INPUTS_ONLY',provider_calls=0,
        missing_context=dict(severity='P1',base='ACCEPTED',fixed='REJECTED',reason=context_error),
        missing_search_query=dict(severity='P1',base_imported_arms=len(before['arms']),fixed='REJECTED',reason=coverage_error),
        lineage_alias=dict(severity='P2',base_signatures_equal=True,fixed_signatures_equal=False))
    (out/'REPRO.json').write_bytes(json.dumps(result,indent=2).encode()+b'\n');print(json.dumps(result,indent=2))
if __name__=='__main__':main()
