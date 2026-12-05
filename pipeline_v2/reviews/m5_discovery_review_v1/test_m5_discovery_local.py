"""Local fixture/replay verification for M5 discovery pilot (refs, payload, budget, pending, resume)."""

import json
from pathlib import Path
import sys
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[3]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from pipeline_v2.agent_harness import (
    Budget,
    HarnessError,
    ModelReply,
    SourceExcerpt,
    ToolResult,
    TransportError,
)
from pipeline_v2.agent_harness.contracts import encode, fingerprint
from pipeline_v2.agent_harness.modal_qwen import (
    MAX_CONTEXT_TOKENS,
    MODEL,
    MODEL_REVISION,
    VLLM_VERSION,
    ModalQwenTransport,
)
from pipeline_v2.m5_assessment import M5_ASSESSMENT_INSTRUCTIONS, assess_fixed_baseline
from pipeline_v2.tests.test_m5_assessment import FixedFixtureTools, StructuredReplay, make_budget, valid_reply


TOKENIZER_DIR = ROOT / "cache/tokenizers/qwen36_27b_fp8"


class _FakeCall:
    def __init__(self, call_id, result=None, exc=None):
        self.object_id = call_id
        self._result = result
        self._exc = exc
        self.cancelled = False

    def get(self, timeout=None):
        if self._exc is not None:
            raise self._exc
        return self._result

    def cancel(self):
        self.cancelled = True


class _FakeGenerate:
    def __init__(self, replies, transport_ref=None):
        self.replies = list(replies)
        self.calls = []
        self._transport = transport_ref

    def spawn(self, prompt, schema, max_tokens):
        self.calls.append({"prompt": prompt, "schema": schema, "max_tokens": max_tokens})
        item = self.replies.pop(0)
        if isinstance(item, Exception):
            raise item
        call_id, fn = item
        if isinstance(fn, Exception):
            return _FakeCall(call_id, exc=fn)
        expected_in = self._transport._count_prompt(prompt) if self._transport else 100
        return _FakeCall(call_id, result=fn(expected_in, max_tokens))


class _FakeRemote:
    def __init__(self, generate):
        self.generate = generate


