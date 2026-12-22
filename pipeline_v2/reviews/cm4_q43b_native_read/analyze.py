"""Independently compare native evidence spans and serialized HTTP mock bodies."""
import argparse
import csv
from hashlib import sha256
import json
from pathlib import Path

HERE = Path(__file__).resolve().parent


def read(path):
    return json.loads(path.read_text(encoding='utf-8'))


def gaps(span, covered):
    pieces = [list(span)]
    for lo, hi in covered:
        pieces = [[a, b] for start, end in pieces for a, b in
                  ((start, min(end, lo)), (max(start, hi), end)) if a < b]
    return pieces


def same_source(row, other):
    return row['case_id'] == other['case_id'] and row['source_hash'] == other['source_hash']


def unique_bytes(rows):
    groups = {}
    for row in rows:
        groups.setdefault((row['case_id'], row['source_hash']), []).extend(row['spans'])
    total = 0
    for intervals in groups.values():
        high = -1
        for lo, hi in sorted(intervals):
            total += max(0, hi - max(lo, high))
            high = max(high, hi)
    return total


def analyze_case(record, spec, result):
    native = result['native']
    row = dict(case=record['case'], native_status=native['status'],
               locator_q43=result['q43_control']['locator']['status'],
               locator_q43b=result['q43b_locator']['status'],
               authority=result['q43_control']['stages']['AUTHORIZED'])
    if native['status'] != 'NATIVE_HTTP_MOCK_COMMITTED':
        row.update(native_delivery=native.get('delivery', 'NOT_ATTEMPTED'),
                   full_request_tokens='NOT_RECOMPUTED', semantic_identity='UNKNOWN_NO_INFERENCE')
        return row
    directory = Path(spec['fixture_root']) / 'native_fixture'
    before = read(directory / 'BASELINE_PREPARED.json')
    after = read(directory / 'NEXT_PREPARED.json')
    bodies = read(directory / 'SERIALIZED_PROVIDER_BODIES.json')
    assert len(bodies) == native['http_mock_calls'] == 2
    old, new = before['manifest']['excerpts'], after['manifest']['excerpts']
    losses = []
    additions = []
    for item in old:
        missing = gaps(item['span_bytes'], [r['span_bytes'] for r in new if same_source(item, r)])
        if missing:
            losses.append(dict(case_id=item['case_id'], source_hash=item['source_hash'], spans=missing,
                               bytes=sum(b-a for a, b in missing)))
    for item in new:
        gained = gaps(item['span_bytes'], [r['span_bytes'] for r in old if same_source(item, r)])
        if gained:
            additions.append(dict(case_id=item['case_id'], source_hash=item['source_hash'], spans=gained,
                                  bytes=sum(b-a for a, b in gained)))
    # Required body and window are audit assertions on declared primary inputs,
    # never locator policy or authority decisions.
    request = read(Path(spec['q43_request_path']))
    window = result['q43_control']['host_target']['actual_delivery_span']
    target = result['q43_control']['locator']['targets'][0]
    target_rows = [r for r in new if r['case_id'] == request['source']['case_id']
                   and r['source_hash'] == request['source']['source_hash']
                   and r['span_bytes'][0] <= window[0] < window[1] <= r['span_bytes'][1]]
    assert target_rows
    old_text = '\n'.join(r['text'] for r in old if r['case_id'] == request['source']['case_id'])
    new_text = '\n'.join(r['text'] for r in new if r['case_id'] == request['source']['case_id'])
    expected_tokens = [before['input_tokens'], after['input_tokens']]
    assert native['baseline_input_tokens'] == expected_tokens[0]
    assert native['next_input_tokens'] == expected_tokens[1]
    assert native['input_token_total_read_plus_next'] == sum(expected_tokens)
    # Cap equality is checked on actual HTTP bodies, independent of locator DTO.
    assert bodies[0]['max_tokens'] == bodies[1]['max_tokens']
    row.update(baseline_tokens=expected_tokens[0], read_request_tokens=expected_tokens[0],
               next_request_tokens=expected_tokens[1], next_minus_baseline_tokens=expected_tokens[1]-expected_tokens[0],
               total_read_plus_next_tokens=sum(expected_tokens), delta_vs_original_one_request=expected_tokens[1],
               extra_requests=1, http_mock_calls=len(bodies), output_cap=bodies[0]['max_tokens'],
               body_bytes=target[1]-target[0], granted_window_bytes=window[1]-window[0],
               old_source_bytes_lost=unique_bytes(losses), loss_spans=losses,
               current_payload_bytes_added=unique_bytes(additions), addition_spans=additions,
               p229_before='p. 229' in old_text, p229_after='p. 229' in new_text,
               p299_before='p. 299' in old_text, p299_after='p. 299' in new_text,
               four_principles_before=all(s in old_text for s in ('examination for discovery', 'areas of ambiguity', 'bias of an expert affiant')),
               four_principles_after=all(s in new_text for s in ('examination for discovery', 'areas of ambiguity', 'bias of an expert affiant')),
               native_delivery=native['delivery'], cite_authority=native['cite_authority'],
               body_hashes=[sha256(json.dumps(b, sort_keys=True, ensure_ascii=False, separators=(',', ':')).encode()).hexdigest() for b in bodies],
               semantic_identity='UNKNOWN_NO_INFERENCE')
    return row


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--specs', type=Path, required=True)
    parser.add_argument('--results', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    args = parser.parse_args()
    output = args.output.resolve()
    if output.exists() or not output.is_relative_to(HERE):
        raise ValueError('Fresh analysis output within Q4.3b reports required')
    rows = []
    for record in read(args.specs):
        rows.append(analyze_case(record, read(Path(record['specification'])),
                                 read(args.results / (record['case'] + '.json'))))
    output.write_text(json.dumps(rows, indent=2) + '\n', encoding='utf-8')
    print(json.dumps(dict(cases=len(rows), native_comparisons=sum('baseline_tokens' in r for r in rows))))


if __name__ == '__main__':
    main()
