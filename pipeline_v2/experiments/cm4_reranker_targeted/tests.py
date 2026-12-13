"""Independent tests for the frozen 016438 targeted reranker replay."""
import copy
import unittest
from pathlib import Path

from pipeline_v2.experiments.cm4_reranker_targeted import core

ROOT = Path(__file__).resolve().parents[3]
GOLD = {'026334.txt', '033345.txt', '073772.txt', '097343.txt'}


class TargetedInputTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = core.build(ROOT)
        cls.requests = core.validate(cls.payload, ROOT)

    def test_build_is_exact_three_frozen_retrievals_and_baseline_shortlist(self):
        self.assertEqual([r['id'] for r in self.requests], ['9dc081ddd437c8a8', '1cac6a61a4bcf13a', '2b176d24bf1cd63a'])
        self.assertEqual([len(r['documents']) for r in self.requests], [53, 108, 71])
        self.assertEqual(sum(map(lambda r: len(r['documents']), self.requests)), 232)
        source = ROOT / core.SOURCE / 'work/waves' / core.WAVE
        for request, item in zip(self.requests, core.ITEMS):
            result = core.read(source / 'items' / item / 'result.json')
            self.assertEqual(request['baseline_top10'],
                             [row['hit_ref'] for row in result['observation']['hits']])
            self.assertEqual(len(request['baseline_top10']), 10)
        # The fixed input has retrieval passages and baseline scores only. Labels are external to it.
        self.assertFalse(GOLD & {value for value in str(self.payload).split()})
        self.assertNotIn('gold', self.payload)
        self.assertNotIn('labels', self.payload)

    def test_baseline_ranks_gold_before_and_after_top10_case_dedup(self):
        report = core.comparison(self.payload,
             {'baseline': {r['id']: r['baseline_scores'] for r in self.requests}}, GOLD)
        self.assertEqual(report['status'], 'OFFLINE_BASELINE')
        rows = {row['request_id']: row for row in report['rows'] if row['arm'] == 'baseline'}
        self.assertEqual(rows['1cac6a61a4bcf13a']['gold_ranks']['033345.txt'], 1)
        self.assertEqual(rows['1cac6a61a4bcf13a']['gold_ranks']['026334.txt'], 16)
        self.assertEqual(rows['2b176d24bf1cd63a']['gold_ranks']['033345.txt'], 15)
        self.assertEqual(rows['2b176d24bf1cd63a']['gold_ranks']['073772.txt'], 23)
        self.assertEqual(rows['2b176d24bf1cd63a']['gold_ranks']['026334.txt'], 27)
        self.assertEqual(rows['9dc081ddd437c8a8']['gold_ranks']['097343.txt'], 14)
        self.assertEqual(report['union']['baseline']['gold_hits'], ['033345.txt'])
        self.assertEqual(report['union']['baseline']['gold_recall'], 0.25)
        # [9] has repeated passages among its ten slots; shortlist dedup comes afterward.
        self.assertEqual(len(rows['1cac6a61a4bcf13a']['top10_passages']), 10)
        self.assertEqual(len(rows['1cac6a61a4bcf13a']['candidate_cases']), 8)

    def test_equal_scores_have_deterministic_source_rank_and_hit_ref_tie_break(self):
        r = copy.deepcopy(self.requests[0])
        r['passages'] = [
            {'case_rank': 8, 'hit_ref': 'z'},
            {'case_rank': 2, 'hit_ref': 'b'},
            {'case_rank': 2, 'hit_ref': 'a'},
        ]
        r['documents'] = ['a', 'b', 'c']
        self.assertEqual(core.ranked(r, [0.5, 0.5, 0.5]), [2, 1, 0])

    def test_source_drift_or_changed_saved_score_is_rejected(self):
        changed = copy.deepcopy(self.payload)
        changed['requests'][0]['baseline_scores'][0] += 0.00001
        with self.assertRaisesRegex(ValueError, 'drift'):
            core.validate(changed, ROOT)

    def test_external_gold_is_not_a_model_wire_request(self):
        for request in self.requests:
            wire = core.ARMS['8b'].wire_request(request)
            self.assertEqual(set(wire), {'id', 'query', 'documents', 'request_sha256', 'wire_sha256'})
            serialized = str(wire)
            for case_id in GOLD:
                self.assertNotIn(case_id, serialized)
            self.assertNotIn('baseline_scores', wire)


