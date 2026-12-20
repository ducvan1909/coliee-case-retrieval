"""Behavioral tests for final-wire delivery authorization (offline fixtures only)."""
from hashlib import sha256
import tempfile
import unittest
from pathlib import Path

from pipeline_v2.experiments.cm4_r32_runtime_compat.delivery_guard import DeliveryGuard, GuardBlocked


class DeliveryGuardTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.journal = Path(self.temp.name) / "delivery.json"
        self.request_id = "request-17"
        self.revision = "source-rev-4"
        self.sources = {
            "query-case-1": ("prefix §0 text 0 §1 text 1 §2 text 2 §3 text 3 suffix").encode()
        }
        raw = self.sources["query-case-1"]
        self.canonical = []
        for i in range(4):
            text = f"§{i} text {i}"
            start = raw.index(text.encode())
            self.canonical.append({
                "ref": f"ref-{i}", "case_id": "query-case-1",
                "span_bytes": [start, start + len(text.encode())], "text": text,
                "source_revision": self.revision,
                "source_hash": sha256(raw).hexdigest(),
                "text_sha256": sha256(text.encode()).hexdigest(),
            })
        self.aliases = {f"alias-{i}": f"ref-{i}" for i in range(4)}
        self.schema = {"type": "object", "required": ["excerpts"]}
        self.spec = {"mode": "fixture"}
        self.admission = {"request_id": self.request_id}
        self.calls = []

    def payload(self, indexes=(0, 1, 2, 3), alias=False):
        rows = []
        for i in indexes:
            row = dict(self.canonical[i])
            # Legacy wire records omit the source hashes. Guard must validate those
            # independently against exact raw source bytes, not demand row equality.
            row.pop("source_hash")
            row.pop("text_sha256")
            if alias:
                row["ref"] = f"alias-{i}"
            rows.append(row)
        import json
        return json.dumps({"excerpts": rows}, separators=(",", ":")).encode()

    def transport(self, status="success", bind=None):
        def send(payload_bytes, binding):
            self.calls.append((payload_bytes, binding))
            return {"status": status, "binding": binding if bind is None else bind(binding)}
        return send

    def send(self, payload=None, **kwargs):
        self.admission.update(request_id=self.request_id)
        # Admission binds exact bytes; this models the caller's final preflight.
        payload = payload or self.payload()
        import json
        self.admission.setdefault("payload_sha256", sha256(payload).hexdigest())
        return DeliveryGuard(self.journal).send(
            payload_bytes=payload, request_id=self.request_id, schema=self.schema,
            spec=self.spec, admission=self.admission, source_revision=self.revision,
            canonical=self.canonical, aliases=self.aliases, sources=self.sources,
            transport=self.transport(), **kwargs)

    def test_original_four_literal_records_and_wire_alias_projection_pass(self):
        receipt = self.send(payload=self.payload(alias=True))
        self.assertEqual(receipt["status"], "success")
        self.assertEqual(len(self.calls), 1)

    def test_drop_all_and_drop_one_are_blocked_before_transport(self):
        for indexes in ((), (0, 1, 2)):
            with self.subTest(indexes=indexes):
                self.journal.unlink(missing_ok=True)
                self.calls.clear()
                with self.assertRaises(GuardBlocked):
                    self.send(payload=self.payload(indexes))
                self.assertEqual(self.calls, [])
                self.assertFalse(self.journal.exists())

    def test_same_text_from_other_case_wrong_alias_truncation_and_mutated_bytes_block(self):
        mutations = []
        rows_payload = self.payload()
        import json
        base = json.loads(rows_payload)
        item = json.loads(rows_payload)
        item["excerpts"][0]["ref"] = "not-an-alias"
        mutations.append(json.dumps(item).encode())
        item = json.loads(rows_payload)
        item["excerpts"][0]["span_bytes"][1] -= 1
        mutations.append(json.dumps(item).encode())
        item = json.loads(rows_payload)
        item["excerpts"][0]["text"] = "text 0"  # substring is insufficient
        mutations.append(json.dumps(item).encode())
        item = json.loads(rows_payload)
        item["excerpts"][0]["case_id"] = "other-case"
        mutations.append(json.dumps(item).encode())
        self.sources["other-case"] = self.sources["query-case-1"]
        item = json.loads(rows_payload)
        item["excerpts"][0]["case_id"] = "other-case"  # same exact text/span in a different source
        mutations.append(json.dumps(item).encode())
        for payload in mutations:
            with self.subTest(payload=payload[:60]):
                self.journal.unlink(missing_ok=True)
                self.calls.clear()
                self.admission.pop("payload_sha256", None)
                with self.assertRaises(GuardBlocked):
                    self.send(payload=payload)
                self.assertEqual(self.calls, [])

    def test_changed_raw_source_after_decision_is_rejected(self):
        payload = self.payload()
        self.sources["query-case-1"] = b"changed after decision"
        with self.assertRaises(GuardBlocked):
            self.send(payload=payload)
        self.assertEqual(self.calls, [])

    def test_admission_is_bound_to_exact_bytes_and_request(self):
        payload = self.payload()
        self.admission["payload_sha256"] = sha256(b"different bytes").hexdigest()
        with self.assertRaises(GuardBlocked):
            self.send(payload=payload)
        self.assertEqual(self.calls, [])

    def test_transport_error_or_bad_receipt_never_allows_second_send(self):
        payload = self.payload()
        guard = DeliveryGuard(self.journal)
        self.admission.update(request_id=self.request_id, payload_sha256=sha256(payload).hexdigest())
        def crash(*_):
            self.calls.append("attempt")
            raise TimeoutError("unknown outcome")
        args = dict(payload_bytes=payload, request_id=self.request_id, schema=self.schema,
                    spec=self.spec, admission=self.admission, source_revision=self.revision,
                    canonical=self.canonical, aliases=self.aliases, sources=self.sources, transport=crash)
        with self.assertRaises(TimeoutError):
            guard.send(**args)
        with self.assertRaises(GuardBlocked):
            guard.send(**args)
        self.assertEqual(self.calls, ["attempt"])

    def test_receipt_with_wrong_binding_is_not_success_or_retryable(self):
        payload = self.payload()
        import json
        self.admission.update(request_id=self.request_id, payload_sha256=sha256(payload).hexdigest())
        guard = DeliveryGuard(self.journal)
        with self.assertRaises(GuardBlocked):
            guard.send(payload_bytes=payload, request_id=self.request_id, schema=self.schema,
                       spec=self.spec, admission=self.admission, source_revision=self.revision,
                       canonical=self.canonical, aliases=self.aliases, sources=self.sources,
                       transport=self.transport(bind=lambda b: dict(b, request_id="stale")))
        self.assertEqual(len(self.calls), 1)
        with self.assertRaises(GuardBlocked):
            self.send(payload=payload)
        self.assertEqual(len(self.calls), 1)

    def test_stale_or_modified_success_proof_cannot_restore_or_authorize(self):
        receipt = self.send()
        binding = self.calls[0][1]
        restored = DeliveryGuard(self.journal)
        self.assertEqual(restored.restore_success(binding), receipt)
        for wrong in (dict(binding, request_id="other"), dict(binding, schema_sha256="0" * 64)):
            with self.subTest(wrong=wrong):
                with self.assertRaises(GuardBlocked):
                    DeliveryGuard(self.journal).restore_success(wrong)
        success_path = Path(str(self.journal) + ".success")
        success_path.write_text('{"status":"SUCCESS","binding":{},"receipt":{}}', encoding="utf-8")
        with self.assertRaises(GuardBlocked):
            DeliveryGuard(self.journal).restore_success(binding)

    def test_duplicate_json_keys_and_nonfinite_values_are_rejected(self):
        # A parser that silently keeps the last duplicate can hide a tampered field.
        duplicate = b'{"excerpts":[],"excerpts":[]} '
        nonfinite = self.payload()[:-1] + b',"unexpected":NaN}'
        overflow = self.payload()[:-1] + b',"unexpected":1e999}'
        for payload in (duplicate, nonfinite, overflow):
            with self.subTest(payload=payload[:30]):
                with self.assertRaises(GuardBlocked):
                    self.send(payload=payload)
                self.assertEqual(self.calls, [])


if __name__ == "__main__":
    unittest.main()
