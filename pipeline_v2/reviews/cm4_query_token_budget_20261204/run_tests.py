"""Focused offline acceptance suite; validate module names before running."""
import json
from pathlib import Path
import socket
import sys
from time import perf_counter
import unittest
from unittest.mock import patch

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
GROUPS={
    'context_manager_v2':'''retrieval_query_contract source_gate model_controlled_survey
        compact_input_v2 compact_input_integration prompt_profiles catalog_descriptor
        passage_review survey_first survey_read_fit tool_repair model_view''',
    'cm4_modal_runtime':'''retrieval_query_wave reason_source_wave cloud_wave
        query_attribution_compare query_upgrade_campaign runtime_profile fresh_case
        fresh_case_worker relocated_bindings handoff_prepare handoff_operator
        matched_allowance matched_pin_retry'''}


def main():
    names=['pipeline_v2.experiments.'+group+'.tests.test_'+name
           for group,tests in GROUPS.items()for name in tests.split()]
    for name in names:
        if not ROOT.joinpath(*name.split('.')).with_suffix('.py').is_file():
            raise ValueError('Unknown test module: '+name)
    loader=unittest.TestLoader();suite=loader.loadTestsFromNames(names)
    if loader.errors:raise ValueError('\n'.join(loader.errors))
    started=perf_counter()
    with patch.object(socket.socket,'connect',side_effect=AssertionError('No network/provider')),patch.object(
            socket.socket,'connect_ex',side_effect=AssertionError('No network/provider')):
        result=unittest.TextTestRunner(stream=sys.stdout,verbosity=2).run(suite)
    receipt={'modules':names,'tests':result.testsRun,'failures':len(result.failures),'errors':len(result.errors),
             'skipped':len(result.skipped),'passed':result.testsRun-len(result.failures)-len(result.errors)-len(result.skipped),
             'elapsed_seconds':perf_counter()-started,'network_blocked':True,'provider_requests':0}
    (OUT/'tests.json').write_text(json.dumps(receipt,indent=2)+'\n',encoding='utf-8')
    return 0 if result.wasSuccessful()else 1


if __name__=='__main__':raise SystemExit(main())