if __name__ == '__main__':
    unittest.main()
from unittest import mock
import tempfile
from types import SimpleNamespace
from pipeline_v2.experiments.cm4_reranker_targeted import replay

class ReplaySafetyTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.payload = core.build(ROOT)
        cls.requests = core.validate(cls.payload, ROOT)

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.base = Path(self.temp.name) / core.CACHE
        self.base.mkdir(parents=True)
        self.execution = self.base / 'execution'
        self.execution.mkdir()
        core.write(self.base / 'owner.json', replay.manifest(self.payload))
        self.root_arg = ROOT
        self.canonical = mock.patch.object(replay, 'canonical', lambda _root: self.base)
        self.canonical.start()
        self.addCleanup(self.canonical.stop)
        self.addCleanup(self.temp.cleanup)

    def test_fixed_campaign_is_eight_calls_and_fenced_before_any_remote_lookup(self):
        cells = replay.cells(self.payload)
        self.assertEqual(len(cells), 8)
        self.assertEqual(sum(cell['operation'] == 'inspect' for cell in cells), 2)
        self.assertEqual(sum(cell['operation'] == 'score' for cell in cells), 6)
        with mock.patch.dict('os.environ', {'MODAL_PROFILE':'ducvan122006', 'MODAL_ENVIRONMENT':'main'}, clear=False):
            # Existing owner is an exclusive claim; run cannot create alternate output or submit calls.
            with self.assertRaises((FileExistsError, OSError)):
                replay.run(self.payload, self.root_arg)

    def test_admission_without_call_id_is_unknown_and_never_resubmitted(self):
        cell = replay.cells(self.payload)[0]
        core.write(self.execution / f"{cell['label']}-admission.json",
                   {'binding': replay.binding(self.payload, cell), 'at_unix': 1})
        method = SimpleNamespace(spawn=mock.Mock(side_effect=AssertionError('must not spawn')))
        with self.assertRaisesRegex(ValueError, 'unknown, never resend'):
            with mock.patch.dict('os.environ', {'MODAL_PROFILE':'ducvan122006', 'MODAL_ENVIRONMENT':'main'}, clear=False):
                replay.collect(self.payload, self.root_arg)
        method.spawn.assert_not_called()
        state = replay.status(self.root_arg)
        self.assertIsNone(state['calls'][0]['submission'])

    def test_failed_spawn_keeps_admission_error_and_collect_refuses_retry(self):
        cell = replay.cells(self.payload)[0]
        method = SimpleNamespace(spawn=mock.Mock(side_effect=ConnectionError('simulated submit uncertainty')))
        with mock.patch.dict('os.environ', {'MODAL_PROFILE':'ducvan122006', 'MODAL_ENVIRONMENT':'main'}, clear=False):
            with self.assertRaises(ConnectionError):
                replay.call_remote(method, ([], self.payload['binding']), self.payload, cell, self.root_arg)
            admission = core.read(self.execution / f"{cell['label']}-admission.json")
            error = core.read(self.execution / f"{cell['label']}-error.json")
            self.assertEqual(admission['binding'], replay.binding(self.payload, cell))
            self.assertEqual(error['status'], 'FAILED_OR_UNKNOWN')
            self.assertIsNone(error['input_tokens'])
            self.assertIsNone(error['cost_usd'])
            modal_stub = SimpleNamespace(FunctionCall=SimpleNamespace(from_id=mock.Mock(side_effect=AssertionError('no saved ID'))))
            with mock.patch.dict('sys.modules', {'modal': modal_stub}):
                with self.assertRaisesRegex(ValueError, 'unknown, never resend'):
                    replay.collect(self.payload, self.root_arg)
            method.spawn.assert_called_once()
            modal_stub.FunctionCall.from_id.assert_not_called()

    def test_pause_file_stops_before_wait_or_call(self):
        (self.base / 'PAUSE').write_text('operator pause', encoding='utf-8')
        with self.assertRaisesRegex(ValueError, 'PAUSE exists'):
            replay.paused(self.root_arg)

    def test_incomplete_score_artifacts_cannot_be_loaded_as_complete_comparison(self):
        with self.assertRaisesRegex(ValueError, 'Incomplete or extra execution cells'):
            replay.load_scores(self.payload, self.root_arg)

    def test_inspector_and_score_receipts_reject_wrong_identity_or_coverage(self):
        request = self.payload['requests'][0]
        for arm, mod in core.ARMS.items():
            good = {'status':'success','operation':'inspect','model':mod.MODEL,'revision':mod.REVISION,
                    'input_binding':self.payload['binding'],'worker_pins':mod.worker_pins(),
                    'pair_tokens':{r['id']:[100]*len(r['documents']) for r in self.payload['requests']}}
            self.assertIs(replay.core.inspect_valid(good, self.payload, arm), good)
            wrong = copy.deepcopy(good); wrong['model'] = 'wrong-model'
            with self.assertRaisesRegex(ValueError, 'Inspector identity mismatch'):
                core.inspect_valid(wrong, self.payload, arm)
            bad_coverage = copy.deepcopy(good); bad_coverage['pair_tokens'][request['id']].pop()
            with self.assertRaisesRegex(ValueError, 'Inspector token mismatch'):
                core.inspect_valid(bad_coverage, self.payload, arm)

    def test_collect_recovers_only_the_saved_call_id_without_spawning(self):
        cell = replay.cells(self.payload)[0]
        mod = core.ARMS[cell['arm']]
        inspector = {'status':'success','operation':'inspect','model':mod.MODEL,'revision':mod.REVISION,
                     'input_binding':self.payload['binding'],'worker_pins':mod.worker_pins(),
                     'pair_tokens':{r['id']:[101]*len(r['documents']) for r in self.payload['requests']},
                     'smoke_ids':[r['id'] for r in self.payload['requests'][:2]]}
        core.write(self.execution / f"{cell['label']}-admission.json",
                   {'binding':replay.binding(self.payload,cell),'at_unix':1})
        call_id = 'fc-saved-call-01'
        core.write(self.execution / f"{cell['label']}-submission.json",
                   {'binding':replay.binding(self.payload,cell),'call_id':call_id})
        call = SimpleNamespace(object_id=call_id, get=mock.Mock(return_value=__import__('json').dumps(inspector)))
        modal_stub = SimpleNamespace(FunctionCall=SimpleNamespace(from_id=mock.Mock(return_value=call)))
        with mock.patch.dict('os.environ', {'MODAL_PROFILE':'ducvan122006', 'MODAL_ENVIRONMENT':'main'}, clear=False):
            with mock.patch.dict('sys.modules', {'modal':modal_stub}):
                state = replay.collect(self.payload, self.root_arg)
        modal_stub.FunctionCall.from_id.assert_called_once_with(call_id)
        call.get.assert_called_once()
        self.assertTrue(state['calls'][0]['receipt'])
        self.assertEqual(core.read(self.execution / f"{cell['label']}-receipt.json"), inspector)

    def test_score_receipts_reject_nonfinite_scores_wrong_shape_and_worker_pin_drift(self):
        request = self.payload['requests'][0]
        for arm, mod in core.ARMS.items():
            pair_tokens = [100]*len(request['documents'])
            receipt = {'model':mod.MODEL,'revision':mod.REVISION,'batch_size':1,'max_tokens':8192,
                       'dtype':'bfloat16','request_sha256':request['request_sha256'],
                       'input_binding':self.payload['binding'],'operation':'score','status':'success',
                       'gpu':'NVIDIA L4','worker_pins':mod.worker_pins(),'pair_tokens':pair_tokens,
                       'scores':[0.5]*len(pair_tokens),'input_tokens':sum(pair_tokens),'output_tokens':0,
                       'score_seconds':1.25,'load_seconds':0.5}
            inspector = {'pair_tokens':{request['id']:pair_tokens}}
            self.assertIs(replay.core.receipt_valid(receipt,request,self.payload,arm,inspector),receipt)
            for mutation, message in ((lambda x:x.update(scores=[float('nan')]*len(pair_tokens)), 'nonfinite'),
                                      (lambda x:x.update(scores=[0.5]), 'Incomplete'),
                                      (lambda x:x.update(worker_pins={'changed':'pin'}), 'mismatch|pins differ')):
                broken = copy.deepcopy(receipt); mutation(broken)
                with self.assertRaisesRegex(ValueError, message):
                    core.receipt_valid(broken,request,self.payload,arm,inspector)

    def test_baseline_only_and_partial_arms_have_distinct_acceptance(self):
        baseline = {'baseline':{r['id']:r['baseline_scores'] for r in self.payload['requests']}}
        report = core.comparison(self.payload,baseline,GOLD)
        self.assertEqual(report['status'],'OFFLINE_BASELINE')
        partial = dict(baseline)
        partial['4b'] = baseline['baseline']
        with self.assertRaisesRegex(ValueError,'complete three-arm'):
            core.comparison(self.payload,partial,GOLD)
    def test_arm_specific_existing_worker_wires_validate_without_gold(self):
        for request in self.requests:
            for arm, mod in core.ARMS.items():
                wire = replay.wire(request, arm)
                if arm == '4b':
                    self.assertEqual(set(wire), {'id','query','documents','passages','prepared_binding','request_sha256'})
                    self.assertEqual(mod.request_hash(wire), request['request_sha256'])
                else:
                    self.assertEqual(set(wire), {'id','query','documents','request_sha256','wire_sha256'})
                    mod.validate_wire(wire)
                self.assertNotIn('baseline_scores', wire)
                self.assertNotIn('gold', wire)
                self.assertNotIn('labels', wire)

    def test_old_modal_row_formatters_accept_exact_frozen_wires_and_do_not_truncate(self):
        import importlib
        import sys
        class Fluent:
            def __getattr__(self, _name): return lambda *args, **kwargs: self
            def __call__(self, *args, **kwargs):
                if args and isinstance(args[0], type): return args[0]
                return identity_decorator(*args, **kwargs)
        def identity_decorator(*args, **kwargs):
            if args and callable(args[0]) and len(args)==1 and not kwargs: return args[0]
            return lambda obj: obj
        class Volume:
            @staticmethod
            def from_name(*args, **kwargs): return Fluent()
        class Image:
            @staticmethod
            def debian_slim(*args, **kwargs): return Fluent()
        modal_stub = SimpleNamespace(App=lambda *_:Fluent(), Volume=Volume, Image=Image, cls=identity_decorator,
            method=identity_decorator, enter=identity_decorator)
        with mock.patch.dict('sys.modules', {'modal':modal_stub}):
            four_app = importlib.import_module('pipeline_v2.experiments.cm4_reranker_compare.modal_app')
            eight_app = importlib.import_module('pipeline_v2.experiments.cm4_reranker_compare_8b.modal_app')
            class Tokenizer:
                def encode(self, _text, add_special_tokens=False): return [1,2]
                def __call__(self, texts, **_kwargs): return {'input_ids':[[3,4,5] for _ in texts]}
            tok = Tokenizer()
            for req in self.requests:
                self.assertEqual(len(four_app.rows(tok,replay.wire(req,'4b'))),len(req['documents']))
                self.assertEqual(len(eight_app.rows(tok,replay.wire(req,'8b'))),len(req['documents']))
            class OversizeTokenizer(Tokenizer):
                def __call__(self, texts, **_kwargs): return {'input_ids':[[1]*8191 for _ in texts]}
            with self.assertRaisesRegex(ValueError, 'no truncation'):
                four_app.rows(OversizeTokenizer(),replay.wire(self.requests[0],'4b'))
            with self.assertRaisesRegex(ValueError, 'no truncation'):
                eight_app.rows(OversizeTokenizer(),replay.wire(self.requests[0],'8b'))
