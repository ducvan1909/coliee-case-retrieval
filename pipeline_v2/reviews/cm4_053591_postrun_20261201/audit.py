"""Verify saved fresh-case terminal review and rescore existing offline metrics."""
from collections import Counter
from copy import deepcopy
from pathlib import Path
from hashlib import sha256
import json

from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest,write_once
from pipeline_v2.experiments.cm4_citation_p3.evaluator import evaluate
from pipeline_v2.reviews.cm4_fresh_053591_20261201.run import saved_result

ROOT=Path(__file__).resolve().parents[3]
DIRECTORY=Path(__file__).resolve().parent
EVAL=ROOT/'pipeline_v2/reviews/cm4_fresh_053591_20261201/evaluation'


def require(ok,message):
    if not ok:raise ValueError(message)


def audit():
    originals=[ROOT/'cache/f053591/result.json',*(p for p in EVAL.iterdir()if p.is_file())]
    before={str(p):digest(p)for p in originals}
    plan,outer,result=saved_result();review=read_json(EVAL/'terminal-review.json');proof=read_json(EVAL/'provenance.json')
    desc=result['terminal_review']
    require(digest(EVAL/'terminal-review.json')==desc['sha256']==proof['terminal_review_sha256']
        and (EVAL/'terminal-review.json').stat().st_size==desc['bytes'],'Terminal review hash/size differs')
    require(before[str(ROOT/'cache/f053591/result.json')]==proof['result_sha256'],'Result/provenance hash differs')
    require(review['query_id']=='053591.txt'and review['gold_included']is False
        and review['final']==result['final']and review['prediction']==result['prediction'],'Review/result differs')
    require(not review['missing_record_refs'],'Exported source refs missing')
    records=review['source_records'];source_cache={}
    for record in records.values():
        case=record['case_id'];require(Path(case).name==case and case.endswith('.txt'),'Unsafe case filename')
        if case not in source_cache:source_cache[case]=(ROOT/'data/task1_train_files_2026/cases'/case).read_bytes()
        raw=source_cache[case];a,b=record['span_bytes'];span=raw[a:b]
        require(0<=a<b<=len(raw)and sha256(raw).hexdigest()==record['source_hash']
            and span.decode('utf-8')==record['text']and sha256(span).hexdigest()==record['text_sha256'],'Source hash/offset differs')
    count=result['query_review_counters'];controller=result['components']['controller'];helpers=result['cache']['components']
    require((controller['requests'],controller['actions'],controller['unknown_receipts'],controller['retries'])==(397,395,0,0),'Controller counters differ')
    require(count['queries']==count['workflow_completed_queries']==15
        and count['workflow_pending_queries']==count['passage_review_pending_pairs']==0
        and count['retrieved_pairs']==count['raw_exposed_pairs']==count['passage_review_finalized_pairs']==145,'Workflow counters differ')
    require(helpers['embedding']['physical_requests']==helpers['reranker']['physical_requests']==15
        and all(v['unknown_calls']==v['invalid_calls']==0 for v in helpers.values()),'Helper counters differ')
    known=controller['reported_input_tokens']+sum(v['known_input_tokens']for v in helpers.values())
    require(known==result['cost']['input_tokens']==2093913 and result['cost']['output_tokens']==35028,'Cost sum differs')
    final=review['final'];coverage=final['source_survey']['coverage']
    require(final['stop_reason']=='partial'and final['review_status']=='partial_source_survey'
        and final['semantic_review_status']=='insufficient_evidence'
        and coverage['unassessed_spans']==[[13188,13312]]and coverage['unassessed_bytes']==124,'Partial coverage differs')
    source=(ROOT/'data/task1_train_files_2026/cases/053591.txt').read_bytes()
    footer={'source_hash':sha256(source).hexdigest(),'span_bytes':[13188,13312],'text':source[13188:13312].decode('utf-8')}
    labels=ROOT/'data/task1_train_files_2026/clean_task1_train_labels_2026.json'
    require(digest(labels)==proof['gold_source_sha256'],'Gold file differs from completed evaluation')
    metrics=evaluate({'query_ids':['053591.txt'],'arms':['citation_native_v2']},[{'query_id':'053591.txt','arm':'citation_native_v2',
        'status':result['status'],'prediction':result['prediction'],'cost':result['cost'],'execution_kind':'model',
        'coverage':{'whole_case_complete':False}}],read_json(labels),mode='absolute')
    require(metrics==read_json(EVAL/'metrics.json'),'Recomputed metrics differ')
    ds=[d for group in review['decisions'].values()for d in group.values()]
    require(Counter(d['citation_relation']for d in ds)=={'cites_B':3,'cites_other':72,'unresolved':70},'Citation counts differ')
    focus=[deepcopy(d)for d in ds if d['citation_relation']=='cites_B'or d['candidate_id']=='030760.txt']
    refs={ref for d in focus for key in ('a_refs','b_refs','identity_refs')for ref in d[key]}
    write_once(DIRECTORY/'decision-diagnostics.json',{'decisions':focus,'source_records':{r:records[r]for r in refs},
        'source_refs_hash_offsets_verified':True,'scope':'Accepted model reasons/refs from terminal review; SDK wire and per-call raw responses not independently audited here.',
        'gold_used_in_model_payload':False,'new_model_calls':0})
    require(before=={str(p):digest(p)for p in originals},'Audit changed sealed run/evaluation')
    value={'status':'PASS_SAVED_RESULT_TERMINAL_REFS_COST_AND_METRICS_NOT_FULL_LEDGER_REPLAY',
        'run_id':plan['target_run_id'],'call_id':outer['receipt']['call_id'],'query_id':'053591.txt',
        'source_refs_verified':len(records),'queries_workflow_complete':15,'pairs_final':145,'pairs_pending':0,
        'final_unresolved_not_blocking':70,'survey_unassessed_footer':footer,'whole_case_complete':False,
        'observed_metrics':metrics['arms']['citation_native_v2']['observed_metrics_full_denominator'],
        'final_micro':None,'new_controller':{'requests':397,'actions':395,'input_tokens':1788190,'output_tokens':35028},
        'helpers':{'embedding_requests':15,'reranker_requests':15,'known_input_tokens':305723,'unknown_calls':0},
        'total_known_input_tokens':known,'billing_complete':False,'model_quality_assessed_for_all_cases':False,
        'source_and_results_modified':False,'new_provider_calls':0,'full_delta_chain_verified':False,
        'original_artifact_hashes':before}
    write_once(DIRECTORY/'audit.json',value);return value


if __name__=='__main__':print(json.dumps(audit(),ensure_ascii=False,indent=2))
