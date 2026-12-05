"""Check delivered context, canonical projection and the predeclared stop criterion."""
from collections import Counter
from hashlib import sha256
import json

from pipeline_v2.agent_harness.ledger import Ledger
from pipeline_v2.experiments.cm4_citation_p3 import core as p3
from .audit import ROOT, RUN, OUT, read, write, files_at


def union(spans):
    out=[]
    for lo,hi in sorted(spans):
        if out and lo<=out[-1][1]: out[-1][1]=max(out[-1][1],hi)
        else: out.append([lo,hi])
    return out


def main():
    before=files_at(RUN)
    result=read(RUN/'result.json');packets=read(OUT/'source_packets.json')
    previous=read(ROOT/'pipeline_v2/reviews/cm4_citation_p2_followup_results_20261127/source_packets.json')
    criteria_path=ROOT/'pipeline_v2/reviews/cm4_citation_last_20261127/evaluation_criteria.json'
    preflight=read(criteria_path.parent/'preflight_validation.json')
    assert sha256(criteria_path.read_bytes()).hexdigest()==preflight['evaluation_criteria_sha256']
    events=Ledger(RUN/'session').read()
    admitted={e['request_id']:e for e in events if e['kind']=='request_admitted'}
    replies={e['request_id']:e for e in events if e['kind']=='request_result'}
    rows={}
    for name,packet in packets.items():
        edge=packet['edge'];query_id=edge['query_id'];case=edge['candidate_id']
        a=admitted[edge['request_id']];payload=json.loads(a['payload'])
        assert payload['m6']['fixed_automatic_packet'] is True
        assert {t['name'] for t in payload['available_tools']}=={
            'conclude_candidate','request_identity_check','return_to_candidates'}
        metadata=payload['m6']['automatic_evidence']
        assert metadata['original_A_anchor']==edge['original_anchor_span']
        closure=result['context']['query_conclusions'][query_id]
        summary=closure['canonical_summary']
        close=next(e for e in replies.values() if e['action']['action']=='conclude_search_query'
                   and admitted[e['request_id']]['cm_search_query_id']==query_id)
        model_reason=close['action']['args']['reason']
        assert closure['model_reason']==summary['model_query_reason']==model_reason
        assert summary['relation_counts']=={r:int(r==edge['relation']) for r in ('cites_B','cites_other','unresolved')}
        assert not summary['pending']
        assert summary['unresolved']==([case] if edge['relation']=='unresolved' else [])
        assert summary['accepted_conclusions'][case]['reason']==edge['reason']
        received=packet['excerpts'];original=previous[name]['excerpts']
        spans={side:union([r['span_bytes'] for r in received if (r['case_id']==case)==(side=='B')]) for side in ('A','B')}
        old_spans={side:union([r['span_bytes'] for r in original if (r['case_id']==case)==(side=='B')]) for side in ('A','B')}
        used_a=[r for r in received if r['ref'] in edge['refs']['a_refs']]
        rows[name]={
            'relation':edge['relation'],'previous_relation':previous[name]['edge']['relation'],
            'reason':edge['reason'],'request_id':edge['request_id'],'action_id':edge['action_id'],
            'selected_scope':edge['selected_scope'],'original_anchor_span':edge['original_anchor_span'],
            'selected_A_texts':[r['text'] for r in used_a],
            'received_union':spans,'previous_received_union':old_spans,
            'new_unique_bytes_vs_previous_receipt':{side:sum(hi-lo for lo,hi in spans[side])-sum(hi-lo for lo,hi in old_spans[side]) for side in ('A','B')},
            'received_auto_metadata':metadata,'host_conclusion':closure,
            'model_query_reason':model_reason,'binary_gold':None,
            'decision_manifest':packet['decision_manifest'],
        }
    assert any('per Dube, J., at para. 9' in text for text in rows['Q49_087624']['selected_A_texts'])
    b17=(ROOT/'data/task1_train_files_2026/cases/024069.txt').read_bytes()[7960:8147]
    assert any(b17.decode() in r['text'] for r in packets['Q56_024069']['excerpts'] if r['case_id']=='024069.txt')
    assert rows['Q39_008851']['received_union']['B']==[[0,2264]]
    trace=[json.loads(line) for line in (RUN/'trace.jsonl').read_text(encoding='utf-8').splitlines()]
    guards=[r for r in trace if r.get('event')=='progress_guard']
    assert len(guards)==18 and all(not r['warning'] and not r['stop'] for r in guards)
    draft=p3.inspect(ROOT/'cache/cm4-citation-p3-infrastructure-draft-v2-20261127')
    assert len(draft['records'])==20 and all(r['status']=='planned' for r in draft['records'])
    assert not draft['real_execution_ready']
    assert before==files_at(RUN)
    write('semantic_review.json',{
        'criteria_sha256':sha256(criteria_path.read_bytes()).hexdigest(), 'cases':rows,
        'relations':dict(Counter(e['relation'] for e in result['edges'])),
        'canonical_host_summary':'PASS_for_all6_accepted_records_not_model_reason_improvement',
        'protocol_observed_paths':'PASS','positive_frozen_model_paths_exercised':0,
        'semantic_acceptance':'not_accepted_for_promotion',
        'stop_rule_triggered':True,'stop_basis':['Q38_unjustified_identity_exclusion_despite_bridge',
                                               'Q49_source_attribution_error_despite_received_and_selected_context'],
        'Q52_AG_interpretation_correction':'B is explicitly an appeal. Same-order attribution to A is not established; this is not proof the model factual claim about appellate status is false.',
        'Q39_disposition':'Factual paragraph-count error fixed; absence of7 is a genuine clue, binary identity remains unadjudicated.',
        'action':'Close this P2 repair cycle; no further prompt/judge/context iteration or automatic P3/full290.',
        'p3_planned_jobs':20,'new_provider_calls':0,'production_edits':0,
        'namespace_unchanged':True,'guard_checks_without_warning_or_stop':18,
        'limits':'Output distribution is not accuracy/F1. Multiple treatment variables changed; no causal model-quality claim.'})
    print(json.dumps({'status':'STOP_RULE_TRIGGERED','requests':18,'canonical_summaries':6,
                      'semantic_stop_basis':['Q38','Q49'],'p3_planned':20,'new_provider_calls':0}))


if __name__=='__main__':main()
