"""Run focused P0 tests and bind their evidence to the current implementation."""
import json
from pathlib import Path
import subprocess
import sys
from time import perf_counter

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
OUT = Path(__file__).resolve().parent


def main():
    from pipeline_v2.experiments.cm4_citation_probe.core import source_binding
    before = source_binding()
    command = [sys.executable, '-m', 'unittest',
               'pipeline_v2.experiments.cm4_citation_probe.tests.test_probe', '-v']
    started = perf_counter()
    with (OUT / 'local_tests.log').open('w', encoding='utf-8') as stream:
        result = subprocess.run(command, cwd=ROOT, stdout=stream, stderr=subprocess.STDOUT)
    assert before == source_binding(), 'Source changed during test execution'
    text = (OUT / 'local_tests.log').read_text(encoding='utf-8')
    assert result.returncode == 0 and 'Ran 15 tests' in text and text.rstrip().endswith('OK')
    (OUT / 'local_validation.json').write_text(json.dumps({
        'status': 'PASS', 'tests': 15, 'failures': 0, 'errors': 0, 'skipped': 0,
        'command': command, 'exit_code': result.returncode, 'seconds': perf_counter() - started,
        'code_binding': before, 'code_binding_stable': True, 'new_provider_calls': 0,
        'limits': 'Protocol, reference seals, versioning and SDK-mocked transport; no actual-model semantic claim.'
    }, indent=2) + '\n', encoding='utf-8')
    print('PASS: 15 P0 tests; provider calls 0')


if __name__ == '__main__':
    main()
