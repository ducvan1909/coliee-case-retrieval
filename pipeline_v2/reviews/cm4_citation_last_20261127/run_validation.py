"""Final scoped local tests and unchanged-code binding receipt; no provider calls."""
import io
import json
from hashlib import sha256
import re
from pathlib import Path
from time import perf_counter
import unittest

from pipeline_v2.experiments.cm4_citation_last import live

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent


def main():
    modules=[
        'pipeline_v2.experiments.cm4_citation_last.tests.test_automatic_evidence',
        'pipeline_v2.experiments.cm4_citation_last.tests.test_summary',
        'pipeline_v2.experiments.cm4_citation_p2.tests.test_alignment',
        'pipeline_v2.experiments.context_manager_v2.tests.test_citation_contract',
        'pipeline_v2.experiments.context_manager_v2.tests.test_passage_review',
        'pipeline_v2.experiments.context_manager_v2.tests.test_evidence_packet',
        'pipeline_v2.experiments.context_manager_v2.tests.test_prompt_profiles',
        'pipeline_v2.experiments.context_manager_v2.tests.test_runtime_snapshot',
        'pipeline_v2.experiments.context_manager_v2.tests.test_progress_guard_performance']
    before=live.binding();start=perf_counter();stream=io.StringIO()
    result=unittest.TextTestRunner(stream=stream,verbosity=2).run(unittest.defaultTestLoader.loadTestsFromNames(modules))
    (OUT/'local_tests.log').write_text(stream.getvalue(),encoding='utf-8')
    native_log=(OUT/'native_tests.log').read_bytes()
    native_text=native_log.decode('utf-8')
    native_match=re.search(r'Ran (\d+) tests in ([\d.]+)s',native_text)
    assert native_match and native_text.rstrip().endswith('OK'),native_text[-3000:]
    native_tests=int(native_match.group(1))
    receipt={'tests':result.testsRun+native_tests,'regression_tests':result.testsRun,
        'native_tests_separate':native_tests,'native_seconds':float(native_match.group(2)),
        'native_log_sha256':sha256(native_log).hexdigest(),
        'passed':result.wasSuccessful(),'failures':len(result.failures),
        'errors':len(result.errors),'skips':len(result.skipped),'seconds':perf_counter()-start,
        'code_binding':before,'code_binding_stable':live.binding()==before,
        'new_provider_calls':0,'independent_final_review':'unavailable_tester_usage_limit',
        'modules':modules}
    (OUT/'local_validation.json').write_text(json.dumps(receipt,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:receipt[k] for k in ('tests','passed','failures','errors','seconds','code_binding_stable')}))
    assert result.wasSuccessful() and receipt['code_binding_stable'],stream.getvalue()[-5000:]


if __name__=='__main__':main()
