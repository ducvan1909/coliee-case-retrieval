"""Reproducible access audit of frozen Q2.2. No extended value extractor.

Only independent development fixtures and four previously published Q2.2 raw
sources are read. Subject labels are used after every selection is frozen.
"""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(HERE))
from audit_regions import audit_source,score_expectations,POLICIES,extractor_digest,EXPECTED_EXTRACTOR_SHA256


def encode(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')


def csv_write(path,rows):
    if not rows:return
    with path.open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader()
        for row in rows:
            writer.writerow({key:json.dumps(value,ensure_ascii=False) if isinstance(value,(list,dict,tuple)) else value
                             for key,value in row.items()})


def identity_signature(result):
    # Compare existing observed host facts, never refs, hashes or source IDs.
    return tuple((field['name'],field['status'],tuple(sorted(v['value'] for v in field['values'])))
                 for field in result['baseline_fields'] if field['name']!='parties')


def parties_simulation(fixtures,results):
    cases={case['id']:case for case in fixtures['cases']};rows=[]
    for pair in fixtures.get('party_comparisons',[]):
        left,right=cases[pair['left']],cases[pair['right']]
        captions={}
        for side,case in (('left',left),('right',right)):
            captions[side]=[obs for obs in case['expected'] if obs['field']=='parties'
                            and obs['subject'] in ('own','own_current')]
        same=identity_signature(results[pair['left']])==identity_signature(results[pair['right']])
        for policy in ('header','header_first','combined'):
            available={}
            for side,case in (('left',left),('right',right)):
                from audit_regions import contains
                available[side]=[obs['source_text'] for obs in captions[side]
                    if contains(results[case['id']]['selections'][policy]['spans'],obs['span_bytes'])]
            masked=any('SUPPRESSED' in text for texts in available.values() for text in texts)
            complete=bool(available['left']) and bool(available['right']) and not masked
            different=complete and tuple(available['left'])!=tuple(available['right'])
            facts={}
            for side,case in (('left',left),('right',right)):
                facts[side]=[fact for fact in case.get('party_facts',[])
                    if any(fact['name'] in text for text in available[side])]
            # Visibility is fixed fixture truth, not a name-restoration regex.
            masked=masked or any(fact['visibility']!='full' for side in facts for fact in facts[side])
            complete=bool(available['left']) and bool(available['right']) and not masked
            different=complete and tuple(available['left'])!=tuple(available['right'])
            facts_complete=complete and all(facts[side] for side in facts) and all(
                fact['visibility']=='full' for side in facts for fact in facts[side])
            fact_signature={side:tuple(sorted((fact['role'],fact['name']) for fact in facts[side])) for side in facts}
            fact_difference=bool(facts_complete and fact_signature['left']!=fact_signature['right'])
            shared_names=sorted({f['name'] for f in facts['left']} & {f['name'] for f in facts['right']})
            common=pair.get('common_party_string')
            common_visible=bool(common) and all(any(common in text for text in available[side]) for side in available)
            rows.append(dict(comparison_id=pair['id'],left=pair['left'],right=pair['right'],policy=policy,
                same_baseline_observed_facts=same,caption_spans_visible_both=bool(available['left'] and available['right']),
                partial_suppression_abstain=masked,complete_caption_strings_differ=bool(different),
                missing_caption_abstain=not bool(available['left'] and available['right']),
                fixed_role_aware_party_facts_complete=bool(facts_complete),
                fixed_role_aware_party_facts_differ=fact_difference,
                potential_added_literal_discrimination=bool(same and fact_difference),
                shared_common_party_visible=common_visible,
                shared_visible_party_names=shared_names,
                shared_name_alone_unsafe=bool(shared_names and fact_difference),
                manual_scenario=pair['scenario'],interpretation='simulated_literal_difference_not_identity_or_precision'))
    return rows


def run(args):
    fixture_path=args.fixtures.resolve()
    if not fixture_path.is_relative_to((HERE/'fixtures').resolve()):
        raise ValueError('Audit reads only its own fixed development fixture manifests')
    if not args.output.resolve().is_relative_to(HERE.resolve()):
        raise ValueError('Audit output must remain inside its report directory')
    fixture_bytes=fixture_path.read_bytes()
    fixture_hash=sha256(fixture_bytes).hexdigest()
    if fixture_hash!=args.expected_fixtures_sha256:raise ValueError('Fixture manifest changed before measurement')
    fixtures=json.loads(fixture_bytes);results={};frozen={};missing=[]
    for case in fixtures['cases']:
        raw=case['raw_text'].encode('utf-8')
        for obs in case['expected']:
            start,end=obs['span_bytes']
            if not 0<=start<end<=len(raw):raise ValueError('Fixture expected interval outside source')
            raw[:start].decode('utf-8');raw[:end].decode('utf-8')
            if raw[start:end].decode('utf-8')!=obs['source_text']:raise ValueError('Fixture exact source span mismatch')
        result=audit_source(case['case_id'],case['source_role'],case['source_version'],sha256(raw).hexdigest(),raw)
        results[case['id']]=result;frozen[case['id']]=sha256(encode(result)).hexdigest()
    # Historical allowlist derives ONLY from the already published Q2.2
    # benchmark. Do not open manifests, predictions, gold or AG resources.
    historical=[]
    history=(json.loads((ROOT/'pipeline_v2/reviews/cm4_quality_q2_2/BENCHMARK.json').read_bytes())['sources']
             if not args.skip_history else [])
    for source in history:
        if source['label']!='known-historical':continue
        path=Path(source['provenance']['source_path'])
        if not path.exists():missing.append(str(path));continue
        raw=path.read_bytes()
        result=audit_source(source['case_id'],source['source_role'],source['source_version'],source['source_hash'],raw)
        result['source_path']=str(path);historical.append(result)
    # From here onward, evaluate labels; selection has finished and is fixed.
    fixture_rows=[]
    for case in fixtures['cases']:
        result=results[case['id']]
        for row in score_expectations(result,case['expected']):
            baseline=next((field for field in result['baseline_fields'] if field['name']==row['field']),None)
            row=dict(fixture_id=case['id'],case_id=case['case_id'],source_role=case['source_role'],**row)
            row['baseline_field_status']=baseline['status'] if baseline else 'unsupported_audit_cue_field'
            row['is_identity_field']=row['field'] in ('case_name','decision_date','decision_year','court','judges',
                'neutral_citation','reporter_citations','parties','judgment_author')
            row['potential_added_field_evidence']=bool(row['newly_reachable'] and row['subject'] in ('own','own_current')
                and row['is_identity_field'] and row['baseline_field_status']=='unknown')
            fixture_rows.append(row)
        if sha256(encode(result)).hexdigest()!=frozen[case['id']]:raise ValueError('Annotation mutated selected output')
    matrix=[]
    for policy in POLICIES:
        selected=[r for r in fixture_rows if r['policy']==policy]
        own=[r for r in selected if r['subject'] in ('own','own_current')]
        traps=[r for r in selected if r['subject'] not in ('own','own_current','ambiguous')]
        ambiguous=[r for r in selected if r['subject']=='ambiguous']
        matrix.append(dict(cohort='fixtures',policy=policy,sources=len(results),
            unique_bytes=sum(r['selections'][policy]['unique_bytes'] for r in results.values()),
            added_bytes=sum(r['selections'][policy]['added_bytes'] for r in results.values()),
            expected_own_spans=len(own),reachable_own_spans=sum(r['reachable'] for r in own),
            added_own_spans=sum(r['newly_reachable'] for r in own),
            added_own_identity_field_spans=sum(r['newly_reachable'] and r['is_identity_field'] for r in own),
            potential_unknown_field_evidence=sum(r['potential_added_field_evidence'] for r in own),
            expected_foreign_traps=len(traps),newly_exposed_foreign_traps=sum(r['newly_reachable'] for r in traps),
            expected_ambiguous=len(ambiguous),newly_exposed_ambiguous=sum(r['newly_reachable'] for r in ambiguous),
            selector_cpu_ms=sum(r['selections'][policy]['selector_cost']['cpu_ms'] for r in results.values()),
            selector_wall_ms_sum=sum(r['selections'][policy]['selector_cost']['wall_ms'] for r in results.values()),
            bytecopy_cpu_ms=sum(r['selections'][policy]['slice_cost']['cpu_ms'] for r in results.values()),
            bytecopy_wall_ms_sum=sum(r['selections'][policy]['slice_cost']['wall_ms'] for r in results.values())))
    parties=parties_simulation(fixtures,results)
    if fixture_path.read_bytes()!=fixture_bytes:raise ValueError('Fixture changed during audit')
    if extractor_digest()!=EXPECTED_EXTRACTOR_SHA256:raise ValueError('Q2.2 changed during audit')
    payload=dict(fixture_sha256=fixture_hash,fixture_manifest=str(fixture_path),fixture_version=fixtures['fixture_version'],
        extractor_sha256=extractor_digest(),fixture_results=results,historical_results=historical,
        selected_output_fingerprints=frozen,region_matrix=matrix,missing=missing,
        party_comparisons=parties,remote_calls=0,
        note='Access and fixed-fixture simulation only. No new Case Profile values, subject classifier, alternate extractor or model DTO.')
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/'RESULTS.json').write_text(json.dumps(payload,ensure_ascii=False,indent=2),encoding='utf-8')
    csv_write(args.output/'REGION_MATRIX.csv',matrix)
    csv_write(args.output/'FIXTURE_RESULTS.csv',fixture_rows)
    csv_write(args.output/'PARTIES_RESULTS.csv',parties)
    print(json.dumps(dict(fixtures=len(results),observations=len(fixture_rows)//len(POLICIES),
        historical_sources=len(historical),missing=missing,fixture_sha256=fixture_hash,
        extractor_sha256=extractor_digest(),region_matrix=matrix),ensure_ascii=False,indent=2))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--fixtures',type=Path,default=HERE/'fixtures/fixtures.json')
    parser.add_argument('--skip-history',action='store_true')
    parser.add_argument('--expected-fixtures-sha256',required=True)
    parser.add_argument('--output',type=Path,default=HERE)
    run(parser.parse_args())
