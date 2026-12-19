"""Fresh-process synthetic cache equivalence and cost probe; never real artifacts."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json,subprocess,sys
from pipeline_v2.experiments.cm4_r32_pool.tests.full_compat_fixture import create

def main():
    results=[]
    for mode in ('dual-search-branch-action-null-v1','compute-cache-null-v1'):
        with TemporaryDirectory() as temp:
            root=Path(temp);adapter,*_=create(root,mode)
            semantic=[]
            for enabled in (False,True):
                output=root/('cached' if enabled else 'uncached')
                command=[sys.executable,'-X','utf8','-B','-m','pipeline_v2.experiments.cm4_r32_pool','inspect','--manifest',str(adapter),'--output',str(output)]
                if not enabled:command.append('--no-ledger-cache')
                child=subprocess.run(command,text=True,capture_output=True,encoding='utf-8')
                if child.returncode:raise RuntimeError(child.stdout+child.stderr)
                semantic.append({name:json.loads((output/(name+'.json')).read_bytes()) for name in ('SUMMARY','OBSERVATIONS','RAW_DIFF','READINESS')})
                performance=json.loads((output/'PERFORMANCE.json').read_bytes())
                results.append({'format':mode,'cache_enabled':enabled,'metrics':performance,'pin_sources':json.loads((output/'PIN_SOURCES.json').read_bytes())})
            assert semantic[0]==semantic[1],'Cache semantic output drift'
    print(json.dumps({'classification':'SYNTHETIC_ONE_SCOPE_PER_FORMAT','semantic_outputs_equal':True,'samples_per_cell':1,'fresh_process_per_cell':True,'provider_calls':0,'rows':results},ensure_ascii=False,indent=2))

if __name__=='__main__':main()
