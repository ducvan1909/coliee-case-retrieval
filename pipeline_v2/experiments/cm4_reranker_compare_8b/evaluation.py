"""Three-way ranking comparison; labels are reviewer judgements, not COLIEE gold."""
from .core import validate_input,ranked,digest


def comparison(payload,fourb,eightb,gold,oldlabels,newlabels):
    requests=validate_input(payload);ids={r['id'] for r in requests}
    if set(fourb)!=ids or set(eightb)!=ids:raise ValueError('Incomplete score coverage')
    arms=('baseline','4b','8b');unions={a:set() for a in arms};rows=[];review=[]
    for r in requests:
        scores={'baseline':r['baseline_scores'],'4b':fourb[r['id']],'8b':eightb[r['id']]}
        orders={a:ranked(r,scores[a]) for a in arms}
        row={'request_id':r['id'],'top10':{},'candidate_cases':{},'gold_ranks':{},'relevance':{}}
        for arm in arms:
            top=orders[arm][:10];cases={r['passages'][i]['case_id'] for i in top};unions[arm].update(cases)
            row['top10'][arm]=[r['passages'][i]['hit_ref'] for i in top];row['candidate_cases'][arm]=sorted(cases)
            row['gold_ranks'][arm]={case:next((n for n,i in enumerate(orders[arm],1) if r['passages'][i]['case_id']==case),None) for case in sorted(gold)}
        for i in sorted(set().union(*(set(v[:10]) for v in orders.values())),key=lambda i:digest([r['id'],r['passages'][i]['hit_ref']])):
            passage=r['passages'][i]
            review.append({'review_id':digest([r['id'],passage['hit_ref']]),'request_id':r['id'],'query':r['query'],'candidate_case':passage['case_id'],'passage':r['documents'][i],'source_hash':passage['source_hash'],'span_bytes':passage['span_bytes'],'open_ref':passage['open_ref']})
        rows.append(row)
    reviewids={v['review_id'] for v in review}
    for labels in (oldlabels,newlabels):
        if not isinstance(labels,dict) or set(labels)-reviewids or any(type(v)is not bool for v in labels.values()):raise ValueError('Invalid boolean review labels')
    if any(oldlabels[k]!=newlabels[k] for k in set(oldlabels)&set(newlabels)):raise ValueError('New labels conflict with frozen historical judgement')
    labels={**oldlabels,**newlabels};metrics={};wins={}
    for arm in arms:
        ps=[];rs=[];known=0
        for r in requests:
            row=next(x for x in rows if x['request_id']==r['id'])
            values=[labels.get(digest([r['id'],hit])) for hit in row['top10'][arm]]
            positive=sum(v is True for v in values);unknown=sum(v is None for v in values)
            row['relevance'][arm]={'positive':positive,'negative':sum(v is False for v in values),'unknown':unknown,'rr10_floor':next((1/n for n,v in enumerate(values,1) if v is True),0)}
            ps.append(positive/10);known+=sum(v is not None for v in values)
            rs.append(next((1/n for n,v in enumerate(values,1) if v is True),0))
        metrics[arm]={'precision_at10_known_positive_floor':sum(ps)/len(ps),'mrr_at10_known_positive_floor':sum(rs)/len(rs),'labeled_top10_slots':known,'total_top10_slots':len(requests)*10}
    for other in ('baseline','4b'):
        differences=[row['relevance']['8b']['positive']-row['relevance'][other]['positive'] for row in rows]
        wins[other]={'8b_wins':sum(n>0 for n in differences),'ties':sum(n==0 for n in differences),'8b_losses':sum(n<0 for n in differences),'scope':'known-positive counts; unknown retained'}
    pending=[r for r in review if r['review_id'] not in labels]
    report={'scope':'single query case frozen retrieval; not end-to-end COLIEE F1','gold_file_coverage':{a:sorted(unions[a]&set(gold)) for a in arms},'candidate_file_union':{a:len(unions[a]) for a in arms},'queries':rows,'known_positive_comparison':wins,'manual_relevance_metrics':metrics,'semantic_quality':'MANUAL_LABELS_COMPLETE' if not pending else 'PARTIAL_LABELS_UNKNOWN_KEPT_IN_DENOMINATOR','label_provenance':{'historical_AG_labels':len(oldlabels),'additional_labels':len(set(newlabels)-set(oldlabels)),'pending':len(pending),'note':'Reused historical AG judgements are not independently verified gold or proof of blind chronology'}}
    return report,review,pending
