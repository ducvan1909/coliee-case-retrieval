"""Focused local checks on the final P1 implementation; provider calls are SDK-mocked."""
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
OUT = Path(__file__).resolve().parent


def main():
    from pipeline_v2.experiments.cm4_citation_p1.core import source_binding
    binding = source_binding()
    modules = ['pipeline_v2.experiments.cm4_citation_p1.tests.test_evidence',
               'pipeline_v2.experiments.cm4_citation_p1.tests.test_core',
               'pipeline_v2.experiments.cm4_citation_probe.tests.test_probe']
    command = [sys.executable, '-m', 'unittest', *modules, '-v']
    start = perf_counter()
    with (OUT/'local_tests.log').open('w', encoding='utf-8') as stream:
        result = subprocess.run(command, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
    assert binding == source_binding(), 'Implementation changed during verification'
    text = (OUT/'local_tests.log').read_text(encoding='utf-8')
    assert result.returncode == 0 and 'Ran 29 tests' in text and text.rstrip().endswith('OK'), text[-2000:]
    (OUT/'local_validation.json').write_text(json.dumps({
        'status':'PASS', 'tests':29, 'failures':0, 'errors':0, 'skipped':0,
        'command':command, 'exit_code':result.returncode, 'seconds':perf_counter()-start,
        'code_binding':binding, 'code_binding_stable':True, 'new_provider_calls':0,
        'scope':'Mechanical evidence/provenance, versioning, reference/source immutability, '
                'resume/unknown safety and SDK-mocked default transport; no semantic/F1 evidence.'
    }, indent=2)+'\n', encoding='utf-8')
    print('PASS: 29 local tests, no provider calls')


if __name__ == '__main__':
    main()
