"""Offline behavioral tests for the bounded controller G1 smoke runner.

All provider methods, calls, and owner storage are fakes. These tests must stay
safe to run without Modal credentials, a live SDK profile, or network access.
"""
from copy import deepcopy
import json
from pathlib import Path
import shutil
import tempfile
import unittest
from unittest.mock import patch

from pipeline_v2.configuration import load_configuration
from pipeline_v2.agent_harness.contracts import HarnessError, TransportError, fingerprint
from pipeline_v2.experiments.cm4_modal_runtime import controller_smoke as smoke

ROOT = Path(__file__).resolve().parents[2]


def snapshot_fixture():
    # Explicit empty env: never inspect the user's .env or Modal credentials.
    with tempfile.TemporaryDirectory() as temp:
        env = Path(temp) / ".env"
        env.write_text(
            "COLIEE_AUTH_MODE=sdk_profile\nMODAL_PROFILE=ducvan122006\n",
            encoding="utf-8",
        )
        snapshot = load_configuration(ROOT, env_file=env, environ={}).snapshot()
    snapshot = deepcopy(snapshot)
    snapshot["target"]["function_ids"] = {
        role: "fu-Test" + role for role in snapshot["target"]["function_ids"]
    }
    return snapshot


def plan_fixture():
    return {
        "version": smoke.VERSION,
        "run_id": "g1-test",
        "profile": "ducvan122006",
        "configuration": snapshot_fixture(),
        "controller_source_sha256": "a" * 64,
        "expected_xgrammar_version": "0.1.33",
        "max_generation_calls": 1,
        "max_runtime_calls": 1,
        "allow_provider_execution": True,
        "probes": [{
            "id": "probe1",
            "rendered_prompt": "fixture prompt",
            "schema": {"type": "object", "properties": {"ok": {"type": "boolean"}},
                       "required": ["ok"], "additionalProperties": False},
            "expected_input_tokens": 10,
            "max_output_tokens": 16,
            "semantic_claim": False,
        }],
    }


class Owners:
    def __init__(self, initial=None):
        self.values = dict(initial or {})
        self.put_calls = []
        self.raise_after_put = set()

    def get(self, key):
        return deepcopy(self.values.get(key))

    def put(self, key, value, *, skip_if_exists):
        self.put_calls.append((key, deepcopy(value), skip_if_exists))
        if key in self.values:
            return False
        self.values[key] = deepcopy(value)
        if key in self.raise_after_put:
            self.raise_after_put.remove(key)
            raise TimeoutError("simulated lost acknowledgement after durable owner put")
        return True


class Call:
    def __init__(self, object_id, kind, args):
        self.object_id, self.kind, self.args = object_id, kind, args


class Method:
    def __init__(self, object_id, kind, *, no_id=False, error=None, fixed_call_id=None):
        self.object_id, self.kind = object_id, kind
        self.no_id, self.error, self.fixed_call_id = no_id, error, fixed_call_id
        self.calls, self.returned_ids = [], []

    def spawn(self, *args):
        self.calls.append(args)
        if self.error:
            raise self.error
        call_id = self.fixed_call_id or f"fc-{self.kind}-{len(self.calls)}"
        self.returned_ids.append(None if self.no_id else call_id)
        return Call(None if self.no_id else call_id, self.kind, args)


class FakeProvider:
    def __init__(self, plan, *, runtime=None, generation=None, no_id=None, errors=None):
        self.plan = plan
        function_id = plan["configuration"]["target"]["function_ids"]["controller"]
        self.methods = {
            "generate": Method(function_id, "generate", no_id=no_id == "generate",
                                error=(errors or {}).get("generate")),
            "inspect_runtime": Method(function_id, "inspect_runtime", no_id=no_id == "runtime",
                                      error=(errors or {}).get("runtime")),
        }
        self.runtime = runtime or runtime_evidence(plan)
        self.generation = generation
        self.calls = {}

    def factory(self, _plan):
        return self.methods

    def resolve(self, call_id):
        self.calls[call_id] = self.calls.get(call_id, 0) + 1
        for method in self.methods.values():
            for index, args in enumerate(method.calls):
                call = Call("unused", method.kind, args)
                call.object_id = method.returned_ids[index]
                if call.object_id == call_id:
                    return call
        raise AssertionError(f"unexpected resolve {call_id}")

    def wait(self, call, telemetry):
        self.calls["wait:" + telemetry["call_id"]] = self.calls.get("wait:" + telemetry["call_id"], 0) + 1
        if call.kind == "inspect_runtime":
            return deepcopy(self.runtime)
        return deepcopy(self.generation if self.generation is not None else generation_reply(self.plan))


