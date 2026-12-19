"""Read-only Q3.1 historical cohorts/effects, never a counterfactual model replay."""
import argparse
from collections import Counter, defaultdict
import csv
from decimal import Decimal
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
CASES = (
    ('PROD_SELECTED10_EVFIX', '024310.txt', 'selected10-evidencefix-20261213/cases/0001-024310'),
    ('PROD_SELECTED10_EVFIX', '053591.txt', 'selected10-evidencefix-20261213/cases/0002-053591'),
    ('PROD_SELECTED10_EVFIX', '016438.txt', 'selected10-evidencefix-20261213/cases/0003-016438'),
    ('PROD_CONTINUE_C74BFD', '038947.txt', 'continue-c74bfd5566f396690c56a784/cases/0004-038947'),
    ('PROD_CONTINUE_C74BFD', '028250.txt', 'continue-c74bfd5566f396690c56a784/cases/0005-028250'))


def digest(path):
    value = sha256()
    with Path(path).open('rb') as stream:
        for piece in iter(lambda: stream.read(1024 * 1024), b''):
            value.update(piece)
    return value.hexdigest()


def readcsv(path):
    with Path(path).open(encoding='utf-8-sig', newline='') as stream:
        return list(csv.DictReader(stream))


def writecsv(path, rows):
    with Path(path).open('w', encoding='utf-8', newline='') as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]) if rows else ['status'])
        writer.writeheader()
        writer.writerows(rows)


def dump(name, value):
    (HERE / name).write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def verify_bundle(folder):
    records = []
    for line in (folder / 'CHECKSUMS.sha256').read_text(encoding='utf-8-sig').splitlines():
        expected, name = line.split(maxsplit=1)
        name = name.lstrip('*').replace('\\', '/')
        path = (folder / name).resolve()
        if not path.is_relative_to(folder.resolve()): raise ValueError('Checksum outside source bundle')
        actual = digest(path)
        records.append(dict(path=str(path), sha256=actual, matches=actual == expected))
    if not all(row['matches'] for row in records): raise ValueError('Source bundle checksum mismatch')
    return records


def episode_key(row):
    return (row['run_id'], row['query_case'], row['search_query_id'], row.get('candidate_case', row.get('candidate_id')))


def historical(main):
    audit = main / 'pipeline_v2/reviews/cm4_r31_review_audit_20261218'
    checks = verify_bundle(audit) + verify_bundle(main / 'pipeline_v2/reviews/cm4_r31_reconciliation_20261219')
    attempts = readcsv(audit / 'USAGE_ATTEMPTS.csv')
    turns = [row for row in attempts if row['is_logical_request_row'] == '1']
    by_id = {row['request_id']: row for row in turns}
    if len(by_id) != len(turns): raise ValueError('Duplicate logical request ID')
    episodes = readcsv(audit / 'REVIEW_EVIDENCE.csv')
    episodes.sort(key=lambda row: (row['query_case'], int(by_id[row['conclude_request_id']]['seq_in_case'])))
    needs = {episode_key(row): row['need_id'] for row in episodes}
    for row in turns:
        row['need_id'] = needs.get(episode_key(row), '')
    first_positive, post_episodes, repeats, tp = {}, set(), [], []
    first_episode = {}
    pair_episodes = defaultdict(list)
    for row in episodes:
        pair = (row['query_case'], row['candidate_case'])
        key = episode_key(row)
        pair_episodes[pair].append(row)
        if pair in first_positive: post_episodes.add(key)
        if pair in first_episode:
            prior = first_episode[pair]
            repeats.append(dict(query_case=pair[0], candidate_case=pair[1], first_need_id=prior['need_id'],
                repeat_need_id=row['need_id'], need_changed=prior['need_id'] != row['need_id'],
                wire_candidate_spans_changed=prior['episode_union_c_spans'] != row['episode_union_c_spans']))
        else: first_episode[pair] = row
        if row['citation_relation'] == 'cites_B' and row['host_acceptance'].startswith('accepted'):
            first_positive.setdefault(pair, row)
    post = {row['request_id'] for row in turns if episode_key(row) in post_episodes}
    zero = {row['request_id'] for row in turns if row['is_zero_new_bytes_read'] == '1'}
    selected = post | zero
    # Gold/history labels are used ONLY in this separate reporting evaluation.
    for pair, sequence in pair_episodes.items():
        positives = [row for row in sequence if row['classification_vs_gold'] == 'SQ_GOLD_TP']
        if not positives: continue
        first = sequence.index(positives[0]) + 1
        tp.append(dict(query_case=pair[0], candidate_case=pair[1], label_source='HISTORICAL_AUDIT_NOT_POLICY_INPUT',
            first_positive_episode=first, first_positive_need_id=positives[0]['need_id'],
            earlier_episode_need_ids='|'.join(row['need_id'] for row in sequence[:first-1]),
            candidate_only_negative_cache_would_risk_historical_tp=first > 1,
            prototype_emits_blocking_verdict=False, downstream_tp_under_new_model_behavior='UNKNOWN'))
    known_cost = sum((Decimal(row['reported_cost_usd']) for row in attempts
                      if row['request_id'] in selected and row['reported_cost_usd']), Decimal(0))
    evidence = dict(source_checksums=checks, logical_requests=len(turns), physical_attempts=len(attempts),
        conclusions=len(episodes), post_positive_episodes=len(post_episodes), post_positive_request_count=len(post),
        zero_new_byte_request_count=len(zero), intersection_request_ids=sorted(post & zero),
        union_count=len(selected), union_observed_cost_usd=str(known_cost), savings_usd=None,
        union_input_tokens_observed=sum(int(row['input_tokens_provider']) for row in attempts if row['request_id'] in selected and row['input_tokens_provider']),
        union_output_tokens_observed=sum(int(row['output_tokens']) for row in attempts if row['request_id'] in selected and row['output_tokens']),
        union_http_wait_ms_observed=str(sum((Decimal(row['http_elapsed_ms']) for row in attempts if row['request_id'] in selected and row['http_elapsed_ms']), Decimal(0))),
        provider_latency_ms='UNOBSERVED_IN_LOGS', compile_time_ms='UNOBSERVED_IN_LOGS',
        observed_cost_unknown_attempts=sum(row['request_id'] in selected and not row['reported_cost_usd'] for row in attempts),
        http_502_outside_cohort=sum(row['request_id'] not in selected and row['http_status'] == '502' for row in attempts),
        repeated_episodes=len(repeats), changed_need_repeats=sum(row['need_changed'] for row in repeats),
        changed_wire_span_repeats=sum(row['wire_candidate_spans_changed'] for row in repeats),
        historical_tp_risk_count=sum(row['candidate_only_negative_cache_would_risk_historical_tp'] for row in tp),
        redesign_303_in_scope=False)
    return evidence, attempts, turns, by_id, selected, post, zero, repeats, tp


