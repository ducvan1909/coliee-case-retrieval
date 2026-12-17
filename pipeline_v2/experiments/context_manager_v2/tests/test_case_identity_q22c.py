"""Frozen synthetic adversarial cases for Q2.2c, independent of corpus labels."""
from hashlib import sha256
import unittest

from pipeline_v2.experiments.context_manager_v2 import case_identity_profile as cip


# Reserve this group untouched until implementation is complete. Byte-span
# anchors below are part of the test contract; sources are invented.
FROZEN = {
    "masked_citation_adjacent": (
        "Federal Court\r\n"
        "Temp. Cite: [DATE_SUPPRESSED] 2021 F.C. 114; [2020] 3 F.C. 19\r\n"
        "Cite As: [DATE_SUPPRESSED] 2020 FC 19\r\n"
        "Neutral citation: 2024 FC <NUMBER_SUPPRESSED>\r\n"
        "Decision date: 2024-03-<DAY_SUPPRESSED>\r\n"
        "[1]\r\nReasons.\r\n"
    ),
    "official_name_not_alias": (
        "Federal Court of Canada\nTrial Division\n"
        "Style of cause: The Crown v. L’Étoile Ltd.\n"
        "Indexed As: Crown v L'Etoile Ltd.\n"
        "RUNNING HEADER Crown v L'Etoile Ltd.\n"
        "[1]\nReasons.\n"
    ),
    "own_panel_multiline": (
        "Court: Federal Court of Canada\nTrial Division\n"
        "[1] Before: Justice Noor Patel and Justice Émile Roy.\n"
        "Justice Gray wrote the quoted reasons; clerk Jules Martin recorded them.\n"
        "Signed by: Registrar Quinn\n[2]\nBody.\n"
    ),
    "quoted_panel_is_not_own_panel": (
        "Federal Court\n[1] The quoted passage says:\n"
        "Before: Justice Gray and Justice White.\n"
        "The present court considers the issue.\n[2]\n"
    ),
}

# Held out from implementer feedback and all development runs. Run only against
# the final candidate implementation as a challenge set.
HELD_OUT = {
    "mask_boundary_multicitations": (
        "Cour fédérale\r\n"
        "Temp Cite: [DATE_SUPPRESSED][2020] 3 F.C. 19;[2021] 4 F.C. 5\r\n"
        "Cite As: <FRAGMENT_SUPPRESSED> [2022] F.C. 7\r\n"
        "Neutral citation: 2024 CF <NUMBER_SUPPRESSED>\r\n"
        "[1]\r\nTexte.\r\n"
    ),
    "panel_quoted_vs_own": (
        "Federal Court of Canada\nTrial Division\n"
        "[1] The old decision states, ‘Before: Justice Quote and Justice Cited.’\n"
        "The present panel is Justice Mira Chen, J.\n"
        "Signed by: Clerk Rowan\n"
    ),
}


def make_profile(text, role="query case", case_id="123456.txt"):
    raw = text.encode("utf-8")
    return cip.build_profile(case_id, role, "q22c-frozen-v1", sha256(raw).hexdigest(), raw), raw


def vals(profile, field):
    return profile.field(field).values


