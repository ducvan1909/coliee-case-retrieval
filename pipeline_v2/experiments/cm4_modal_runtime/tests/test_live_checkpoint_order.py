"""Deterministic paid-helper source audit without provider calls."""
from copy import deepcopy
from pathlib import Path
import random
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError,encode
from pipeline_v2.experiments.cm4_modal_runtime import live_checkpoint as core
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage

ROOT=Path(__file__).resolve().parents[4]


class StableHelperAuditTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        contract=ROOT/'cache/lc412/source-contract.json'
        cls.directory=ROOT/'cache/b412/restored/work/helper-rpc'
        if not contract.is_file()or not cls.directory.is_dir():
            raise unittest.SkipTest('Actual paid source unavailable')
        cls.contract=read_json(contract)

    def test_permutations_match_frozen_contract_exactly(self):
        original_glob=Path.glob
        paths=list(original_glob(self.directory,'calls/*/admission.json'))
        self.assertEqual(len(paths),36)
        unordered_totals=set()
        for seed in range(12):
            shuffled=list(paths);random.Random(seed).shuffle(shuffled)
            def glob(path,pattern):
                return iter(shuffled)if path==self.directory and pattern=='calls/*/admission.json'else original_glob(path,pattern)
            with patch.object(Path,'glob',glob):
                # Exercise the actual sequential += reducer, not built-in sum
                # (Python 3.12 float sum has different accumulation behavior).
                unordered_totals.add(core.RPCJournal(self.directory,
                    self.contract['source_helper_limits']).usage()['reranker']['provider_seconds'])
                usage=core.SourceAuditRPCJournal(self.directory,self.contract['source_helper_limits']).usage()
            self.assertEqual(encode(usage),encode(self.contract['source_helper_usage']))
            self.assertEqual([usage[k]['physical_requests']for k in('embedding','reranker')],[18,18])
            self.assertEqual(sum(x['known_input_tokens']for x in usage.values()),363285)
        self.assertGreater(len(unordered_totals),1)
        self.assertEqual(self.contract['source_helper_limits']['embedding']['max_requests'],23)
        self.assertEqual(self.contract['source_helper_limits']['reranker']['max_requests'],24)

    def test_changed_paid_time_or_receipt_is_not_normalized_away(self):
        original_read=storage.read
        for mutation in('time','receipt'):
            changed=[False]
            def read(path):
                value=original_read(path)
                if not changed[0]and Path(path).name==('raw.json'if mutation=='time'else'receipt.json'):
                    value=deepcopy(value);changed[0]=True
                    if mutation=='time':
                        key='remote_elapsed_seconds'if'remote_elapsed_seconds'in value else'inference_seconds'
                        value[key]+=1
                    else:value['status']='invalid'
                return value
            with patch.object(storage,'read',side_effect=read):
                usage=core.SourceAuditRPCJournal(self.directory,self.contract['source_helper_limits']).usage()
            self.assertNotEqual(encode(usage),encode(self.contract['source_helper_usage']))
            changed_contract=deepcopy(self.contract);changed_contract['source_helper_usage']=usage
            with patch.object(core,'build_contract',return_value=changed_contract):
                with self.assertRaisesRegex(HarnessError,'source_helper_usage'):
                    core.inspect_source(ROOT,'unused','unused','unused',self.contract)

    def test_diagnostics_are_bounded_and_hide_values(self):
        expected={str(i):'secret prompt original'for i in range(20)}
        actual={str(i):'secret prompt changed'for i in range(20)}
        differences=core.contract_differences(expected,actual)
        self.assertEqual(len(differences),8)
        self.assertNotIn(b'secret',encode(differences))
        self.assertTrue(all('path'in row and'expected_sha256'in row for row in differences))


if __name__=='__main__':unittest.main()
