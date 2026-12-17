"""Offline acceptance rehearsal. Never imports/runs AG CLI or a remote transport."""
import argparse,ast,hashlib,json,math,sqlite3,sys
from collections import defaultdict,Counter
from pathlib import Path
from typing import Any
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import read
from pipeline_v2.experiments.cm4_controlled_rerank.engine import execute,collect,status
from pipeline_v2.experiments.cm4_controlled_rerank.evaluation import evaluate
from pipeline_v2.experiments.cm4_controlled_rerank.transport import durable
from make_fixture import create

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument('--output-dir',type=Path,required=True)
    parser.add_argument('--ag-evaluator',type=Path,required=True)
    args=parser.parse_args();out=args.output_dir
    if out.exists():raise FileExistsError('Use a fresh synthetic output directory')
    create(out/'fixture');bundle=read(out/'fixture/bundle.json')
    assert bundle['mode']=='mock' and bundle['operator_authorized'] is False
    root=out/'measurement'
    first=execute(bundle,root);again=execute(bundle,root);collected=collect(bundle,root)
    assert len(first['attempts'])==len(again['attempts'])==len(collected['attempts'])==4
    result=evaluate(bundle,root,out/'fixture/gold.json')
    durable(out/'evaluation.json',result)
    # Parse only the four audited pure functions; do not execute imports,
    # prepare_part_a, main or any other top-level AG code.
    raw=args.ag_evaluator.read_bytes();tree=ast.parse(raw.decode('utf-8-sig'))
    names={'sha256_bytes','sha256_text','rank_passages_b0','evaluate_paired_runs'}
    functions=[node for node in tree.body if isinstance(node,ast.FunctionDef) and node.name in names]
    assert {f.name for f in functions}==names
    namespace={'hashlib':hashlib,'sha256':hashlib.sha256,'isfinite':math.isfinite,'defaultdict':defaultdict,'Counter':Counter,'Any':Any}
    exec(compile(ast.Module(body=functions,type_ignores=[]),str(args.ag_evaluator),'exec'),namespace)
    gold=read(out/'fixture/gold.json');records=defaultdict(list)
    db=sqlite3.connect(root/'journal.sqlite3')
    scores={logical:read(root/'attempts'/attempt/'raw_receipt.json')['scores'] for attempt,logical in db.execute("SELECT id,logical FROM attempts WHERE state='SUCCESS'")}
    db.close()
    from pipeline_v2.experiments.cm4_controlled_rerank.contracts import logical_id
    for arm in bundle['arms']:
        records[arm['variant']].append(dict(cohort=arm['cohort'],run_id=arm['run_id'],query_case=arm['query_case_id'],
            search_query_id=arm['search_query_id'],need_id=arm['need_id'],gold=gold[arm['query_case_id']],
            passages=arm['passages'],documents=arm['documents'],query_text=arm['query'],
            scores=scores[logical_id(arm,bundle['scorer'])]))
    oracle=namespace['evaluate_paired_runs'](records['BASELINE'],records['PROPOSITION'])
    durable(out/'ag_oracle.json',oracle)
    actual=result['cohorts'][0];expected=oracle['cohort_summary']['MOCK_COMPLETE']
    mapping={'baseline_recall_micro':'baseline_micro_recall_at_10','variant_recall_micro':'variant_micro_recall_at_10',
      'baseline_recall_macro':'baseline_macro_recall_at_10','variant_recall_macro':'variant_macro_recall_at_10',
      'baseline_conditional_pool_recall':'baseline_conditional_pool_recall','variant_conditional_pool_recall':'variant_conditional_pool_recall'}
    for ours,theirs in mapping.items():assert math.isclose(actual[ours],expected[theirs]),(ours,actual.get(ours),expected[theirs])
    for side,word in [('base','baseline'),('variant','variant')]:
        assert math.isclose(actual['mrr'][side],expected['mrr_passage_all_sqs_'+word])
        assert actual['review_pairs'][side]==expected[word+'_pairs']
    assert actual['eligible_quality_gain'] is False and expected['gate_eligible'] is False
    for row in actual['paired_rank_delta']:
        other=next(r for r in oracle['per_search_query'] if r['search_query_id']==row['search_query_id'])
        for ours in row['gold_paths']:
            theirs=next((p for p in other['path_deltas'] if p['gold_case']==ours['candidate_case_id']),None)
            if not ours['in_pool']:
                assert theirs is None
                continue
            assert theirs is not None
            for ours_key,theirs_key in [('baseline_rank','baseline_best_rank'),('variant_rank','variant_best_rank'),
                ('rank_delta','rank_delta_base_minus_var'),('baseline_top10','baseline_in_top10'),('variant_top10','variant_in_top10')]:
                assert ours[ours_key]==theirs[theirs_key],(ours_key,ours,theirs)
        base=next(a for a in records['BASELINE'] if a['search_query_id']==row['search_query_id'])
        prop=next(a for a in records['PROPOSITION'] if a['search_query_id']==row['search_query_id'])
        for rec,key in [(base,'baseline_refs'),(prop,'variant_refs')]:
            expected_refs=[p['hit_ref'] for p in namespace['rank_passages_b0'](rec['passages'],rec['scores'])['hits']]
            assert row[key]==expected_refs
    report={'fixture_only':True,'physical_attempts':4,'resume_extra_calls':0,'collect_extra_calls':0,
      'ag_source_sha256':hashlib.sha256(raw).hexdigest(),'ag_comparison':'PASS',
      'micro_recall':[actual['baseline_recall_micro'],actual['variant_recall_micro']],
      'macro_recall':[actual['baseline_recall_macro'],actual['variant_recall_macro']],
      'gold_gain_lost_case_gate':False,'new_live_calls':0}
    durable(out/'VALIDATION.json',report);print(json.dumps(report,indent=2))
if __name__=='__main__':main()
