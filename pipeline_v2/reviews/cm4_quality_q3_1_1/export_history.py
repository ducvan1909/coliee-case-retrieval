"""Export frozen pre-decision wire evidence, never labels/verdicts/future features."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
from time import perf_counter, process_time
HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_q31_review.contracts import span, canonical_json
from pipeline_v2.reviews.cm4_quality_q3_1.historical_audit import CASES, digest, writecsv


def dump(path, value):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2) + '\n', encoding='utf-8')


def episode_from_wire(run, query_case, seq, request, directory, ledger_hash):
    rid = request['request_id']
    context = request.get('cm_context') or {}
    candidate, need = context.get('candidate_id'), context.get('need_id')
    if not isinstance(candidate, str) or not isinstance(need, str): raise ValueError('Missing pre-decision binding')
    path = (directory / request['cm_manifest_path']).resolve()
    if not path.is_relative_to(directory.resolve()): raise ValueError('Manifest outside native source')
    raw = path.read_bytes()
    manifest = json.loads(raw)
    payload = json.loads(request['payload'])
    payload_hash = sha256(request['payload'].encode('utf-8')).hexdigest()
    if (fingerprint(manifest) != request['cm_manifest_sha256'] or manifest.get('request_id') != rid
            or manifest.get('payload_sha256') != payload_hash
            or manifest.get('schema_sha256') != fingerprint(manifest['schema'])
            or manifest.get('excerpts_sha256') != fingerprint(request['excerpts'])):
        raise ValueError('Frozen manifest/payload binding differs')
    aliases = manifest.get('wire_aliases') or {}
    canonical = {row['ref']: row for row in request['excerpts']}
    evidence, excluded = [], []
    for wire in payload.get('excerpts', []):
        ref = wire.get('ref')
        source = canonical.get(aliases.get(ref, ref))
        case_id = wire.get('case_id')
        role = 'query_case' if case_id == query_case else 'candidate_case' if case_id == candidate else None
        if (source is None or role is None or not isinstance(wire.get('text'), str) or not span(wire.get('span_bytes'))
                or wire['span_bytes'] != source.get('span_bytes') or wire['text'] != source.get('text')
                or case_id != source.get('case_id')
                or len(wire['text'].encode('utf-8')) != wire['span_bytes'][1] - wire['span_bytes'][0]):
            excluded.append(dict(ref=ref, reason='UNSUPPORTED_OR_UNVERIFIED_WIRE_ROW'))
            continue
        evidence.append(dict(ref=ref, role=role, case_id=case_id, source_hash=source['source_hash'],
            span_bytes=wire['span_bytes'], text=wire['text'], visible_at_seq=seq))
    episode_id = ':'.join((run, query_case, need, candidate, rid))
    tools = {row['name']: row for row in payload.get('available_tools', [])}
    schema = tools.get('read_query_citation_context', {}).get('parameters', {})
    offered = schema.get('properties', {}).get('target_ref', {}).get('enum', [])
    menu = (payload.get('m6') or {}).get('reading_options') or {}
    supporting = [row for row in evidence if row['role'] == 'query_case']
    hashes = {row['source_hash'] for row in supporting}
    grants = []
    if len(hashes) == 1:
        source_hash = next(iter(hashes))
        for target_ref in offered:
            option = menu.get(target_ref) or {}
            if option.get('case_id') != query_case or not span(option.get('span_bytes')): continue
            # Bind the offer to a visible cue it surrounds, not merely any ranked hit.
            matches = [row for row in supporting if option['span_bytes'][0] <= row['span_bytes'][0]
                       and option['span_bytes'][1] >= row['span_bytes'][1]]
            if not matches: continue
            for row in matches:
                grants.append(dict(id='offer:' + target_ref + ':' + row['ref'], role='query_case', case_id=query_case,
                    source_hash=source_hash, actions=['read_source'], span_bytes=option['span_bytes'],
                    episode_id=episode_id, need_id=need, provenance='LOG_OBSERVED', valid_from_seq=seq,
                    valid_through_seq=seq, evidence_ref=row['ref'], origin_proof=dict(kind='FROZEN_TOOL_SCHEMA_ENUM',
                        tool='read_query_citation_context', target_ref=target_ref, payload_sha256=payload_hash)))
    result = dict(episode_id=episode_id, query_case_id=query_case, candidate_case_id=candidate, need_id=need,
        cutoff_seq=seq, request_id=rid, provenance=dict(ledger_sha256=ledger_hash,
            manifest_sha256=request['cm_manifest_sha256'], payload_sha256=payload_hash,
            origin_manifest=str(path), cutoff_proof=dict(request_id=rid, admission_seq=seq)),
        evidence=evidence, grants=grants)
    inventory = dict(request_id=rid, path=str(path), file_sha256=sha256(raw).hexdigest(),
                     manifest_sha256=request['cm_manifest_sha256'], payload_sha256=payload_hash,
                     cutoff_seq=seq, evidence_rows=len(evidence), grants=len(grants), excluded_wire_rows=excluded)
    return result, inventory


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--main-root', type=Path, required=True)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--report-dir', type=Path, default=HERE)
    args = parser.parse_args()
    cpu, wall = process_time(), perf_counter()
    episodes, inventories, ledgers, statuses = [], [], [], []
    selection = json.loads((HERE / 'APPROVED_OPERATIONS.json').read_bytes())
    approved = {row['request_id']: row for row in selection['selection']}
    observed_operations = []
    for run, query_case, relative in CASES:
        directory = args.main_root / 'cache/cm4-runs' / relative / 'work/native/session'
        path = directory / 'events.sqlite3'
        if any(path.with_name(path.name + suffix).exists() for suffix in ('-wal', '-shm')):
            raise ValueError('Historical source needs a consistent read-only snapshot')
        source_hash = digest(path)
        db = sqlite3.connect(path.resolve().as_uri() + '?mode=ro', uri=True)
        try:
            # This audit index locates a decision boundary by ACTION NAME only.
            # Never export its arguments, reply, verdict, acceptance or later trace as features.
            action_names, action_sequences = {}, {}
            for action_seq, rid, name in db.execute("SELECT seq,json_extract(record,'$.request_id'),json_extract(record,'$.action.action') FROM events WHERE json_extract(record,'$.kind')='action_started'"):
                if rid in action_names:
                    raise ValueError('Ambiguous repeated action request ID')
                action_names[rid], action_sequences[rid] = name, action_seq
            cutoffs = {rid for rid,name in action_names.items() if name=='conclude_candidate'}
            seen_admissions = set()
            for rid, row in approved.items():
                if rid in action_names and action_names[rid] != row['action_name']:
                    raise ValueError('Approved request action differs from native source')
            for seq, raw in db.execute("SELECT seq,record FROM events WHERE json_extract(record,'$.kind')='request_admitted' ORDER BY seq"):
                request = json.loads(raw)
                rid = request['request_id']
                if rid in cutoffs or rid in approved:
                    if rid in seen_admissions or rid not in action_sequences or seq >= action_sequences[rid]:
                        raise ValueError('Ambiguous or non-prefix decision/operation admission')
                    seen_admissions.add(rid)
                if rid in cutoffs:
                    episode, inventory = episode_from_wire(run, query_case, seq, request, directory, source_hash)
                    episodes.append(episode)
                    inventories.append(inventory)
                    statuses.append(dict(episode_id=episode['episode_id'], request_id=rid, query_case=query_case,
                        candidate_case=episode['candidate_case_id'], need_id=episode['need_id'], cutoff_seq=seq,
                        status='VERIFIED_PRE_DECISION_WIRE', evidence_rows=len(episode['evidence']),
                        active_bounded_grants=len(episode['grants']), excluded_wire_rows=len(inventory['excluded_wire_rows']),
                        future_decision_features_exported=False, human_signals_exported=False))
                if rid in approved:
                    observed_operations.append(dict(request_id=rid, action_name=approved[rid]['action_name'],
                        query_case_id=query_case, candidate_case_id=(request.get('cm_context') or {}).get('candidate_id'),
                        need_id=(request.get('cm_context') or {}).get('need_id'), admission_seq=seq,
                        payload_sha256=sha256(request['payload'].encode()).hexdigest(), source_ledger_sha256=source_hash,
                        omitted_trace_available=False))
            if not cutoffs.issubset(seen_admissions):
                raise ValueError('Decision missing its pre-action admission')
        finally: db.close()
        after = digest(path)
        if after != source_hash: raise ValueError('Historical source changed during export')
        ledgers.append(dict(path=str(path), before_sha256=source_hash, after_sha256=after, unchanged=True,
                            episodes=len(cutoffs), query_case=query_case))
        print(json.dumps(dict(query_case=query_case, episodes=len(cutoffs))), flush=True)
    if len(episodes) != 473 or len(observed_operations) != 12 or len({row['request_id'] for row in observed_operations}) != 12:
        raise ValueError('Historical episode/operation cohort incomplete')
    inventory = dict(ledgers=ledgers, manifests=inventories)
    inventory_hash = sha256(canonical_json(inventory).encode()).hexdigest()
    envelope = dict(version='cm4-q311-history-v1', mode='ADVISORY_ONLY', source_inventory_sha256=inventory_hash, episodes=episodes)
    dump(args.output / 'EPISODES.json', envelope)
    dump(args.output / 'SOURCE_INVENTORY.json', inventory)
    dump(args.output / 'OPERATIONS12_OBSERVED.json', observed_operations)
    args.report_dir.mkdir(parents=True, exist_ok=True)
    writecsv(args.report_dir / 'EXPORT_COVERAGE.csv', statuses)
    summary = dict(episodes=len(episodes), evidence_rows=sum(len(row['evidence']) for row in episodes),
        query_grants=sum(len(row['grants']) for row in episodes), source_inventory_sha256=inventory_hash,
        export_path=str((args.output / 'EPISODES.json').resolve()), export_sha256=digest(args.output / 'EPISODES.json'),
        ledgers=ledgers, manifest_files_verified=len(inventories), excluded_wire_rows=sum(len(row['excluded_wire_rows']) for row in inventories),
        labels_or_future_features_exported=False, human_signals=0, operations12=len(observed_operations),
        admission_before_action_verified=True, duplicate_request_actions_or_admissions=0,
        wall_seconds=perf_counter()-wall, cpu_seconds=process_time()-cpu, provider_calls=0,
        cutoff_locator='terminal action NAME only; never args/outcome; all features from its preceding admission wire')
    dump(args.report_dir / 'EXPORT_SUMMARY.json', summary)
    print(json.dumps({key:value for key,value in summary.items() if key!='ledgers'}))


if __name__ == '__main__': main()