def source_effects(main, selected, by_id, post, zero):
    output, native_checks = [], []
    for run, query_case, relative in CASES:
        directory = main / 'cache/cm4-runs' / relative / 'work/native/session'
        path = directory / 'events.sqlite3'
        if any(path.with_name(path.name + suffix).exists() for suffix in ('-wal', '-shm')):
            raise ValueError('Historical DB has WAL/SHM; require consistent read-only snapshot')
        before_hash = digest(path)
        wanted = {rid for rid in selected if by_id[rid]['query_case'] == query_case}
        admissions, receipts, actions, outcomes, all_actions = {}, {}, {}, {}, {}
        wanted_actions = set()
        connection = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
        try:
            # One streaming pass; do not load/copy the complete native ledger.
            for seq, raw in connection.execute('SELECT seq,record FROM events ORDER BY seq'):
                event = json.loads(raw)
                kind, rid = event.get('kind'), event.get('request_id')
                if kind == 'action_started':
                    all_actions[rid] = {'seq': seq, 'action': event.get('action'), 'action_id': event['action_id']}
                    if rid in wanted:
                        actions[rid] = event
                        wanted_actions.add(event['action_id'])
                if kind == 'request_admitted':
                    # Keep minimal hashes/refs for following-action dependencies.
                    raw_context = event.get('cm_context') or {}
                    context = raw_context if rid in wanted else {key: raw_context.get(key) for key in ('need_id','candidate_id')}
                    admissions[rid] = dict(seq=seq, context=context,
                        refs=event.get('current_payload_source_refs') or [], payload_sha256=sha256(event['payload'].encode()).hexdigest(),
                        excerpts=event.get('excerpts') or [] if rid in wanted else [])
                elif kind in ('request_result', 'request_reconciled') and rid in wanted:
                    receipts[rid] = {key: event.get(key) for key in ('status', 'received_response', 'schema_validation', 'error')}
                elif kind == 'action_result' and event['action_id'] in wanted_actions:
                    outcomes[event['action_id']] = dict(seq=seq, context=event.get('cm_context') or {}, status=event.get('status'))
        finally: connection.close()
        ordered = sorted(admissions, key=lambda rid: admissions[rid]['seq'])
        for rid in sorted(wanted, key=lambda value: int(by_id[value]['seq_in_case'])):
            turn, admission, action = by_id[rid], admissions[rid], actions[rid]
            outcome = outcomes[action['action_id']]
            before, after = admission['context'], outcome['context']
            changed = sorted(key for key in set(before) | set(after) if before.get(key) != after.get(key))
            ps_before, ps_after = before.get('passage_session') or {}, after.get('passage_session') or {}
            read_before = (ps_before.get('review_evidence') or {}).get('read_requests') or []
            read_after = (ps_after.get('review_evidence') or {}).get('read_requests') or []
            index = ordered.index(rid)
            following = ordered[index + 1] if index + 1 < len(ordered) else None
            next_action = all_actions.get(following, {}).get('action') or {}
            same_episode = bool(following and episode_key(by_id[following]) == episode_key(turn))
            new_refs = set(admissions[following]['refs']) - set(admission['refs']) if same_episode else set()
            later_used = set()
            for later_id in ordered[index + 1:]:
                later_turn = by_id[later_id]
                if episode_key(later_turn) != episode_key(turn) or later_turn['need_id'] != turn['need_id']: continue
                later_action = all_actions.get(later_id, {}).get('action') or {}
                if later_action.get('action') not in ('request_identity_check', 'conclude_candidate'): continue
                args = later_action.get('args') or {}
                for key in ('a_refs', 'b_refs', 'identity_refs', 'b_identity_refs', 'b_rule_refs'):
                    later_used.update(args.get(key) or [])
            output.append(dict(run_id=run, query_case=query_case, request_id=rid,
                action_id=action['action_id'], native_request_seq=admission['seq'], native_result_seq=outcome['seq'],
                search_query_id=turn['search_query_id'], need_id=turn.get('need_id', ''), candidate_case=turn['candidate_id'],
                in_post_positive=int(rid in post), in_zero_new_bytes=int(rid in zero), action=turn['action_name'],
                changed_context_keys='|'.join(changed), changed_nonrevision_keys='|'.join(key for key in changed if key != 'revision'),
                first_observed_state_effect=next((key for key in changed if key != 'revision'), 'revision' if changed else 'NONE_OBSERVED'),
                read_request_lifecycle_changed=read_before != read_after,
                attribution_context_changed=ps_before.get('comparison_context') != ps_after.get('comparison_context'),
                mode_before=before.get('mode'), mode_after=after.get('mode'),
                stage_before=before.get('stage'), stage_after=after.get('stage'),
                receipt_status=receipts.get(rid, {}).get('status', 'UNKNOWN'), action_status=outcome['status'],
                following_request_id=following or 'UNKNOWN', following_action=next_action.get('action', 'UNKNOWN'),
                following_same_episode=bool(following and episode_key(by_id[following]) == episode_key(turn)),
                next_model_input_sha256=admissions[following]['payload_sha256'] if following else 'UNKNOWN',
                new_refs_following='|'.join(sorted(new_refs)), reloaded_refs_used_later='|'.join(sorted(new_refs & later_used)),
                kept_trace_status='LOG_OBSERVED', omitted_trace_status='UNOBSERVED', counterfactual_equivalence='UNKNOWN',
                removal_authorized=False, observed_cost_usd=turn['reported_cost_usd'], savings_usd='UNKNOWN',
                observed_input_tokens=turn['input_tokens_provider'], observed_output_tokens=turn['output_tokens'], observed_http_elapsed_ms=turn['http_elapsed_ms'],
                missing_proof='omitted model input/state/permission/release/receipt/aggregation/following-action trace'))
        after_hash = digest(path)
        native_checks.append(dict(path=str(path), before_sha256=before_hash, after_sha256=after_hash,
                                 unchanged=before_hash == after_hash))
    return output, native_checks


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--main-root', type=Path, required=True)
    args = parser.parse_args()
    evidence, attempts, turns, by_id, selected, post, zero, repeats, tp = historical(args.main_root)
    rows, checks = source_effects(args.main_root, selected, by_id, post, zero)
    if len(rows) != len(selected) or not all(item['unchanged'] for item in checks): raise ValueError('Native audit incomplete')
    evidence.update(native_source_checks=checks,
        measured_effects=dict(context_changed=sum(bool(row['changed_context_keys']) for row in rows),
            read_request_lifecycle_changed=sum(row['read_request_lifecycle_changed'] for row in rows),
            reloaded_refs_used_later=sum(bool(row['reloaded_refs_used_later']) for row in rows)),
        omitted_counterfactual_unknown=len(rows), proven_runtime_savings_usd=None,
        classification='LOG_OBSERVED_KEPT_EFFECTS_COUNTERFACTUAL_UNKNOWN', provider_calls=0)
    writecsv(HERE / 'TURNS_72.csv', rows)
    writecsv(HERE / 'CROSS_NEED_EPISODES.csv', repeats)
    writecsv(HERE / 'HISTORICAL_TP_RISK.csv', tp)
    dump('EFFICIENCY_HISTORICAL.json', evidence)
    print(json.dumps({key: value for key, value in evidence.items() if key not in ('source_checksums', 'native_source_checks')}))


if __name__ == '__main__':
    main()
