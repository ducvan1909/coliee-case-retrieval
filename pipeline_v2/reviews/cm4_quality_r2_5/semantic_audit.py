"""Post-label semantic audit; no retrieval, scoring or policy. Judgments are not gold truth."""
import argparse
import csv
import hashlib
import json
import re
from pathlib import Path
from collections import defaultdict

HERE = Path(__file__).parent

def read(path):
    return json.loads(path.read_text(encoding='utf-8'))

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def write(name, rows):
    with (HERE / (name + '.csv')).open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)

# Reviewed actual queries in frozen order. Information flags, not quality gains.
NOTES = {
0: ('INCOMPLETE_ANCHOR', 'Retrieval has four principles; rerank anchor stops at introduction/1.'),
2: ('ATTRIBUTED_QUOTE', 'Teitelbaum/p299 candidate-target cue, not own query judge Richard.'),
4: ('NESTED_QUOTE', 'Lord Loreburn nested inside Level; intermediary differs from original source.'),
6: ('NESTED_QUOTE', '2007 FCJ882 nested inside Lagace2008; exact quotation favors038147, does not disprove030760.'),
8: ('DEICTIC_CONTEXT', 'This question refers to preceding H&C/PRRA context; preserve outer Lagace2008 attribution.'),
12: ('DEICTIC_CONTEXT', 'Thus focus hardship not risk is short conclusion; retrieval retains nested2007 citation.'),
13: ('MULTIPLE_TARGETS', 'WHO facts plus two citations: topic and cited identity are separate tasks.'),
15: ('MULTIPLE_PROPOSITIONS', 'Correctness/natural justice/H&C test;036378paragraph8 relevant but not returned here.'),
16: ('MULTIPLE_TARGETS', '2008/2005 masked citations and Mexico facts;0098802005 has general legal contrast.'),
17: ('MASKED_DEICTIC', 'Applied/followed masked names, no visible substantive proposition.'),
18: ('MASKED_DEICTIC', 'Same conclusion/Muldoon/question not certified lacks substantive rule.'),
19: ('INCOMPLETE_ANCHOR', 'Reranker only Board dealt briefly; retrieval adds atrocious/appalling and psychology.'),
20: ('MASKED_DEICTIC', 'Not reasonable/Muldoon without legal issue is broad.'),
21: ('FAITHFUL_PROPOSITION', 'Clear prerequisite refugee finding;073772paragraph10 relevant.'),
22: ('MASKED_PROPOSITION', 'Only Tremblay-Lamer/paragraph11 survives; legal proposition absent.'),
23: ('ATTRIBUTION_SHIFT', 'Retrieval emphasizes jurisdiction though source says cited case does not discuss jurisdiction.'),
25: ('INCOMPLETE_ANCHOR', 'By analogy/FCA masked; retrieval supplies Registrar statutory-power proposition.'),
27: ('DEICTIC_CONTEXT', 'Support this submission needs preceding genuine-mistake proposition.'),
32: ('MASKED_DEICTIC', 'Supports interpretation; retrieval supplies s8/instrument of record.'),
34: ('MASKED_QUOTE', 'Mahoney/p73 retained but quotation masked.'),
38: ('NESTED_QUOTE', 'Baker in intermediary decision; do not conflate original/intermediary target.'),
40: ('DEICTIC_CONTEXT', 'Following masked decision needs adult-child context.'),
44: ('NESTED_QUOTE', 'deMontigny2009 discusses Mandamin nested decision.'),
45: ('DEICTIC_CONTEXT', 'Second issue unspecified; generic reasonableness plus reporter.'),
50: ('GENERIC_STANDARD', 'Common deference formula weak cited-identity discriminator.'),
52: ('UNSUPPORTED_NARROWING', 'General Court Martial added in retrieval; source only says Court.'),
53: ('GENERIC_STANDARD', 'Reasons requirement applies across tribunals.'),
54: ('GENERIC_STANDARD', 'Reasonableness formula shared; CDS helpful but not unique.'),
55: ('MULTIPLE_TARGETS', 'Six masked authorities share CDS mixed fact-law proposition.'),
59: ('INCOMPLETE_ANCHOR', 'At least what Supreme Court pointed out lacks proposition; retrieval supplies reasons standard.'),
60: ('ATTRIBUTED_QUOTE', 'Richard Boivin is cited-target cue; own query judge LeBlanc wrong subject.'),
61: ('GENERIC_STANDARD', 'Judicial paradigm/tribunals may identify intermediary or original source.'),
63: ('MASKED_DEICTIC', 'Otherwise job impossible lacks discrimination; retrieval adds Forces support context.'),
65: ('FAITHFUL_QUOTE', 'E1 full Teitelbaum quote/supports; source branch preserves judge.'),
71: ('NESTED_QUOTE', 'Lord Loreburn nested quote; distinguish original and Level.'),
72: ('GENERALIZED_QUERY', 'E1 drops Lagace2008FCJ564 and PRRA/H&C specificity; source retains attribution.'),
75: ('GENERALIZED_QUERY', 'E1 drops visible appellate/reporter1995 cues.'),
78: ('FAITHFUL_PROPOSITION', 'E1 full risk/hardship contrast; query drops nested reporter.'),
79: ('GENERALIZED_QUERY', 'E1 drops2007 reporter; exact source quotation still matches038147.'),
81: ('MULTIPLE_PROPOSITIONS', 'Correctness/PRRA/H&C covered; absence036378 alone not query-failure proof.'),
82: ('GENERALIZED_QUERY', 'E1 drops2008/2005 citations and Mexico facts; hardship topic retained.'),
83: ('NESTED_QUOTE', 'Decary contains Suresh/Baker nested authorities.'),
84: ('FAITHFUL_QUOTE', 'E1 full Level information-source sentence.'),
85: ('GENERALIZED_QUERY', 'E1 drops reporter/2004 citation, retains WHO fairness issue.'),
}
FOCUS = {
'009880.txt': (6, 'F', 'E|B', 'MEDIUM', 'Risk/H&C distinction rank50; exact2007 target038147 rank1. Not proof scorer wrong.'),
'036378.txt': (12, 'F', 'E|B', 'MEDIUM', 'Risk/hardship holding rank17; correctness paragraph8 absent at corresponding need.'),
'026334.txt': (19, 'E', 'B|F', 'MEDIUM', 'Best paragraph9 Board narrative rank16; corrective holding21 rank48. Query only Board dealt briefly.'),
'073772.txt': (21, 'F', 'G', 'MEDIUM', 'Paragraph10 prerequisite refugee finding rank23; controls share rule, not proof cited identity.'),
'097343.txt': (22, 'E', 'B|G', 'HIGH', 'Header only at target need; proposition masked. Cannot diagnose substantive scorer failure.'),
'031058.txt': (61, 'G', 'B|F', 'MEDIUM', 'Partial best rank13 generic tribunal rule; CDS passage22 another need rank33. Outcome censored.'),
}
BETTER = [
('009880.txt', 3, 5, 16, 'H&C25 versus PRRA legal tests'),
('036378.txt', 8, 8, 15, 'Correctness in selecting legal test'),
('026334.txt', 21, 22, 19, 'Court corrects atrocious/appalling test; distinguish Board finding from holding'),
('073772.txt', 10, 10, 21, 'Already retrieved relevant prerequisite; passage repair alone insufficient'),
('097343.txt', 11, 11, 22, 'State-protection mixed fact-law absent in header; linkage inferred from surrounding query case'),
('030760.txt', 23, 24, 8, 'Outer Lagace2008 with nested2007 quotation'),
('031058.txt', 22, 24, 55, 'CDS discretion and mixed fact-law standard'),
]

