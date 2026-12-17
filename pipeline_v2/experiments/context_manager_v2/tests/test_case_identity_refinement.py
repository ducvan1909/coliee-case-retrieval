"""Independent synthetic contracts for Q2.2b profile refinement.

All sources are invented fixtures; no corpus, reference set, or AG result is
embedded here. Expected source spans are UTF-8 byte slices, not character
offsets. Keep this fixture set fixed while production rules are iterated.
"""
from dataclasses import replace
from hashlib import sha256
import unittest

from pipeline_v2.experiments.context_manager_v2 import case_identity_profile as cip
from pipeline_v2.experiments.context_manager_v2.whole_case_source_index import build_index


FIXTURES = {
    # A masked party must not suppress the independently visible judge/date.
    "field_scoped_mask_crlf": (
        "Court of Appeal\r\n"
        "Decision date: 2024-03-14 <NAME_SUPPRESSED>\r\n"
        "Before: Justice Ana Ruiz <NAME_SUPPRESSED>\r\n"
        "Case name: <NAME_SUPPRESSED> v <NAME_SUPPRESSED>\r\n"
        "[1]\r\nReasons in the present matter.\r\n"
    ),
    # Equivalent caption/indexed-name forms, but retain their individual refs.
    "caption_aliases_unicode": (
        "Court: Cour d’appel\n"
        "Style of cause: État v. L’Étoile\n"
        "Indexed As: Etat v L'Etoile\n"
        "Nom de l’affaire: État c. L’Étoile\n"
        "Date de décision: 14 mars 2024\n"
        "[1]\nMotifs.\n"
    ),
    # EN/FR parallel citations and more than one reporter citation in header.
    "citation_header_bilingual": (
        "Court of Appeal / Cour d’appel\r\n"
        "Neutral citation / Référence neutre: 2022 ONCA 315 / 2022 ONCA 315\r\n"
        "Reported citations: [2022] O.J. No. 1234; (2022) 161 O.R. (3d) 10\r\n"
        "Docket: A-123-22\r\n"
        "[1]\r\nThe court cites Sample v Example [2019] SCC 8.\r\n"
    ),
    # A hearing date and a date of the appealed decision are not this decision.
    "date_roles_and_appeal": (
        "Federal Court\n"
        "Hearing: 2023-01-10\n"
        "Decision under review: 2022-11-04\n"
        "Signed: 2023-02-09\n"
        "Date of decision: 2023-02-08\n"
        "[1]\nReasons.\n"
    ),
    # A paragraph distinguishes present-panel judge from quoted writer, party,
    # clerk and signer; no value may be inferred from the signature alone.
    "first_paragraph_judges": (
        "Court: High Court\n"
        "[1] Before: Justice Noor Patel and Justice Émile Roy. "
        "As Justice Gray wrote in the quoted reasons, the claimant submits "
        "that the clerk, Jules Martin, recorded the hearing.\n"
        "Signed by: Registrar Quinn\n"
        "[2]\nJudgment delivered by Justice Patel.\n"
    ),
}


def source_bytes(name):
    return FIXTURES[name].encode("utf-8")


def source_spans(name, needle):
    """Frozen exact byte spans for every occurrence of a fixture anchor."""
    raw = source_bytes(name)
    needle_bytes = needle.encode("utf-8")
    spans, cursor = [], 0
    while True:
        start = raw.find(needle_bytes, cursor)
        if start < 0:
            return tuple(spans)
        spans.append((start, start + len(needle_bytes)))
        cursor = start + len(needle_bytes)


def make_profile(raw, *, role="query case", case_id="123456.txt", index=None):
    return cip.build_profile(case_id, role, "q22b-fixture-v1", sha256(raw).hexdigest(), raw,
                             index=index)


def values(profile, field):
    return profile.field(field).values


def assert_values_bind_to_source(test, profile, raw):
    for field in profile.fields:
        for value in field.values:
            start, end = value.span_bytes
            test.assertEqual(raw[start:end].decode("utf-8"), value.raw_text)
            test.assertEqual(cip.resolve_ref(profile, value.ref, raw), value.raw_text)


