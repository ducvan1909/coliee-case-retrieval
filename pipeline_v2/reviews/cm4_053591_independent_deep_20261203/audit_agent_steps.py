"""Audit actual controller actions, preserving all sealed execution artifacts."""
from collections import Counter,defaultdict
from hashlib import sha256
import json
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent


def main():
    trace=[json.loads(l)for l in(OUT/'trace.jsonl').read_text(encoding='utf-8').splitlines()if l.strip()]
    terminal=json.loads((ROOT/'cache/cm4-prepared/3fc4f476ea665833cf00b976-97637f2e8053/execution/terminal-review.json').read_bytes())
    raw_actions=json.loads((OUT/'verified-model-actions.json').read_bytes())
    by_request={r['request_id']:r for r in raw_actions}
    decisions={d['request_id']:d for ds in terminal['decisions'].values()for d in ds.values()}
    search=set(terminal['query_review']['queries'])
    observed=[];receipt=None;before={}
    for row in trace:
        if row['event']=='controller_receipt':receipt=row['receipt']
        elif row['event']in('progress_guard','progress_guard_checkpoint'):
            if receipt:
                rid=receipt['request_id']
                if rid in by_request:
                    saved=by_request[rid]
                    data=(OUT/'model-actions'/(rid+'.json')).read_bytes()
                    assert sha256(data).hexdigest()==saved['text_sha256']and len(data)==saved['text_bytes']
                    action=saved['model_action'];source='verified complete raw model JSON'
                elif rid in decisions:
                    d=decisions[rid];assert d['action_id']==row['action_id']
                    action={'action':'conclude_candidate','args':{k:d[k]for k in('citation_relation','a_refs','identity_refs','b_refs','reason')}}
                    source='accepted durable terminal decision'
                elif row['action_id']in search:
                    action={'action':'search_corpus'};source='accepted search action ID in terminal query review'
                else:raise AssertionError(('Unclassified action',rid))
                observed.append({'request_id':rid,'action_id':row['action_id'],'action':action,'source':source,
                    'before':before,'after':row.get('context')or{},'input_tokens':receipt['input_tokens'],
                    'output_tokens':receipt['output_tokens'],'provider_seconds':receipt['latency_ms']/1000,
                    'ledger_seq_after':row['ledger_seq']})
                receipt=None
            before=row.get('context')or{}
    assert len(observed)==438
    steps=defaultdict(Counter)
    for row in observed:steps[row['action']['action']].update(requests=1,input_tokens=row['input_tokens'],output_tokens=row['output_tokens'],provider_seconds=row['provider_seconds'])
    reads=[r for r in observed if r['action']['action']in('read_query_citation_context','read_candidate_identity')]
    nonfinal=[r for r in observed if r['before'].get('mode')=='assessment'and r['action']['action']!='conclude_candidate']
    pairs={(r['before'].get('need_id'),r['before'].get('candidate_id'))for r in nonfinal}
    q=next(q for q in terminal['query_review']['queries']if q.startswith('6e4c43f26c51'))
    need=terminal['query_review']['queries'][q]['need_id']
    selected=[d['candidate_id']for d in terminal['decisions'][q].values()if d['citation_relation']=='cites_B']
    assert len(selected)==6
    explicit_read_by_selected={c:[r['action']['action']for r in reads if r['before'].get('candidate_id')==c and r['before'].get('need_id')==need]for c in selected}
    checks={
        'all_post_restart_requests_accounted_for':len(observed),
        'pre_restart_survey_requests_from_usage':trace[0]['usage']['requests'],
        'all_controller_requests':len(observed)+trace[0]['usage']['requests'],
        'post_restart_input_plus_restored_input':sum(r['input_tokens']for r in observed)+trace[0]['usage']['charged_input_tokens'],
        'source_files_changed':[],
        'literal_paragraph_reads':sum(r['action']['action']=='read_case_passages'for r in observed),
        'attribution_reads':sum(r['action']['action']=='read_passage_attribution'for r in observed),
        'additional_read_actions':len(reads),
        'pairs_with_additional_reads':len({(r['before'].get('need_id'),r['before'].get('candidate_id'))for r in reads}),
        'pairs_finalized_on_first_candidate_review':183-len(pairs),
        'lagace_selected_candidates_additional_reads':explicit_read_by_selected,
    }
    assert checks['all_controller_requests']==466 and checks['post_restart_input_plus_restored_input']==2051962
    frozen=json.loads((ROOT/'pipeline_v2/reviews/cm4_provider_pins_20261203/frozen-code.json').read_bytes())['code']
    checks['source_files_changed']=[p for p,h in frozen.items()if sha256((ROOT/p).read_bytes()).hexdigest()!=h]
    assert not checks['source_files_changed']
    report={'status':'READ_ONLY_AGENT_ACTION_AUDIT','checks':checks,'steps':dict(steps),'actions':observed,
        'recommendations':[
            {'step':'survey/source scope','change':'Preserve literal leading attribution and following citation via existing supports/grouping before retrieval freeze; do not merge on topic alone.',
             'acceptance':'A18/A21/A25 retain the selected authority relation; separate outer and inner targets when justified, not every sentence as a new citation.'},
            {'step':'retrieval evidence','change':'Separate short B identity headers from legal passage competition; compare pool preservation and lead changes independently at50/10.',
             'acceptance':'Measure target-specific channel/pool/passages/shortlist and physical requests; no claim from global gold alone.'},
            {'step':'candidate reads','change':'Use existing literal paragraph reader when scoped A gives paragraph references and B identity is otherwise nonunique; missing/ambiguous markers are structural feedback, not automatic rejection.',
             'acceptance':'Lagace cases receive actual23/24 or explicit marker feedback before a partial-identity positive; avoid a blanket nonempty b_refs rule.'},
            {'step':'final packet','change':'Stop collapsing judge/year compatibility into a positive link. Reuse existing refs; if final packet reveals a gap, provide a bounded return to evidence before locking.',
             'acceptance':'Evaluate TP/FP/FN/unresolved on fixed real packets, including B quotes C positives; do not improve precision merely by making all cases unresolved.'},
            {'step':'scope status','change':'Make A-target scope state independent of positive/negative relation; current direct negative path derives bound from cites_other and unbound from unresolved.',
             'acceptance':'Same selected A scope remains stable across candidates; only an explicit A-scope revision changes it.'},
            {'step':'candidate navigation','change':'First activate/test existing guarded deterministic paging; then evaluate automatic next pending candidate for already committed exhaustive review, preserving pause/compare/defer.',
             'acceptance':'Same evidence delivery and decision opportunities; fewer model navigation requests; do not claim all20 page calls removable before replaying guards.'},
            {'step':'query closure','change':'Implement/wire the existing canonical summary hook from locked decisions; derive counts mechanically while preserving model requests to reopen a source need.',
             'acceptance':'038147 positive cannot be summarized as no selection; finalized unresolved stays semantically uncertain.'},
            {'step':'final consistency','change':'Flag competing positive decisions for the same A target and check only those groups with the model; preserve duplicate-file exceptions.',
             'acceptance':'No forced one-file-per-citation or forced winner; report conflicts and unresolved explicitly.'},
        ],'limits':{'new_inference':0,'production_changes':0,'remote_mutations':0,
            'remote_reads':'244 completed raw model JSON responses fetched by hashes recorded in sealed trace.',
            'savings':'Recorded token counts are current costs, not guaranteed savings from proposed changes.',
            'scope':'One completed discovery case; changes remain proposals and controlled experiments.'}}
    (OUT/'agent-step-audit.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'checks':checks,'steps':dict(steps)},ensure_ascii=True))


if __name__=='__main__':main()