def run(root, pack):
    final = read(pack)['records']
    binding = [(r['run_id'], r['query_case'], r['search_query_id'],
                sha(r.get('helper', {}).get('query', '').encode())) for r in final]
    lock = read(HERE / 'SEMANTIC_LOCK.json')
    assert sha(json.dumps(binding, ensure_ascii=False).encode()) == lock['ordered_binding_sha256'], 'Semantic annotations require reviewed frozen sequence'
    assert all(r['status'] == 'MEASURED' for r in final), 'No silent semantic denominator loss'
    early = [dict(r, need=r['action']['args']['_m6_need'], rerank_query=r['helper']['query'],
                  prepared_path=r['db_path']) for r in final]
    queries, passages, causes = [], [], []
    scopes = defaultdict(list)
    for i, record in enumerate(early):
        scopes[record['run_id'], record['query_case']].append(record)
        need = record['need']; context = need.get('query_source_context') or {}; anchor = need.get('a_anchor') or {}
        ids = {k: record[k] for k in ('cohort', 'run_id', 'query_case', 'search_query_id', 'need_id', 'event_seq')}
        flag, note = NOTES.get(i, ('FAITHFUL_LOCAL_PROPOSITION', 'Visible local proposition preserved; masked identity unresolved. Topic fit is not cited-source proof.'))
        queries.append(dict(**ids, record_index=i, status='AGENT_ASSESSED', query_text=need.get('retrieval_query', 'UNKNOWN'),
            rerank_query=record['rerank_query'], source_refs='|'.join(need.get('a_refs', [])), anchor_span_bytes=json.dumps(anchor.get('span_bytes')),
            source_context_ref=context.get('context_id', 'UNKNOWN'), writer_request_id=context.get('writer_request_id', 'UNKNOWN'),
            quality_flag=flag, assessment=note, need_coverage='VISIBLE_NEED_PRESENT_NOT_PROOF_SURVEY_COMPLETE',
            truncation='UNKNOWN_TOKEN_RECEIPT_REQUIRED', evidence_path=record.get('prepared_path', 'UNKNOWN'), gold_used_to_form_query=False))
        rows = record['scored_passages']; chosen = defaultdict(set)
        for rank in (1, 5, 10):
            if len(rows) >= rank: chosen[rank - 1].add('CONTROL_' + str(rank))
        for gold in record['gold']:
            indexes = [j for j, row in enumerate(rows) if row['case_id'] == gold]
            if not indexes: continue
            j = indexes[0]; chosen[j].add('BEST_GOLD')
            if j: chosen[j - 1].add('ABOVE_GOLD_' + gold)
            tokens = set(re.findall(r'\w+', rows[j]['source'].get('text', '').lower())); other = []
            for k, row in enumerate(rows):
                if row['case_id'] == gold: continue
                candidate_tokens = set(re.findall(r'\w+', row['source'].get('text', '').lower()))
                other.append((len(tokens & candidate_tokens) / max(1, len(tokens | candidate_tokens)), -k, k))
            if other: chosen[max(other)[2]].add('NEAREST_TOKEN_CONTROL_' + gold)
        for j, roles in sorted(chosen.items()):
            row = rows[j]; source = row['source']; state = 'UNKNOWN'
            note = 'Control text measured; semantic relevance UNKNOWN unless explicitly reviewed.'
            if row['case_id'] in FOCUS and i == FOCUS[row['case_id']][0]:
                state = 'AGENT_ASSESSED'; note = FOCUS[row['case_id']][4]
            if row['case_id'] == '030760.txt' and i in (8, 72):
                state = 'AGENT_ASSESSED'; note = 'Production header rank5 versus direct paragraph23 rank13; E1 direct paragraph23 rank13. Preserve outer attribution.'
            passages.append(dict(**ids, record_index=i, kind='ACTUAL_RERANK_DOCUMENT', candidate_case=row['case_id'], roles='|'.join(sorted(roles)),
                rank=j + 1, score=row['score'], hit_ref=row['hit_ref'], source_hash=row['source_hash'], span_bytes=json.dumps(row['span_bytes']),
                excerpt=source.get('text', 'UNKNOWN'), source_path=source.get('source_path', 'UNKNOWN'), status=source['status'],
                semantic_status=state, assessment=note, legal_truth='NOT_GOLD_ADJUDICATION'))
    for case, first, last, i, note in BETTER:
        path = root / 'data/task1_train_files_2026/cases' / case
        raw = path.read_bytes(); text = raw.decode('utf-8')
        start = re.search(r'(?m)^\s*\[' + str(first) + r'\]', text)
        assert start, (case, first)
        stop = re.search(r'(?m)^\s*\[' + str(last + 1) + r'\]', text[start.end():])
        end = start.end() + stop.start() if stop else len(text)
        span = [len(text[:start.start()].encode()), len(text[:end].encode())]
        snippet = raw[span[0]:span[1]].decode(); record = early[i]
        passages.append(dict(cohort=record['cohort'], run_id=record['run_id'], query_case=record['query_case'],
            search_query_id=record['search_query_id'], need_id=record['need_id'], candidate_case=case,
            kind='SOURCE_CONTEXT_ALTERNATIVE_NOT_SCORED', status='MEASURED', semantic_status='AGENT_ASSESSED',
            assessment=note, score='UNKNOWN_NOT_SCORED', rank='UNKNOWN_NOT_SCORED', source_path=str(path), source_hash=sha(raw),
            span_bytes=json.dumps(span), excerpt=snippet, excerpt_sha256=sha(snippet.encode())))
    inventory = read(root / 'pipeline_v2/reviews/cm4_adaptive_shortlist_offline_20261216/RESULTS/raw_verified_dataset.json')
    for key, records in scopes.items():
        inv = next(x for x in inventory if (x['run_id'], x['query_case']) == key)
        for gold in records[0]['gold']:
            scope = records[0]['cohort']; predicted = gold in inv['prediction']
            shortlisted = any(gold in x.get('candidates', []) for x in final if (x['run_id'], x['query_case']) == key)
            hits = [(j + 1, r, row) for r in records for j, row in enumerate(r['scored_passages']) if row['case_id'] == gold]
            best = min(hits, key=lambda z: (z[0], z[1]['event_seq'])) if hits else None
            if predicted:
                primary, secondary, confidence, note = 'NONE', '', 'HIGH', 'Historical gold predicted; no failure.'
            elif scope == '006926_partial_audit':
                primary, secondary, confidence, note = ('G', 'J', 'HIGH', 'Observed scored gold outside Top10 in frozen scope; final outcome censored, semantic cause unresolved.') if hits and not shortlisted else ('J', '', 'LOW', 'Partial censored; observed Review path only, not final FN.')
            elif shortlisted:
                primary, secondary, confidence, note = 'J', 'H|I', 'LOW', 'Reached Review but not predicted; evidence availability versus decision error unresolved without actual wire adjudication.'
            elif not hits:
                if scope == 'E1_complete' and gold == '036378.txt':
                    primary, secondary, confidence, note = 'D', 'B', 'HIGH', 'Raw source hybrid37/caseBM2516/passageBM2534; dual union61 but outside pool50 in afbeae1c7e969c0199729c4ee44d8b2c66e7a5f35bbc1d19a5af5b98b8571465. Another raw caseBM2542 path lost before hybrid union. B is unconfirmed secondary hypothesis.'
                else:
                    primary, secondary, confidence, note = 'J', 'B|C|D', 'LOW', 'No scored gold; exact raw channels needed to separate raw miss and filter loss.'
            else:
                _, primary, secondary, confidence, note = FOCUS.get(gold, (0, 'G', '', 'MEDIUM', 'Scored gold outside passageTop10.'))
                if scope == 'E1_complete' and gold == '009880.txt':
                    note = 'Relevant risk/H&C distinction best rank46. Exact quoted2007 target038147 ranks1; E1 query generalization is a secondary hypothesis, not a measured scorer fault.'
            causes.append(dict(cohort=scope, run_id=key[0], query_case=key[1], gold_candidate_case=gold, status='AGENT_ASSESSED',
                final_outcome='CENSORED' if scope == '006926_partial_audit' else ('TP' if predicted else 'FN'), shortlisted=shortlisted,
                primary_cause=primary, secondary_causes=secondary, confidence=confidence, assessment=note,
                best_passage_rank=best[0] if best else 'UNKNOWN_NO_PASSAGE',
                evidence_search_query_id=('afbeae1c7e969c0199729c4ee44d8b2c66e7a5f35bbc1d19a5af5b98b8571465' if scope == 'E1_complete' and gold == '036378.txt' else best[1]['search_query_id'] if best else records[0]['search_query_id']),
                evidence_hit_ref=best[2]['hit_ref'] if best else 'UNKNOWN',
                alternative='Masked/indirect target, similar authorities or Review exposure can explain outcome.',
                confirmation_needed='Blind need/source adjudication; raw channel/Review wire for unresolved layer; no inference executed.',
                reproduce='audit_data.py + diagnostics.py + semantic_audit.py'))
    for name, rows in [('SEARCH_QUERY_QUALITY', queries), ('PASSAGE_ALIGNMENT', passages), ('ROOT_CAUSE_MATRIX', causes)]:
        write(name, rows)
    return dict(queries=len(queries), passages=len(passages), root_causes=len(causes))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--artifact-root', type=Path, required=True)
    parser.add_argument('--pack', type=Path, required=True)
    args = parser.parse_args()
    print(run(args.artifact_root, args.pack))
