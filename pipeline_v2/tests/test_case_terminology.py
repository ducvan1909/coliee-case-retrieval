"""Guard model-facing prompts against query/candidate case role shorthand."""
import re
import unittest

from pipeline_v2 import m4_live, m5_assessment, m6, m6_live
from pipeline_v2.agent_harness.model_tools import CORPUS_MODEL_TOOLS
from pipeline_v2.experiments.cm4_citation_probe.prompts import CITATION_V2
from pipeline_v2.experiments.cm4_modal_runtime import (
    query_attribution_compare, query_replay_generation,
)
from pipeline_v2.experiments.context_manager_v2 import citation_contract, live, model_view


_ROLE_SHORTHAND = re.compile(
    r"\b(?:query|candidate|raw|source|evidence|passage|excerpt|authority|"
    r"decision|reference)\s+[AB]\b"
    r"|\b[AB]\s+(?:case|itself|authority|excerpt|text|passage|"
    r"cites|relies|references|uses|is cited|was cited)\b"
    r"|\b[AB]'s\s+(?:case|reference|authority|excerpt|text|passage)\b"
    r"|\bA\s*(?:→|->)\s*B\b",
)


def _texts(value):
    if isinstance(value, str):
        yield value
    elif isinstance(value, dict):
        for child in value.values():
            yield from _texts(child)
    elif isinstance(value, (list, tuple)):
        for child in value:
            yield from _texts(child)


class CaseTerminologyTests(unittest.TestCase):
    def test_model_facing_role_prompts_use_query_and_candidate_case_names(self):
        prompts = {
            "M4": m4_live.CORPUS_INSTRUCTIONS,
            "M5": m5_assessment.M5_ASSESSMENT_INSTRUCTIONS,
            "M6": m6.M6_INSTRUCTIONS,
            "M6 live": m6_live.INSTRUCTIONS,
            "CM4 live": live.INSTRUCTIONS,
            "CM4 citation contract": citation_contract.INSTRUCTIONS,
            "citation probe": CITATION_V2,
            "query attribution experiment": query_attribution_compare.INSTRUCTIONS,
            "query replay generation": query_replay_generation.INSTRUCTIONS,
            "M4 tool descriptions": CORPUS_MODEL_TOOLS,
        }
        for label, value in prompts.items():
            with self.subTest(prompt=label):
                texts = list(_texts(value))
                self.assertTrue(texts)
                joined = "\n".join(texts)
                self.assertNotRegex(joined, _ROLE_SHORTHAND)
                if label not in ("query replay generation",):
                    self.assertIn("query case", joined.lower())
                if label in ("M4 tool descriptions", "CM4 live", "CM4 citation contract",
                             "citation probe"):
                    self.assertIn("candidate case", joined.lower())

    def test_article_a_in_canonical_candidate_labels_is_preserved(self):
        descriptions = "\n".join(_texts(CORPUS_MODEL_TOOLS)).lower()
        self.assertIn("a candidate case", descriptions)
        self.assertNotRegex(descriptions, re.compile(r"\bcandidate case B\b", re.IGNORECASE))

    def test_legacy_tool_labels_are_rendered_with_canonical_role_names(self):
        rendered = model_view._tool_guidance({
            "description": "Compare raw A/B excerpts and decide A-to-B use.",
        })["description"]
        self.assertEqual(
            rendered,
            "Compare raw excerpts from the query case and candidate case and decide "
            "use of the candidate case by the query case.",
        )

    def test_citation_wire_labels_remain_stable_while_prompt_names_are_expanded(self):
        self.assertEqual(citation_contract.RELATIONS, ("cites_B", "cites_other", "unresolved"))
        schema = citation_contract.final_fields(["query-ref"], ["candidate-id-ref"], ["candidate-rule-ref"])
        self.assertEqual(set(schema), {"citation_relation", "a_refs", "identity_refs", "b_refs", "reason"})


if __name__ == "__main__":
    unittest.main()