def runtime_evidence(plan):
    snapshot = plan["configuration"]
    model = snapshot["models"]["controller"]
    return {
        "model": model["model"], "revision": model["revision"], "image": model["image"],
        "vllm_version": model["vllm_version"], "xgrammar_version": plan["expected_xgrammar_version"],
        "gpu": model["gpu"], "tokenizer_assets": deepcopy(model["assets"]),
        "context_tokens": model["context_tokens"],
        "output_tokens": snapshot["policy"]["max_output_tokens"],
        "temperature": 0.0, "enable_thinking": False, "max_num_seqs": 1,
        "deployment_source_sha256": plan["controller_source_sha256"],
        "structured_outputs": deepcopy(model["structured_outputs"]),
        "startup_seconds": 2.5,
        "vram": {"free_bytes": 8, "total_bytes": 100, "allocated_bytes": 20,
                 "reserved_bytes": 30, "peak_allocated_bytes": 40, "peak_reserved_bytes": 50},
    }


def generation_reply(plan, *, text=None, finish="stop", runtime=None):
    probe = plan["probes"][0]
    model = plan["configuration"]["models"]["controller"]
    return {
        "text": '{"ok":true}' if text is None else text,
        "input_tokens": probe["expected_input_tokens"], "output_tokens": 3,
        "latency_seconds": 0.5, "finish_reason": finish,
        "model": model["model"], "revision": model["revision"],
        "vllm_version": model["vllm_version"], "gpu": model["gpu"],
        "runtime_evidence": deepcopy(runtime or runtime_evidence(plan)),
        "structured_outputs_policy": {
            "config": deepcopy(model["structured_outputs"]),
            "xgrammar_version": plan["expected_xgrammar_version"],
            "deployment_source_sha256": plan["controller_source_sha256"],
        },
    }


