"""Independent behavioral tests for the offline R2.7b query builder.

These fixtures contain no candidate-case content, gold labels, or model scores.
"""
from copy import deepcopy
from hashlib import sha256
import unittest

from pipeline_v2.experiments.context_manager_v2.reranker_input_builder import (
    VARIANTS,
    build_variants,
)
from pipeline_v2.experiments.context_manager_v2.source_gate import query_text


def _digest(text):
    return sha256(text.encode("utf-8")).hexdigest()


def _row(source, snippet, role, ref, start_at=0):
    start = source.encode("utf-8").find(snippet.encode("utf-8"), start_at)
    if start < 0:
        raise AssertionError(f"fixture snippet not found: {snippet!r}")
    end = start + len(snippet.encode("utf-8"))
    return {
        "role": role,
        "text": snippet,
        "span_bytes": [start, end],
        "source_hash": _digest(source),
        "case_id": "query-case-fixture",
        "ref": ref,
    }


def _fixture(*, source_bound=False, contract="cm4-source-bound-v5"):
    source = (
        "[1] The Court, per Martin J., considered the nested quotation: "
        "‘In 1998, the limitation period was suspended.’ "
        "Martin J. attributed that proposition to the Court. "
        "The appeal concerned notice in Québec."
    )
    proposition_text = "The Court, per Martin J., considered the nested quotation:"
    proposition = _row(source, proposition_text, "proposition", "src:prop")
    supports = [
        _row(source, "In 1998, the limitation period was suspended.", "citation", "src:cite"),
        _row(source, "Martin J. attributed that proposition to the Court.", "attribution", "src:attr"),
        _row(source, "Québec", "legal_context", "src:context"),
    ]
    if source_bound:
        # v5 query_text includes attribution and citation support. The builder's
        # approved retrieval query remains a distinct value.
        canonical = {
            "proposition": proposition,
            "a_supports": supports,
            "source_query_contract": contract,
        }
        baseline = query_text(canonical)
        source_query = baseline
    else:
        # Legacy DualSearch prepares with the canonical anchor itself as the
        # actual reranker query, without a source-bound retrieval_query value.
        baseline = proposition_text
        source_query = None
    return {
        "baseline_query": baseline,
        "baseline_query_sha256": _digest(baseline),
        "retrieval_query": "Judicial notice and suspension of a limitation period",
        "source_bound": source_bound,
        "source_query_contract": contract if source_bound else None,
        "source_query_text": source_query,
        "source": {
            "case_id": "query-case-fixture",
            "source_hash": _digest(source),
            "text": source,
        },
        "proposition": proposition,
        "supports": supports,
    }


def _by_variant(rows):
    return {row["variant"]: row for row in rows}


