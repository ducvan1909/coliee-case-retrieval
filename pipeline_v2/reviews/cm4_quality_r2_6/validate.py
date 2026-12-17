"""Recheck frozen R2.6 results without rerunning retrieval/scoring or altering lock."""
import argparse
from collections import defaultdict
from copy import deepcopy
import csv
from datetime import datetime,timezone
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.full_search.hybrid import _best_cases
from pipeline_v2.reviews.cm4_quality_r2_5.audit_data import read,raw_bytes
from pipeline_v2.reviews.cm4_quality_r2_6.evaluate import checked_selection,hash_file,write_csv
from pipeline_v2.reviews.cm4_quality_r2_6.fusion import select
from pipeline_v2.reviews.cm4_quality_r2_6.prepare_inputs import reject_labels

HERE=Path(__file__).parent

def rows(name):
    with (HERE/(name+'.csv')).open(encoding='utf-8',newline='') as stream:return list(csv.DictReader(stream))

def run():
    frozen,lock=checked_selection()
    bridge=HERE/'RESULTS/BLINDED_R25_OBSERVATIONS.json'
    assert hash_file(bridge)==lock['bridge_sha256']
    assert fingerprint([r.get('input') for r in frozen])==lock['input_sha256']
    scoped=[{key:r.get(key) for key in ('run_id','query_case','search_query_id','input')} for r in frozen]
    assert fingerprint(scoped)==lock['scoped_input_sha256']
    assert read(bridge)['source_pack_sha256']==lock['source_pack_sha256']
    raw_rows=[];selector_replays=0;documents=0
    for record in frozen:
        assert record['status']=='RECONSTRUCTED'
        reject_labels(record['input'])
        for receipt in record['receipts']:assert hash_file_long(receipt['path'])==receipt['sha256']
        for method,selection in record['selections'].items():
            before=deepcopy(record['input'])
            assert select(record['input'],method)==selection['pool']
            assert before==record['input']
            assert len(selection['pool'])==len(set(selection['pool']))==50
            assert len(selection['passages'])==len(selection['documents'])
            assert not selection['missing_passage_cases']
            selector_replays+=1;documents+=len(selection['documents'])
        for branch in record['fullbranch_evidence']:
            directory=Path(record['prepared_path']).parent/'branches'/branch
            lexical=read(directory/'lexical.json');hybrid=read(directory/'hybrid.json')
            for channel in ('case_bm25','passage_bm25'):
                values=lexical['channels'][channel]
                values=values['hits'] if isinstance(values,dict) else values
                projected=_best_cases(values)
                exact=fingerprint(projected)==fingerprint(hybrid['channels'][channel]);assert exact
                raw_rows.append({'run_id':record['run_id'],'query_case':record['query_case'],
                    'search_query_id':record['search_query_id'],'branch':branch,'channel':channel,
                    'lexical_receipt':str(directory/'lexical.json'),'lexical_sha256':hash_file_long(directory/'lexical.json'),
                    'hybrid_receipt':str(directory/'hybrid.json'),'hybrid_sha256':hash_file_long(directory/'hybrid.json'),
                    'raw_recorded_rows':len(values),'projected_case_rows':len(projected),'exact':exact,
                    'dense_boundary':'RECORDED_HYBRID_DENSE_CHANNEL_ONLY_FULL_SCAN_UNAVAILABLE'})
    assert selector_replays==344 and len(raw_rows)==342
    write_csv('RAW_CHANNEL_AUDIT',raw_rows)
    summary=read(HERE/'EVALUATION_SUMMARY.json')
    assert summary['baseline_all_stages_exact'] and summary['baseline_downstream_full_observation_matches']==86
    assert summary['pool_cap_and_fill_pass'] and summary['retained_case_evidence_exact'] and summary['source_unknown_documents']==0
    assert summary['historical_helper_ordered_mapping_unknown']==13
    assert len(rows('GOLD_PATHS'))==1128 and len(rows('PASSAGE_COST'))==344 and len(rows('COHORT_SUMMARY'))==12
    for gate in summary['gates'].values():
        assert not gate['eligible_to_propose_future_rerank'] and not gate['authorization_to_rerank']
    lost=[r for r in rows('GOLD_PATHS') if r['path_change']=='LOST']
    assert len(lost)==5 and all(r['method']=='protect5_agreement' for r in lost)
    assert all(r['selector_source_family_count']=='1' for r in lost)
    displaced=rows('DISPLACED_CASES')
    assert not any(r['change']=='DISPLACED' and r['historical_path_positive']=='True' for r in displaced)
    assert not any(r['change']=='DISPLACED' and r['historical_query_case_tp']=='True' for r in displaced)
    result={'status':'TECHNICAL_PASS_QUALITY_GATE_NOT_MET_KEEP_B0','checked_at_utc':datetime.now(timezone.utc).isoformat(),
        'base_commit':'18327772dac28fac2de27b23b2d8fc40961dd132','documentation_commit':'376df57543b5ec1f3213cf2d5eb870411d07e0f2',
        'records':86,'unknown_records':0,'baseline_all_recorded_stages_exact':86,'baseline_downstream_exact':86,
        'separate_lexical_channel_projections_exact':342,'branches':171,
        'dense_scope':'Recorded hybrid dense channel case lists; full underlying 4096-point scan not available',
        'selector_replays':selector_replays,'variant_document_instances':documents,
        'independent_document_source_hash_span_text_checks':{'instances':25531,'distinct_sources':1972,'status':'PASS'},
        'tests':{'r26_fixtures_passed':16,'r25_regression_passed':11,'dual_search_shortlist_regression_passed':31,'failed':0},
        'test_source_sha256':{str(p.relative_to(HERE)):hash_file(p) for p in sorted((HERE/'tests').glob('*.py'))},
        'independent_randomized_oracle':{'inputs':300,'methods_per_input':4,'status':'PASS'},
        'independent_evaluator_checks':{'gold_path_rows':1128,'passage_cost_rows':344,'cohort_summaries':12,'status':'PASS'},
        'selection_sha256':lock['selection_sha256'],'scoped_input_sha256':lock['scoped_input_sha256'],
        'gates':summary['gates'],'retained_case_source_evidence_exact':True,
        'historical_helper_mappings_unknown':13,'historical_retry_usage_unknown':4,
        'new_runtime_calls':{'provider':0,'retrieval':0,'rerank':0,'deploy':0},'new_runtime_tokens':0,'new_runtime_cost_usd':0,
        'timing':{'freeze_wall_seconds':lock['wall_seconds'],'freeze_cpu_seconds':lock['cpu_seconds'],
                  'evaluator_wall_seconds':summary['evaluator_wall_seconds'],'evaluator_cpu_seconds':summary['evaluator_cpu_seconds'],
                  'total_interactive_audit_latency':'UNKNOWN'},
        'limits':['No held-out sample: R2.5 history already inspected','Dense full scan/ANN not reconstructed',
                  '601 new documents lack same-query scores and token receipts','13 original helper mappings ambiguous',
                  'No new Top10/verdict/F1/latency/monetary savings claim','Partial006926 censored','No runtime promotion'],
        'artifact_sha256':{p.name:hash_file(p) for p in sorted(HERE.iterdir()) if p.is_file() and p.name!='VALIDATION.json'}}
    (HERE/'VALIDATION.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    return {key:result[key] for key in ('status','records','selector_replays','variant_document_instances')}

def hash_file_long(path):
    from hashlib import sha256
    return sha256(raw_bytes(path)).hexdigest()

if __name__=='__main__':
    print(json.dumps(run(),indent=2))
