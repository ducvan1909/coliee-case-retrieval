"""Explicit source adapters for the independent synthetic utility scenarios.

Request intent is separate from scoring annotations in fixtures. No expected
candidate, gold/verdict, or field value is passed to a selector.
"""
from dataclasses import dataclass

@dataclass(frozen=True)
class UtilityInput:
    name: str
    request_intent: str
    query_source: str
    candidate_sources: tuple[str,...]

def header(name,court='Federal Court',date=None,judge=None,citations=(),extra=''):
    lines=['Court: '+court,'Case name: '+name]
    if date:lines.append('Decision date: '+date)
    if judge:lines.append('Judges: '+judge)
    lines.extend('Neutral citation: '+c for c in citations)
    if extra:lines.append(extra)
    return '\n'.join(lines)+'\n[1] Reasons in this proceeding.\n'

UTILITY_INPUTS=(
    UtilityInput('same-caption-different-year','Compare decision date; a caption may recur.',
        header('R. v. Northstar',date='2008-04-03'),
        (header('R. v. Northstar',date='1998-04-03'),header('R. v. Northstar',date='2008-04-03'))),
    UtilityInput('same-year-different-court','Compare court; a shared year is insufficient.',
        header('R. v. Meridian',extra='Decision year: 2014'),
        (header('R. v. Meridian',extra='Decision year: 2014'),header('R. v. Meridian','Ontario Superior Court',extra='Decision year: 2014'))),
    UtilityInput('same-judge-different-case','Compare case name; shared judges do not establish identity.',
        header('Aster Holdings v. Crown',judge='Justice Élodie Martin'),
        (header('Aster Holdings v. Crown',judge='Justice Élodie Martin'),header('Boréal Ltd. v. Crown',judge='Justice Élodie Martin'))),
    UtilityInput('nested-citation-and-review-target','Compare case name and decision date, preserving attribution.',
        header('Cedar v. Birch',extra='Decision under review: Birch v. Lake')+'[2] The source quotes "Elm v. Pine, 1987 FC 9".\n',
        (header('Birch v. Lake',date='2001-02-03'),header('Elm v. Pine',date='1987-06-09'))),
    UtilityInput('masked-party-name','Compare case name and neutral citation without reconstructing masked names.',
        header('A.B. v. Director',citations=('2019 FC 41',),extra='Party name: <NAME_SUPPRESSED>'),
        (header('A.B. v. Director',citations=('2019 FC 41',)),header('X.Y. v. Director',citations=('2019 FC 41',)))),
    UtilityInput('hearing-date-versus-decision-date','Compare decision date; hearing is a different event.',
        header('Lumen v. Agency',date='2013-01-15',extra='Hearing: 2012-09-10'),
        (header('Lumen v. Agency',date='2013-01-15'),header('Lumen v. Agency',extra='Hearing date: 2012-09-10'))),
    UtilityInput('candidate-conflicting-identity','Compare neutral citation including conflicting information.',
        header('Orion v. Province',citations=('2020 FC 12',)),
        (header('Orion v. Province',citations=('2020 FC 12','2021 FC 12')),header('Orion v. Province',citations=('2020 FC 12',)))),
    UtilityInput('near-duplicate-candidates-with-counterevidence','Compare court, case name, and decision date including mismatches.',
        header('Maple v. Harbour',date='2017-05-06'),
        (header('Maple v. Harbour',date='2017-05-06'),header('Maple v. Harbour','Federal Court of Appeal',date='2017-05-06'))),
)

def intent_fields(intent):
    """Versioned lexical need adapter, not a value matcher or verdict rule."""
    names=(('neutral citation','neutral_citation'),('reporter citation','reporter_citations'),
           ('case name','case_name'),('decision date','decision_date'),('court','court'),('judge','judges'))
    return tuple(field for cue,field in names if cue in intent.casefold())
