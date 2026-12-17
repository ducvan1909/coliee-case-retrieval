"""Label-free dual candidate fusion; frozen branch outputs only."""
from copy import deepcopy
from math import isfinite
from pipeline_v2.agent_harness.contracts import fingerprint

CHANNELS = {'case_bm25','passage_bm25','dense_passage'}

def bind(branches):
    return {'branches':deepcopy(branches),'binding':fingerprint(branches)}

def validate(data):
    if set(data) != {'branches','binding'} or fingerprint(data['branches']) != data['binding']:
        raise ValueError('Binding or input schema mismatch')
    branches=data['branches']
    if not isinstance(branches,dict) or len(branches)>2: raise ValueError('Invalid branches')
    for name,rows in branches.items():
        if not isinstance(name,str) or not name or not isinstance(rows,list) or len(rows)>50: raise ValueError('Missing/invalid branch rows')
        seen=set()
        for row in rows:
            if set(row)!={'case_id','channels','score'} or row['case_id'] in seen: raise ValueError('Invalid candidate schema/duplicate')
            seen.add(row['case_id'])
            if not isinstance(row['case_id'],str) or not row['case_id']:raise ValueError('Invalid candidate ID')
            if type(row['score']) not in (int,float) or not isfinite(row['score']): raise ValueError('Invalid score')
            if set(row['channels'])-CHANNELS: raise ValueError('Unknown channel')
            for lead in row['channels'].values():
                allowed={'case_id','rank','score','source_hash','span_bytes','passage_ids','passage_id'}
                if set(lead)-allowed: raise ValueError('Contaminated lead')
                if lead.get('case_id')!=row['case_id'] or type(lead.get('rank')) is not int or lead['rank']<1:raise ValueError('Invalid lead binding/rank')
                digest=lead.get('source_hash')
                if not isinstance(digest,str) or len(digest)!=64 or any(c not in '0123456789abcdef' for c in digest):raise ValueError('Invalid source hash')
                span=lead.get('span_bytes')
                if span is not None and (not isinstance(span,list) or len(span)!=2 or any(type(v) is not int for v in span) or not 0<=span[0]<span[1]):raise ValueError('Invalid source span')
                if type(lead.get('score')) not in (int,float) or not isfinite(lead['score']):raise ValueError('Invalid channel score')
    return branches

def rank(branches,k):
    scores={}
    for rows in branches.values():
        for position,row in enumerate(rows,1):
            case=row['case_id'];scores[case]=scores.get(case,0.)+1/(k+position)
    return sorted(scores,key=lambda c:(-scores[c],c))

def select(data,method='baseline'):
    branches=validate(data);base=rank(branches,60)
    if method=='baseline':return base[:50]
    if method=='rrf_k20':return rank(branches,20)[:50]
    if method not in ('quota10','protect5_agreement'):raise ValueError('Unknown fixed method')
    n=10 if method=='quota10' else 5
    protected={row['case_id'] for rows in branches.values() for row in rows[:n]}
    heads=[case for case in base if case in protected]
    rest=[case for case in base if case not in protected]
    if method=='protect5_agreement':
        families={case:set() for case in base}
        for rows in branches.values():
            for row in rows:
                for channel in row['channels']:
                    families[row['case_id']].add('dense' if channel=='dense_passage' else 'lexical')
        positions={case:i for i,case in enumerate(base)}
        rest.sort(key=lambda case:(-len(families[case]),positions[case]))
    return (heads+rest)[:50]