class Q22CFrozenSyntheticTests(unittest.TestCase):
    def test_frozen_utf8_anchor_spans(self):
        # Expected byte offsets are frozen and checked before assertions that
        # exercise extraction behavior.
        anchors = {
            ("masked_citation_adjacent", "2021 F.C. 114"): ((45, 58),),
            ("masked_citation_adjacent", "[2020] 3 F.C. 19"): ((60, 76),),
            ("official_name_not_alias", "The Crown v. L’Étoile Ltd."): ((55, 84),),
            ("own_panel_multiline", "Justice Noor Patel"): ((58, 76),),
        }
        for (fixture, needle), expected in anchors.items():
            raw = FROZEN[fixture].encode("utf-8")
            b = needle.encode("utf-8")
            found, at = [], 0
            while (at := raw.find(b, at)) >= 0:
                found.append((at, at + len(b)))
                at += len(b)
            self.assertEqual(tuple(found), expected, (fixture, needle))

    def test_masked_year_or_partial_locator_is_never_reconstructed(self):
        p, raw = make_profile(FROZEN["masked_citation_adjacent"])
        reporter = vals(p, "reporter_citations")
        self.assertTrue(any(v.raw_text == "[2020] 3 F.C. 19" for v in reporter))
        self.assertFalse(any("2021" in v.value for v in reporter))
        self.assertFalse(any(v.status in {"explicit", "inferred"}
                             for v in vals(p, "neutral_citation")))
        self.assertFalse(any(v.status in {"explicit", "inferred"}
                             for v in vals(p, "decision_date")))
        for f in p.fields:
            for v in f.values:
                self.assertEqual(raw[v.span_bytes[0]:v.span_bytes[1]].decode(), v.raw_text)

    def test_multiline_court_and_official_style_are_kept_without_alias_promotion(self):
        p, _ = make_profile(FROZEN["official_name_not_alias"], "candidate case", "654321.txt")
        self.assertTrue(any("Federal Court of Canada" in v.value and "Trial Division" in v.value
                            for v in vals(p, "court")))
        names = vals(p, "case_name")
        self.assertTrue(any(v.value == "The Crown v. L’Étoile Ltd." for v in names))
        self.assertFalse(any(v.value == "Crown v L'Etoile Ltd." for v in names))

    def test_first_paragraph_panel_is_bounded_and_subject_specific(self):
        p, _ = make_profile(FROZEN["own_panel_multiline"])
        judges = [v.value for v in vals(p, "judges")]
        self.assertTrue(any("Justice Noor Patel" in v for v in judges))
        self.assertTrue(any("Justice Émile Roy" in v for v in judges))
        for wrong in ("Justice Gray", "Jules Martin", "Registrar Quinn"):
            self.assertFalse(any(wrong in v for v in judges), wrong)

    def test_quoted_other_panel_is_not_current_panel(self):
        p, _ = make_profile(FROZEN["quoted_panel_is_not_own_panel"])
        self.assertFalse(any("Justice Gray" in v.value or "Justice White" in v.value
                             for v in vals(p, "judges")))


class Q22CHeldOutChallengeTests(unittest.TestCase):
    """Do not run until final Q2.2c candidate is frozen by Main."""

    def test_held_out_utf8_anchor_spans(self):
        anchors = {
            ("mask_boundary_multicitations", "[2020] 3 F.C. 19"): (45, 61),
            ("mask_boundary_multicitations", "[2021] 4 F.C. 5"): (62, 77),
            ("mask_boundary_multicitations", "[2022] F.C. 7"): (110, 123),
            ("panel_quoted_vs_own", "Justice Mira Chen, J."): (136, 157),
        }
        for (fixture, needle), expected in anchors.items():
            raw, sought = HELD_OUT[fixture].encode(), needle.encode()
            at = raw.find(sought)
            self.assertEqual((at, at + len(sought)), expected)

    def test_masks_preserve_complete_neighbor_citations_only(self):
        p, _ = make_profile(HELD_OUT["mask_boundary_multicitations"])
        reporters = [v.raw_text for v in vals(p, "reporter_citations")]
        self.assertIn("[2020] 3 F.C. 19", reporters)
        self.assertIn("[2021] 4 F.C. 5", reporters)
        self.assertIn("[2022] F.C. 7", reporters)
        self.assertFalse(any(v.status in {"explicit", "inferred"}
                             for v in vals(p, "neutral_citation")))

    def test_held_out_subject_and_multiline_court(self):
        p, _ = make_profile(HELD_OUT["panel_quoted_vs_own"])
        self.assertTrue(any("Federal Court of Canada" in v.value and "Trial Division" in v.value
                            for v in vals(p, "court")))
        judges = [v.value for v in vals(p, "judges")]
        self.assertTrue(any("Mira Chen" in value for value in judges))
        self.assertFalse(any("Justice Quote" in value or "Justice Cited" in value or
                             "Clerk Rowan" in value for value in judges))


if __name__ == "__main__":
    unittest.main()
