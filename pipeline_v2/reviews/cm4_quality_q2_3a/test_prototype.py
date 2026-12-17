"""Independent synthetic contract, leakage, binding, and utility regression tests."""
import json
import unittest
from tempfile import TemporaryDirectory
from dataclasses import replace, fields as dataclass_fields
from hashlib import sha256

from pipeline_v2.experiments.context_manager_v2.case_identity_profile import (
    build_profile, EXTRACTOR_VERSION,
)
from .fixtures import UTILITY_CASES
from .prototype import (
    EligibilityPolicy, ModelField, ModelProfile, ModelValue, PROFILE_EXPLICIT,
    PROFILE_NONE, PROFILE_SELECTIVE, PROFILE_UNCERTAINTY, SelectionContext,
    SourceBinding, model_object, project_profile, render, shared_context,
)
from .fixture_adapter import make_fixture, make_actual_pending_engine
from .offline_adapter import SECTION, build_visibility, fit_prepared, offline_prepare


def source_profile(raw, role="candidate case", case_id="000041.txt", version="source-v1"):
    digest = sha256(raw).hexdigest()
    host = build_profile(case_id, role, version, digest, raw)
    binding = SourceBinding(case_id, role, version, digest)
    return host, binding


def poison_host(host, canaries):
    def mark(label):
        key = f"HOST_META_KEY_{label}_A917"
        value = f"HOST_META_VALUE_{label}_C204"
        canaries["host_keys"].add(key)
        canaries["host_values"].add(value)
        return key, value

    key, value = mark("PROFILE")
    poisoned = replace(host)
    object.__setattr__(poisoned, key, value)
    canaries["host_keys"].add("HOST_META_NESTED_KEY_51DF")
    canaries["host_values"].add("HOST_META_NESTED_VALUE_E811")
    fields = []
    for field in poisoned.fields:
        changed = replace(field)
        if changed.values:
            fkey, fvalue = mark("FIELD_" + field.name)
            values = []
            for index, item in enumerate(changed.values):
                vkey, vvalue = mark(f"VALUE_{field.name}_{index}")
                values.append(replace(item, reason={vkey: {"HOST_META_REASON_KEY_2D51": vvalue}}))
                canaries["host_keys"].add("HOST_META_REASON_KEY_2D51")
            changed = replace(changed, values=tuple(values))
            object.__setattr__(changed, fkey, {"HOST_META_INNER_KEY_83A2": fvalue})
            canaries["host_keys"].add("HOST_META_INNER_KEY_83A2")
        fkey, fvalue = mark("AUX_FIELD_" + field.name)
        object.__setattr__(changed, fkey, {"HOST_META_AUX_KEY_83B1": fvalue})
        canaries["host_keys"].add("HOST_META_AUX_KEY_83B1")
        object.__setattr__(changed, "cache_metadata", {"HOST_META_CACHE_KEY_47A0": fvalue})
        object.__setattr__(changed, "timestamps", {"HOST_META_TIMESTAMP_KEY_5D31": value})
        canaries["host_keys"].update(("HOST_META_CACHE_KEY_47A0", "HOST_META_TIMESTAMP_KEY_5D31"))
        fields.append(changed)
    poisoned = replace(poisoned, fields=tuple(fields))
    # dataclasses.replace copies declared fields only; attach unknown host-only
    # attributes after the final reconstruction so the test really carries them.
    object.__setattr__(poisoned, key, value)
    object.__setattr__(poisoned, "unknown_nested", {"HOST_META_NESTED_KEY_51DF": "HOST_META_NESTED_VALUE_E811"})
    object.__setattr__(poisoned, "provenance", {"HOST_META_PROVENANCE_KEY_27AF": "HOST_META_PROVENANCE_VALUE_A9C1"})
    object.__setattr__(poisoned, "internal_id_mappings", {"HOST_META_IDMAP_KEY_5C34": "HOST_META_IDMAP_VALUE_188B"})
    object.__setattr__(poisoned, "technical_confidence", {"HOST_META_TECHCONF_KEY_604E": "HOST_META_TECHCONF_VALUE_D132"})
    for host_key, host_value in (("HOST_META_PROVENANCE_KEY_27AF", "HOST_META_PROVENANCE_VALUE_A9C1"),
                                 ("HOST_META_IDMAP_KEY_5C34", "HOST_META_IDMAP_VALUE_188B"),
                                 ("HOST_META_TECHCONF_KEY_604E", "HOST_META_TECHCONF_VALUE_D132")):
        canaries["host_keys"].add(host_key)
        canaries["host_values"].add(host_value)
    for field in poisoned.fields:
        object.__setattr__(field, "debug", {"HOST_META_DEBUG_KEY_1A38": "HOST_META_DEBUG_VALUE_3B2F"})
        canaries["host_keys"].add("HOST_META_DEBUG_KEY_1A38")
        canaries["host_values"].add("HOST_META_DEBUG_VALUE_3B2F")
        for item in field.values:
            object.__setattr__(item, "confidence", "HOST_META_CONFIDENCE_VALUE_7D04")
            canaries["host_values"].add("HOST_META_CONFIDENCE_VALUE_7D04")
    return poisoned


