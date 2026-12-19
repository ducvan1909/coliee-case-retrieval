"""R3.2a.2 cache and historical code-pin regressions; fixtures only."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import tempfile
import unittest

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_r32_pool import compat, core
from pipeline_v2.experiments.cm4_r32_pool.tests.full_compat_fixture import create


DUAL = "pipeline_v2/experiments/context_manager_v2/dual_search.py"
CLOUD = "pipeline_v2/experiments/cm4_modal_runtime/cloud_wave.py"
CACHE = "pipeline_v2/experiments/cm4_modal_runtime/compute/cache.py"
COMPUTE = "pipeline_v2/experiments/cm4_modal_runtime/compute/core.py"


def write_json(path, value):
    path.write_text(json.dumps(value, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")


def reseal(root, adapter_path, proof_path, ledger_path, mapping_path):
    adapter = json.loads(adapter_path.read_text(encoding="utf-8"))
    proof = json.loads(proof_path.read_text(encoding="utf-8"))
    mapping = proof["mapping"]
    ledger_sha = sha256(ledger_path.read_bytes()).hexdigest()
    proof["ledger"]["sha256"] = ledger_sha
    mapping["ledger_sha256"] = ledger_sha
    projection = json.loads(mapping_path.read_text(encoding="utf-8"))
    projection["cases"] = [mapping]
    write_json(mapping_path, projection)
    proof["campaign_manifest"]["sha256"] = sha256(mapping_path.read_bytes()).hexdigest()
    write_json(proof_path, proof)
    capture = Path(adapter["capture_inventory"]["root"])
    adapter["capture_inventory"]["files"] = core.verified_inventory(
        capture, {p.relative_to(capture).as_posix(): sha256(p.read_bytes()).hexdigest()
                  for p in capture.rglob("*") if p.is_file()})
    write_json(adapter_path, adapter)
    return adapter


class CodePinResolverTests(unittest.TestCase):
    def test_both_historical_tables_must_agree_and_report_sources(self):
        digest = "a" * 64
        config = {"code": {DUAL: digest}, "run_binding": {"local_plan": {"manifest": {"code": {DUAL: digest}}}}}
        self.assertEqual(compat.resolve_code_pin(config, DUAL), {
            "path": DUAL, "sha256": digest,
            "sources": ["config.cm23.code", "config.cm23.run_binding.local_plan.manifest.code"],
        })
        for code, plan_code, expected in (({DUAL: digest}, {}, "config.cm23.code"),
                                           ({}, {DUAL: digest}, "config.cm23.run_binding.local_plan.manifest.code")):
            value = compat.resolve_code_pin({"code": code, "run_binding": {"local_plan": {"manifest": {"code": plan_code}}}}, DUAL)
            self.assertEqual(value["sha256"], digest)
            self.assertEqual(value["sources"], [expected])

    def test_missing_malformed_and_conflicting_pins_are_rejected(self):
        empty = {"code": {}, "run_binding": {"local_plan": {"manifest": {"code": {}}}}}
        with self.assertRaisesRegex(ValueError, "Missing code pin"):
            compat.resolve_code_pin(empty, DUAL)
        for bad in ("not-a-digest", "A" * 64, 12, None):
            with self.subTest(bad=bad), self.assertRaisesRegex(ValueError, "Invalid code pin"):
                compat.resolve_code_pin({"code": {DUAL: bad}}, DUAL)
        with self.assertRaisesRegex(ValueError, "Conflicting code pins"):
            compat.resolve_code_pin({"code": {DUAL: "a" * 64},
                                     "run_binding": {"local_plan": {"manifest": {"code": {DUAL: "b" * 64}}}}}, DUAL)
        with self.assertRaisesRegex(ValueError, "Invalid code pin table"):
            compat.resolve_code_pin({"code": None}, DUAL)

    def test_each_compat_format_resolves_plan_only_producer_pin(self):
        for mode in ("dual-search-branch-action-null-v1", "compute-cache-null-v1"):
            with self.subTest(mode=mode), tempfile.TemporaryDirectory() as tmp:
                root = Path(tmp)
                adapter_path, selector, proof, events, sources = create(root, mode=mode)
                adapter = json.loads(adapter_path.read_text(encoding="utf-8"))
                capture = Path(adapter["capture_inventory"]["root"])
                proof_path = capture / adapter["captures"][0]["packet"]
                packet = json.loads(proof_path.read_text(encoding="utf-8"))
                provenance_path = capture / packet["provenance_path"]
                provenance = json.loads(provenance_path.read_text(encoding="utf-8"))
                ledger_path = capture / provenance["ledger"]["path"]
                rows = [json.loads(line) for line in ledger_path.read_text(encoding="utf-8").splitlines()]
                cm23 = rows[0]["config"]["cm23"]
                plan_code = cm23["run_binding"]["local_plan"]["manifest"]["code"]
                paths = [DUAL] if mode.startswith("dual-") else [DUAL, CLOUD, CACHE, COMPUTE]
                # Reproduce the historical shape: a non-empty primary table is
                # missing the producer key, while the local plan has it.
                cm23["code"] = {"unrelated/source.py": "c" * 64}
                for path in paths:
                    plan_code.setdefault(path, "d" * 64)
                ledger_path.write_text("".join(json.dumps(row, separators=(",", ":")) + "\r\n" for row in rows), encoding="utf-8")
                mapping_path = capture / provenance["campaign_manifest"]["path"]
                adapter = reseal(root, adapter_path, provenance_path, ledger_path, mapping_path)
                adapter = json.loads(adapter_path.read_text(encoding="utf-8"))
                packet = json.loads((capture / adapter["captures"][0]["packet"]).read_text(encoding="utf-8"))
                files = adapter["capture_inventory"]["files"]
                proof, ledger_rows, _ = compat.load(capture, files, packet["provenance_path"], packet["scope"])
                config = ledger_rows[0]["config"]["cm23"]
                self.assertEqual(compat.resolve_code_pin(config, DUAL)["sources"],
                                 ["config.cm23.run_binding.local_plan.manifest.code"])
                self.assertEqual(compat.null_branches(packet, capture, files).keys(), packet["baseline_observation"]["dual_retrieval"]["branches"].keys())

    def test_swapped_producer_bytes_are_rejected_even_after_inventory_reseal(self):
        with tempfile.TemporaryDirectory() as tmp:
            adapter_path, _, _, _, _ = create(Path(tmp), mode="dual-search-branch-action-null-v1")
            adapter = json.loads(adapter_path.read_text(encoding="utf-8"))
            capture = Path(adapter["capture_inventory"]["root"])
            packet_path = capture / adapter["captures"][0]["packet"]
            packet = json.loads(packet_path.read_text(encoding="utf-8"))
            proof_path = capture / packet["provenance_path"]
            proof = json.loads(proof_path.read_text(encoding="utf-8"))
            producer_ref = proof["producer"]
            producer_path = capture / producer_ref["path"]
            producer_path.write_bytes((Path(__file__).resolve().parents[2] / "cm4_modal_runtime" / "cloud_wave.py").read_bytes())
            producer_ref["sha256"] = sha256(producer_path.read_bytes()).hexdigest()
            write_json(proof_path, proof)
            files = core.verified_inventory(capture, {p.relative_to(capture).as_posix(): sha256(p.read_bytes()).hexdigest()
                                                       for p in capture.rglob("*") if p.is_file()})
            with self.assertRaisesRegex(ValueError, "Producer source is not bound"):
                compat.null_branches(packet, capture, files)

    def test_wave_plan_producer_pin_conflict_is_rejected_after_resealing(self):
        with tempfile.TemporaryDirectory() as tmp:
            adapter_path, _, _, _, _ = create(Path(tmp), mode="compute-cache-null-v1")
            adapter = json.loads(adapter_path.read_text(encoding="utf-8"))
            capture = Path(adapter["capture_inventory"]["root"])
            packet_path = capture / adapter["captures"][0]["packet"]
            packet = json.loads(packet_path.read_text(encoding="utf-8"))
            proof_path = capture / packet["provenance_path"]
            proof = json.loads(proof_path.read_text(encoding="utf-8"))
            wave_path = capture / proof["wave_plan"]["path"]
            cache_path = capture / proof["cache_result"]["path"]
            wave = json.loads(wave_path.read_text(encoding="utf-8"))
            cached = json.loads(cache_path.read_text(encoding="utf-8"))
            wave["bindings"]["code"][CLOUD] = "0" * 64
            write_json(wave_path, wave)
            cached["plan_sha256"] = fingerprint(wave)
            write_json(cache_path, cached)
            proof["wave_plan"]["sha256"] = sha256(wave_path.read_bytes()).hexdigest()
            proof["cache_result"]["sha256"] = sha256(cache_path.read_bytes()).hexdigest()
            write_json(proof_path, proof)
            files = core.verified_inventory(capture, {p.relative_to(capture).as_posix(): sha256(p.read_bytes()).hexdigest()
                                                       for p in capture.rglob("*") if p.is_file()})
            with self.assertRaisesRegex(ValueError, "Compute producer code pin differs"):
                compat.null_branches(packet, capture, files)


class LedgerCacheTests(unittest.TestCase):
    def make_ledger(self, root, body=b"\n"):
        root.mkdir(parents=True, exist_ok=True)
        raw = b'{"kind":"run_created","seq":1}' + body
        path = root / "history.jsonl"
        path.write_bytes(raw)
        return path, {"history.jsonl": sha256(raw).hexdigest()}, {"path": "history.jsonl", "sha256": sha256(raw).hexdigest()}

    def test_hot_cache_avoids_read_and_parse_and_returns_isolated_events(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path, files, ref = self.make_ledger(root)
            with compat.ledger_session(True) as session:
                raw1, rows1 = compat.ledger(root, files, ref)
                rows1[0]["kind"] = "mutated caller copy"
                raw2, rows2 = compat.ledger(root, files, ref)
                self.assertEqual(raw1, raw2)
                self.assertEqual(rows2[0]["kind"], "run_created")
                self.assertEqual(session.metrics["ledger_reads"], 1)
                self.assertEqual(session.metrics["ledger_parses"], 1)
                self.assertEqual(session.metrics["ledger_cache_hits"], 1)
                self.assertEqual(session.metrics["ledger_read_bytes"], path.stat().st_size)

    def test_cache_key_includes_root_path_and_digest_and_detects_mutation(self):
        with tempfile.TemporaryDirectory() as tmp:
            base = Path(tmp)
            root_a, root_b = base / "a", base / "b"
            path_a, files_a, ref_a = self.make_ledger(root_a)
            _, files_b, ref_b = self.make_ledger(root_b)
            with compat.ledger_session(True) as session:
                compat.ledger(root_a, files_a, ref_a)
                compat.ledger(root_b, files_b, ref_b)
                self.assertEqual(session.metrics["ledger_parses"], 2)
                # The cache is intentionally bounded to one ledger, so make
                # root A the current entry before exercising mutation detection.
                compat.ledger(root_a, files_a, ref_a)
                path_a.write_bytes(b'{"kind":"run_createX","seq":1}\n')
                with self.assertRaisesRegex(ValueError, "Ledger changed after first read"):
                    compat.ledger(root_a, files_a, ref_a)

    def test_cache_disabled_matches_cold_cached_output_and_errors(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            path, files, ref = self.make_ledger(root)
            with compat.ledger_session(False) as session:
                first = compat.ledger(root, files, ref)
                second = compat.ledger(root, files, ref)
                self.assertEqual(first, second)
                self.assertEqual(session.metrics["ledger_parses"], 2)
                self.assertEqual(session.metrics["ledger_cache_hits"], 0)
            bad = {"path": "history.jsonl", "sha256": "0" * 64}
            for enabled in (True, False):
                with compat.ledger_session(enabled):
                    with self.assertRaisesRegex(ValueError, "Ledger inventory digest differs"):
                        compat.ledger(root, files, bad)

    def test_full_static_inspect_outputs_match_cached_and_uncached(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            adapter, _, _, _, _ = create(root, mode="compute-cache-null-v1")
            cached = core.inspect(adapter, root / "cached", ledger_cache=True)
            uncached = core.inspect(adapter, root / "uncached", ledger_cache=False)
            self.assertEqual(cached, uncached)
            for name in ("SUMMARY.json", "OBSERVATIONS.json", "RAW_DIFF.json", "READINESS.json"):
                left = json.loads((root / "cached" / name).read_text(encoding="utf-8"))
                right = json.loads((root / "uncached" / name).read_text(encoding="utf-8"))
                self.assertEqual(left, right, name)
            fast = json.loads((root / "cached" / "PERFORMANCE.json").read_text(encoding="utf-8"))
            slow = json.loads((root / "uncached" / "PERFORMANCE.json").read_text(encoding="utf-8"))
            self.assertEqual(fast["ledger_parses"], 1)
            self.assertLess(fast["ledger_parses"], slow["ledger_parses"])
            self.assertGreater(fast["ledger_cache_hits"], 0)
            self.assertEqual(slow["ledger_cache_hits"], 0)
            pins = json.loads((root / "cached" / "PIN_SOURCES.json").read_text(encoding="utf-8"))
            self.assertTrue(any(DUAL in row["path"] for row in pins))


if __name__ == "__main__":
    unittest.main()
