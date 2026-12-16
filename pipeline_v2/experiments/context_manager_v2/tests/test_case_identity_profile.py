"""Independent contract tests for host-only case identity profiles.

Fixtures here are synthetic development sources, never evaluation/gold data.
"""
from dataclasses import FrozenInstanceError, replace
from copy import deepcopy
from hashlib import sha256
import json
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.experiments.context_manager_v2 import case_identity_profile as cip
from pipeline_v2.experiments.context_manager_v2.whole_case_source_index import build_index
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.agent_harness import RunIdentity
from pipeline_v2.tests.test_m6_adaptive import Tools


def profile(raw, *, case_id="012345.txt", role="query case", version="fixture-v1", index=None):
    return cip.build_profile(case_id, role, version, sha256(raw).hexdigest(), raw, index=index)


def field(profile_, name):
    return profile_.field(name)


class CaseIdentityProfileTests(unittest.TestCase):
    def test_explicit_header_identity_and_utf8_provenance_resolve_exact_source(self):
        raw = ("Cour d'appel de Paris\nArrêt du 12 mars 2020\n".encode() +
               "Élodie Martin, présidente\nPourvoi n° 19-12.345\n".encode() +
               b"\nLe tribunal rejette le recours.\n")
        p = profile(raw)
        for name in ("case_name", "decision_date", "decision_year", "court", "judges",
                     "neutral_citation", "reporter_citations"):
            self.assertIn(field(p, name).check_level, {"partially_checked", "checked"}, name)
        date_values = field(p, "decision_date").values
        self.assertTrue(date_values)
        for value in date_values:
            a, b = value.span_bytes
            self.assertEqual(raw[a:b].decode("utf-8"), value.raw_text)
            self.assertEqual(cip.resolve_ref(p, value.ref, raw), value.raw_text)
        self.assertIn("2020", [v.value for v in field(p, "decision_year").values])

    def test_p1_is_unchecked_and_role_is_preserved(self):
        raw = b"Supreme Court\nDecision of 2020-01-02\n\nOpinion.\n"
        p = profile(raw, role="candidate case", case_id="987654.txt")
        self.assertEqual(p.source_role, "candidate case")
        self.assertEqual(p.case_id, "987654.txt")
        for name in ("docket_number", "parties", "case_aliases", "judgment_author",
                     "language", "decision_type"):
            self.assertEqual(field(p, name).check_level, "unchecked", name)

    def test_conflicting_decision_dates_preserve_both_provenanced_values(self):
        raw = (b"Court of Appeal\nDecision date: 2020-01-02\n"
               b"Judgment date: 2020-02-03\n\nReasons.\n")
        p = profile(raw)
        values = field(p, "decision_date").values
        dates = {v.value for v in values}
        self.assertTrue({"2020-01-02", "2020-02-03"}.issubset(dates))
        self.assertEqual(field(p, "decision_date").status, "conflicting")
        self.assertTrue(all(v.ref and v.span_bytes[0] < v.span_bytes[1] for v in values))

    def test_administrative_dates_and_cited_case_citations_do_not_become_identity(self):
        raw = (b"Supreme Court\n\nFiled: 2019-01-01\nHearing: 2019-02-03\n"
               b"The court follows Smith v Jones [2018] UKSC 12.\n"
               b"Counsel submits that Doe [2017] 3 SCR 99 applies.\n")
        p = profile(raw)
        self.assertNotIn("2019-01-01", [v.value for v in field(p, "decision_date").values])
        self.assertNotIn("2019-02-03", [v.value for v in field(p, "decision_date").values])
        self.assertNotIn("[2018] UKSC 12", [v.value for v in field(p, "reporter_citations").values])
        self.assertNotIn("[2017] 3 SCR 99", [v.value for v in field(p, "reporter_citations").values])

    def test_suppression_is_field_scoped_and_does_not_restore_hidden_names(self):
        raw = (b"Court of Appeal\nDecision date: 2021-06-07\n"
               b"Case name: <NAME_SUPPRESSED> v <NAME_SUPPRESSED>\n")
        p = profile(raw)
        name = field(p, "case_name")
        self.assertEqual(name.status, "suppressed")
        self.assertTrue(name.values[0].raw_text.startswith("<NAME_SUPPRESSED>"))
        self.assertEqual(field(p, "parties").check_level, "unchecked")

    def test_nested_and_party_citations_are_not_own_reporter_citations(self):
        raw = (b"Court of Appeal\nDecision date: 2022-03-04\n\n"
               b"The court said, 'In Brown [2010] UKSC 5, the court noted \"Green [2009] EWCA Civ 2\".'\n"
               b"The appellant submits Smith [2017] UKSC 12.\n")
        p = profile(raw)
        cited = [v.value for v in field(p, "reporter_citations").values]
        self.assertNotIn("[2010] UKSC 5", cited)
        self.assertNotIn("[2009] EWCA Civ 2", cited)
        self.assertNotIn("[2017] UKSC 12", cited)

    def test_leading_unmarked_preamble_footnote_and_signature_are_not_false_identity(self):
        raw = (b"IN THE MATTER OF AN APPLICATION\n"
               b"[1] This is a procedural history, not the case caption.\n"
               b"Signed: A. Judge\n\nThe court orders a rehearing.\n"
               b"\n[1] Smith v Jones [2011] UKSC 4, cited for background.\n")
        p = profile(raw)
        self.assertNotIn("A. Judge", [v.value for v in field(p, "judges").values])
        self.assertNotIn("[2011] UKSC 4", [v.value for v in field(p, "reporter_citations").values])
        self.assertNotEqual(field(p, "case_name").status, "explicit")

    def test_french_english_bilingual_sources_preserve_multiple_judges(self):
        french = ("Court: Cour d'appel\nDate de décision: 2021-04-08\n"
                  "Juges: Mme Claire Dubois, présidente; M. Jean Noël, conseiller\n\n"
                  "La cour confirme le jugement.\n").encode("utf-8")
        bilingual = (b"Court: Court of Appeal / Cour d'appel\nDecision date: 2023-05-06\n"
                     b"Before / Devant: Justice Alex Lee; Justice Marie Roy\n\nReasons / Motifs\n")
        for raw in (french, bilingual):
            p = profile(raw)
            self.assertTrue(field(p, "court").values)
            self.assertTrue(field(p, "decision_date").values)
            self.assertGreaterEqual(len(field(p, "judges").values), 1)

    def test_index_reuse_determinism_and_profile_immutability(self):
        raw = b"High Court\nDecision date: 2024-02-03\n\nReasons.\n"
        idx = build_index("012345.txt", "fixture-v1", sha256(raw).hexdigest(), raw)
        p1 = profile(raw, index=idx)
        p2 = profile(raw, index=idx)
        self.assertEqual(p1.to_dict(), p2.to_dict())
        self.assertEqual(idx.raw_bytes, raw)
        with self.assertRaises((FrozenInstanceError, AttributeError, TypeError)):
            p1.source_role = "candidate case"
        view = p1.to_dict()
        self.assertNotIn("whole_case_source_index", json.dumps(view))
        self.assertNotIn("raw_bytes", view)

    def test_empty_source_is_unknown_and_host_profile_keeps_hash(self):
        raw = b""
        p = profile(raw)
        self.assertEqual(p.source_hash, sha256(raw).hexdigest())
        self.assertEqual(field(p, "decision_date").status, "unknown")
        self.assertTrue(all(field(p, n).check_level in {"checked", "partially_checked", "unchecked"}
                            for n in ("case_name", "decision_date", "court", "judges")))

    def test_wrong_hash_version_role_and_case_identity_fail_closed(self):
        raw = b"Court\nDecision date: 2020-01-02\n"
        kwargs = dict(case_id="012345.txt", role="query case", version="fixture-v1",
                      expected_hash=sha256(raw).hexdigest(), raw=raw)
        for change in ({"expected_hash": "0" * 64}, {"version": ""}, {"role": "candidate"}):
            bad = dict(kwargs); bad.update(change)
            with self.subTest(change=change), self.assertRaises((ValueError, TypeError)):
                cip.build_profile(bad["case_id"], bad["role"], bad["version"],
                                  bad["expected_hash"], bad["raw"])
        invalid_utf8 = b"Court: Federal Court\nDate de d\xe9cision: \xff\n"
        with self.assertRaises((ValueError, UnicodeDecodeError)):
            cip.build_profile("012345.txt", "query case", "fixture-v1",
                              sha256(invalid_utf8).hexdigest(), invalid_utf8)

    def test_wrong_index_source_and_tampered_or_mid_utf8_refs_are_rejected(self):
        raw = "Cour d'appel\nDate de décision: 2020-01-02\nÉté\n".encode()
        other = b"Different source\n"
        idx = build_index("012345.txt", "fixture-v1", sha256(other).hexdigest(), other)
        with self.assertRaises((ValueError, TypeError)):
            profile(raw, index=idx)
        p = profile(raw)
        value = field(p, "decision_date").values[0]
        with self.assertRaises(ValueError):
            cip.resolve_ref(p, value.ref + "tampered", raw)
        # The first byte of É is followed by a continuation byte; that offset is invalid.
        continuation = raw.index("Été".encode()) + 1
        fake = replace(value, span_bytes=(continuation, continuation + 1), ref=value.ref)
        forged = replace(p, fields=tuple(replace(f, values=(fake,)) if f.name == "decision_date" else f
                                         for f in p.fields))
        with self.assertRaises(ValueError):
            cip.validate_profile(forged, raw)

    def test_validator_rejects_forged_statuses_and_orphan_year_evidence(self):
        raw = b"Court: Federal Court\nDecision date: 2020-01-02\n"
        p = profile(raw)
        date_field = field(p, "decision_date")
        forged_date = replace(date_field, status="unknown", values=())
        forged = replace(p, fields=tuple(forged_date if f.name == "decision_date" else f for f in p.fields))
        with self.assertRaises(ValueError):
            cip.validate_profile(forged, raw)
        inferred_raw = b"Federal Court\nJanuary 2, 2020\n"
        inferred = profile(inferred_raw)
        inferred_date = field(inferred, "decision_date")
        self.assertEqual(inferred_date.values[0].status, "inferred")
        forged_item = replace(inferred_date.values[0], status="explicit")
        forged_field = replace(inferred_date, status="explicit", values=(forged_item,))
        forged = replace(inferred, fields=tuple(forged_field if f.name == "decision_date" else f
                                                for f in inferred.fields))
        with self.assertRaises(ValueError):
            cip.validate_profile(forged, inferred_raw)
        p1 = field(p, "parties")
        forged_p1 = replace(p1, status="explicit", check_level="checked", values=date_field.values)
        forged = replace(p, fields=tuple(forged_p1 if f.name == "parties" else f for f in p.fields))
        with self.assertRaises(ValueError):
            cip.validate_profile(forged, raw)
        year = field(p, "decision_year")
        orphan_value = replace(year.values[0], ref=year.values[0].ref + "orphan")
        forged_year = replace(year, values=(orphan_value,))
        forged = replace(p, fields=tuple(forged_year if f.name == "decision_year" else f for f in p.fields))
        with self.assertRaises(ValueError):
            cip.validate_profile(forged, raw)

    def test_quoted_multiline_header_facts_are_not_case_identity(self):
        raw = (b"Federal Court\n\xe2\x80\x9c\nDecision date: May 4, 2010\n"
               b"Court: Supreme Court of Canada\n\xe2\x80\x9d\n[1] cited excerpt\n")
        p = profile(raw)
        self.assertEqual(field(p, "decision_date").values, ())
        courts = field(p, "court").values
        self.assertEqual([v.value for v in courts], ["Federal Court"])

    def test_appealed_decision_header_is_not_misattributed_to_own_case(self):
        raw = (b"Federal Court\r\nOn appeal from the Federal Court of Appeal\r\n"
               b"Date of judgment: June 2, 2007\r\n[1]\r\nReasons in current case.\r\n")
        p = profile(raw)
        self.assertEqual(field(p, "decision_date").values, ())

    def test_unlabelled_english_date_with_sentence_period_is_preserved_as_hypothesis(self):
        raw = b"Federal Court\r\nNovember 10, 2010.\r\n[1]\r\nBody.\r\n"
        p = profile(raw)
        values = field(p, "decision_date").values
        self.assertEqual(len(values), 1)
        self.assertEqual(values[0].value, "2010-11-10")
        self.assertEqual(values[0].status, "inferred")

    def test_statute_title_is_not_misclassified_as_suppressed_case_name(self):
        sources = (
            b"Federal Court\nSummary:\nStatutes Noticed:\nImmigration Act, R.S.C. 1985, c. I-2 <FRAGMENT_SUPPRESSED>\n[1]\nBody.\n",
            b"Federal Court\nImmigration Act, R.S.C. 1985, c. I-2 <FRAGMENT_SUPPRESSED>\n[1]\nBody.\n",
        )
        for raw in sources:
            with self.subTest(raw=raw):
                p = profile(raw)
                self.assertEqual(field(p, "case_name").status, "unknown")
                self.assertEqual(field(p, "case_name").values, ())

    def test_host_extraction_does_not_change_actual_engine_prepare_payload(self):
        with TemporaryDirectory() as directory:
            tools = Tools()
            identity = RunIdentity("cm23", "A", tools.a.source_hash, "c", "i", "p", "m", "p", "t", "z")
            raw_by_case = {"A": tools.a.text.encode(), "B": tools.b.text.encode()}
            engine = Engine(directory, identity=identity, tools=tools,
                            count_tokens=lambda body: len(body) // 6 + 100,
                            raw_reader=lambda case: raw_by_case[case], counter_binding="fixture-count-v1")
            before = deepcopy(engine.prepare(admit=False)["payload"])
            query_raw = raw_by_case["A"]
            host_profile = cip.build_profile("012345.txt", "query case", "fixture-v1",
                                             sha256(query_raw).hexdigest(), query_raw)
            cip.validate_profile(host_profile, query_raw)
            after = engine.prepare(admit=False)["payload"]
            self.assertEqual(before, after)
            self.assertNotIn("case_identity_profile", json.dumps(after))
            self.assertNotIn(host_profile.source_hash, json.dumps(after))


if __name__ == "__main__":
    unittest.main()