def host_object_text(host):
    return repr((vars(host), tuple((vars(field), tuple(vars(value) for value in field.values))
                                   for field in host.fields)))


class ProjectionTests(unittest.TestCase):
    def test_none_is_disabled(self):
        host, binding = source_profile(b"R. v. Sentinel\n2020-01-02\nFederal Court\n")
        self.assertEqual(project_profile(host, b"R. v. Sentinel\n2020-01-02\nFederal Court\n", binding).reason,
                         "disabled")

    def test_binding_rejects_wrong_role_source_hash_and_version(self):
        raw = b"R. v. Sentinel\n2020-01-02\nFederal Court\n"
        host, binding = source_profile(raw)
        for bad in (replace(binding, source_role="query case"),
                    replace(binding, case_id="000042.txt"),
                    replace(binding, source_hash="0" * 64),
                    replace(binding, source_version="stale")):
            with self.subTest(bad=bad):
                self.assertEqual(project_profile(host, raw, bad, PROFILE_UNCERTAINTY).reason,
                                 "validation_failed")

    def test_profile_allowlist_excludes_host_sentinels_in_keys_and_values(self):
        raw = (b"R. v. Public\n2020-01-02\nFederal Court\n"
               b"HOST_VALUE_SOURCE_HASH_9D7A HOST_VALUE_INTERNAL_REF_61AC")
        host, binding = source_profile(raw)
        # Poison every level of the actual frozen host dataclasses. The unique
        # host key/value canaries must travel through the projection call.
        poison = {"host_keys": set(), "host_values": set()}
        host = poison_host(host, poison)
        encoded_host = host_object_text(host)
        for sentinel in poison["host_keys"] | poison["host_values"]:
            self.assertIn(sentinel, encoded_host)
        result = project_profile(host, raw, binding, PROFILE_UNCERTAINTY)
        serialized = render(result.dto)
        model_keys = json.dumps(model_object(result.dto), ensure_ascii=False)
        for text in (serialized, model_keys):
            for sentinel in poison["host_keys"] | poison["host_values"]:
                self.assertNotIn(sentinel, text)
        # Literal source text may coincidentally contain sentinel-like strings;
        # do not mutate the source to achieve the metadata leakage assertion.
        self.assertIn("HOST_VALUE_SOURCE_HASH_9D7A", raw.decode())

    def test_p1_policy_and_unknown_fields_cannot_enter_model(self):
        raw = b"R. v. Public\n2020-01-02\nFederal Court\n"
        host, binding = source_profile(raw)
        bad_policy = EligibilityPolicy(allowed_fields=("parties",))
        self.assertEqual(project_profile(host, raw, binding, PROFILE_UNCERTAINTY,
                                         policy=bad_policy).reason, "validation_failed")
        dto = ModelProfile("candidate case", (ModelField("unknown_HOST_KEY", (
            ModelValue("HOST_VALUE_UNKNOWN_FIELD", "explicit"),)),))
        with self.assertRaises(ValueError):
            model_object(dto)

    def test_selective_fallback_does_not_use_gold_or_values(self):
        raw = b"R. v. Public\n2020-01-02\nFederal Court\n"
        host, binding = source_profile(raw)
        fallback = project_profile(host, raw, binding, PROFILE_SELECTIVE)
        self.assertIsNotNone(fallback.dto)
        selective = project_profile(host, raw, binding, PROFILE_SELECTIVE,
                                    selection=SelectionContext(("court",)))
        self.assertTrue(all(field.name == "court" for field in selective.dto.fields))
        invalid = project_profile(host, raw, binding, PROFILE_SELECTIVE,
                                  selection=SelectionContext(("gold_verdict",)))
        self.assertEqual(invalid.reason, "validation_failed")
        self.assertIsNone(invalid.dto)

    def test_renderers_preserve_uncertainty_and_conflict(self):
        dto = ModelProfile("candidate case", (
            ModelField("decision_date", (ModelValue("2012-09-10", "inferred"),)),
            ModelField("court", (ModelValue("Federal Court", "explicit"),
                                  ModelValue("Federal Court of Appeal", "explicit")), True),
        ))
        for rendered in (render(dto), render(dto, "labelled"), render(dto, "summary")):
            self.assertIn("inferred", rendered)
            self.assertTrue("conflicting" in rendered or '"conflict":true' in rendered)
        with self.assertRaises(ValueError):
            shared_context(dto, None)

    def test_model_object_rejects_oversize_values_and_profiles_without_clipping(self):
        too_long_value = ModelProfile("candidate case", (
            ModelField("case_name", (ModelValue("x" * 257, "explicit"),)),))
        with self.assertRaises(ValueError):
            model_object(too_long_value)
        many_fields = ModelProfile("candidate case", tuple(
            ModelField("case_name", (ModelValue("x" * 256, "explicit"),)) for _ in range(9)))
        with self.assertRaises(ValueError):
            model_object(many_fields)

    def test_synthetic_utility_cases_are_not_verdicts_or_selector_inputs(self):
        self.assertGreaterEqual(len(UTILITY_CASES), 8)
        names = {case.name for case in UTILITY_CASES}
        self.assertTrue({"same-caption-different-year", "same-year-different-court",
                         "same-judge-different-case", "nested-citation-and-review-target",
                         "masked-party-name", "hearing-date-versus-decision-date",
                         "candidate-conflicting-identity",
                         "near-duplicate-candidates-with-counterevidence"}.issubset(names))
        for case in UTILITY_CASES:
            self.assertTrue(case.distinguishing_cues)
            self.assertEqual(set(case.candidates) & set(), set())
            self.assertFalse(any("gold" in cue.lower() or "verdict" in cue.lower()
                                 for cue in case.distinguishing_cues))

    def test_empty_host_profile_has_no_projection_or_compact_section(self):
        raw = b""
        host, binding = source_profile(raw)
        for variant in (PROFILE_EXPLICIT, PROFILE_UNCERTAINTY, PROFILE_SELECTIVE):
            with self.subTest(variant=variant):
                result = project_profile(host, raw, binding, variant)
                self.assertIsNone(result.dto)
                self.assertEqual(result.reason, "empty")
        self.assertEqual(shared_context(None, None), {})


