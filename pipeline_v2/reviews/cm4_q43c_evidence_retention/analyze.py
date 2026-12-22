"""Independent source/role accounting over native Q4.3c artifacts."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.cm4_q43c_evidence_retention.coverage import compare, union_bytes


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def query_rows(rows, query):
    return [r for r in rows if r['case_id'] == query]


def permitted_query_refs(prepared):
    refs = set()
    aliases = prepared['manifest']['wire_aliases']
    for branch in prepared['manifest']['schema'].get('anyOf', []):
        if branch.get('properties', {}).get('action', {}).get('const') != 'conclude_candidate':
            continue
        props = branch['properties']['args'].get('properties', {})
        refs.update(aliases.get(ref, ref) for ref in props.get('a_refs', {}).get('items', {}).get('enum', []))
    return refs


def analyze(record, spec, result):
    native = result['native']
    directory = Path(spec['fixture_root']) / 'native_fixture'
    row = dict(case=record['case'], arm=record['arm'], status=native['status'],
               no_inference=True, semantic_identity='UNKNOWN',
               requests='NOT_APPLICABLE', total_tokens='NOT_APPLICABLE')
    if not (directory / 'BASELINE_PREPARED.json').exists():
        return row, []
    before = read(directory / 'BASELINE_PREPARED.json')
    row['original_tokens'] = before['input_tokens']
    row['baseline_payload_parity'] = native.get('baseline_payload_sha256') == native.get('baseline_expected_payload_sha256', before['manifest']['payload_sha256'])
    if record['arm'] == 'A_ORIGINAL':
        row.update(requests=1, total_tokens=before['input_tokens'], request_scope='OBSERVED_ORIGINAL_REQUEST_NOT_NEW_INFERENCE',
                   local_http_mock_calls=native.get('http_mock_calls', 0))
        return row, []
    if record['arm'] == 'D_REUSE':
        row.update(requests='NOT_AVAILABLE', total_tokens='NOT_AVAILABLE', reason=native.get('direct_reuse'))
        return row, []
    trace = read(Path(spec['fixture_root']) / 'RETENTION_TRACE.json')
    stages = []
    for i, event in enumerate(trace):
        if event['stage'] in ('comparison_state', 'pressure_fixtures_complete'):
            continue
        check = compare(before['manifest']['excerpts'], event.get('source_rows', []))
        stages.append(dict(case=record['case'], arm=record['arm'], index=i, stage=event['stage'],
                           baseline_missing_unique_bytes=check['missing_unique_bytes'],
                           missing_ref_ids=check['missing_ref_ids'], source_rows=event.get('source_rows', []),
                           scope='PARTIAL_STAGE_OUTPUT_IS_NOT_A_FULL_PACKET_UNLESS_EXPLICITLY_NAMED'))
    if not (directory / 'NEXT_PREPARED.json').exists():
        row['conflict'] = native.get('blocker')
        return row, stages
    after = read(directory / 'NEXT_PREPARED.json')
    old, new = before['manifest']['excerpts'], after['manifest']['excerpts']
    lost, added = compare(old, new), compare(new, old)
    query = result['q43_control']['scope']['query_case_id']
    oldtext = '\n'.join(r['text'] for r in query_rows(old, query))
    newtext = '\n'.join(r['text'] for r in query_rows(new, query))
    eligible_before, eligible_after = permitted_query_refs(before), permitted_query_refs(after)
    eligible_loss = compare([r for r in old if r['ref'] in eligible_before],
                            [r for r in new if r['ref'] in eligible_after])
    row.update(requests=2, total_tokens=before['input_tokens'] + after['input_tokens'],
               next_tokens=after['input_tokens'], delta_vs_original_one_request=after['input_tokens'],
               local_http_mock_calls=native.get('http_mock_calls', 0),
               old_source_loss=lost, newly_visible_source_bytes=added['missing_unique_bytes'],
               new_unique_source_bytes=0, source_novelty_proof='Q43B_FROZEN_OFFER_PREVIOUSLY_DELIVERED',
               query_refs_no_longer_schema_eligible=sorted(eligible_before-eligible_after),
               query_refs_newly_schema_eligible=sorted(eligible_after-eligible_before),
               query_role_source_coverage_lost=eligible_loss,
               cite_scope='QUERY_ROLE_ENUM_ONLY_NOT_FULL_SOURCE_GATE_OR_VERDICT',
               p299_before='p. 299' in oldtext, p299_after='p. 299' in newtext,
               p229_before='p. 229' in oldtext, p229_after='p. 229' in newtext,
               four_principles_before=all(s in oldtext for s in ('examination for discovery', 'areas of ambiguity', 'bias of an expert affiant')),
               four_principles_after=all(s in newtext for s in ('examination for discovery', 'areas of ambiguity', 'bias of an expert affiant')),
               delivery=native.get('delivery'), protected_evidence_status=native.get('protected_evidence_status'))
    return row, stages


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--specs', type=Path, required=True)
    parser.add_argument('--results', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() or not output.is_relative_to(HERE):
        raise ValueError('Fresh Q4.3c report directory required')
    output.mkdir(parents=True)
    rows, stages = [], []
    for record in read(args.specs):
        row, trace = analyze(record, read(Path(record['specification'])), read(args.results / (record['key'] + '.json')))
        rows.append(row)
        stages.extend(trace)
    (output / 'ANALYSIS.json').write_text(json.dumps(rows, indent=2)+'\n', encoding='utf-8')
    (output / 'STAGE_TRACE.json').write_text(json.dumps(stages, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(dict(rows=len(rows), traced_stages=len(stages))))


if __name__ == '__main__':
    main()