class CaseIdentityRefinementTests(unittest.TestCase):
    def test_fixtures_have_frozen_utf8_anchor_spans(self):
        expected = {
            ("field_scoped_mask_crlf", "Justice Ana Ruiz"): ((70, 86),),
            ("field_scoped_mask_crlf", "2024-03-14"): ((32, 42),),
            ("caption_aliases_unicode", "État v. L’Étoile"): ((38, 58),),
            ("citation_header_bilingual", "2022 ONCA 315"): ((73, 86), (89, 102)),
            ("date_roles_and_appeal", "2023-02-08"): ((105, 115),),
            ("first_paragraph_judges", "Justice Noor Patel"): ((30, 48),),
        }
        for (name, needle), spans in expected.items():
            with self.subTest(name=name, needle=needle):
                self.assertEqual(source_spans(name, needle), spans)

    def test_visible_fields_survive_adjacent_field_suppression_without_restoration(self):
        raw = source_bytes("field_scoped_mask_crlf")
        p = make_profile(raw)
        self.assertIn("2024-03-14", [v.value for v in values(p, "decision_date")])
        self.assertIn("Justice Ana Ruiz", [v.value for v in values(p, "judges")])
        self.assertEqual(p.field("case_name").status, "suppressed")
        self.assertNotIn("NAME_SUPPRESSED", [v.value for f in p.fields for v in f.values])
        assert_values_bind_to_source(self, p, raw)

    def test_partial_suppression_masks_never_emit_incomplete_identity_values(self):
        # These boundary probes are intentionally separate from FIXTURES: they
        # were added after group 1 and expose its unmasked-tail regression.
        probes = (
            ("visible prefix, hidden judge suffix",
             "Court of Appeal\nBefore: Justice Ana <NAME_SUPPRESSED>\n[1]\nBody.\n",
             "judges"),
            ("hidden judge prefix, visible suffix",
             "Court of Appeal\nBefore: <NAME_SUPPRESSED>thstein, J.\n[1]\nBody.\n",
             "judges"),
            ("citation number hidden",
             "Court of Appeal\nNeutral citation: 2024 FC <NUMBER_SUPPRESSED>\n[1]\nBody.\n",
             "neutral_citation"),
            ("decision day hidden",
             "Court of Appeal\nDecision date: 2024-03-<DAY_SUPPRESSED>\n[1]\nBody.\n",
             "decision_date"),
        )
        for label, text, field_name in probes:
            with self.subTest(label=label):
                raw = text.encode("utf-8")
                p = make_profile(raw)
                field = p.field(field_name)
                self.assertFalse(any(v.status == "explicit" for v in field.values))
                self.assertIn(field.status, {"suppressed", "unknown"})
                assert_values_bind_to_source(self, p, raw)

        # A complete, whitespace-delimited surname after a masked prefix is
        # independently visible and should retain the pre-Q2.2b correct gain.
        visible_raw = ("Court of Appeal\nBefore: <FRAGMENT_SUPPRESSED> Rothstein, J.\n"
                       "[1]\nBody.\n").encode("utf-8")
        visible_profile = make_profile(visible_raw)
        visible_judges = values(visible_profile, "judges")
        self.assertTrue(any(v.value == "Rothstein, J." and v.raw_text == "Rothstein, J."
                            for v in visible_judges))
        assert_values_bind_to_source(self, visible_profile, visible_raw)

    def test_caption_and_indexed_as_preserve_refs_without_false_conflict(self):
        raw = source_bytes("caption_aliases_unicode")
        p = make_profile(raw, role="candidate case", case_id="654321.txt")
        names = values(p, "case_name")
        self.assertGreaterEqual(len(names), 2)
        self.assertNotEqual(p.field("case_name").status, "conflicting")
        self.assertTrue(all(v.raw_text in ("État v. L’Étoile", "Etat v L'Etoile",
                                           "État c. L’Étoile") for v in names))
        self.assertEqual(p.source_role, "candidate case")
        assert_values_bind_to_source(self, p, raw)

    def test_header_citations_keep_parallel_and_multiple_reporters_not_body_citations(self):
        raw = source_bytes("citation_header_bilingual")
        p = make_profile(raw)
        neutral = values(p, "neutral_citation")
        reporter = values(p, "reporter_citations")
        self.assertTrue(neutral)
        self.assertTrue(reporter)
        self.assertFalse(any("SCC 8" in v.value for v in reporter))
        self.assertTrue(any("O.J." in v.value for v in reporter))
        self.assertTrue(any("O.R." in v.value for v in reporter))
        assert_values_bind_to_source(self, p, raw)

    def test_parallel_citation_occurrences_keep_refs_and_true_number_conflicts(self):
        parallel = ("Court of Appeal / Cour d’appel\n"
                    "Neutral citation / Référence neutre: 2024 ONCA 17 / 2024 ONCA 17\n"
                    "[1]\nReasons.\n").encode("utf-8")
        p = make_profile(parallel)
        parallel_values = values(p, "neutral_citation")
        self.assertEqual([v.value for v in parallel_values], ["2024 ONCA 17", "2024 ONCA 17"])
        self.assertEqual(len({v.ref for v in parallel_values}), 2)
        self.assertEqual(len({v.span_bytes for v in parallel_values}), 2)
        assert_values_bind_to_source(self, p, parallel)

        conflict = ("Court of Appeal / Cour d’appel\n"
                    "Neutral citation: 2024 ONCA 17\n"
                    "Référence neutre: 2024 ONCA 18\n"
                    "[1]\nReasons.\n").encode("utf-8")
        p = make_profile(conflict)
        conflict_values = values(p, "neutral_citation")
        self.assertEqual(p.field("neutral_citation").status, "conflicting")
        self.assertEqual({v.value for v in conflict_values}, {"2024 ONCA 17", "2024 ONCA 18"})
        assert_values_bind_to_source(self, p, conflict)

    def test_under_review_and_nested_quote_citations_are_not_self_identity(self):
        raw = ("Court of Appeal\n"
               "Decision under review: 2022 ONCA 222\n"
               "[1] The court quotes “Smith v Brown [2019] SCC 55.”\n"
               "[2]\nReasons.\n").encode("utf-8")
        p = make_profile(raw)
        self.assertEqual(values(p, "neutral_citation"), ())
        self.assertEqual(values(p, "reporter_citations"), ())
        self.assertEqual(p.field("docket_number").check_level, "unchecked")
        assert_values_bind_to_source(self, p, raw)

    def test_standalone_neutral_citation_formats_are_not_reporter_citations(self):
        for citation in ("2004 FC 645", "2024 FCA 12", "2024 ONCA 17", "2024 SCC 4"):
            with self.subTest(citation=citation):
                raw = ("Court of Appeal\n" + citation + "\n[1]\nReasons.\n").encode("utf-8")
                p = make_profile(raw)
                self.assertTrue(values(p, "neutral_citation"))
                self.assertEqual(values(p, "reporter_citations"), ())
                assert_values_bind_to_source(self, p, raw)

    def test_french_english_neutral_abbreviations_normalize_but_keep_each_raw_ref(self):
        raw = ("Cour fédérale / Federal Court\n"
               "Référence neutre: 2024 CF 580\n"
               "Neutral citation: 2024 FC 580\n"
               "[1]\nReasons.\n").encode("utf-8")
        p = make_profile(raw)
        citations = values(p, "neutral_citation")
        self.assertEqual(p.field("neutral_citation").status, "explicit")
        self.assertEqual([v.value for v in citations], ["2024 FC 580", "2024 FC 580"])
        self.assertEqual([v.raw_text for v in citations], ["2024 CF 580", "2024 FC 580"])
        self.assertEqual(len({v.ref for v in citations}), 2)
        assert_values_bind_to_source(self, p, raw)

    def test_decision_date_not_hearing_review_or_signature_and_bare_date_stays_inferred(self):
        raw = source_bytes("date_roles_and_appeal")
        p = make_profile(raw)
        dates = values(p, "decision_date")
        self.assertEqual([v.value for v in dates], ["2023-02-08"])
        self.assertTrue(all(v.status == "explicit" for v in dates))
        for excluded in ("2023-01-10", "2022-11-04", "2023-02-09"):
            self.assertNotIn(excluded, [v.value for v in dates])
        inferred_raw = b"Federal Court\r\nApril 5, 2024.\r\n[1]\r\nText.\r\n"
        inferred = make_profile(inferred_raw)
        inferred_dates = values(inferred, "decision_date")
        inferred_years = values(inferred, "decision_year")
        self.assertEqual(len(inferred_dates), 1)
        self.assertEqual(inferred_dates[0].status, "inferred")
        self.assertEqual(len(inferred_years), 1)
        self.assertEqual(inferred_years[0].status, "inferred")
        self.assertEqual(inferred_years[0].value, "2024")
        self.assertEqual(inferred_years[0].span_bytes, inferred_dates[0].span_bytes)

    def test_first_paragraph_and_bounded_judgment_identify_panel_not_author_clerk_or_party(self):
        raw = source_bytes("first_paragraph_judges")
        p = make_profile(raw)
        judges = [v.value for v in values(p, "judges")]
        self.assertIn("Justice Noor Patel", judges)
        self.assertIn("Justice Émile Roy", judges)
        for wrong_subject in ("Justice Gray", "Jules Martin", "Registrar Quinn"):
            self.assertNotIn(wrong_subject, judges)
        assert_values_bind_to_source(self, p, raw)

    def test_panel_is_not_expanded_by_author_signer_party_quote_or_footnote(self):
        raw = ("Court of Appeal\n"
               "Before: Justice Alpha and Justice Beta\n"
               "[1] Judgment written by Justice Writer. The appellant, Alex Party, "
               "quotes Justice Gray. Registrar Casey Clerk signed the order.\n"
               "[2]\nReasons.\n"
               "Footnotes\n1. Justice Footnote authored a cited decision.\n").encode("utf-8")
        p = make_profile(raw)
        judges = values(p, "judges")
        self.assertTrue(any(v.value == "Justice Alpha and Justice Beta" for v in judges))
        for wrong_subject in ("Justice Writer", "Alex Party", "Justice Gray", "Casey Clerk",
                              "Justice Footnote"):
            self.assertFalse(any(wrong_subject in v.value for v in judges), wrong_subject)
        assert_values_bind_to_source(self, p, raw)

        author_only = ("Court of Appeal\n"
                       "[1] Judgment written by Justice Writer.\n"
                       "Signed by: Registrar Casey Clerk\n[2]\nReasons.\n").encode("utf-8")
        no_panel = make_profile(author_only)
        self.assertEqual(no_panel.field("judges").status, "unknown")
        self.assertEqual(values(no_panel, "judges"), ())

    def test_artificial_header_byte_cutoff_drops_partial_panel_and_citation_lines(self):
        limit = 16_384  # Q2.2b bounded header byte limit.
        header_prefix = b"Court of Appeal\n"
        partial_lines = (
            (b"Before: Justice ExtraordinarilyLongSurname", "judges"),
            (b"Neutral citation: 2024 ONCA 12", "neutral_citation"),
        )
        for partial_line, field_name in partial_lines:
            with self.subTest(field=field_name):
                filler_length = limit - len(header_prefix) - 1 - len(partial_line)
                raw = (header_prefix + b"X" * filler_length + b"\n" + partial_line +
                       b"345" + b"Z" * 600 + b"\n[1]\nReasons.\n")
                p = make_profile(raw)
                self.assertEqual(values(p, field_name), ())
                self.assertEqual(p.field(field_name).status, "unknown")
                assert_values_bind_to_source(self, p, raw)

    def test_contradictory_explicit_panels_remain_conflicting_not_unioned(self):
        raw = ("Court of Appeal\n"
               "Before: Justice Alpha and Justice Beta\n"
               "Before: Justice Alpha and Justice Gamma\n"
               "[1]\nReasons.\n").encode("utf-8")
        p = make_profile(raw)
        judges = values(p, "judges")
        self.assertEqual(p.field("judges").status, "conflicting")
        self.assertTrue(any(v.value == "Justice Alpha and Justice Beta" for v in judges))
        self.assertTrue(any(v.value == "Justice Alpha and Justice Gamma" for v in judges))
        assert_values_bind_to_source(self, p, raw)

    def test_comma_and_conjunction_panel_spellings_are_equivalent(self):
        raw = ("Federal Court\n"
               "Before: Justice Alpha, Justice Beta\n"
               "[1] Before: Justice Alpha and Justice Beta.\n").encode("utf-8")
        p = make_profile(raw)
        judges = values(p, "judges")
        self.assertEqual(p.field("judges").status, "explicit")
        # Keep the original combined header ref and both individually recovered
        # panel members from the first-paragraph observation.
        self.assertEqual(len(judges), 3)
        self.assertCountEqual([v.value for v in judges], [
            "Justice Alpha, Justice Beta", "Justice Alpha", "Justice Beta",
        ])
        assert_values_bind_to_source(self, p, raw)

    def test_both_source_roles_and_reused_index_keep_profile_binding(self):
        raw = source_bytes("caption_aliases_unicode")
        for role, case_id in (("query case", "123456.txt"), ("candidate case", "654321.txt")):
            index = build_index(case_id, "q22b-fixture-v1", sha256(raw).hexdigest(), raw)
            p = make_profile(raw, role=role, case_id=case_id, index=index)
            self.assertEqual((p.source_role, p.case_id, p.source_hash),
                             (role, case_id, sha256(raw).hexdigest()))
            assert_values_bind_to_source(self, p, raw)

    def test_version_bump_makes_pre_refinement_profile_and_ref_stale(self):
        from unittest.mock import patch
        raw = b"Federal Court\nDecision date: 2024-03-14\n"
        current = make_profile(raw)
        value = values(current, "decision_date")[0]
        self.assertEqual(cip.EXTRACTOR_VERSION, "cm4-case-identity-extractor-v3")
        self.assertTrue(cip.validate_profile(current, raw, expected_version="q22b-fixture-v1"))
        self.assertEqual(cip.resolve_ref(current, value.ref, raw), value.raw_text)
        current_refs={f.name:[v.ref for v in f.values] for f in current.fields}
        for stale_version in ("cm4-case-identity-extractor-v1",
                              "cm4-case-identity-extractor-v2"):
            with self.subTest(stale_version=stale_version):
                with patch.object(cip,'EXTRACTOR_VERSION',stale_version):
                    stale_fields=[]
                    old_refs=[]
                    for field in current.fields:
                        stale_values=[]
                        for current_value in field.values:
                            old_ref=cip._ref(current.case_id,current.source_role,current.source_version,
                                             current.source_hash,field.name,current_value.span_bytes,current_value.method)
                            self.assertNotEqual(old_ref,current_value.ref)
                            old_refs.append((old_ref,current_value))
                            stale_values.append(replace(current_value,ref=old_ref))
                        stale_fields.append(replace(field,values=tuple(stale_values)))
                self.assertTrue(old_refs)
                self.assertNotEqual({ref for ref,_ in old_refs},
                                    {ref for refs in current_refs.values() for ref in refs})
                stale=replace(current,fields=tuple(stale_fields),extractor_version=stale_version)
                with self.assertRaises((ValueError, TypeError)):
                    cip.validate_profile(stale, raw)
                for old_ref,old_value in old_refs:
                    with self.assertRaises((ValueError, TypeError)):
                        cip.resolve_ref(stale, old_ref, raw)
                    with self.assertRaises((ValueError, TypeError)):
                        cip.resolve_ref(current, old_ref, raw)


if __name__ == "__main__":
    unittest.main()