class AdapterTests(unittest.TestCase):
    @staticmethod
    def _refreeze(engine, prepared, payload, *, revision=None, request_id=None):
        schema = prepared["manifest"]["schema"]
        wire, _, spec = engine.input_policy.prepare(
            payload, schema, max_payload_tokens=100000)
        rebound = json.loads(json.dumps(prepared))
        rebound["payload"] = wire
        rebound["manifest"]["cm_prompt_spec"] = spec
        if revision is not None:
            rebound["manifest"]["context"]["revision"] = revision
        if request_id is not None:
            rebound["manifest"]["request_id"] = request_id
        # Intentionally leave visibility proof unchanged to test stale-proof fail-closed behavior.
        return rebound

    def test_actual_formatter_selective_omits_proven_visible_fields(self):
        with TemporaryDirectory() as directory:
            engine, prepared, inputs = make_fixture(directory)
            result = fit_prepared(engine, prepared, inputs, PROFILE_SELECTIVE)
            self.assertEqual(result["reason"], "empty")
            self.assertEqual(result["payload"], prepared["payload"])
            self.assertEqual(result["provider_body"], __import__(
                "pipeline_v2.reviews.cm4_quality_q2_3a.offline_adapter", fromlist=["serialized_body"]
            ).serialized_body(engine.input_policy.transport, prepared["payload"],
                              prepared["manifest"]["schema"], prepared["manifest"]["cm_prompt_spec"]))
            self.assertNotIn(SECTION, result["payload"])

    def test_actual_formatter_adds_profile_without_changing_baseline_or_envelope(self):
        with TemporaryDirectory() as directory:
            engine, prepared, inputs = make_fixture(directory)
            baseline = json.loads(__import__(
                "pipeline_v2.reviews.cm4_quality_q2_3a.offline_adapter", fromlist=["serialized_body"]
            ).serialized_body(engine.input_policy.transport, prepared["payload"],
                              prepared["manifest"]["schema"], prepared["manifest"]["cm_prompt_spec"]))
            result = fit_prepared(engine, prepared, inputs, PROFILE_EXPLICIT)
            self.assertEqual(result["reason"], "selected")
            self.assertEqual(result["variant"], PROFILE_EXPLICIT)
            self.assertEqual(result["payload"].get(SECTION, {}).keys(), {"query case", "candidate case", "notice"})
            self.assertEqual(prepared["payload"], engine.prepare(admit=False)["payload"])
            body = json.loads(result["provider_body"])
            self.assertEqual({key: value for key, value in body.items() if key != "messages"},
                             {key: value for key, value in baseline.items() if key != "messages"})
            section = body["messages"][-1]["content"]
            compact_start = section.find('"compact_case_profiles"')
            self.assertGreaterEqual(compact_start, 0)
            messages = json.dumps(body["messages"], ensure_ascii=False)
            # Allow baseline evidence metadata (including span_bytes) to remain
            # in its existing contract; inspect only the new compact DTO.
            dto = result["payload"][SECTION]
            encoded_dto = json.dumps(dto, ensure_ascii=False)
            for forbidden in ("source_hash", "source_version", "extractor_version", "profile_version",
                              "raw_text", "span_bytes", "internal_ref", "host-profile-"):
                self.assertNotIn(forbidden, encoded_dto)
            self.assertIn("2024-03-14", messages)
            self.assertIn("2023-03-14", messages)
            self.assertIn("Justice Émile Roy", messages)

    def test_literal_source_sentinel_is_preserved_in_raw_dto_and_provider_body(self):
        literal = "HOST_LITERAL_SOURCE_CANARY_5C8E v. Agency"
        raw = (f"Court: Federal Court\nCase name: {literal}\nDecision date: 2023-03-14\n"
               "Judges: Justice Émile Roy\nNeutral citation: 2023 FCA 18\n[1] Reasons.\n").encode("utf-8")
        with TemporaryDirectory() as directory:
            engine, prepared, inputs = make_fixture(directory, candidate_raw=raw)
            original_bytes = inputs[1].raw
            result = fit_prepared(engine, prepared, inputs, PROFILE_EXPLICIT)
            self.assertEqual(result["reason"], "selected")
            self.assertIs(inputs[1].raw, original_bytes)
            self.assertEqual(inputs[1].raw, raw)
            self.assertIn(literal, json.dumps(result["payload"][SECTION], ensure_ascii=False))
            self.assertIn(literal, result["provider_body"].decode("utf-8"))

    def test_invalid_host_metadata_sentinels_force_profile_none(self):
        with TemporaryDirectory() as directory:
            engine, prepared, inputs = make_fixture(directory)
            adapter = __import__(
                "pipeline_v2.reviews.cm4_quality_q2_3a.offline_adapter", fromlist=["serialized_body"]
            )
            baseline = adapter.serialized_body(engine.input_policy.transport, prepared["payload"],
                                               prepared["manifest"]["schema"],
                                               prepared["manifest"]["cm_prompt_spec"])
            base = inputs[1]
            field = base.host.field("case_name")
            value = field.values[0]
            mutations = (
                ("source_hash", replace(base.host, source_hash="HOST_BAD_SOURCE_HASH_7A2D")),
                ("source_version", replace(base.host, source_version="HOST_BAD_SOURCE_VERSION_314F")),
                ("extractor_version", replace(base.host, extractor_version="HOST_BAD_EXTRACTOR_VERSION_904C")),
                ("profile_version", replace(base.host, profile_version="HOST_BAD_PROFILE_VERSION_D572")),
                ("raw_text", replace(base.host, fields=tuple(
                    replace(f, values=tuple(replace(v, raw_text="HOST_BAD_RAW_TEXT_8F43") if v is value else v
                                            for v in f.values)) if f.name == "case_name" else f
                    for f in base.host.fields))),
                ("span", replace(base.host, fields=tuple(
                    replace(f, values=tuple(replace(v, span_bytes=(0, 1)) if v is value else v
                                            for v in f.values)) if f.name == "case_name" else f
                    for f in base.host.fields))),
                ("ref", replace(base.host, fields=tuple(
                    replace(f, values=tuple(replace(v, ref="HOST_BAD_REF_61B4") if v is value else v
                                            for v in f.values)) if f.name == "case_name" else f
                    for f in base.host.fields))),
                ("method", replace(base.host, fields=tuple(
                    replace(f, values=tuple(replace(v, method="HOST_BAD_METHOD_5E8B") if v is value else v
                                            for v in f.values)) if f.name == "case_name" else f
                    for f in base.host.fields))),
                ("check_level", replace(base.host, fields=tuple(
                    replace(f, check_level="HOST_BAD_CHECK_LEVEL_194A") if f.name == "case_name" else f
                    for f in base.host.fields))),
            )
            for label, bad_host in mutations:
                with self.subTest(metadata=label):
                    altered_inputs = (inputs[0], replace(base, host=bad_host))
                    result = fit_prepared(engine, prepared, altered_inputs, PROFILE_EXPLICIT)
                    self.assertTrue(result["fallback"])
                    self.assertEqual(result["variant"], PROFILE_NONE)
                    self.assertEqual(result["provider_body"], baseline)
                    self.assertEqual(result["payload"], prepared["payload"])

    def test_wrong_candidate_binding_or_revision_falls_back_to_unmodified_wire(self):
        with TemporaryDirectory() as directory:
            engine, prepared, inputs = make_fixture(directory)
            wrong_candidate = replace(inputs[1], binding=replace(inputs[1].binding, case_id="999999.txt"))
            result = fit_prepared(engine, prepared, (inputs[0], wrong_candidate), PROFILE_EXPLICIT)
            self.assertTrue(result["fallback"])
            self.assertEqual(result["variant"], PROFILE_NONE)
            self.assertEqual(result["payload"], prepared["payload"])
            stale = json.loads(json.dumps(prepared))
            stale["manifest"]["review_evidence_visibility"]["revision"] = 99
            result = fit_prepared(engine, stale, inputs, PROFILE_SELECTIVE)
            self.assertTrue(result["fallback"])
            self.assertEqual(result["payload"], stale["payload"])

    def test_budget_failure_drops_profile_before_fallback_wire(self):
        with TemporaryDirectory() as directory:
            engine, prepared, inputs = make_fixture(directory, max_payload_tokens=1)
            result = fit_prepared(engine, prepared, inputs, PROFILE_EXPLICIT)
            self.assertTrue(result["fallback"])
            self.assertEqual(result["variant"], PROFILE_NONE)
            self.assertEqual(result["payload"], prepared["payload"])

    def test_final_fit_that_drops_required_excerpt_falls_back_to_exact_baseline_body(self):
        with TemporaryDirectory() as directory:
            engine, prepared, inputs = make_fixture(directory)
            adapter = __import__(
                "pipeline_v2.reviews.cm4_quality_q2_3a.offline_adapter", fromlist=["serialized_body"]
            )
            baseline = adapter.serialized_body(engine.input_policy.transport, prepared["payload"],
                                               prepared["manifest"]["schema"],
                                               prepared["manifest"]["cm_prompt_spec"])
            original_prepare = engine.input_policy.prepare
            calls = []

            def drop_excerpt_on_proposed_fit(payload, *args, **kwargs):
                calls.append(True)
                altered = json.loads(json.dumps(payload))
                altered["excerpts"] = altered["excerpts"][1:]
                return original_prepare(altered, *args, **kwargs)

            engine.input_policy.prepare = drop_excerpt_on_proposed_fit
            result = fit_prepared(engine, prepared, inputs, PROFILE_EXPLICIT)
            self.assertEqual(len(calls), 1)
            self.assertTrue(result["fallback"])
            self.assertEqual(result["variant"], PROFILE_NONE)
            self.assertEqual(result["payload"], prepared["payload"])
            self.assertEqual(result["provider_body"], baseline)

    def test_host_mutation_during_final_fit_fails_postfit_revalidation(self):
        with TemporaryDirectory() as directory:
            engine, prepared, inputs = make_fixture(directory)
            adapter = __import__(
                "pipeline_v2.reviews.cm4_quality_q2_3a.offline_adapter", fromlist=["serialized_body"]
            )
            baseline = adapter.serialized_body(engine.input_policy.transport, prepared["payload"],
                                               prepared["manifest"]["schema"],
                                               prepared["manifest"]["cm_prompt_spec"])
            original_prepare = engine.input_policy.prepare
            mutations = []

            def mutate_host_after_fit(payload, *args, **kwargs):
                fitted = original_prepare(payload, *args, **kwargs)
                if payload is not prepared["payload"]:
                    object.__setattr__(inputs[1].host, "profile_version", "stale-host-version")
                    mutations.append(True)
                return fitted

            engine.input_policy.prepare = mutate_host_after_fit
            result = fit_prepared(engine, prepared, inputs, PROFILE_EXPLICIT)
            self.assertEqual(mutations, [True])
            self.assertTrue(result["fallback"])
            self.assertEqual(result["variant"], PROFILE_NONE)
            self.assertEqual(result["payload"], prepared["payload"])
            self.assertEqual(result["provider_body"], baseline)

    def test_actual_pending_engine_is_nonadmitting_and_profile_none_is_exact_baseline(self):
        with TemporaryDirectory() as directory:
            engine = make_actual_pending_engine(directory)
            before = engine.prepare(admit=False)
            result = offline_prepare(engine)
            after = engine.prepare(admit=False)
            self.assertFalse(before["admitted"])
            self.assertEqual(result["payload"], before["payload"])
            self.assertEqual(result["provider_body"], __import__(
                "pipeline_v2.reviews.cm4_quality_q2_3a.offline_adapter", fromlist=["serialized_body"]
            ).serialized_body(engine.input_policy.transport, before["payload"], before["manifest"]["schema"],
                              before["manifest"]["cm_prompt_spec"]))
            self.assertEqual(before, after)

    def test_duplicate_source_observations_keep_distinct_refs_but_dedupe_model_value(self):
        raw = b"Court: Federal Court\nCourt: Federal Court\n[1] Reasons"
        host, binding = source_profile(raw)
        observations = host.field("court").values
        self.assertEqual(len(observations), 2)
        self.assertEqual(observations[0].value, observations[1].value)
        self.assertNotEqual(observations[0].ref, observations[1].ref)
        result = project_profile(host, raw, binding, PROFILE_UNCERTAINTY)
        self.assertIsNotNone(result.dto)
        court = next(field for field in result.dto.fields if field.name == "court")
        self.assertEqual(tuple(value.text for value in court.values), ("Federal Court",))

    def test_actual_suppressed_caption_is_omitted_or_kept_as_suppressed_literal(self):
        raw = (b"Case name: <NAME_SUPPRESSED> v <NAME_SUPPRESSED>\n"
               b"Court: Federal Court\n[1] Reasons")
        host, binding = source_profile(raw)
        explicit = project_profile(host, raw, binding, PROFILE_EXPLICIT)
        self.assertNotIn("case_name", {field.name for field in explicit.dto.fields})
        uncertain = project_profile(host, raw, binding, PROFILE_UNCERTAINTY)
        case_name = next(field for field in uncertain.dto.fields if field.name == "case_name")
        self.assertEqual(tuple((value.text, value.certainty) for value in case_name.values),
                         (("<NAME_SUPPRESSED> v <NAME_SUPPRESSED>", "suppressed"),))
        self.assertNotIn("invented", json.dumps(model_object(uncertain.dto), ensure_ascii=False).lower())

    def test_prompt_feedback_retry_and_recovery_variants_keep_wire_contract_and_do_not_leak_host_metadata(self):
        feedback_modes = (
            {"tool_repair": {"issue": "synthetic malformed tool args", "attempt": 1}},
            {"progress_warning": {"issue": "synthetic repeated action"}},
            {"batch_length_recovery": {"issue": "synthetic batch boundary"}},
            {"generation_repair": {"issue": "synthetic schema repair"}},
        )
        for feedback in feedback_modes:
            with self.subTest(feedback=feedback), TemporaryDirectory() as directory:
                engine, prepared, inputs = make_fixture(directory, feedback=feedback)
                canaries = {"host_keys": set(), "host_values": set()}
                poisoned = replace(inputs[1], host=poison_host(inputs[1].host, canaries))
                inputs = (inputs[0], poisoned)
                result = fit_prepared(engine, prepared, inputs, PROFILE_EXPLICIT)
                self.assertEqual(result["reason"], "selected")
                self.assertEqual(result["payload"]["last_action_feedback"], feedback)
                body = result["provider_body"].decode("utf-8")
                # Existing feedback/retry material remains in the actual request,
                # while internal-only sentinels do not appear in the new section.
                self.assertIn(next(iter(feedback)), body)
                self.assertTrue(canaries["host_keys"] and canaries["host_values"])
                self.assertTrue(all(s in host_object_text(poisoned.host)
                                    for s in canaries["host_keys"] | canaries["host_values"]))
                transmitted_surfaces = {
                    "full serialized provider body": body,
                    "detached wire payload": json.dumps(result["payload"], ensure_ascii=False, default=str),
                    "instructions": str(result["spec"].get("instructions", "")),
                    "tool schema": json.dumps(result["schema"], ensure_ascii=False, default=str),
                    "frozen prompt spec": json.dumps(result["spec"], ensure_ascii=False, default=str),
                }
                for surface, text in transmitted_surfaces.items():
                    for sentinel in canaries["host_keys"] | canaries["host_values"]:
                        with self.subTest(surface=surface, sentinel=sentinel):
                            self.assertNotIn(sentinel, text)
                # Known legacy evidence metadata remains present by contract;
                # poison canaries are distinct from its keys and values.
                self.assertIn("span_bytes", json.dumps(result["payload"], ensure_ascii=False))
                self.assertIn("return_to_candidates", body)
                self.assertIn("release_requested_evidence", body)

    def test_continuation_copy_with_new_request_revision_and_candidate_never_reuses_stale_visibility(self):
        with TemporaryDirectory() as directory:
            engine, prepared, inputs = make_fixture(directory)
            payload = json.loads(json.dumps(prepared["payload"]))
            payload["m6"]["cm_context"]["candidate_id"] = "777777.txt"
            continuation = self._refreeze(engine, prepared, payload, revision=2,
                                          request_id="continuation-request-new")
            continuation["manifest"]["context"]["candidate_id"] = "777777.txt"
            result = fit_prepared(engine, continuation, inputs, PROFILE_SELECTIVE)
            self.assertTrue(result["fallback"])
            self.assertEqual(result["payload"], continuation["payload"])
            self.assertEqual(build_visibility(inputs[1].host, inputs[1].raw, inputs[1].binding,
                                              continuation), frozenset())

    def test_stale_request_revision_hash_and_schema_visibility_proofs_never_suppress_fields(self):
        with TemporaryDirectory() as directory:
            engine, prepared, inputs = make_fixture(directory)
            mutations = (
                ("request_id", "old-request"),
                ("revision", 41),
                ("payload_sha256", "0" * 64),
                ("schema_sha256", "f" * 64),
            )
            for proof_key, value in mutations:
                for variant in (PROFILE_EXPLICIT, PROFILE_UNCERTAINTY, PROFILE_SELECTIVE):
                    with self.subTest(proof_key=proof_key, variant=variant):
                        stale = json.loads(json.dumps(prepared))
                        stale["manifest"]["review_evidence_visibility"][proof_key] = value
                        result = fit_prepared(engine, stale, inputs, variant)
                        self.assertTrue(result["fallback"])
                        self.assertEqual(result["payload"], stale["payload"])
                        self.assertEqual(build_visibility(inputs[1].host, inputs[1].raw,
                                                          inputs[1].binding, stale), frozenset())

    def test_visibility_requires_explicit_matching_source_version_on_canonical_row(self):
        with TemporaryDirectory() as directory:
            engine, prepared, inputs = make_fixture(directory)
            for mutation in ("missing", "stale"):
                with self.subTest(mutation=mutation):
                    altered = json.loads(json.dumps(prepared))
                    row = next(row for row in altered["manifest"]["excerpts"]
                               if row["case_id"] == inputs[1].binding.case_id)
                    if mutation == "missing":
                        row.pop("source_version")
                    else:
                        row["source_version"] = "old-source-version"
                    # The proof still binds request, revision, and wire bytes, but
                    # it cannot establish which source version the excerpt shows.
                    self.assertEqual(build_visibility(inputs[1].host, inputs[1].raw,
                                                      inputs[1].binding, altered), frozenset())
                    result = fit_prepared(engine, altered, inputs, PROFILE_SELECTIVE)
                    self.assertIn(SECTION, result["payload"])
                    fields = result["payload"][SECTION]["candidate case"]["fields"]
                    self.assertTrue(fields, "unproven source-version excerpt must not suppress profile fields")

    def test_visibility_binding_requires_actual_candidate_and_both_source_hashes(self):
        with TemporaryDirectory() as directory:
            engine, prepared, inputs = make_fixture(directory)
            cases = (("candidate", "candidate_id", "different.txt"),
                     ("candidate hash", "candidate_source_hash", "f" * 64))
            for label, key, value in cases:
                with self.subTest(binding=label):
                    altered = json.loads(json.dumps(prepared))
                    altered["manifest"]["review_evidence_visibility"]["binding"][key] = value
                    self.assertEqual(build_visibility(inputs[1].host, inputs[1].raw,
                                                      inputs[1].binding, altered), frozenset())
                    result = fit_prepared(engine, altered, inputs, PROFILE_SELECTIVE)
                    self.assertEqual(result["payload"], altered["payload"])

            altered = json.loads(json.dumps(prepared))
            altered["manifest"]["review_evidence_visibility"]["binding"]["query_source_hash"] = "0" * 64
            query_profile = inputs[0]
            self.assertEqual(build_visibility(query_profile.host, query_profile.raw,
                                              query_profile.binding, altered), frozenset())

    def test_candidate_change_refrozen_wire_with_old_proof_keeps_candidate_profile(self):
        with TemporaryDirectory() as directory:
            engine, prepared, inputs = make_fixture(directory)
            payload = json.loads(json.dumps(prepared["payload"]))
            payload["m6"]["cm_context"]["candidate_id"] = "777777.txt"
            changed = self._refreeze(engine, prepared, payload, revision=2,
                                     request_id="new-candidate-request")
            changed["manifest"]["context"]["candidate_id"] = "777777.txt"
            result = fit_prepared(engine, changed, inputs, PROFILE_SELECTIVE)
            self.assertTrue(result["fallback"])
            self.assertEqual(result["payload"], changed["payload"])
            self.assertEqual(build_visibility(inputs[1].host, inputs[1].raw,
                                              inputs[1].binding, changed), frozenset())


if __name__ == "__main__":
    unittest.main()
