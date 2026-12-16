"""Run independently authored synthetic contracts against one archived stage.

Failures on historical checkpoints are expected and reported, not waived on
the final extractor. No evaluation labels or source corpus are read here.
"""
import argparse
import hashlib
import json
import unittest
from replay import HERE, ROOT, PACKAGE, load

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--stage', required=True)
    args = ap.parse_args()
    stage = HERE/'stages'/args.stage
    if (stage/'case_identity_rules.py').exists():
        load(PACKAGE+'.case_identity_rules', stage/'case_identity_rules.py')
    cip = load(PACKAGE+'._q22b_fixture_stage', stage/'case_identity_profile.py')
    test_file = ROOT/'pipeline_v2/experiments/context_manager_v2/tests/test_case_identity_refinement.py'
    module = load('_q22b_independent_tests', test_file)
    module.cip = cip
    results = []
    class Recorder(unittest.TestResult):
        def addSuccess(self, test):
            super().addSuccess(test)
            results.append(dict(test=test.id(),status='PASS', detail=''))
        def addFailure(self, test, err):
            super().addFailure(test,err)
            results.append(dict(test=test.id(),status='FAIL', detail=self._exc_info_to_string(err,test)))
        def addError(self, test, err):
            super().addError(test,err)
            results.append(dict(test=test.id(),status='ERROR', detail=self._exc_info_to_string(err,test)))
        def addSubTest(self, test, subtest, err):
            super().addSubTest(test,subtest,err)
            if err:
                results.append(dict(test=subtest.id(),status='SUBTEST_FAIL', detail=self._exc_info_to_string(err,test)))
    result = Recorder()
    unittest.defaultTestLoader.loadTestsFromModule(module).run(result)
    report=dict(stage=args.stage, test_file_sha256=hashlib.sha256(test_file.read_bytes()).hexdigest(),
        run=result.testsRun, failures=len(result.failures), errors=len(result.errors), results=results)
    (stage/'FIXTURES.json').write_text(json.dumps(report,indent=2)+'\n', encoding='utf-8')
    print(json.dumps({k:v for k,v in report.items() if k != 'results'}))

if __name__ == '__main__':
    main()
