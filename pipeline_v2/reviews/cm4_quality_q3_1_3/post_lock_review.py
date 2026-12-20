"""Post-lock label join and declared host-only locator controls, never signals."""
import argparse
from collections import Counter
from hashlib import sha256
import json
from pathlib import Path
import re
import sys

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_q313_review.adapter import digest
from pipeline_v2.experiments.context_manager_v2.whole_case_source_index import build_index
from pipeline_v2.experiments.context_manager_v2.citation_navigation import resolve
from pipeline_v2.reviews.cm4_quality_q3_1.historical_audit import writecsv


def dump(path,value):
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--locked',type=Path,required=True)
    parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--q312-output',type=Path,required=True)
    parser.add_argument('--labels',type=Path,required=True)
    parser.add_argument('--sources-root',type=Path,required=True)
    parser.add_argument('--report-dir',type=Path,default=HERE)
    args=parser.parse_args()
    destination=args.report_dir;destination.mkdir(parents=True,exist_ok=True)
    lock=json.loads(args.locked.read_bytes());analysis=lock['analysis']
    assert digest(analysis)==lock['analysis_sha256']
    lock_record=json.loads((destination/'OUTPUT_LOCK.json').read_bytes())
    assert lock_record['analysis_sha256']==lock['analysis_sha256']
    assert lock_record['locked_file_sha256']==sha256(args.locked.read_bytes()).hexdigest()
    source=json.loads(args.input.read_bytes());episodes=source['episodes']
    outputs=json.loads(args.q312_output.read_bytes());byrequest={r['request_id']:r for r in outputs}
    assert digest(source)==analysis['bindings']['input_sha256'] and digest(outputs)==analysis['bindings']['q312_output_sha256']
    labels=json.loads(args.labels.read_bytes())
    assert labels['locked_quality_results_sha256']==sha256(args.q312_output.read_bytes()).hexdigest()
    pairs=[];fn_episodes=[]
    for pair in labels['evaluated_pairs']:
        selected=[e for e in episodes if e['query_case_id']==pair['query_case'] and e['candidate_case_id']==pair['candidate_case']]
        ids={e['episode_id'] for e in selected}
        cues=[r for r in analysis['cue_rows'] if r['episode_id'] in ids]
        suggestions=[r for r in analysis['suggestion_rows'] if r['episode_id'] in ids]
        pairs.append(dict(query_case_id=pair['query_case'],candidate_case_id=pair['candidate_case'],
            evaluation_group=pair['group'],evaluation_layer=pair['layer'],episodes=len(selected),
            first_stops=json.dumps(dict(Counter(r['first_stop'] for r in cues)),sort_keys=True),
            query_suggestions=sum(r['role']=='query_case' for r in suggestions),
            candidate_suggestions=sum(r['role']=='candidate_case' for r in suggestions),
            raw_warnings=sum(byrequest[e['request_id']]['advisory']['raw_warning_count'] for e in selected),
            grouped_warnings=sum(len(byrequest[e['request_id']]['advisory']['warnings']) for e in selected),
            known_revisit=sum(r['prior_delivery']=='KNOWN_REVISIT' for r in suggestions),
            semantic_usefulness='UNKNOWN_NO_INDEPENDENT_NEEDED_PASSAGE_LABEL',evaluation_only=True))
        if pair['layer']!='REVIEW_FN':continue
        for episode in selected:
            result=byrequest[episode['request_id']]
            target_cues=[s['cue'] for s in result['stages'] if 'paragraphs' in s['cue']]
            fn_episodes.append(dict(episode_id=episode['episode_id'],request_id=episode['request_id'],
                query_case_id=episode['query_case_id'],candidate_case_id=episode['candidate_case_id'],
                need_id=episode['need_id'],cutoff_seq=episode['cutoff_seq'],
                visible_refs=[dict(ref=r['ref'],role=r['role'],source_hash=r['source_hash'],span_bytes=r['span_bytes']) for r in episode['evidence']],
                auto_cues=Counter(c['signal'] for c in result['lexical_cues']),automatic_pinpoint_cues=target_cues,
                candidate_context_grants=[dict(id=g['id'],span_bytes=g['span_bytes'],tool=g['origin_proof']['tool'])
                    for g in episode['extra_grants'] if g['role']=='candidate_case'],
                fragment_markers=sum(len(re.findall(r'<FRAGMENT_SUPPRESSED>',r['text'])) for r in episode['evidence']),
                explicit_name_markers=sum(len(re.findall(r'\[NAME_SUPPRESSED\]',r['text'])) for r in episode['evidence']),
                new_signal_generated=False,human_reference=pair.get('expected_q31_signals'),
                note='HUMAN_EXPECTATION_IS_EVALUATION_METADATA_NOT_AN_AUTOMATIC_TARGET'))
    writecsv(destination/'POST_LOCK_PAIR_EVALUATION.csv',pairs)
    dump(destination/'FN_EPISODE_TRACE.json',fn_episodes)
    # Existing independent AG expectation supplies this candidate target, not the
    # algorithm. Only return index metadata, never text from an ungranted range.
    human=[]
    for pair in labels['evaluated_pairs']:
        if pair['layer']!='REVIEW_FN':continue
        expected=pair.get('expected_q31_signals','')
        matches=re.findall(r'paras\s+(\d+)-(\d+)\s+\[(\d+),(\d+)\]',expected)
        if not matches:continue
        for episode in [e for e in episodes if e['query_case_id']==pair['query_case'] and e['candidate_case_id']==pair['candidate_case']]:
            visible=[r for r in episode['evidence'] if r['role']=='candidate_case']
            hashes={r['source_hash'] for r in visible}
            assert len(hashes)==1
            expected_hash=next(iter(hashes));raw=(args.sources_root/pair['candidate_case']).read_bytes()
            index=build_index(pair['candidate_case'],'q313-host-review-only',expected_hash,raw)
            for low,high,declared_left,declared_right in matches:
                for number in range(int(low),int(high)+1):
                    located=index.paragraph(number)
                    spans=[list(r.span_bytes) for r in located]
                    grants=episode['grants']+episode['extra_grants']
                    human.append(dict(episode_id=episode['episode_id'],request_id=episode['request_id'],
                        case_id=pair['candidate_case'],source_hash=expected_hash,paragraph_number=number,index_spans=spans,
                        host_literal_resolution=resolve(raw,number),declared_ag_span=[int(declared_left),int(declared_right)],
                        declared_span_paragraph_markers=[dict(r.attributes).get('number') for r in index.lookup(int(declared_left),int(declared_right),kinds='paragraph')],
                        annotation_consistency='UNVERIFIED_REFERENCE;COMPARE_PARAGRAPH_AND_BYTE_BINDINGS',
                        unique_marker=len(spans)==1,visible_coverage=any(r['span_bytes'][0]<=s[0] and s[1]<=r['span_bytes'][1] for s in spans for r in visible),
                        bounded_context_permission=any(g['role']=='candidate_case' and g['case_id']==pair['candidate_case']
                            and g['source_hash']==expected_hash and g['episode_id']==episode['episode_id'] and g['need_id']==episode['need_id']
                            and g['valid_from_seq']<=episode['cutoff_seq']<=g['valid_through_seq'] and 'read_source' in g['actions']
                            and g['span_bytes'][0]<=s[0] and s[1]<=g['span_bytes'][1] for s in spans for g in grants),
                        paragraph_tool_permission='OTHER_TYPE_NOT_CONVERTED',prior_delivery='UNKNOWN_WITHOUT_RECEIPT_PREFIX',
                        origin='HUMAN_AG_EXPECTATION_POST_LOCK_NOT_AUTOMATIC',content_returned=False))
    dump(destination/'HUMAN_POTENTIAL_TARGETS.json',human)
    # A complete UNKNOWN template exposes the missing independent review layer;
    # it is not manufactured gold or an assessment based on TP/FP membership.
    annotations=dict(analysis_sha256=lock['analysis_sha256'],reviewer='UNASSESSED_TEMPLATE_NOT_INDEPENDENT_GOLD',
        provenance='No independent needed-passage span annotations supplied; label group does not determine usefulness.',
        annotations=[dict(suggestion_id=r['suggestion_id'],label='UNKNOWN',evidence_refs=[r['evidence_ref']],
            reason='NO_INDEPENDENT_NEEDED_PASSAGE_LABEL') for r in analysis['suggestion_rows']],potential_targets=[])
    dump(destination/'UNKNOWN_REVIEW_TEMPLATE.json',annotations)
    dump(destination/'POST_LOCK_SUMMARY.json',dict(analysis_sha256=lock['analysis_sha256'],
        label_source_sha256=sha256(args.labels.read_bytes()).hexdigest(),pairs=len(pairs),
        review_fn_pairs=sum(r['evaluation_layer']=='REVIEW_FN' for r in pairs),review_fn_episodes=len(fn_episodes),
        outside_review_fn_pairs=sum(r['evaluation_layer']=='SHORTLIST_CUTOFF_FN_OUTSIDE_REVIEW' for r in pairs),
        review_fn_suggestions=sum(r['query_suggestions']+r['candidate_suggestions'] for r in pairs if r['evaluation_layer']=='REVIEW_FN'),
        human_potential_paragraphs=len(human),independent_usefulness_annotations_available=False,
        candidate_suggestion_usefulness=dict(USEFUL=0,EXCESS=0,UNKNOWN=sum(r['role']=='candidate_case' for r in analysis['suggestion_rows'])),
        no_labels_in_algorithm=True,no_permission_expansion=True,no_text_outside_grant_returned=True))
    print(json.dumps(dict(review_fn_episodes=len(fn_episodes),human_target_rows=len(human),pairs=len(pairs))))


if __name__=='__main__':main()