class M5DiscoveryLocalTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)

    def test_payload_and_ref_isolation_rejects_wrong_side_and_keeps_gold_out(self):
        collection = FixedFixtureTools().frozen_result()
        # Verify gold / AG reference fields are absent from model payload
        replay = StructuredReplay([valid_reply()])
        result = assess_fixed_baseline(
            collection, self.root / "iso", budget=make_budget(),
            transport=replay, count_tokens=replay.count_tokens,
            verify_source=lambda cid, h: True,
            model_fingerprint="m", tokenizer_fingerprint="t", prompt_fingerprint="p",
        )
        self.assertEqual(result["status"], "assessment_complete")
        payload = replay.payloads[0]
        raw_json = json.dumps(payload)
        self.assertNotIn("train_gold", raw_json)
        self.assertNotIn("ag_proposed", raw_json)
        self.assertNotIn("holdout", raw_json)
        a_ref = collection["source_needs"][0]["a_context_refs"][0]
        b_ref = collection["pairs"][0]["b_passage_refs"][0]
        self.assertEqual(set(payload["current_payload_source_refs"]), {a_ref, b_ref})

        # Mutate B ref to point to A ref -> must raise HarnessError with 0 model requests
        bad = json.loads(json.dumps(collection))
        bad["pairs"][0]["b_passage_refs"] = [a_ref]
        replay_bad = StructuredReplay([valid_reply()])
        with self.assertRaises(HarnessError):
            assess_fixed_baseline(
                bad, self.root / "bad_ref", budget=make_budget(),
                transport=replay_bad, count_tokens=replay_bad.count_tokens,
                verify_source=lambda cid, h: True,
                model_fingerprint="m", tokenizer_fingerprint="t", prompt_fingerprint="p",
            )
        self.assertEqual(replay_bad.payloads, [])

    def test_budget_pending_and_resume_no_duplicate_requests(self):
        collection = FixedFixtureTools(need_count=2, candidate_count=3).frozen_result()
        # First run with max_requests=1 -> 1 accepted, 2 pending_budget, plus 3 unacquired need contexts
        budget_one = make_budget(max_requests=1, max_actions=1)
        replay1 = StructuredReplay([valid_reply()])
        res1 = assess_fixed_baseline(
            collection, self.root / "resume_run", budget=budget_one,
            transport=replay1, count_tokens=replay1.count_tokens,
            verify_source=lambda cid, h: True,
            model_fingerprint="m", tokenizer_fingerprint="t", prompt_fingerprint="p",
        )
        self.assertEqual(res1["model_requests"], 1)
        statuses1 = [c["status"] for c in res1["assessment_contexts"]]
        self.assertEqual(statuses1.count("accepted"), 1)
        self.assertEqual(statuses1.count("pending_budget"), 2)
        self.assertEqual(statuses1.count("pending_evidence"), 3)

        # Resuming with the same frozen budget does not duplicate the completed call
        replay2 = StructuredReplay([valid_reply()])
        res2 = assess_fixed_baseline(
            collection, self.root / "resume_run", budget=budget_one,
            transport=replay2, count_tokens=replay2.count_tokens,
            verify_source=lambda cid, h: True,
            model_fingerprint="m", tokenizer_fingerprint="t", prompt_fingerprint="p",
        )
        self.assertEqual(replay2.payloads, [])
        self.assertEqual(res2["model_requests"], 1)
        self.assertEqual([c["status"] for c in res2["assessment_contexts"]], statuses1)

        # Changing frozen budget mid-run is explicitly rejected
        with self.assertRaises(HarnessError):
            assess_fixed_baseline(
                collection, self.root / "resume_run", budget=make_budget(max_requests=3, max_actions=3),
                transport=replay2, count_tokens=replay2.count_tokens,
                verify_source=lambda cid, h: True,
                model_fingerprint="m", tokenizer_fingerprint="t", prompt_fingerprint="p",
            )

        # Partial run interrupted after target 1 (transport error/budget) vs resume on same budget:
        # Simulate transport error on target 2 after target 1 succeeds; verify target 1 isn't re-called
        replay_partial = StructuredReplay([valid_reply(), TransportError("transient_stop")])
        res_p1 = assess_fixed_baseline(
            collection, self.root / "resume_partial", budget=make_budget(max_requests=3, max_actions=3),
            transport=replay_partial, count_tokens=replay_partial.count_tokens,
            verify_source=lambda cid, h: True,
            model_fingerprint="m", tokenizer_fingerprint="t", prompt_fingerprint="p",
        )
        self.assertEqual(res_p1["model_requests"], 2)
        loc_contexts = [c for c in res_p1["assessment_contexts"] if c["reason"] != "b_context_not_acquired_for_need"]
        self.assertEqual(loc_contexts[0]["status"], "accepted")
        self.assertEqual(loc_contexts[1]["status"], "error")
        self.assertEqual(loc_contexts[2]["reason"], "previous_assessment_failed")
        replay_p2 = StructuredReplay([])
        res_p2 = assess_fixed_baseline(
            collection, self.root / "resume_partial", budget=make_budget(max_requests=3, max_actions=3),
            transport=replay_p2, count_tokens=replay_p2.count_tokens,
            verify_source=lambda cid, h: True,
            model_fingerprint="m", tokenizer_fingerprint="t", prompt_fingerprint="p",
        )
        self.assertEqual(replay_p2.payloads, [])
        self.assertEqual(res_p2["model_requests"], 2)

    def test_zero_retry_required_and_truncated_or_unknown_receipt_preserves_usage(self):
        collection = FixedFixtureTools(candidate_count=2).frozen_result()
        with self.assertRaises(HarnessError):
            assess_fixed_baseline(
                collection, self.root / "retry_bad", budget=make_budget(max_retries=1),
                transport=StructuredReplay([]), count_tokens=lambda p: len(p),
                verify_source=lambda cid, h: True,
                model_fingerprint="m", tokenizer_fingerprint="t", prompt_fingerprint="p",
            )

        # Simulate Modal finish_reason='length' at 256 tokens using ModalQwenTransport mock
        gen = _FakeGenerate([
            ("fc-trunc-1", lambda in_tok, out_cap: {
                "text": '{"action":"assess_case_link","args":{"case_relation":"plausible"',
                "input_tokens": in_tok,
                "output_tokens": 256,
                "latency_seconds": 1.25,
                "model": MODEL,
                "revision": MODEL_REVISION,
                "vllm_version": VLLM_VERSION,
                "gpu": "NVIDIA L40S",
                "finish_reason": "length",
            }),
        ])
        transport = ModalQwenTransport(
            TOKENIZER_DIR,
            instructions=M5_ASSESSMENT_INSTRUCTIONS,
            remote_factory=lambda: _FakeRemote(gen),
        )
        gen._transport = transport
        res = assess_fixed_baseline(
            collection, self.root / "trunc_run",
            budget=make_budget(max_requests=2, max_actions=2, max_output_tokens=256, max_retries=0),
            transport=transport, count_tokens=transport.count_tokens,
            verify_source=lambda cid, h: True,
            model_fingerprint="m", tokenizer_fingerprint=transport.tokenizer_fingerprint,
            prompt_fingerprint=transport.prompt_fingerprint,
        )
        self.assertEqual(res["status"], "assessment_failed")
        self.assertEqual(res["model_requests"], 1)
        self.assertEqual(res["usage"]["requests"], 1)
        self.assertEqual(res["usage"]["reported_output_tokens"], 256)
        self.assertGreater(res["usage"]["reported_input_tokens"], 0)
        self.assertEqual(res["assessment_contexts"][0]["status"], "error")
        self.assertEqual(res["assessment_contexts"][0]["reason"], "transport_error")
        self.assertEqual(res["assessment_contexts"][1]["reason"], "previous_assessment_failed")
        self.assertEqual(transport.receipts[0]["finish_reason"], "length")
        self.assertEqual(transport.receipts[0]["error_code"], "modal_incomplete_generation")

        # Simulate uncertain/unknown receipt -> receipt status='unknown' and run halts without retry
        gen_unk = _FakeGenerate([("fc-unk-1", RuntimeError("network drop"))])
        transport_unk = ModalQwenTransport(
            TOKENIZER_DIR,
            instructions=M5_ASSESSMENT_INSTRUCTIONS,
            remote_factory=lambda: _FakeRemote(gen_unk),
        )
        res_unk = assess_fixed_baseline(
            collection, self.root / "unk_run",
            budget=make_budget(max_requests=2, max_actions=2, max_output_tokens=256, max_retries=0),
            transport=transport_unk, count_tokens=transport_unk.count_tokens,
            verify_source=lambda cid, h: True,
            model_fingerprint="m", tokenizer_fingerprint=transport_unk.tokenizer_fingerprint,
            prompt_fingerprint=transport_unk.prompt_fingerprint,
        )
        self.assertEqual(res_unk["status"], "assessment_failed")
        self.assertEqual(transport_unk.receipts[0]["status"], "unknown")
        self.assertEqual(transport_unk.receipts[0]["call_id"], "fc-unk-1")
        self.assertEqual(len(gen_unk.calls), 1)

    def test_missing_b_context_stays_pending_and_context_limit_is_enforced(self):
        collection = FixedFixtureTools(open_candidate=False).frozen_result()
        replay = StructuredReplay([])
        res = assess_fixed_baseline(
            collection, self.root / "missing_b", budget=make_budget(),
            transport=replay, count_tokens=replay.count_tokens,
            verify_source=lambda cid, h: True,
            model_fingerprint="m", tokenizer_fingerprint="t", prompt_fingerprint="p",
        )
        self.assertEqual(replay.payloads, [])
        self.assertEqual(res["model_requests"], 0)
        self.assertEqual(res["pairs"][0]["case_relation"], "unknown")
        self.assertEqual(res["assessment_contexts"][0]["status"], "pending_evidence")
        self.assertEqual(res["assessment_contexts"][0]["reason"], "missing_a_or_b_context")

        # Verify Modal context cap (input_tokens + max_output_tokens > 8192) stops before remote call
        huge_text = "word " * 8200
        transport = ModalQwenTransport(
            TOKENIZER_DIR,
            instructions=M5_ASSESSMENT_INSTRUCTIONS,
            remote_factory=lambda: _FakeRemote(_FakeGenerate([])),
        )
        big_payload = encode({"max_output_tokens": 256, "text": huge_text})
        with self.assertRaises(TransportError) as ctx:
            transport.send_structured(big_payload, "req-too-big", {"type": "object"})
        self.assertEqual(str(ctx.exception), "modal_context_limit")
        self.assertFalse(transport.receipts[0]["submission_attempted"])

    def test_curated_dossiers_provenance_and_collection_isolation(self):
        from provenance import build_query_m5_collection, verify_all_dossiers

        dossiers_path = Path(__file__).parent / "dossiers.json"
        if not dossiers_path.exists():
            self.skipTest("dossiers.json not yet generated")
        doc = json.loads(dossiers_path.read_text(encoding="utf-8"))
        dossiers = doc["dossiers"]
        self.assertEqual(len(dossiers), 20)
        self.assertEqual(sum(1 for d in dossiers if d["train_gold_noticed"]), 10)
        self.assertEqual(verify_all_dossiers(ROOT, dossiers), 20)
        for d in dossiers:
            self.assertTrue(d["ag_proposed_label"]["independent_verification_required"])

        by_query = {}
        for d in dossiers:
            by_query.setdefault(d["query_id"], []).append(d)
        qwen_counter = ModalQwenTransport(TOKENIZER_DIR, instructions=M5_ASSESSMENT_INSTRUCTIONS)
        for qid, q_dossiers in by_query.items():
            col = build_query_m5_collection(qid, q_dossiers)
            n = len(q_dossiers)
            replies = [valid_reply() for _ in q_dossiers]
            replay = StructuredReplay(replies)
            res = assess_fixed_baseline(
                col,
                self.root / f"curated_{qid.replace('.txt', '')}",
                budget=make_budget(
                    max_requests=n,
                    max_actions=n,
                    max_input_tokens=n * 6144,
                    max_payload_tokens=6144,
                    max_output_tokens=256,
                    max_total_tokens=n * (6144 + 256),
                    max_retries=0,
                ),
                transport=replay,
                count_tokens=qwen_counter.count_tokens,
                verify_source=lambda cid, h: True,
                model_fingerprint="m",
                tokenizer_fingerprint=qwen_counter.tokenizer_fingerprint,
                prompt_fingerprint=qwen_counter.prompt_fingerprint,
            )
            self.assertEqual(res["status"], "assessment_complete")
            self.assertEqual(len(replay.payloads), n)
            for payload in replay.payloads:
                raw_payload = json.dumps(payload)
                for forbidden in ("train_gold", "ag_proposed", "independent_verification", "holdout"):
                    self.assertNotIn(forbidden, raw_payload)


if __name__ == "__main__":
    unittest.main(verbosity=2)
