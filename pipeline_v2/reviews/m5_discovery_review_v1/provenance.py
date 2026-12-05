"""Helpers to build and strictly verify raw-byte provenance and M5 assessment collections."""

from hashlib import sha256
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline_v2.agent_harness.contracts import SourceExcerpt, fingerprint
from pipeline_v2.m5_assessment import _source_rows, _validate_pairs


CASES_DIR = ROOT / "data/task1_train_files_2026/cases"


def verify_excerpt_record(root, rec):
    """Verify every excerpt field directly against raw bytes on disk."""
    rel = Path(rec["path"])
    full_path = (root / rel).resolve()
    raw_file = full_path.read_bytes()
    actual_source_hash = sha256(raw_file).hexdigest()
    if actual_source_hash != rec["source_hash"]:
        raise ValueError(f"source_hash mismatch for {rec['case_id']}: {actual_source_hash} != {rec['source_hash']}")
    start, end = rec["span_bytes"]
    if not (isinstance(start, int) and isinstance(end, int) and 0 <= start < end <= len(raw_file)):
        raise ValueError(f"invalid span_bytes {rec['span_bytes']} for {rec['case_id']}")
    slice_bytes = raw_file[start:end]
    decoded = slice_bytes.decode("utf-8")
    if decoded != rec["text"]:
        raise ValueError(f"decoded raw slice mismatch for {rec['case_id']} {rec['span_bytes']}")
    actual_text_hash = sha256(slice_bytes).hexdigest()
    if actual_text_hash != rec["text_sha256"]:
        raise ValueError(f"text_sha256 mismatch for {rec['case_id']} {rec['span_bytes']}")
    ex = SourceExcerpt(
        case_id=rec["case_id"],
        source_hash=rec["source_hash"],
        span_bytes=(start, end),
        text=rec["text"],
        text_sha256=rec["text_sha256"],
        provenance=rec.get("provenance"),
    )
    if ex.ref != rec["ref"]:
        raise ValueError(f"excerpt ref mismatch for {rec['case_id']}: {ex.ref} != {rec['ref']}")
    return True


def verify_all_dossiers(root, dossiers):
    """Verify all A and B raw excerpts across the curated dossiers."""
    for d in dossiers:
        for side in ("a_excerpts", "b_excerpts"):
            for rec in d[side]:
                if side == "a_excerpts" and rec["case_id"] != d["query_id"]:
                    raise ValueError(f"{d['dossier_id']}: A excerpt wrong case_id {rec['case_id']}")
                if side == "b_excerpts" and rec["case_id"] != d["candidate_id"]:
                    raise ValueError(f"{d['dossier_id']}: B excerpt wrong case_id {rec['case_id']}")
                verify_excerpt_record(root, rec)
    return len(dossiers)


def build_query_m5_collection(query_id, query_dossiers, tools_fingerprint="m5-discovery-curated-v1"):
    """Build a valid M5 collection (without gold/AG labels) ready for assess_fixed_baseline."""
    if not query_dossiers:
        raise ValueError(f"No dossiers for {query_id}")
    query_source_hash = query_dossiers[0]["query_source_hash"]
    source_catalog = {}
    source_needs = []
    pairs = []
    seen_needs = {}

    for d in query_dossiers:
        if d["query_id"] != query_id:
            raise ValueError(f"Mismatched query_id {d['query_id']} != {query_id}")
        a_refs = []
        for rec in d["a_excerpts"]:
            ex = SourceExcerpt(
                rec["case_id"], rec["source_hash"], tuple(rec["span_bytes"]),
                rec["text"], rec["text_sha256"], rec.get("provenance"),
            )
            source_catalog[ex.ref] = ex.to_record()
            a_refs.append(ex.ref)
        b_refs = []
        for rec in d["b_excerpts"]:
            ex = SourceExcerpt(
                rec["case_id"], rec["source_hash"], tuple(rec["span_bytes"]),
                rec["text"], rec["text_sha256"], rec.get("provenance"),
            )
            source_catalog[ex.ref] = ex.to_record()
            b_refs.append(ex.ref)

        need_id = d["source_need_id"]
        if need_id not in seen_needs:
            first_a = d["a_excerpts"][0]
            seen_needs[need_id] = {
                "source_need_id": need_id,
                "kind": d.get("source_need_kind", "anchor"),
                "handle": d.get("a_handle", "curated"),
                "anchor_refs": list(d.get("a_anchor_refs", [])),
                "preview": {
                    "case_id": query_id,
                    "source_hash": query_source_hash,
                    "span_bytes": first_a["span_bytes"],
                    "text": first_a["text"][:320],
                    "text_sha256": sha256(first_a["text"][:320].encode("utf-8")).hexdigest(),
                    "ref": first_a["ref"],
                    "kind": "retrieval_lead",
                    "anchor_refs": list(d.get("a_anchor_refs", [])),
                    "matched_row_anchor_refs": list(d.get("a_anchor_refs", [])),
                },
                "a_context_refs": a_refs,
            }
            source_needs.append(seen_needs[need_id])
        else:
            if seen_needs[need_id]["a_context_refs"] != a_refs:
                # Use distinct source_need_id if curated A contexts differ
                raise ValueError(f"Conflicting a_context_refs for shared need_id {need_id}")

        pairs.append({
            "query_id": query_id,
            "candidate_id": d["candidate_id"],
            "source_need_ids": [need_id],
            "locator_source_need_id": need_id,
            "retrieval_signals": list(d.get("retrieval_signals", [])),
            "a_context_refs": a_refs,
            "b_passage_refs": b_refs,
            "source_requests": [],
            "open_status": "opened" if b_refs else "empty",
            "case_relation": "unknown",
        })

    collection = {
        "schema_version": "m5-fixed-evidence-v1",
        "status": "evidence_collected",
        "query_id": query_id,
        "query_source_hash": query_source_hash,
        "tools_fingerprint": tools_fingerprint,
        "source_catalog": source_catalog,
        "source_needs": source_needs,
        "pairs": pairs,
    }
    catalog = _source_rows(collection)
    needs = {row["source_need_id"]: row for row in collection["source_needs"]}
    _validate_pairs(collection, catalog, needs)
    return collection
