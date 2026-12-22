"""Check actual fitted wire bytes of the separate forced-window fixture."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.cm4_q43c_evidence_retention.retention import verified_rows
from pipeline_v2.experiments.cm4_q43c_evidence_retention.coverage import compare


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--edge-result', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() or not output.is_relative_to(HERE):
        raise ValueError('Fresh output within Q4.3c report scope required')
    edge = read(args.edge_result)
    assert not edge.get('blocker') and edge['HTTP_calls'] == edge['admissions'] == 0
    directory = ROOT / 'pipeline_v2/experiments/cm4_q43c_evidence_retention/local' / ('edge_' + sha256(str(args.edge_result.resolve()).encode()).hexdigest()[:10])
    value = read(directory / 'EDGE_INPUT.json')
    spec = value['spec']
    request, inventory = read(Path(spec['q43_request_path'])), read(Path(spec['q43_sources_path']))
    sources = {r['case_id']: (Path(inventory['root']) / r['path']).read_bytes() for r in inventory['files']}
    for row in inventory['files']:
        assert sha256(sources[row['case_id']]).hexdigest() == row['sha256']
    original = read(Path(spec['pilot_root']) / 'attempts' / spec['attempt_id'] / 'prepared.json')['manifest']['excerpts']
    target = dict(case_id=request['source']['case_id'], source_hash=request['source']['source_hash'],
                  span_bytes=value['expected_offered_span'], ref='required_offer')
    # Literal body expectation is supplied by the locked locator result; it is
    # an audit target, not an algorithm condition or a grant.
    from pipeline_v2.experiments.cm4_q43_targeted_read.core import locate
    from pipeline_v2.experiments.context_manager_v2.whole_case_source_index import build_index
    index = build_index(target['case_id'], 'q43c-edge-audit', target['source_hash'], sources[target['case_id']])
    body_locator = locate(index, request['marker'])
    assert body_locator['status'] == 'FOUND' and len(body_locator['targets']) == 1
    body = dict(target, span_bytes=body_locator['targets'][0])
    checks = []
    for byte_limit in (5000, 180):
        path = directory / ('NATIVE_PACKET_' + str(byte_limit) + '.json')
        packet = read(path)
        rows = verified_rows(original + [target], packet['payload']['excerpts'], lambda case: sources[case])
        checks.append(dict(byte_limit=byte_limit,
                           wire_window_missing_bytes=compare([target], rows)['missing_unique_bytes'],
                           wire_body_missing_bytes=compare([body], rows)['missing_unique_bytes'],
                           protected_wire_coverage=compare(original + [target], rows),
                           packet_sha256=sha256(path.read_bytes()).hexdigest(),
                           scope='EXACT_RAW_HASH_AND_LITERAL_FITTED_WIRE;NOT_ADAPTIVE_OR_DELIVERY'))
    output.write_text(json.dumps(dict(cases=checks, scope='FORCED_NATIVE_WINDOW;C_COVERAGE_DIAGNOSTIC_NOT_EXECUTED_GUARD'), indent=2)+'\n', encoding='utf-8')
    print(json.dumps(dict(cases=len(checks), status='PASS')))


if __name__ == '__main__':
    main()
