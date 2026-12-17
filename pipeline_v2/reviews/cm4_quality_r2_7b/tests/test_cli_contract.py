"""CLI schema, immutable documents, and output safety regression tests."""
from contextlib import redirect_stderr, redirect_stdout
from hashlib import sha256
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from pipeline_v2.reviews.cm4_quality_r2_7b import build_inputs
from pipeline_v2.reviews.cm4_quality_r2_7b.tests.test_builder_contract import _fixture


def _jsonl(row):
    return json.dumps(row, ensure_ascii=False) + "\n"


class CliContractTests(unittest.TestCase):
    def _history(self):
        documents = ["same court paragraph", "same court paragraph", "Décary v. Québec"]
        mappings = [
            {"hit_ref": "ref-a", "case_id": "candidate-a", "span_bytes": [0, 20]},
            {"hit_ref": "ref-b", "case_id": "candidate-b", "span_bytes": [30, 50]},
            {"hit_ref": "ref-c", "case_id": "candidate-c", "span_bytes": [3, 19]},
        ]
        return {
            "run_id": "run-fixture",
            "query_case_id": "query-fixture",
            "search_query_id": "sq-fixture",
            "need_id": "need-fixture",
            "export_status": "READY",
            "builder_input": _fixture(),
            "documents": documents,
            "document_mapping": mappings,
            "original_preparation_binding": "opaque-preparation-binding",
            "historical_mapping_status": "UNKNOWN",
        }, documents, mappings

    def test_cli_emits_four_rows_hashes_documents_and_ordered_sidecar(self):
        history, documents, mappings = self._history()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "history.jsonl"
            output = root / "inputs.jsonl"
            report = root / "validation.json"
            source.write_text(_jsonl(history), encoding="utf-8")

            result = build_inputs.run(source, output, report)
            rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
            sidecar_path = output.with_suffix(output.suffix + ".sidecar.jsonl")
            sidecar = [json.loads(line) for line in sidecar_path.read_text(encoding="utf-8").splitlines()]

            self.assertEqual(len(rows), 4)
            self.assertEqual(result["records"], 1)
            self.assertEqual(result["rows"], 4)
            self.assertEqual(result["expected_rows"], 4)
            self.assertEqual([row["variant"] for row in rows], ["BASELINE", "PROPOSITION", "CONTEXT", "ATTRIBUTION"])
            expected_digest = sha256(json.dumps(documents, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()
            self.assertTrue(all(row["documents_sha256"] == expected_digest for row in rows))
            self.assertTrue(all(row["document_count"] == 3 for row in rows))
            self.assertEqual(rows[0]["token_status"], "UNKNOWN")
            self.assertEqual(rows[0]["pair_tokens"], None)
            self.assertEqual(sidecar[0]["document_mapping"], mappings)
            self.assertEqual(sidecar[0]["documents"], documents)
            self.assertEqual(sidecar[0]["scorer_payload"]["documents"], documents)
            self.assertEqual(sidecar[0]["scorer_payload"]["query"], rows[0]["rerank_query"])
            self.assertEqual(json.loads(report.read_text(encoding="utf-8"))["token_status"], "UNKNOWN")

    def test_cli_report_aggregates_available_token_measurements(self):
        from pipeline_v2.reviews.cm4_quality_r2_7b.tests.test_token_limits import RecordingTokenizer
        history, _, _ = self._history()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, output, report = root / "history.jsonl", root / "inputs.jsonl", root / "validation.json"
            source.write_text(_jsonl(history), encoding="utf-8")
            with patch.object(build_inputs, "load_local", return_value=RecordingTokenizer()):
                result = build_inputs.run(source, output, report)
            rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
            self.assertTrue(all(row["token_status"] == "READY" for row in rows))
            self.assertEqual(result["token_status"], "READY")
            self.assertEqual(result["token_verified_pairs"], 12)
            self.assertEqual(result["over_limit_pairs"], 0)

    def test_missing_export_is_four_unknown_rows_including_baseline(self):
        history = {
            "run_id": "run-unknown", "query_case_id": "query-unknown",
            "search_query_id": "sq-unknown", "need_id": "need-unknown",
            "export_status": "UNKNOWN", "reason": "ambiguous historical helper mapping",
        }
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, output, report = root / "history.jsonl", root / "inputs.jsonl", root / "validation.json"
            source.write_text(_jsonl(history), encoding="utf-8")
            result = build_inputs.run(source, output, report)
            rows = [json.loads(line) for line in output.read_text(encoding="utf-8").splitlines()]
            self.assertEqual(result["expected_rows"], 4)
            self.assertEqual([r["status"] for r in rows], ["UNKNOWN"] * 4)
            self.assertTrue(all(r["rerank_query"] is None for r in rows))
            self.assertTrue(all(r["documents_sha256"] is None for r in rows))

    def test_duplicate_record_keys_refuse_run_without_partial_outputs(self):
        history, _, _ = self._history()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, output, report = root / "history.jsonl", root / "inputs.jsonl", root / "validation.json"
            source.write_text(_jsonl(history) + _jsonl(history), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate historical record key"):
                build_inputs.run(source, output, report)
            self.assertFalse(output.exists())
            self.assertFalse(report.exists())
            self.assertFalse(output.with_suffix(output.suffix + ".sidecar.jsonl").exists())

            # A duplicate search query remains duplicate even if the exporter
            # supplies a different need ID for it.
            changed_need = dict(history, need_id="different-need")
            source.write_text(_jsonl(history) + _jsonl(changed_need), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate historical record key"):
                build_inputs.run(source, output, report)

    def test_duplicate_json_keys_and_overwrite_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, output, report = root / "history.jsonl", root / "inputs.jsonl", root / "validation.json"
            source.write_text('{"run_id":"first","run_id":"second"}\n', encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "Duplicate JSON key"):
                build_inputs.run(source, output, report)

            source.write_text("{}\n", encoding="utf-8")
            output.write_text("keep", encoding="utf-8")
            with self.assertRaises(FileExistsError):
                build_inputs.run(source, output, report)
            self.assertEqual(output.read_text(encoding="utf-8"), "keep")

    def test_output_report_and_sidecar_path_collisions_are_rejected(self):
        history, _, _ = self._history()
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source = root / "history.jsonl"
            source.write_text(_jsonl(history), encoding="utf-8")
            output = root / "inputs.jsonl"
            sidecar = output.with_suffix(output.suffix + ".sidecar.jsonl")
            with self.assertRaisesRegex(ValueError, "paths must be distinct"):
                build_inputs.run(source, output, output)
            with self.assertRaisesRegex(ValueError, "paths must be distinct"):
                build_inputs.run(source, output, sidecar)
            self.assertFalse(output.exists())
            self.assertFalse(sidecar.exists())

    def test_cli_exit_codes_for_invalid_record_and_bad_input(self):
        history, _, _ = self._history()
        history["builder_input"]["baseline_query_sha256"] = "0" * 64
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            source, output, report = root / "history.jsonl", root / "inputs.jsonl", root / "validation.json"
            source.write_text(_jsonl(history), encoding="utf-8")
            stdout, stderr = io.StringIO(), io.StringIO()
            with patch("sys.argv", ["build_inputs", "--input", str(source), "--output", str(output), "--report", str(report)]):
                with redirect_stdout(stdout), redirect_stderr(stderr):
                    code = build_inputs.main()
            self.assertEqual(code, 2)
            self.assertTrue(output.exists())
            self.assertEqual([r["status"] for r in map(json.loads, output.read_text(encoding="utf-8").splitlines())], ["INVALID"] * 4)

            absent = root / "absent.jsonl"
            with patch("sys.argv", ["build_inputs", "--input", str(absent), "--output", str(root / "o.jsonl"), "--report", str(root / "r.json")]):
                with redirect_stdout(io.StringIO()), redirect_stderr(io.StringIO()):
                    code = build_inputs.main()
            self.assertEqual(code, 3)


if __name__ == "__main__":
    unittest.main()