class ControllerSmokeTests(unittest.TestCase):
    def setUp(self):
        self.plan = plan_fixture()
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.out = Path(self.temp.name) / "smoke"
        self.owners = Owners()

    def run_fake(self, provider, plan=None, owners=None):
        return smoke.run(plan or self.plan, self.out, owners=owners or self.owners,
                         method_factory=provider.factory, resolve=provider.resolve, wait=provider.wait)

    def test_success_is_finite_protocol_pass_and_leaves_cost_and_quality_unknown(self):
        provider = FakeProvider(self.plan)
        result = self.run_fake(provider)
        self.assertEqual(result["status"], "PASS_G1_PROTOCOL")
        self.assertEqual(result["runtime_admissions"], 1)
        self.assertEqual(result["generation_admissions"], 1)
        self.assertEqual(len(provider.methods["inspect_runtime"].calls), 1)
        self.assertEqual(len(provider.methods["generate"].calls), self.plan["max_generation_calls"])
        self.assertIsNone(result["gpu_billed_seconds"])
        self.assertIsNone(result["allocated_idle_seconds"])
        self.assertIsNone(result["money_cost"])
        self.assertFalse(result["model_quality_claim"])
        self.assertFalse(result["experiment_ready"])

    def test_resume_after_terminal_completion_uses_receipts_without_any_provider_access(self):
        provider = FakeProvider(self.plan)
        first = self.run_fake(provider)
        with patch.object(provider, "factory", side_effect=AssertionError("no RPC on completed resume")), \
             patch.object(provider, "resolve", side_effect=AssertionError("no RPC on completed resume")), \
             patch.object(provider, "wait", side_effect=AssertionError("no RPC on completed resume")):
            second = smoke.run(self.plan, self.out, owners=self.owners,
                               method_factory=provider.factory, resolve=provider.resolve, wait=provider.wait)
        self.assertEqual(second["status"], "PASS_G1_PROTOCOL")
        self.assertEqual(first["generation_success"], second["generation_success"])

    def test_restores_saved_raw_after_interrupted_receipt_write_without_resending(self):
        provider = FakeProvider(self.plan)
        self.run_fake(provider)
        receipt = self.out / "effects" / "probe1" / "receipt.json"
        receipt.unlink()  # Simulate interruption after durable raw save, before receipt commit.
        before = len(provider.methods["generate"].calls)
        result = self.run_fake(provider)
        self.assertEqual(result["status"], "PASS_G1_PROTOCOL")
        self.assertEqual(len(provider.methods["generate"].calls), before)
        self.assertEqual(provider.calls.get("wait:fc-generate-1"), 1)

    def test_unknown_collection_retries_only_same_saved_call(self):
        provider = FakeProvider(self.plan)
        generation_waits = []

        def wait(call, telemetry):
            if call.kind == "generate":
                generation_waits.append(telemetry["call_id"])
                if len(generation_waits) == 1:
                    raise TransportError("receipt unavailable", unknown=True, input_tokens=10)
            return provider.wait(call, telemetry)

        with self.assertRaises(TransportError):
            smoke.run(self.plan, self.out, owners=self.owners, method_factory=provider.factory,
                      resolve=provider.resolve, wait=wait)
        self.assertEqual(smoke.summarize(self.plan, self.out)["status"], "UNKNOWN")
        self.assertEqual(len(provider.methods["generate"].calls), 1)
        result = smoke.run(self.plan, self.out, owners=self.owners, method_factory=provider.factory,
                           resolve=provider.resolve, wait=wait)
        self.assertEqual(result["status"], "PASS_G1_PROTOCOL")
        self.assertEqual(generation_waits, ["fc-generate-1", "fc-generate-1"])
        self.assertEqual(len(provider.methods["generate"].calls), 1)

    def test_runtime_attestation_mismatch_blocks_generation(self):
        runtime = runtime_evidence(self.plan)
        runtime["tokenizer_assets"][next(iter(runtime["tokenizer_assets"]))] = "0" * 64
        provider = FakeProvider(self.plan, runtime=runtime)
        with self.assertRaises(HarnessError):
            self.run_fake(provider)
        self.assertEqual(len(provider.methods["inspect_runtime"].calls), 1)
        self.assertEqual(provider.methods["generate"].calls, [])
        result = smoke.summarize(self.plan, self.out)
        self.assertEqual(result["generation_admissions"], 0)

    def test_identity_source_and_decoder_pin_mismatches_block_before_generation(self):
        for field, value in (("model", "Qwen/Qwen3.6-27B-FP8"),
                             ("revision", "0" * 40),
                             ("image", "registry.invalid/wrong:latest"),
                             ("vllm_version", "0.0.0"),
                             ("deployment_source_sha256", "b" * 64),
                             ("xgrammar_version", "0.0.0"),
                             ("structured_outputs", {"type": "json_object"}),
                             ("enable_thinking", True),
                             ("gpu", "NVIDIA A100")):
            with self.subTest(field=field):
                out = self.out / field
                provider = FakeProvider(self.plan)
                provider.runtime[field] = value
                with self.assertRaises(HarnessError):
                    smoke.run(self.plan, out, owners=Owners(), method_factory=provider.factory,
                              resolve=provider.resolve, wait=provider.wait)
                self.assertEqual(provider.methods["generate"].calls, [])

    def test_invalid_schema_duplicate_keys_and_length_outputs_are_charged_and_terminal(self):
        cases = [("{\"ok\":false,\"extra\":1}", "stop"),
                 ("{\"ok\":true,\"ok\":false}", "stop"),
                 ('{"ok":true}', "length")]
        for index, (text, finish) in enumerate(cases):
            with self.subTest(text=text, finish=finish):
                out = self.out / f"bad-{index}"
                provider = FakeProvider(self.plan, generation=generation_reply(self.plan, text=text, finish=finish))
                with self.assertRaises(Exception):
                    smoke.run(self.plan, out, owners=Owners(), method_factory=provider.factory,
                              resolve=provider.resolve, wait=provider.wait)
                raw = json.loads((out / "effects" / "probe1" / "raw.json").read_text(encoding="utf-8"))
                receipt = json.loads((out / "effects" / "probe1" / "receipt.json").read_text(encoding="utf-8"))
                self.assertEqual(raw["input_tokens"], 10)
                self.assertEqual(raw["output_tokens"], 3)
                self.assertIn(receipt["status"], {"invalid", "failed"})
                self.assertFalse(receipt["semantic_claim"])
                summary = smoke.summarize(self.plan, out)
                self.assertFalse(summary["model_quality_claim"])
                self.assertEqual(summary["known_input_tokens"], 10)
                self.assertEqual(summary["known_output_tokens"], 3)

    def test_missing_call_id_is_unknown_and_resume_never_repeats_admitted_spawn(self):
        provider = FakeProvider(self.plan, no_id="runtime")
        with self.assertRaises(HarnessError):
            self.run_fake(provider)
        self.assertEqual(smoke.summarize(self.plan, self.out)["status"], "UNKNOWN")
        self.assertTrue((self.out / "effects" / "runtime" / "admission.json").is_file())
        self.assertFalse((self.out / "effects" / "runtime" / "submission.json").exists())
        self.assertTrue(list((self.out / "effects" / "runtime").glob("collection-error-*.json")))
        self.assertEqual(provider.methods["generate"].calls, [])
        with self.assertRaises(HarnessError):
            self.run_fake(provider)
        self.assertEqual(len(provider.methods["inspect_runtime"].calls), 1)

    def test_reused_provider_call_id_cannot_be_counted_for_two_effects(self):
        provider = FakeProvider(self.plan)
        for method in provider.methods.values():
            method.fixed_call_id = "fc-shared"
        with self.assertRaises(HarnessError):
            self.run_fake(provider)
        self.assertTrue((self.out / "effects" / "runtime" / "submission.json").is_file())
        self.assertTrue((self.out / "effects" / "probe1" / "admission.json").is_file())
        self.assertFalse((self.out / "effects" / "probe1" / "submission.json").exists())
        self.assertEqual(provider.calls.get("wait:fc-shared"), 1)
        self.assertEqual(smoke.summarize(self.plan, self.out)["status"], "UNKNOWN")

    def test_unknown_spawn_cost_and_recovery_report_stays_explicit(self):
        provider = FakeProvider(self.plan, no_id="generate")
        with self.assertRaises(HarnessError):
            self.run_fake(provider)
        result = smoke.summarize(self.plan, self.out)
        self.assertEqual(result["status"], "UNKNOWN")
        self.assertEqual(result["unknown_generation_calls" if "unknown_generation_calls" in result else "unknown_calls"], 1)
        self.assertGreaterEqual(result["unknown_input_calls"], 1)
        self.assertGreaterEqual(result["unknown_output_calls"], 1)
        self.assertIsNone(result["money_cost"])

    def test_global_owner_and_foreign_workspace_block_before_any_method_lookup(self):
        calls = []
        provider = FakeProvider(self.plan)
        owner = Owners({"global-cpu-owner": {"run_id": "some-live-run"}})
        with self.assertRaises(HarnessError):
            smoke.run(self.plan, self.out, owners=owner,
                      method_factory=lambda p: calls.append(p) or provider.factory(p),
                      resolve=provider.resolve, wait=provider.wait)
        self.assertEqual(calls, [])
        self.assertEqual(provider.methods["inspect_runtime"].calls, [])

        foreign = deepcopy(self.plan)
        foreign["configuration"]["target"]["workspace"] = "some-other-account"
        with self.assertRaises(HarnessError):
            smoke.validate_plan(foreign)

    def test_remote_once_grant_mismatch_and_local_plan_drift_never_spawn(self):
        provider = FakeProvider(self.plan)
        key = smoke.FENCE_PREFIX + self.plan["run_id"]
        owner = Owners({key: {"wrong": "grant"}})
        with self.assertRaises(HarnessError):
            smoke.run(self.plan, self.out, owners=owner, method_factory=provider.factory,
                      resolve=provider.resolve, wait=provider.wait)
        self.assertEqual(provider.methods["inspect_runtime"].calls, [])

        # A validly shaped but different configuration cannot resume an existing local admission.
        provider = FakeProvider(self.plan)
        smoke.run(self.plan, self.out, owners=self.owners, method_factory=provider.factory,
                  resolve=provider.resolve, wait=provider.wait)
        changed = deepcopy(self.plan)
        changed["configuration"]["policy"]["max_output_tokens"] -= 1
        with self.assertRaises(HarnessError):
            smoke.run(changed, self.out, owners=self.owners, method_factory=provider.factory,
                      resolve=provider.resolve, wait=provider.wait)

    def test_lost_remote_grant_after_local_effects_cannot_be_recreated(self):
        provider = FakeProvider(self.plan)
        self.run_fake(provider)
        key = smoke.FENCE_PREFIX + self.plan["run_id"]
        del self.owners.values[key]
        before = {name: len(method.calls) for name, method in provider.methods.items()}
        with self.assertRaises(HarnessError):
            self.run_fake(provider)
        self.assertEqual(before, {name: len(method.calls) for name, method in provider.methods.items()})

    def test_cloned_run_admission_before_effects_allows_only_one_process_to_spend_caps(self):
        provider_a, provider_b = FakeProvider(self.plan), FakeProvider(self.plan)
        out_a = self.out
        out_b = self.out.parent / "cloned-run-journal"
        smoke._safe_directory(out_a)
        smoke._claim(self.plan, out_a, self.owners)
        shutil.copytree(out_a, out_b)

        smoke.run(self.plan, out_a, owners=self.owners, method_factory=provider_a.factory,
                  resolve=provider_a.resolve, wait=provider_a.wait)
        with self.assertRaises(HarnessError):
            smoke.run(self.plan, out_b, owners=self.owners, method_factory=provider_b.factory,
                      resolve=provider_b.resolve, wait=provider_b.wait)
        self.assertEqual(len(provider_a.methods["inspect_runtime"].calls), 1)
        self.assertEqual(len(provider_a.methods["generate"].calls), 1)
        self.assertEqual(provider_b.methods["inspect_runtime"].calls, [])
        self.assertEqual(provider_b.methods["generate"].calls, [])

    def test_cloned_effect_admission_without_call_id_cannot_retry_spawn(self):
        provider_a = FakeProvider(self.plan, errors={"runtime": RuntimeError("lost spawn result")})
        with self.assertRaises(RuntimeError):
            self.run_fake(provider_a)
        clone = self.out.parent / "cloned-effect-journal"
        shutil.copytree(self.out, clone)

        provider_b = FakeProvider(self.plan)
        with self.assertRaises(HarnessError):
            smoke.run(self.plan, clone, owners=self.owners, method_factory=provider_b.factory,
                      resolve=provider_b.resolve, wait=provider_b.wait)
        self.assertEqual(len(provider_a.methods["inspect_runtime"].calls), 1)
        self.assertEqual(provider_b.methods["inspect_runtime"].calls, [])
        self.assertEqual(provider_b.methods["generate"].calls, [])

    def test_uncertain_effect_fence_put_cannot_authorize_spawn_or_resume(self):
        key = smoke.FENCE_PREFIX + self.plan["run_id"] + ":effect:runtime"
        self.owners.raise_after_put.add(key)
        provider = FakeProvider(self.plan)
        with self.assertRaises(TimeoutError):
            self.run_fake(provider)
        self.assertIn(key, self.owners.values)  # Durable remote put, lost acknowledgement.
        self.assertEqual(provider.methods["inspect_runtime"].calls, [])
        with self.assertRaises(HarnessError):
            self.run_fake(provider)
        self.assertEqual(provider.methods["inspect_runtime"].calls, [])
        self.assertEqual(provider.methods["generate"].calls, [])

    def test_missing_or_tampered_per_effect_fence_blocks_collection(self):
        for mutation in ("remove", "tamper"):
            with self.subTest(mutation=mutation):
                out = self.out / mutation
                owners = Owners()
                provider = FakeProvider(self.plan)
                smoke.run(self.plan, out, owners=owners, method_factory=provider.factory,
                          resolve=provider.resolve, wait=provider.wait)
                key = smoke.FENCE_PREFIX + self.plan["run_id"] + ":effect:runtime"
                if mutation == "remove":
                    del owners.values[key]
                else:
                    owners.values[key]["claim_nonce"] = "0" * 32
                before = {name: len(method.calls) for name, method in provider.methods.items()}
                with self.assertRaises(HarnessError):
                    smoke.run(self.plan, out, owners=owners, method_factory=provider.factory,
                              resolve=provider.resolve, wait=provider.wait)
                self.assertEqual(before, {name: len(method.calls) for name, method in provider.methods.items()})

    def test_plan_rejects_unbounded_or_semantic_claim_packets(self):
        bad = deepcopy(self.plan)
        bad["max_generation_calls"] = 2
        with self.assertRaises(HarnessError):
            smoke.validate_plan(bad)
        bad = deepcopy(self.plan)
        bad["probes"][0]["semantic_claim"] = True
        with self.assertRaises(HarnessError):
            smoke.validate_plan(bad)


if __name__ == "__main__":
    unittest.main()
