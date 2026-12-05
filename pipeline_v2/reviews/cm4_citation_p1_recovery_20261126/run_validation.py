"""Run focused policy/continuation checks and retain the exact code binding."""
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
OUT=Path(__file__).resolve().parent


def main():
    from pipeline_v2.experiments.cm4_citation_p1.core import source_binding
    binding=source_binding()
    modules=['pipeline_v2.experiments.cm4_citation_p1.tests.test_evidence',
             'pipeline_v2.experiments.cm4_citation_p1.tests.test_core',
             'pipeline_v2.experiments.cm4_citation_p1.tests.test_continuation',
             'pipeline_v2.experiments.cm4_citation_probe.tests.test_probe']
    command=[sys.executable,'-m','unittest',*modules,'-v']
    start=perf_counter()
    with (OUT/'local_tests.log').open('w',encoding='utf-8') as stream:
        result=subprocess.run(command,cwd=ROOT,stdout=stream,stderr=subprocess.STDOUT)
    assert binding==source_binding(),'Source changed during verification'
    text=(OUT/'local_tests.log').read_text(encoding='utf-8')
    assert result.returncode==0 and 'Ran 38 tests' in text and text.rstrip().endswith('OK'),text[-2500:]
    (OUT/'local_validation.json').write_text(json.dumps({
        'status':'PASS','tests':38,'failures':0,'errors':0,'skipped':0,'command':command,
        'seconds':perf_counter()-start,'code_binding':binding,'code_binding_stable':True,
        'new_provider_calls':0,'limits':'Formatting and continuation protocol only; model judgments and semantic labels are not validated by these tests.'
    },indent=2)+'\n',encoding='utf-8')
    print('PASS: 38 local tests, no provider calls')


if __name__=='__main__':main()
