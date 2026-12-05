"""Read-only source-grounded audit of completed T1/T3; no provider dispatch."""
from collections import Counter,defaultdict
from hashlib import sha256
import json,re
from pathlib import Path

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
T1=ROOT/'cache/cm4-prepared/962ef1db5e91b75e2bd650df-86f0137a516a'
T3=ROOT/'cache/cm4-prepared/3fc4f476ea665833cf00b976-97637f2e8053'
CASES=ROOT/'data/task1_train_files_2026/cases'
GOLD={'009880.txt','030760.txt','036378.txt','038147.txt'}


def read(p):return json.loads(p.read_bytes())


def main():
    t1=read(T1/'execution/result.json')['result']['result']
    t3=read(T3/'execution/result.json')['result']['result']
    terminal_raw=(T3/'execution/terminal-review.json').read_bytes()
    assert sha256(terminal_raw).hexdigest()==t3['terminal_review']['sha256']
    assert len(terminal_raw)==t3['terminal_review']['bytes']
    terminal=json.loads(terminal_raw)
    trace_raw=(OUT/'trace.jsonl').read_bytes();export=read(OUT/'telemetry-export.json')
    ref=export['files']['work/native/trace.jsonl']
    assert len(trace_raw)==ref['bytes']and sha256(trace_raw).hexdigest()==ref['sha256']
    assert sha256((OUT/'telemetry-export.json').read_bytes()).hexdigest()==(OUT/'telemetry-export.sha256').read_text().strip()
    trace=[json.loads(line)for line in trace_raw.decode().splitlines()if line.strip()]
    final=next(r['result']for r in reversed(trace)if r['event']=='run_finished')
    code=read(ROOT/'pipeline_v2/reviews/cm4_provider_pins_20261203/frozen-code.json')['code']
    drift=[name for name,h in code.items()if sha256((ROOT/name).read_bytes()).hexdigest()!=h]
    assert not drift
    for record in terminal['source_records'].values():
        raw=(CASES/record['case_id']).read_bytes();left,right=record['span_bytes']
        assert sha256(raw).hexdigest()==record['source_hash']
        assert raw[left:right].decode()==record['text']
    raw_cache={};first_para={}
    def header(p):
        case=p['case_id']
        if case not in first_para:
            raw_cache[case]=(CASES/case).read_bytes()
            match=re.search(rb'(?m)^\s*\[(?!\d{4}\])\d+\]',raw_cache[case])
            first_para[case]=match.start()if match else None
        end=first_para[case]
        left,right=p['span_bytes']
        text=raw_cache[case][left:right].decode()
        # Short literal opening identity only. Do not misclassify headnotes,
        # case summaries or cited-authority tables before numbered paragraphs.
        return (end is not None and right<=end and left<=1 and right-left<=128
                and 'Federal Court' in text and 'Counsel:' not in text)
    retention=[];changes=[];shared=0;different=0;header_counts=defaultdict(Counter);perquery=[]
    for i,q in enumerate(t1['queries'],1):
        arms=q['arms'];so=arms['source_only'];du=arms['dual']
        pools={k:set(v['dual_retrieval']['rerank_pool'])for k,v in arms.items()}
        retention.append(len(pools['source_only']&pools['dual']))
        changes.append({'query':i,'source_span':so['m6_source_need']['a_anchor']['span_bytes'],
                        'gold_lost':sorted((pools['source_only']-pools['dual'])&GOLD),
                        'gold_gained':sorted((pools['dual']-pools['source_only'])&GOLD)})
        maps={k:{p['hit_ref']:p for p in v['dual_retrieval']['scored_passages']}for k,v in arms.items()}
        for refid in maps['source_only'].keys()&maps['dual'].keys():
            shared+=1;different+=maps['source_only'][refid]['score']!=maps['dual'][refid]['score']
        row={'query':i,'source_span':so['m6_source_need']['a_anchor']['span_bytes'],'arms':{}}
        for mode,o in arms.items():
            scored=o['dual_retrieval']['scored_passages'];hits=o['hits']
            counts={'scored_passages':len(scored),'header_scored':sum(map(header,scored)),
                    'shortlist_passages':len(hits),'header_shortlist':sum(map(header,hits))}
            header_counts[mode].update(counts)
            no_headers=[p for p in scored if not header(p)]
            row['arms'][mode]={**counts,'gold_shortlist':sorted({p['case_id']for p in hits}&GOLD),
                'gold_in_saved_scores_after_header_removal':[
                    {'case_id':c,'rank':next((n for n,p in enumerate(no_headers,1)if p['case_id']==c),None)}for c in sorted(GOLD)]}
            if i==10:
                row['arms'][mode]['actual_top10']=[{k:p[k]for k in('case_id','span_bytes','score','origins')}for p in hits]
                row['arms'][mode]['top10_after_header_removal']=[{k:p[k]for k in('case_id','span_bytes','score')}for p in no_headers[:10]]
        perquery.append(row)
    qs=terminal['query_review']['queries'];needq={v['need_id']:q for q,v in qs.items()}
    profiles=defaultdict(Counter);byq=defaultdict(Counter);stage=Counter();context={}
    for row in trace:
        if row['event']in('progress_guard','progress_guard_checkpoint'):context=row.get('context')or{}
        elif row['event']=='stage_finished':stage[row['stage']]+=row.get('stage_elapsed_seconds',0)
        elif row['event']=='controller_receipt':
            rc=row['receipt'];profile=rc['prompt_profile_id']
            values={'requests':1,'input_tokens':rc['input_tokens'],'output_tokens':rc['output_tokens'],
                    'provider_seconds':rc.get('latency_ms',0)/1000}
            profiles[profile].update(values)
            q=needq.get(context.get('need_id'),'no_active_need')
            byq[q].update(values)
    searched=[v for v in final['context']['source_gate'].values()if v['status']=='searched']
    decision_groups=defaultdict(list);labels=Counter();contradictions=[];selected=[]
    for q,row in qs.items():
        for c,d in row['candidate_conclusions'].items():
            labels[(d['citation_relation'],d['target_status'])]+=1
            decision_groups[(q,json.dumps(d['scope'],sort_keys=True))].append(d)
            if d['citation_relation']=='cites_B':selected.append({'query_id':q,'case_id':c,
                'reason':d['reason'],'b_refs':d['b_refs'],'identity_spans':[terminal['source_records'][r]['span_bytes']for r in d['identity_refs']]})
        positive=sum(d['citation_relation']=='cites_B'for d in row['candidate_conclusions'].values())
        reason=row['conclusion']['reason']
        if positive and re.search(r'no candidate|no selected|all.*not_select',reason,re.I):
            contradictions.append({'query_id':q,'positive_pairs':positive,'query_reason':reason})
    qcost=[{'query_id':q,'span':qs[q]['source_need']['a_anchor']['span_bytes']if q in qs else None,**v}for q,v in byq.items()]
    report={'scope':'One discovery case; read-only saved-score counterfactuals, no new inference.',
        'verified':{'active_code_pins':len(code),'source_records':len(terminal['source_records']),
                    'terminal_review_sha256':t3['terminal_review']['sha256'],'trace_sha256':ref['sha256'],
                    'trace_receipts':sum(p['requests']for p in profiles.values()),'controller_requests_total':t3['components']['controller']['requests'],
                    'receipts_before_trace_restart':trace[0]['usage']['requests']},
        'retrieval':{'source_pool_slots':sum(len(q['arms']['source_only']['dual_retrieval']['rerank_pool'])for q in t1['queries']),
            'source_pool_slots_retained_by_dual':sum(retention),'retention_per_query':retention,
            'pool_gold_changes':[r for r in changes if r['gold_lost']or r['gold_gained']],
            'shared_scored_passages':shared,'shared_score_differences':different,
            'header_definition':'start<=1, length<=128 bytes, Federal Court text, no Counsel, ends before first numbered paragraph; excludes substantive headnotes',
            'headers_by_arm':dict(header_counts),'perquery':perquery},
        'survey':{'searched_needs':len(searched),'context_incomplete':sum(not r['context_complete']for r in searched),
            'without_supports':sum(not r.get('a_supports')for r in searched),
            'supports_outside_proposition':sum(any(s['span_bytes']!=r['proposition']['span_bytes']for s in r.get('a_supports',[]))for r in searched),
            'searched_details':[{'span':r['proposition']['span_bytes'],'reason_query':r['reason'],
                'attribution':r['attribution'],'context_complete':r['context_complete'],
                'supports':r.get('a_supports',[])}for r in searched]},
        'decision':{'relation_and_scope_status':{'/'.join(k):v for k,v in labels.items()},
            'scope_groups':len(decision_groups),'mixed_bound_groups':sum(len({d['target_status']for d in ds})>1 for ds in decision_groups.values()),
            'selected':selected,'query_reason_contradictions':contradictions,
            'missing_gold_reviewed_pairs':{c:sum(c in ds for ds in terminal['decisions'].values())for c in('009880.txt','036378.txt')}},
        'cost':{'post_restart_profiles':dict(profiles),'by_pre_request_active_need':qcost,
            'scope_note':'Per-query grouping uses active need before request; includes associated navigation and conclusions, not exact intervention savings.',
            'timed_stages_seconds':dict(stage),'controller_total':t3['components']['controller'],
            'final_cost':t3['cost'],'unknown_cost':t3['unknown_cost']},
        'review_limits':{'independent_agents':'Both supplied concrete findings but final turns hit usage limits. Main independently verified all numerical findings in this JSON.',
            'new_provider_calls':0,'remote_mutations':0,'production_edits':0,
            'temporal_filter':'No unverified date inferred from facts; no full filtered retrieval rerun.',
            'semantic_quality':'No proposed fix has yet been validated with new model decisions.'}}
    (OUT/'findings.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'verified':report['verified'],'retrieval':{k:v for k,v in report['retrieval'].items()if k!='perquery'},
        'survey':{k:v for k,v in report['survey'].items()if k!='searched_details'},'profiles':dict(profiles),
        'decision':{k:v for k,v in report['decision'].items()if k!='selected'}},ensure_ascii=True))


if __name__=='__main__':main()
