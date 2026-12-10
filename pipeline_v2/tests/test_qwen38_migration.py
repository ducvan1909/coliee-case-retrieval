"""Offline regression coverage for the configured Qwen3.8 controller migration.

These tests exercise local profile resolution, tokenizer/accounting, helper
transport selection, deployment receipts, and the preserved 3.6 baseline. They
never contact Modal or Hugging Face.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
import tempfile
import unittest
from unittest.mock import patch

from pipeline_v2.configuration import (
    ConfigurationError, finalize, load_configuration, validate_binding,
)
from pipeline_v2.configuration import deployment as deployment_config
from pipeline_v2.agent_harness.contracts import TransportError
from pipeline_v2.agent_harness.modal_qwen import (
    ModalQwenTransport, ProfiledQwenTransport,
)
from pipeline_v2.experiments.cm4_modal_runtime import bundle

ROOT = Path(__file__).resolve().parents[2]
EXPECTED_MODEL = "Qwen/Qwen3.8-27B-FP8"
LEGACY_MODEL = "Qwen/Qwen3.6-27B-FP8"


def configured_snapshot():
    # Supply a temporary auth profile so tests never read or echo the user's
    # local .env and never require Modal credentials or SDK state.
    with tempfile.TemporaryDirectory() as temporary:
        env = Path(temporary) / ".env"
        env.write_text(
            "COLIEE_AUTH_MODE=sdk_profile\nMODAL_PROFILE=ducvan122006\n",
            encoding="utf-8",
        )
        cfg = load_configuration(ROOT, env_file=env, environ={})
        return cfg.snapshot(), cfg


def deployment_receipts(snapshot, *, workspace=None, function_prefix="fu-Test"):
    target = snapshot["target"]
    result = {}
    for role in ("controller", "embedding", "reranker", "cpu"):
        result[role] = {
            "workspace": workspace or target["workspace"],
            "environment": target["environment"],
            **target["apps"][role],
            "function_id": function_prefix + role,
            "source_sha256": "a" * 64,
        }
    return result


class Qwen38MigrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.snapshot, cls.configuration = configured_snapshot()
        cls.profile = cls.snapshot["models"]["controller"]

    def make_transport(self, profile=None):
        profile = self.profile if profile is None else profile
        tokenizer_dir = ROOT / profile["tokenizer_dir"]
        return ProfiledQwenTransport(
            tokenizer_dir,
            model_profile=profile,
            resources=self.snapshot["resources"],
            remote_factory=lambda: None,
            wait_seconds=None,
        )

    def test_current_profile_binds_account_model_and_exact_local_tokenizer_assets(self):
        target = self.snapshot["target"]
        profile = self.profile
        self.assertEqual(target["workspace"], "ducvan122006")
        self.assertEqual(target["environment"], "main")
        self.assertEqual(profile["model"], EXPECTED_MODEL)
        self.assertEqual(target["apps"]["controller"]["app"], profile["app"])
        self.assertRegex(profile["revision"], r"^[a-f0-9]{40}$")
        self.assertNotEqual(profile["model"], LEGACY_MODEL)
        self.assertEqual(profile["gpu"], "L40S")
        self.assertEqual(profile["context_tokens"], 12288)
        self.assertEqual(profile["output_tokens"], 1024)
        self.assertEqual(profile["serving"]["max_containers"], 1)
        self.assertEqual(profile["structured_outputs"]["backend"], "xgrammar")

        asset_dir = ROOT / profile["tokenizer_dir"]
        self.assertEqual(set(profile["assets"]), {"tokenizer.json", "chat_template.jinja"})
        for name, expected_hash in profile["assets"].items():
            self.assertRegex(expected_hash, r"^[a-f0-9]{64}$")
            self.assertEqual(sha256((asset_dir / name).read_bytes()).hexdigest(), expected_hash)

    def test_sdk_profile_is_explicitly_propagated_without_stale_tokens(self):
        with tempfile.TemporaryDirectory() as temporary:
            env = Path(temporary) / ".env"
            env.write_text(
                "COLIEE_AUTH_MODE=sdk_profile\nMODAL_PROFILE=ducvan122006\n",
                encoding="utf-8",
            )
            cfg = load_configuration(ROOT, env_file=env, environ={})
        child = cfg.environment({
            "MODAL_PROFILE": "old-profile",
            "MODAL_TOKEN_ID": "stale-id",
            "MODAL_TOKEN_SECRET": "stale-secret",
            "KEEP": "yes",
        })
        self.assertEqual(child["MODAL_PROFILE"], "ducvan122006")
        self.assertEqual(child["MODAL_ENVIRONMENT"], "main")
        self.assertEqual(child["KEEP"], "yes")
        self.assertNotIn("MODAL_TOKEN_ID", child)
        self.assertNotIn("MODAL_TOKEN_SECRET", child)

    def test_tokenizer_rendering_counting_and_frozen_request_use_38_assets(self):
        transport = self.make_transport()
        self.assertEqual(transport._model, EXPECTED_MODEL)
        self.assertEqual(transport._revision, self.profile["revision"])
        self.assertEqual(transport.tokenizer_fingerprint,
                         transport.tokenizer_fingerprint)
        payload = json.dumps({"query": "quotation attribution", "max_output_tokens": 64},
                             ensure_ascii=False, separators=(",", ":")).encode("utf-8")
        rendered = transport.render_prompt(payload)
        self.assertIn("quotation attribution", rendered)
        count = transport.count_tokens(payload)
        self.assertGreater(count, 0)
        spec = transport.freeze_request(payload, {"type": "object"}, profile_id="survey")
        self.assertEqual(spec["input_tokens"], count)
        self.assertEqual(spec["tokenizer_fingerprint"], transport.tokenizer_fingerprint)
        self.assertEqual(transport.verify_frozen_request(payload, {"type": "object"}, spec)[1], count)

    def test_configured_query_generation_uses_same_38_profile_and_rejects_target_drift(self):
        from pipeline_v2.experiments.cm4_modal_runtime import query_replay_generation as generation
        from pipeline_v2.experiments.cm4_modal_runtime.configured import target_of

        transport = generation.transport(ROOT, self.snapshot)
        self.assertIsInstance(transport, ProfiledQwenTransport)
        self.assertEqual(transport._model, EXPECTED_MODEL)
        snapshot=deepcopy(self.snapshot)
        snapshot['target']['function_ids']={role:'fu-test'+role for role in snapshot['target']['function_ids']}
        source='pipeline_v2/deployments/configured_controller/app.py'
        plan = {"configuration": snapshot, "execution_target": target_of(snapshot),
            'code':{source:'a'*64},'expected_structured_outputs_policy':{
                'config':snapshot['models']['controller']['structured_outputs'],
                'xgrammar_version':'0.1.33','deployment_source_sha256':'a'*64}}
        self.assertEqual(generation._configuration(plan)["models"]["controller"]["model"], EXPECTED_MODEL)
        plan["execution_target"] = deepcopy(plan["execution_target"])
        plan["execution_target"]["workspace"] = "different-workspace"
        with self.assertRaises(Exception):
            generation._configuration(plan)

    def test_explicit_incomplete_profile_or_missing_target_never_uses_legacy_endpoint(self):
        from pipeline_v2.agent_harness.contracts import HarnessError
        with self.assertRaisesRegex(HarnessError,'incomplete'):
            ProfiledQwenTransport(ROOT/self.profile['tokenizer_dir'],model_profile={'model':EXPECTED_MODEL})
        transport=ProfiledQwenTransport(ROOT/self.profile['tokenizer_dir'],model_profile=self.profile)
        with self.assertRaisesRegex(TransportError,'modal_profile_target_required'):
            transport._remote_factory()

    def test_configured_generation_with_actual_21_frozen_sources_restores_without_resend(self):
        from pipeline_v2.experiments.cm4_modal_runtime import query_replay as core,query_replay_generation as gen
        from pipeline_v2.experiments.cm4_modal_runtime.tests.test_query_replay_generation import part,FakeProvider,SOURCE
        if not(SOURCE/'restored/work/native/session/events.sqlite3').is_file():
            self.skipTest('Exact historical source export unavailable')
        snapshot=deepcopy(self.snapshot)
        snapshot['target']['function_ids']={role:'fu-test'+role for role in snapshot['target']['function_ids']}
        source='pipeline_v2/deployments/configured_controller/app.py'
        code={source:sha256((ROOT/source).read_bytes()).hexdigest()}
        decoder={'config':self.profile['structured_outputs'],'xgrammar_version':'0.1.33',
            'deployment_source_sha256':code[source]}
        import socket
        with tempfile.TemporaryDirectory(dir=ROOT/'cache')as directory,\
                patch.object(socket.socket,'connect',side_effect=AssertionError('No provider')):
            plan=core.prepare(ROOT,{'code':code},directory,part(),configuration=snapshot,
                structured_outputs_policy=decoder)
            class Provider(FakeProvider):
                object_id='fu-testcontroller'
                def __init__(self,plan):
                    super().__init__(plan);self.tx=gen.transport(ROOT,snapshot)
                def spawn(self,*args):
                    call=super().spawn(*args)
                    call.raw.update(model=self.tx._model,revision=self.tx._revision)
                    return call
            provider=Provider(plan)
            result=gen.run(ROOT,directory,plan,lambda _:None,method=provider,resolve=provider.resolve,wait=provider.wait)
            self.assertEqual(len(result['generations']),21)
            self.assertEqual(len(provider.calls),21)
            with patch.object(provider,'spawn',side_effect=AssertionError('No resend')):
                self.assertEqual(gen.run(ROOT,directory,plan,lambda _:None,
                    method=provider,resolve=provider.resolve,wait=provider.wait),result)
            bad=deepcopy(result['generations'])
            next(iter(bad.values()))['raw']['model']=LEGACY_MODEL
            with self.assertRaises(TransportError):gen.validate_complete(plan,bad)
            tampered=deepcopy(plan)
            tampered['expected_structured_outputs_policy']['deployment_source_sha256']='0'*64
            with self.assertRaises(Exception):gen.validate_complete(tampered,result['generations'])

    def test_all_controller_prompt_phases_share_the_frozen_38_tokenizer_and_model(self):
        from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
        policy=InputPolicy(self.make_transport(),catalog_profile='compact_catalog_v2',
            instruction_profile='phase_instructions_v1',citation_prompt_version='citation_v2',survey_completion_policy='model_controlled_v1',
            decision_contract='citation_v1')
        modes=[('source_survey','query',['assess_source_need'],'survey'),
            ('permit_selection','query',['search_cases_by_issue'],'retrieval'),
            ('candidate_list','results',['open_candidate_passages'],'retrieval'),
            ('candidate_review','assessment',['conclude_candidate','request_identity_check'],'retrieval'),
            ('identity_only','identity_check',['conclude_candidate'],'retrieval'),
            ('full','unknown',['repair'],'retrieval')]
        for expected,mode,tools,phase in modes:
            payload={'query_id':'053591.txt','max_output_tokens':1024,'available_tools':[
                {'name':n,'description':'fixture','parameters':{'type':'object','properties':{}}}for n in tools],
                'excerpts':[],'m6':{'cm_context':{'mode':mode},'source_survey':{
                    'policy':'model_controlled_v1','phase':phase}}}
            with self.subTest(phase=expected):
                rendered,tokens,frozen=policy.prepare(payload,{'type':'object'},max_payload_tokens=8500)
                self.assertEqual(frozen['profile_id'],expected)
                self.assertEqual(frozen['tokenizer_fingerprint'],policy.transport.tokenizer_fingerprint)
                self.assertEqual(policy.transport._model,EXPECTED_MODEL)
                self.assertGreater(tokens,0)

    def test_38_receipt_accepts_only_exact_model_revision_runtime_and_usage(self):
        transport = self.make_transport()
        result = {
            "text": "{}", "input_tokens": 23, "output_tokens": 2,
            "latency_seconds": 0.25, "finish_reason": "stop",
            "model": EXPECTED_MODEL, "revision": self.profile["revision"],
            "vllm_version": self.profile["vllm_version"], "gpu": "NVIDIA L40S",
        }
        reply = transport._model_reply(result, 23, 64, {})
        self.assertEqual(reply.action, "{}")
        for field, bad_value in (
            ("model", LEGACY_MODEL),
            ("revision", "0" * 40),
            ("vllm_version", "0.0.0"),
        ):
            bad = dict(result)
            bad[field] = bad_value
            with self.subTest(field=field), self.assertRaises(TransportError):
                transport._model_reply(bad, 23, 64, {})

    def test_38_exact_input_boundary_and_nonterminal_output_are_rejected(self):
        from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
        from pipeline_v2.agent_harness.contracts import HarnessError
        transport=self.make_transport();policy=InputPolicy(transport)
        schema={'type':'object'}
        def body(n):return {'query_id':'fixture.txt','max_output_tokens':1024,
            'available_tools':[],'excerpts':[],'padding':' word'*n}
        lo,hi=0,9000
        while lo<hi:
            mid=(lo+hi)//2
            _,count,_=policy.prepare(body(mid),schema,max_payload_tokens=20000)
            if count<8500:lo=mid+1
            else:hi=mid
        _,tokens,_=policy.prepare(body(lo),schema,max_payload_tokens=8500)
        self.assertEqual(tokens,8500)
        with self.assertRaises(HarnessError):policy.prepare(body(lo+1),schema,max_payload_tokens=8500)
        raw={'text':'{}','input_tokens':8500,'output_tokens':2,'latency_seconds':0.1,
            'model':self.profile['model'],'revision':self.profile['revision'],
            'vllm_version':self.profile['vllm_version'],'gpu':'L40S','finish_reason':'length'}
        with self.assertRaisesRegex(TransportError,'incomplete_generation'):
            transport._model_reply(raw,8500,1024,{})

    def test_unbound_ids_require_receipts_and_receipt_must_match_target(self):
        target = self.snapshot["target"]
        self.assertTrue(all(value is None for value in target["function_ids"].values()))
        with self.assertRaises(ConfigurationError):
            validate_binding(self.snapshot, {})
        wrong = deployment_receipts(self.snapshot, workspace="other-account")
        with self.assertRaisesRegex(ConfigurationError, "target mismatch"):
            validate_binding(self.snapshot, wrong)
        receipts = deployment_receipts(self.snapshot)
        bound = finalize(self.snapshot, receipts)
        self.assertFalse(bound["allow_provider_execution"])
        self.assertEqual(bound["configuration"]["target"]["function_ids"], {
            role: receipts[role]["function_id"]
            for role in ("controller", "embedding", "reranker", "cpu")
        })

    def test_alternate_workspace_cannot_reuse_current_receipts(self):
        alternate = deepcopy(self.snapshot)
        alternate["target"]["workspace"] = "alternate-workspace"
        receipts = deployment_receipts(self.snapshot)
        with self.assertRaisesRegex(ConfigurationError, "target mismatch"):
            validate_binding(alternate, receipts)
        self.assertEqual(finalize(alternate, deployment_receipts(alternate))["configuration"]["target"]["workspace"],
                         "alternate-workspace")

    def test_legacy_36_profile_and_receipt_contract_remain_unchanged(self):
        legacy_path = ROOT / "pipeline_v2/configs/models/controller-qwen36.json"
        legacy = json.loads(legacy_path.read_text(encoding="utf-8"))
        self.assertEqual(legacy["model"], LEGACY_MODEL)
        self.assertRegex(legacy["revision"], r"^[a-f0-9]{40}$")
        self.assertEqual(legacy["tokenizer_dir"], "cache/tokenizers/qwen36_27b_fp8")
        transport = self.make_transport(legacy)
        result = {
            "text": "{}", "input_tokens": 23, "output_tokens": 2,
            "latency_seconds": 0.25, "finish_reason": "stop",
            "model": legacy["model"], "revision": legacy["revision"],
            "vllm_version": legacy["vllm_version"], "gpu": "NVIDIA L40S",
        }
        self.assertEqual(transport._model_reply(result, 23, 64, {}).action, "{}")
        bad = dict(result, model=EXPECTED_MODEL)
        with self.assertRaises(TransportError):
            transport._model_reply(bad, 23, 64, {})

    def test_deployment_snapshot_is_local_and_hash_pinned(self):
        with tempfile.TemporaryDirectory() as temporary:
            path = deployment_config.freeze_deployment_snapshot(self.snapshot, temporary)
            loaded = deployment_config.read_deployment_snapshot(
                path, expected_sha256=self.configuration.fingerprint, environ={},
            )
            self.assertEqual(loaded["models"]["controller"]["model"], EXPECTED_MODEL)
            with self.assertRaises(ConfigurationError):
                deployment_config.read_deployment_snapshot(
                    path, expected_sha256="0" * 64, environ={},
                )

    def _bundle_fixture(self, root):
        # Construct only the directory skeleton selected_files requires. The
        # corpus/artifact contents are irrelevant to this tokenizer allowlist
        # test, so avoid scanning or copying the real training corpus.
        for relative in (
            "data/task1_train_files_2026/cases",
            "pipeline_v2/vendor/qwen3_embedding_4b_tokenizer",
            "cache/tokenizers/qwen36_27b_fp8",
            "cache/tokenizers/qwen38_27b_fp8",
            "cache/gw3", "cache/c3full",
            "pipeline_v2/artifacts/m0_20261105_v2",
            "pipeline_v2/artifacts/m1_20261105_v2",
            "pipeline_v2/artifacts/m2_navigation_20261106_v3",
            "pipeline_v2/artifacts/m2_passages_20261106_v1",
            "pipeline_v2/artifacts/m3_full_train_20261108_v1",
            "pipeline_v2/artifacts/m3_sparse_20261110_v1",
            "pipeline_v2/artifacts/m3_opt_v2_index_20261108_v1",
            "pipeline_v2/artifacts/m3_opt_v2_index_20261108_v1_runtime",
            "pipeline_v2/artifacts/m3_opt_v2_compat_20261108_v1",
            "pipeline_v2/artifacts/m3_full_search_runtime_v1",
        ):
            (root / relative).mkdir(parents=True, exist_ok=True)
        configs = root / "pipeline_v2/configs"
        for name in ("runtime", "models", "policies"):
            import shutil
            shutil.copytree(ROOT / "pipeline_v2/configs" / name, configs / name)
        # Tiny pinned assets exercise inventory independently of historical
        # tokenizer caches that may be absent on a restored checkout.
        for model_path in (configs / "models").glob("*.json"):
            controller = json.loads(model_path.read_text(encoding="utf-8"))
            if "assets" not in controller:
                continue
            destination = root / controller["tokenizer_dir"]
            destination.mkdir(parents=True, exist_ok=True)
            for filename in controller["assets"]:
                raw = (controller["model"] + "/" + filename).encode("utf-8")
                (destination / filename).write_bytes(raw)
                controller["assets"][filename] = sha256(raw).hexdigest()
            model_path.write_text(json.dumps(controller), encoding="utf-8")
        (root / "cache/tokenizers/qwen38_27b_fp8/unlisted.bin").write_bytes(b"exclude me")
        index_dir = root / "pipeline_v2/artifacts/m3_opt_v2_index_20261108_v1"
        (index_dir / "manifest.json").write_text(json.dumps({
            "upstream_fingerprints": {},
            "profile": {"baseline_run": "cache/c3full/baseline"},
        }), encoding="utf-8")

    def test_bundle_selection_adds_only_pinned_qwen38_assets(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._bundle_fixture(root)
            with patch("pipeline_v2.experiments.cm4_modal_runtime.source_closure.source_closure", return_value=set()):
                selected = set(bundle.selected_files(root))
            for filename in self.profile["assets"]:
                self.assertIn(f"{self.profile['tokenizer_dir']}/{filename}", selected)
            self.assertNotIn(f"{self.profile['tokenizer_dir']}/unlisted.bin", selected)

    def test_local_runtime_wrappers_resolve_configuration_tokenizer_assets(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._bundle_fixture(root)
            wrapped = {"pipeline_v2/configs/runtime/openrouter-local-full-case-recovery.json"}
            actual = bundle.configured_tokenizer_assets(root, wrapped)
            expected = bundle.configured_tokenizer_assets(root, {
                "pipeline_v2/configs/runtime/openrouter.json"})
            self.assertEqual(actual, expected)
            self.assertEqual(len(actual), 2)

    def test_layered_overlay_v2_allows_pinned_assets_but_v1_does_not(self):
        for filename in self.profile["assets"]:
            path = f"{self.profile['tokenizer_dir']}/{filename}"
            self.assertTrue(bundle.overlay_source_allowed(path, configuration=True))
            self.assertFalse(bundle.overlay_source_allowed(path, configuration=False))
        self.assertFalse(bundle.overlay_source_allowed(
            f"{self.profile['tokenizer_dir']}/unlisted.bin", configuration=True))

    def test_bundle_asset_inventory_rejects_declared_hash_mismatch_and_unsafe_path(self):
        with tempfile.TemporaryDirectory() as temporary:
            root = Path(temporary)
            self._bundle_fixture(root)
            runtime_profiles = {"pipeline_v2/configs/runtime/current.json"}
            before = bundle.configured_tokenizer_assets(root, runtime_profiles)
            self.assertEqual(set(before), {
                f"{self.profile['tokenizer_dir']}/tokenizer.json",
                f"{self.profile['tokenizer_dir']}/chat_template.jinja",
            })
            model_path = root / "pipeline_v2/configs/models/controller-qwen38.json"
            value = json.loads(model_path.read_text(encoding="utf-8"))
            value["assets"]["tokenizer.json"] = "0" * 64
            model_path.write_text(json.dumps(value), encoding="utf-8")
            with self.assertRaisesRegex(ValueError, "asset differs"):
                bundle.configured_tokenizer_assets(root, runtime_profiles)
            value["tokenizer_dir"] = "cache/tokenizers/../../outside"
            model_path.write_text(json.dumps(value), encoding="utf-8")
            with self.assertRaises(ValueError):
                bundle.configured_tokenizer_assets(root, runtime_profiles)


if __name__ == "__main__":
    unittest.main()