class BuilderContractTests(unittest.TestCase):
    def test_legacy_keeps_actual_admission_query_separate_from_search_query(self):
        payload = _fixture(source_bound=False)
        self.assertEqual(payload["baseline_query"], payload["proposition"]["text"])
        rows = _by_variant(build_variants(payload))
        baseline = rows["BASELINE"]
        proposition = rows["PROPOSITION"]
        self.assertEqual(baseline["status"], "READY")
        self.assertEqual(baseline["rerank_query"], payload["baseline_query"])
        self.assertEqual(baseline["query_sha256"], _digest(payload["baseline_query"]))
        self.assertIn(payload["retrieval_query"], proposition["rerank_query"])
        self.assertNotEqual(payload["retrieval_query"], payload["baseline_query"])
        self.assertEqual(set(rows), set(VARIANTS))

    def test_source_bound_canonical_query_is_verified_but_not_used_as_retrieval_query(self):
        payload = _fixture(source_bound=True)
        rows = _by_variant(build_variants(payload))
        self.assertEqual(rows["BASELINE"]["status"], "READY")
        self.assertEqual(rows["BASELINE"]["rerank_query"], payload["baseline_query"])
        self.assertEqual(rows["BASELINE"]["source_refs"], ["src:prop", "src:cite", "src:attr"])
        self.assertIn(payload["retrieval_query"], rows["PROPOSITION"]["rerank_query"])
        self.assertNotEqual(rows["PROPOSITION"]["rerank_query"], payload["baseline_query"])

    def test_conflicting_canonical_ref_beyond_context_cap_rejects_constructed_variants(self):
        payload = _fixture(source_bound=True)
        source = payload["source"]["text"] + " An additional cited proposition."
        payload["source"]["text"] = source
        source_hash = _digest(source)
        payload["source"]["source_hash"] = source_hash
        for row in [payload["proposition"], *payload["supports"]]:
            row["source_hash"] = source_hash
        extra = _row(source, "An additional cited proposition.", "group_member", "src:cite")
        extra["source_hash"] = source_hash
        payload["supports"].append(extra)
        canonical = query_text({
            "proposition": payload["proposition"],
            "a_supports": payload["supports"],
            "source_query_contract": payload["source_query_contract"],
        })
        payload["baseline_query"] = canonical
        payload["baseline_query_sha256"] = _digest(canonical)
        payload["source_query_text"] = canonical

        rows = build_variants(payload)
        self.assertEqual([row["status"] for row in rows], ["READY", "INVALID", "INVALID", "INVALID"])

    def test_source_bound_contract_mismatch_is_invalid_not_baseline_fallback(self):
        payload = _fixture(source_bound=True)
        payload["source_query_text"] += " altered"
        rows = build_variants(payload)
        self.assertEqual([row["status"] for row in rows], ["READY", "INVALID", "INVALID", "INVALID"])
        self.assertTrue(all(row["rerank_query"] is None for row in rows[1:]))

    def test_source_bound_canonical_support_provenance_is_checked_before_building_variants(self):
        payload = _fixture(source_bound=True)
        # Attribution participates in the historical source-bound canonical
        # query under v5. Text equality alone must not validate a false span.
        payload["supports"][1]["span_bytes"] = [0, 1]
        rows = build_variants(payload)
        self.assertEqual([row["status"] for row in rows], ["READY", "INVALID", "INVALID", "INVALID"])
        self.assertEqual(rows[0]["rerank_query"], payload["baseline_query"])
        self.assertTrue(all(row["rerank_query"] is None for row in rows[1:]))

    def test_source_hash_or_span_tampering_is_invalid(self):
        for mutate, expected in (
            (lambda p: p["source"].__setitem__("text", p["source"]["text"] + " changed"), ["READY", "INVALID", "INVALID", "INVALID"]),
            (lambda p: p["proposition"].__setitem__("span_bytes", [0, 3]), ["READY", "INVALID", "INVALID", "INVALID"]),
            (lambda p: p["supports"][0].__setitem__("span_bytes", [2, 5]), ["READY", "READY", "INVALID", "INVALID"]),
        ):
            with self.subTest(mutate=mutate):
                payload = _fixture()
                mutate(payload)
                rows = build_variants(payload)
                self.assertEqual([row["status"] for row in rows], expected)
                self.assertTrue(all(row["rerank_query"] is None for row in rows[1:] if row["status"] != "READY"))

    def test_utf8_spans_are_byte_offsets_and_split_codepoints_fail_closed(self):
        payload = _fixture()
        row = payload["supports"][2]
        # The source contains Québec; the span must include the two-byte é.
        start = payload["source"]["text"].encode("utf-8").find("Québec".encode("utf-8"))
        row["text"] = "Québec"
        row["span_bytes"] = [start, start + len("Québec".encode("utf-8"))]
        self.assertIn("Québec", _by_variant(build_variants(payload))["CONTEXT"]["rerank_query"])
        row["span_bytes"] = [start, start + 4]
        self.assertEqual([r["status"] for r in build_variants(payload)], ["READY", "READY", "INVALID", "INVALID"])

    def test_context_then_nested_attribution_order_and_multiple_dates(self):
        payload = _fixture()
        rows = _by_variant(build_variants(payload))
        context = rows["CONTEXT"]["rerank_query"]
        attribution = rows["ATTRIBUTION"]["rerank_query"]
        self.assertLess(context.index("In 1998"), context.index("Québec"))
        self.assertNotIn("attributed that proposition", context)
        self.assertLess(attribution.index("Québec"), attribution.index("attributed that proposition"))
        self.assertIn("In 1998", payload["source"]["text"])

    def test_support_already_in_retrieval_query_does_not_create_whitespace_variant(self):
        payload = _fixture()
        payload["retrieval_query"] += " In 1998, the limitation period was suspended."
        payload["retrieval_query"] += " Québec"
        rows = _by_variant(build_variants(payload))
        self.assertEqual(rows["PROPOSITION"]["status"], "READY")
        self.assertNotIn("\nIn 1998, the limitation period was suspended.", rows["PROPOSITION"]["rerank_query"])
        self.assertEqual(rows["PROPOSITION"]["rerank_query"], rows["CONTEXT"]["rerank_query"])
        self.assertEqual(rows["CONTEXT"]["status"], "IDENTICAL")
        self.assertEqual(rows["CONTEXT"].get("identical_to"), "PROPOSITION")

    def test_conflicting_duplicate_ref_is_invalid(self):
        payload = _fixture()
        conflicting = deepcopy(payload["supports"][1])
        conflicting["ref"] = payload["supports"][0]["ref"]
        payload["supports"].append(conflicting)
        self.assertEqual([row["status"] for row in build_variants(payload)], ["READY", "READY", "READY", "INVALID"])

    def test_same_bound_source_ref_with_distinct_roles_is_deduplicated(self):
        payload = _fixture(source_bound=True)
        citation = deepcopy(payload["supports"][0])
        citation["role"] = "group_member"
        duplicate = deepcopy(citation)
        duplicate["role"] = "context"
        payload["supports"].append(duplicate)
        canonical = query_text({
            "proposition": payload["proposition"],
            "a_supports": payload["supports"],
            "source_query_contract": payload["source_query_contract"],
        })
        payload["baseline_query"] = canonical
        payload["baseline_query_sha256"] = _digest(canonical)
        payload["source_query_text"] = canonical

        rows = _by_variant(build_variants(payload))
        self.assertEqual(rows["PROPOSITION"]["status"], "READY")
        self.assertEqual(rows["CONTEXT"]["status"], "READY")
        query = rows["CONTEXT"]["rerank_query"]
        self.assertEqual(query.count("In 1998, the limitation period was suspended."), 1)
        self.assertEqual(rows["CONTEXT"]["source_refs"].count(citation["ref"]), 1)

    def test_later_context_failure_preserves_valid_proposition_variant(self):
        payload = _fixture()
        payload["supports"][2]["span_bytes"] = [0, 1]
        rows = _by_variant(build_variants(payload))
        self.assertEqual(rows["BASELINE"]["status"], "READY")
        self.assertEqual(rows["PROPOSITION"]["status"], "READY")
        self.assertEqual(rows["CONTEXT"]["status"], "INVALID")
        self.assertEqual(rows["ATTRIBUTION"]["status"], "INVALID")
        self.assertIsNotNone(rows["PROPOSITION"]["rerank_query"])

    def test_context_guard_is_cumulative_and_does_not_invalidate_proposition(self):
        payload = _fixture()
        source = payload["source"]["text"]
        long_a = "A" * 2200
        long_b = "B" * 2200
        payload["source"]["text"] = source + "\n" + long_a + "\n" + long_b
        payload["source"]["source_hash"] = _digest(payload["source"]["text"])
        payload["supports"][0]["role"] = "other"
        payload["supports"][2]["role"] = "other"
        # Existing spans remain valid because the fixture source is a prefix.
        for row in [payload["proposition"], *payload["supports"]]:
            row["source_hash"] = payload["source"]["source_hash"]
        start_a = len(source.encode("utf-8")) + 1
        start_b = start_a + len(long_a.encode("utf-8")) + 1
        payload["supports"].extend([
            {"role": "legal_context", "text": long_a, "span_bytes": [start_a, start_a + 2200],
             "source_hash": payload["source"]["source_hash"], "case_id": "query-case-fixture", "ref": "long-a"},
            {"role": "legal_context", "text": long_b, "span_bytes": [start_b, start_b + 2200],
             "source_hash": payload["source"]["source_hash"], "case_id": "query-case-fixture", "ref": "long-b"},
        ])
        rows = _by_variant(build_variants(payload))
        self.assertEqual(rows["PROPOSITION"]["status"], "READY")
        self.assertEqual(rows["CONTEXT"]["status"], "UNKNOWN")
        self.assertEqual(rows["ATTRIBUTION"]["status"], "UNKNOWN")

    def test_candidate_documents_and_decision_metadata_cannot_influence_builder(self):
        payload = _fixture()
        # Such fields are outside the pure query-case builder's contract. Their
        # presence must be rejected rather than used to alter variant content.
        for forbidden in (
            "documents", "candidate_case", "candidate_case_id", "gold", "verdict",
            "score", "rank", "cohort", "review_outcome", "ag_description",
        ):
            with self.subTest(forbidden=forbidden):
                contaminated = deepcopy(payload)
                contaminated[forbidden] = "must not affect selection"
                rows = build_variants(contaminated)
                self.assertEqual([row["status"] for row in rows], ["INVALID"] * 4)
                self.assertTrue(all(row["rerank_query"] is None for row in rows))

    def test_empty_retrieval_query_and_missing_provenance_fail_closed(self):
        payload = _fixture()
        payload["retrieval_query"] = " \t\n"
        rows = build_variants(payload)
        self.assertEqual([row["status"] for row in rows], ["READY", "UNKNOWN", "UNKNOWN", "UNKNOWN"])
        self.assertTrue(all(row["rerank_query"] is None for row in rows[1:]))

        payload = _fixture()
        del payload["baseline_query"]
        self.assertEqual([r["status"] for r in build_variants(payload)], ["UNKNOWN"] * 4)

    def test_overlong_support_or_query_is_not_truncated(self):
        payload = _fixture()
        payload["retrieval_query"] = "x" * 12001
        rows = build_variants(payload)
        self.assertEqual(rows[1]["status"], "UNKNOWN")
        self.assertIsNone(rows[1]["rerank_query"])

    def test_builder_is_deterministic_and_does_not_mutate_input(self):
        payload = _fixture(source_bound=True)
        original = deepcopy(payload)
        first = build_variants(payload)
        second = build_variants(payload)
        self.assertEqual(first, second)
        self.assertEqual(payload, original)


if __name__ == "__main__":
    unittest.main()
