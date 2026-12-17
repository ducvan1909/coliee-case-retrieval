"""Historical adapter binding tests over tiny local synthetic artifacts."""
import json
from pathlib import Path
import tempfile
import unittest

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.reviews.cm4_quality_r2_7b import adapter


def _span(raw: bytes, text: str):
    start = raw.index(text.encode("utf-8"))
    return [start, start + len(text.encode("utf-8"))]


class AdapterBindingTests(unittest.TestCase):
    def _artifact(self, root: Path, *, same_text=False):
        query_case = "query-fixture.txt"
        candidate_a, candidate_b = "candidate-a.txt", "candidate-b.txt"
        source = "Anchor proposition. Supporting citation text."
        candidate = "Shared candidate paragraph." if same_text else "Candidate paragraph."
        for case_id, text in ((query_case, source), (candidate_a, candidate), (candidate_b, candidate)):
            path = root / "data" / "task1_train_files_2026" / "cases" / case_id
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(text.encode("utf-8"))

        query_raw = source.encode("utf-8")
        candidate_raw = candidate.encode("utf-8")
        qhash = __import__("hashlib").sha256(query_raw).hexdigest()
        chash = __import__("hashlib").sha256(candidate_raw).hexdigest()
        anchor_span = _span(query_raw, "Anchor proposition.")
        cite_span = _span(query_raw, "Supporting citation text.")
        passages = [
            {"hit_ref": "hit-a", "case_id": candidate_a, "source_hash": chash, "span_bytes": [0, len(candidate_raw)]},
            {"hit_ref": "hit-b", "case_id": candidate_b, "source_hash": chash, "span_bytes": [0, len(candidate_raw)]},
        ]
        documents = [candidate, candidate]
        need = {
            "source_need_id": "need-fixture",
            "source_bound": False,
            "retrieval_query": "approved legacy retrieval query",
            "a_sources": [{"case_id": query_case, "source_hash": qhash}],
            "a_anchor": {"source_ref": "anchor-ref", "span_bytes": anchor_span},
            "a_supports": [{"role": "citation", "source_ref": "citation-ref", "case_id": query_case,
                            "source_hash": qhash, "span_bytes": cite_span, "text": "Supporting citation text."}],
        }
        prepared = {"query": "Anchor proposition.", "documents": documents, "need": need, "passages": passages}
        prepared["binding"] = fingerprint(prepared)
        admission = {"request_id": "request-fixture", "payload": {"query": prepared["query"], "documents": documents}}
        paths = root / "prepared.json", root / "admission.json"
        paths[0].write_text(json.dumps(prepared, ensure_ascii=False), encoding="utf-8")
        paths[1].write_text(json.dumps(admission, ensure_ascii=False), encoding="utf-8")
        locator = {
            "run_id": "run-fixture", "query_case_id": query_case, "search_query_id": "search-fixture",
            "need_id": "need-fixture", "prepared_path": str(paths[0]),
            "prepared_binding": prepared["binding"], "admission_path": str(paths[1]),
            "admission_sha256": __import__("hashlib").sha256(paths[1].read_bytes()).hexdigest(),
            "request_id": "request-fixture", "mapping_status": "EXACT",
        }
        locator_file = root / "locators.jsonl"
        locator_file.write_text(json.dumps(locator) + "\n", encoding="utf-8")
        return locator_file, prepared, locator, paths

    def test_exports_verified_documents_and_translates_source_ref(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            locators, _, _, _ = self._artifact(root, same_text=True)
            output = root / "history.jsonl"
            result = adapter.export(locators, root, output)
            self.assertEqual(result["records"], 1)
            self.assertEqual(result["ready"], 1)
            row = json.loads(output.read_text(encoding="utf-8").strip())
            self.assertEqual(row["export_status"], "READY")
            self.assertEqual(row["documents"], ["Shared candidate paragraph."] * 2)
            self.assertEqual([m["hit_ref"] for m in row["document_mapping"]], ["hit-a", "hit-b"])
            self.assertEqual(row["builder_input"]["proposition"]["ref"], "anchor-ref")
            self.assertEqual(row["builder_input"]["supports"][0]["ref"], "citation-ref")

    def test_same_text_reference_reorder_is_rejected_by_frozen_prepared_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            locators, prepared, locator, paths = self._artifact(root, same_text=True)
            prepared["passages"].reverse()
            prepared.pop("binding")
            prepared["binding"] = fingerprint(prepared)
            paths[0].write_text(json.dumps(prepared, ensure_ascii=False), encoding="utf-8")
            # Admission text array is byte-identical because both documents
            # have the same contents. Only the frozen host preparation binding
            # detects that the hit_ref order was changed.
            output = root / "history.jsonl"
            result = adapter.export(locators, root, output)
            row = json.loads(output.read_text(encoding="utf-8").strip())
            self.assertEqual(result["ready"], 0)
            self.assertEqual(row["export_status"], "INVALID")
            self.assertIn("externally frozen B0 binding", row["reason"])

    def test_wrong_need_id_or_admission_request_id_is_invalid(self):
        for mismatch in ("need", "request"):
            with self.subTest(mismatch=mismatch), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                locators, prepared, locator, paths = self._artifact(root)
                if mismatch == "need":
                    prepared["need"]["source_need_id"] = "other-need"
                    prepared.pop("binding")
                    prepared["binding"] = fingerprint(prepared)
                    paths[0].write_text(json.dumps(prepared, ensure_ascii=False), encoding="utf-8")
                    locator["prepared_binding"] = prepared["binding"]
                else:
                    admission = json.loads(paths[1].read_text(encoding="utf-8"))
                    admission["request_id"] = "other-request"
                    paths[1].write_text(json.dumps(admission), encoding="utf-8")
                    locator["admission_sha256"] = __import__("hashlib").sha256(paths[1].read_bytes()).hexdigest()
                locators.write_text(json.dumps(locator) + "\n", encoding="utf-8")
                output = root / "history.jsonl"
                adapter.export(locators, root, output)
                row = json.loads(output.read_text(encoding="utf-8").strip())
                self.assertEqual(row["export_status"], "INVALID")


if __name__ == "__main__":
    unittest.main()
