"""Independent synthetic utility cases for Q2.3a compact profile review.

These are hand-authored counterexample pairs, not gold labels and not inputs to
the selector. Each case states which literal identity cues distinguish its
candidate cases and which ambiguity must remain visible to a human/model.
"""
from dataclasses import dataclass


@dataclass(frozen=True)
class CandidateIdentity:
    label: str
    cues: tuple[str, ...]


@dataclass(frozen=True)
class UtilityCase:
    name: str
    query_case_cues: tuple[str, ...]
    candidates: tuple[CandidateIdentity, ...]
    distinguishing_cues: tuple[str, ...]
    ambiguity_to_preserve: tuple[str, ...] = ()
    misleading_cues: tuple[str, ...] = ()


# Deliberately synthetic. No source corpus, AG reference, gold relationship,
# model verdict, or retrieval score is represented here.
UTILITY_CASES = (
    UtilityCase(
        "same-caption-different-year",
        ("R. v. Northstar", "decision date 2008-04-03"),
        (CandidateIdentity("candidate-old", ("R. v. Northstar", "decision date 1998-04-03")),
         CandidateIdentity("candidate-current", ("R. v. Northstar", "decision date 2008-04-03"))),
        ("decision date",),
        misleading_cues=("matching case name alone",),
    ),
    UtilityCase(
        "same-year-different-court",
        ("R. v. Meridian", "decision year 2014", "Federal Court"),
        (CandidateIdentity("candidate-fc", ("R. v. Meridian", "2014", "Federal Court")),
         CandidateIdentity("candidate-prov", ("R. v. Meridian", "2014", "Ontario Superior Court"))),
        ("court",),
        misleading_cues=("matching name and year alone",),
    ),
    UtilityCase(
        "same-judge-different-case",
        ("Aster Holdings v. Crown", "Justice Élodie Martin"),
        (CandidateIdentity("candidate-aster", ("Aster Holdings v. Crown", "Justice Élodie Martin")),
         CandidateIdentity("candidate-boreal", ("Boréal Ltd. v. Crown", "Justice Élodie Martin"))),
        ("case name",),
        misleading_cues=("shared judge alone",),
    ),
    UtilityCase(
        "nested-citation-and-review-target",
        ("Cedar v. Birch", "decision under review: Birch v. Lake", "text quotes Elm v. Pine"),
        (CandidateIdentity("candidate-review", ("Birch v. Lake", "decision date 2001-02-03")),
         CandidateIdentity("candidate-nested", ("Elm v. Pine", "decision date 1987-06-09"))),
        ("case name", "decision date"),
        ambiguity_to_preserve=("A cited nested decision is not automatically the decision under review",),
        misleading_cues=("citation occurrence without citation role",),
    ),
    UtilityCase(
        "masked-party-name",
        ("A.B. v. Director", "party name masked in source"),
        (CandidateIdentity("candidate-ab", ("A.B. v. Director", "neutral citation [2019] FC 41")),
         CandidateIdentity("candidate-xy", ("X.Y. v. Director", "neutral citation [2019] FC 41"))),
        ("visible caption", "neutral citation"),
        ambiguity_to_preserve=("masked text remains unavailable",),
        misleading_cues=("invented expansion of A.B.",),
    ),
    UtilityCase(
        "hearing-date-versus-decision-date",
        ("Lumen v. Agency", "hearing 2012-09-10", "decision 2013-01-15"),
        (CandidateIdentity("candidate-decision", ("Lumen v. Agency", "decision date 2013-01-15")),
         CandidateIdentity("candidate-hearing", ("Lumen v. Agency", "hearing date 2012-09-10"))),
        ("labelled decision date",),
        ambiguity_to_preserve=("hearing date is not decision date",),
    ),
    UtilityCase(
        "candidate-conflicting-identity",
        ("Orion v. Province", "neutral citation [2020] FC 12"),
        (CandidateIdentity("candidate-conflict", ("Orion v. Province", "[2020] FC 12", "[2021] FC 12")),
         CandidateIdentity("candidate-clear", ("Orion v. Province", "[2020] FC 12"))),
        ("both conflicting neutral citations remain visible",),
        ambiguity_to_preserve=("conflicting field values and their uncertainty",),
    ),
    UtilityCase(
        "near-duplicate-candidates-with-counterevidence",
        ("Maple v. Harbour", "decision date 2017-05-06", "Federal Court"),
        (CandidateIdentity("candidate-close", ("Maple v. Harbour", "2017-05-06", "Federal Court")),
         CandidateIdentity("candidate-counterevidence", ("Maple v. Harbour", "2017-05-06", "Federal Court of Appeal"))),
        ("court",),
        ambiguity_to_preserve=("court mismatch is counterevidence despite other matching fields",),
        misleading_cues=("name/date matches as proof of identity",),
    ),
)
