"""Lock Q312 output and compare staged coverage to Q311 without label joins."""
import argparse
from collections import Counter, defaultdict
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter, process_time

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_q312_review.adapter import analyze_export
from pipeline_v2.experiments.cm4_q312_review.__main__ import load_sources
from pipeline_v2.experiments.cm4_q31_review.contracts import write
from pipeline_v2.experiments.cm4_q31_review.quality import _remaining
from pipeline_v2.reviews.cm4_quality_q3_1.historical_audit import writecsv
from pipeline_v2.reviews.cm4_quality_q3_1_1.measure import process_memory


def dump(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--data',type=Path,required=True)
    parser.add_argument('--baseline-results',type=Path,required=True)
    parser.add_argument('--report-dir',type=Path,default=HERE)
    args=parser.parse_args()
    destination=args.report_dir;destination.mkdir(parents=True,exist_ok=True)
    cpu,wall=process_time(),perf_counter()
    envelope=json.loads((args.data/'EPISODES.json').read_bytes())
    sources=load_sources(args.data/'SOURCES.json')
    load=dict(wall_seconds=perf_counter()-wall,cpu_seconds=process_time()-cpu)
    cpu,wall=process_time(),perf_counter()
    outputs=analyze_export(envelope,sources)
    processing=dict(wall_seconds=perf_counter()-wall,cpu_seconds=process_time()-cpu)
    rss,peak=process_memory()
    locked=args.data/'QUALITY_RESULTS.json'
    write(locked,outputs)
    baseline=json.loads(args.baseline_results.read_bytes())
    byrequest={row['request_id']:row for row in baseline}
    assert len(outputs)==len(byrequest)==473
    rows=[];stage_rows=[];roles=defaultdict(Counter);candidates=defaultdict(Counter)
    reasons=Counter();classifications=Counter();families=Counter()
    inputs={row['request_id']:row for row in envelope['episodes']}
    for output in outputs:
        assert output['mode']=='ADVISORY_ONLY' and not output['runtime_authority']
        assert output['advisory']['verdict']=='NOT_PRODUCED'
        old=byrequest[output['request_id']]
        reads=output['advisory']['suggested_reads'];stages=output['stages']
        warnings=output['advisory']['warnings']
        reasons.update(s['resolution']['reason'] for s in stages)
        classifications.update(s['classification']['reason'] for s in stages if 'classification' in s)
        families.update(c['signal'] for c in output['lexical_cues'])
        previously_proposed=defaultdict(list)
        for position,stage in enumerate(stages):
            cue=stage['cue']
            source=next(r for r in inputs[output['request_id']]['evidence'] if r['ref']==cue['ref'])
            cue=dict(source,**cue) if not all(k in cue for k in ('role','case_id','source_hash')) else cue
            key=(cue['role'],cue['case_id'],cue['source_hash'])
            visible=[r['span_bytes'] for r in inputs[output['request_id']]['evidence']
                if (r['role'],r['case_id'],r['source_hash'])==key]
            unseen=[]
            for interval in stage['permitted_target_spans']:
                pieces=_remaining(interval,visible+previously_proposed[key])
                unseen.extend(pieces);previously_proposed[key].extend(pieces)
            stage_rows.append(dict(episode_id=output['episode_id'],request_id=output['request_id'],
                stage=position,role=cue['role'],case_id=cue['case_id'],source_hash=cue['source_hash'],
                cue_ref=cue['ref'],cue_origin=cue.get('origin','UNKNOWN'),signal=cue['signal'],
                resolution=stage['resolution']['status'],reason=stage['resolution']['reason'],
                located_spans=json.dumps(stage['resolution']['spans']),grant_assessment=stage['grant'],
                permitted_spans=json.dumps(stage['permitted_target_spans']),unseen_spans=json.dumps(unseen),
                unseen_bytes=sum(b-a for a,b in unseen),
                final_suggestion_spans=json.dumps([r['expected_new_span'] for r in reads if
                    (r['role'],r['case_id'],cue['source_hash'])==key and r['expected_new_span'] in unseen]),
                text_returned=False,runtime_authority=False))
        row=dict(episode_id=output['episode_id'],request_id=output['request_id'],query_case_id=output['query_case_id'],
            candidate_case_id=output['candidate_case_id'],need_id=output['need_id'],**output['coverage'],
            stages=len(stages),warnings=len(warnings),baseline_warnings=len(old['advisory']['warnings']),
            baseline_suggested_reads=len(old['advisory']['suggested_reads']),
            expected_unseen_bytes=sum(r['expected_new_span'][1]-r['expected_new_span'][0] for r in reads),
            pinpoint_located=sum(s['cue'].get('paragraphs') is not None and s['resolution']['status']=='LOCATED_METADATA_ONLY' for s in stages),
            potential_tp_effect='UNKNOWN_NO_LABEL_JOIN',runtime_authority=False)
        for role in ('query_case','candidate_case'):
            scoped=[r for r in reads if r['role']==role]
            oldscoped=[r for r in old['advisory']['suggested_reads'] if r['role']==role]
            row[role+'_suggestions']=len(scoped)
            metrics=dict(stages=sum(next(r['role'] for r in inputs[output['request_id']]['evidence'] if r['ref']==s['cue']['ref'])==role for s in stages),
                suggested_spans=len(scoped),suggested_bytes=sum(r['expected_new_span'][1]-r['expected_new_span'][0] for r in scoped),
                baseline_suggested_spans=len(oldscoped),warnings=sum(w['role']==role for w in warnings))
            roles[role].update(metrics)
        rows.append(row)
        candidates[(output['query_case_id'],output['candidate_case_id'])].update(dict(episodes=1,
            suggestions=len(reads),warnings=len(warnings),baseline_suggestions=len(old['advisory']['suggested_reads']),
            baseline_warnings=len(old['advisory']['warnings']),expected_unseen_bytes=row['expected_unseen_bytes']))
    writecsv(destination/'EPISODE_COVERAGE.csv',rows)
    writecsv(destination/'STAGE_COVERAGE.csv',stage_rows)
    writecsv(destination/'CANDIDATE_COVERAGE.csv',[dict(query_case_id=q,candidate_case_id=c,**counts)
        for (q,c),counts in sorted(candidates.items())])
    dump(destination/'QUALITY_SUMMARY.json',dict(episodes=len(outputs),query_candidate_pairs=len(candidates),
        lexical_cue_families=dict(families),stage_resolution_reasons=dict(reasons),classifications=dict(classifications),
        role_metrics={role:dict(value) for role,value in roles.items()},
        episodes_with_suggestions=sum(bool(r['suggested_reads']) for r in rows),
        pinpoint_located=sum(r['pinpoint_located'] for r in rows),
        totals={key:sum(r[key] for r in rows) for key in ('stages','warnings','baseline_warnings','suggested_reads',
            'baseline_suggested_reads','expected_unseen_bytes')},
        expected_bytes_scope='SUM_OF_EPISODE_PROPOSALS_NOT_UNIQUE_CORPUS_BYTES_OR_DELIVERY',
        semantic_pinpoint_accuracy='UNKNOWN_WITHOUT_INDEPENDENT_ANNOTATION',historical_tp_effect='UNKNOWN_NO_LABEL_JOIN',
        redundant_warning_semantics='UNKNOWN_WITHOUT_ANNOTATION;STRUCTURAL_DUPLICATES_TRACKED_IN_STAGES',
        output_sha256=sha256(locked.read_bytes()).hexdigest(),export_sha256=sha256((args.data/'EPISODES.json').read_bytes()).hexdigest(),
        gold_features=False,labels_joined=False,provider_calls=0,direct_removal_12='CLOSED',contract_60='DEFERRED',redesign_303='DEFERRED'))
    dump(destination/'BENCHMARK.json',dict(load_sources_and_json=load,analyze_473=processing,
        process_rss_after_bytes=rss,process_lifetime_peak_rss_bytes=peak,
        timing_scope='ONE_FULL_BATCH_API_CALL;SOURCE_INDEX_REUSED_ONLY_WITHIN_BATCH;JSON_OUTPUT_EXCLUDED',
        memory_scope='WHOLE_PROCESS_INCLUDING_PYTHON_INPUT_SOURCES_AND_OUTPUT;NOT_INCREMENTAL_RAM',
        provider_calls=0,tokenize_calls=0,live_savings='UNKNOWN'))
    print(json.dumps(dict(episodes=len(outputs),processing=processing,rss=rss,peak=peak,locked_output_sha256=sha256(locked.read_bytes()).hexdigest())))


if __name__=='__main__':main()
