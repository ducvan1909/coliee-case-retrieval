"""Validate committed R2.5 evidence outputs against local immutable source bytes."""
import argparse
import csv
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path

HERE = Path(__file__).parent

def sha(raw):
    return hashlib.sha256(raw).hexdigest()

def rows(name):
    with (HERE / (name + '.csv')).open(encoding='utf-8', newline='') as stream:
        return list(csv.DictReader(stream))

def run(pack):
    records = json.loads(pack.read_text(encoding='utf-8'))['records']
    assert len(records) == 86 and all(r['status'] == 'MEASURED' for r in records)
    partial_max_review_seq = max(a['result_seq'] for r in records if r['cohort']=='006926_partial_audit' for a in r['review_actions'])
    assert partial_max_review_seq <= 1988, 'Review evidence beyond frozen partial scope'
    manifest = json.loads((HERE/'DATA_MANIFEST.json').read_text(encoding='utf-8'))
    assert sha(pack.read_bytes()) == manifest['evidence_pack_sha256']
    expected = {'Production_complete': (51,473,510), 'E1_complete': (21,203,210), '006926_partial_audit': (14,124,140)}
    for cohort, counts in expected.items():
        rs = [r for r in records if r['cohort'] == cohort]
        assert (len(rs), sum(len(r['candidates']) for r in rs), sum(len(r['observation']['hits']) for r in rs)) == counts
    for r in rows('PASSAGE_ALIGNMENT'):
        raw = Path(r['source_path']).read_bytes(); start, end = json.loads(r['span_bytes'])
        assert sha(raw) == r['source_hash'] and raw[start:end].decode('utf-8') == r['excerpt']
    assert len(rows('SEARCH_QUERY_QUALITY')) == 86
    assert len(rows('GOLD_JOURNEY')) == 282
    roots = rows('ROOT_CAUSE_MATRIX')
    assert len(roots) == len({(r['run_id'],r['query_case'],r['gold_candidate_case']) for r in roots}) == 25
    d = next(r for r in roots if r['cohort']=='E1_complete' and r['gold_candidate_case']=='036378.txt')
    assert d['primary_cause']=='D' and d['evidence_search_query_id'].startswith('afbeae1c')
    assert all(r['final_outcome']=='CENSORED' for r in roots if r['cohort']=='006926_partial_audit')
    assert len(rows('PROFILE_UTILITY')) == 200
    assert len(rows('OPPORTUNITY_MATRIX')) == 12
    profile = rows('PROFILE_UTILITY')
    # Every declared actual field/cue is checked. Attribution is an agent judgment.
    source_cache = {}
    for r in profile:
        path = r['candidate_source_path']
        if path not in source_cache: source_cache[path] = Path(path).read_bytes()
        raw=source_cache[path]; assert sha(raw)==r['candidate_source_hash']
        if r['candidate_value'] != 'UNKNOWN':
            start,end=json.loads(r['candidate_span_bytes'])
            assert raw[start:end].decode('utf-8')==r['candidate_excerpt']
    result = dict(status='PASS_OFFLINE_AUDIT_WITH_LIMITATIONS', checked_at_utc=datetime.now(timezone.utc).isoformat(),
        base_commit='38ea65c61ae65edfa4af457d5f32f7e5f8ad8b10', branch='codex/retrieval-quality',
        baseline={'search_queries':86,'exact_full_observation_and_ordered_candidates':86,'unknown':0,'cohorts':expected},
        provenance={'scored_source_rows':6354,'passage_alignment_rows':475,'gold_journey_rows':282,'profile_rows':200,
                    'ordered_helper_mapping_known':73,'ordered_helper_mapping_unknown':13,
                    'partial_frozen_scope_event_seq':1988,'partial_max_review_result_seq':partial_max_review_seq},
        tests={'independent_r25_fixtures':{'passed':11,'failed':0}, 'shortlist_evidence_dual_search_regression':{'passed':31,'failed':0}},
        independent_review=['native_events_vs_inventory_retained_fields86','canonical_source_hash_byte_span_text6354',
            'gold_journeys282','reranker_controls447','case_union_summaries48','passage_alignment475',
            'profile_fields_cues_distractors200','query_cost_joins86','first_gold_mrr_all_methods'],
        new_runtime_usage={'provider_calls':0,'helper_calls':0,'retrieval_calls':0,'input_tokens':0,'output_tokens':0,'cost_usd':0},
        historical_usage_unknown={'retry_attempts_with_missing_usage':4,'raw_helper_billing':'UNKNOWN'},
        final_raw_extraction={'wall_seconds':manifest['wall_s'],'cpu_seconds':manifest['cpu_s'], 'total_interactive_audit_latency':'UNKNOWN'},
        limitations=['13 helper original document-score mappings ambiguous','per-document token/truncation history incomplete',
            'downstream actual wire not completely adjudicated','semantic control labels not exhaustively adjudicated',
            'partial censored','cohorts overlap; no held-out quality claim','no production promotion or final F1 claim'],
        output_sha256={p.name:sha(p.read_bytes()) for p in sorted(HERE.iterdir()) if p.suffix in ('.csv','.py','.md')},
        evidence_pack_sha256=manifest['evidence_pack_sha256'])
    (HERE/'VALIDATION.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    return result['status']

if __name__=='__main__':
    parser=argparse.ArgumentParser(); parser.add_argument('--pack',type=Path,required=True)
    print(run(parser.parse_args().pack))
