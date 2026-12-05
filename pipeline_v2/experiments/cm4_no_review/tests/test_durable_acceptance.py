"""Failure and restart checks for the isolated experiment's provider receipts."""
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.cm4_no_review.durable import durable_call


class DurableCallTests(unittest.TestCase):
    def test_completed_operation_reuses_saved_value_without_calling_provider_again(self):
        with TemporaryDirectory() as directory:
            calls = []
            request = {"query": "frozen source"}
            execute = lambda request_id: calls.append(request_id) or {"hits": ["B"]}

            first, reused_first = durable_call(directory, request, execute)
            second, reused_second = durable_call(directory, request, execute)

            self.assertEqual(first, {"hits": ["B"]})
            self.assertEqual(second, first)
            self.assertFalse(reused_first)
            self.assertTrue(reused_second)
            self.assertEqual(len(calls), 1)

    def test_admission_without_result_blocks_retry_and_preserves_unknown(self):
        with TemporaryDirectory() as directory:
            request = {"query": "frozen source"}
            request_id = fingerprint(request)
            path = Path(directory) / "admission.json"
            path.write_text(json.dumps({"request_id": request_id, "request": request}), encoding="utf-8")
            calls = []

            with self.assertRaisesRegex(HarnessError, "never resend"):
                durable_call(directory, request, lambda _ident: calls.append(True))

            self.assertEqual(calls, [])

    def test_corrupt_cached_result_is_rejected_without_provider_call(self):
        with TemporaryDirectory() as directory:
            request = {"query": "frozen source"}
            durable_call(directory, request, lambda _ident: {"hits": ["B"]})
            result_path = Path(directory) / "result.json"
            envelope = json.loads(result_path.read_bytes())
            envelope["value"]["hits"] = ["C"]
            result_path.write_text(json.dumps(envelope), encoding="utf-8")
            calls = []

            with self.assertRaisesRegex(HarnessError, "Cached operation binding differs"):
                durable_call(directory, request, lambda _ident: calls.append(True))

            self.assertEqual(calls, [])

    def test_unknown_exception_is_journaled_and_blocks_retry(self):
        with TemporaryDirectory() as directory:
            request = {"query": "frozen source"}
            calls = []

            class UnknownCall(RuntimeError):
                unknown = True

            def execute(_ident):
                calls.append(True)
                raise UnknownCall("submitted but receipt unavailable")

            with self.assertRaises(UnknownCall):
                durable_call(directory, request, execute)
            with self.assertRaisesRegex(HarnessError, "never resend"):
                durable_call(directory, request, execute)

            failure = json.loads((Path(directory) / "failure.json").read_bytes())
            self.assertTrue(failure["unknown"])
            self.assertEqual(calls, [True])


if __name__ == "__main__":
    unittest.main()
