"""Pure CPU, query-case-only input construction. Not connected to runtime."""
from hashlib import sha256
import re
from pipeline_v2.agent_harness.contracts import HarnessError

VERSION='cm4-reranker-input-builder-v1'
VARIANTS=('BASELINE','PROPOSITION','CONTEXT','ATTRIBUTION')
MAX_QUERY_CHARS=12000
MAX_SUPPORT_CHARS=4000

def digest(text):return sha256(text.encode('utf-8')).hexdigest()
def normalized(text):return ' '.join(text.split())

def build_variants(data):
    """Strict host input. Documents/labels/metadata cannot enter this API."""
    allowed={'baseline_query','baseline_query_sha256','retrieval_query','source_bound','source_query_contract','source_query_text','source','proposition','supports'}
    results=[]
    baseline_valid=False
    try:
        if not isinstance(data,dict):raise ValueError('Builder input must be an object')
        if set(data)-allowed:raise ValueError('Unsupported builder input')
        baseline=data.get('baseline_query')
        if not isinstance(baseline,str) or not baseline.strip():raise LookupError('Historical admission query unavailable')
        if digest(baseline)!=data.get('baseline_query_sha256'):raise ValueError('Baseline query hash mismatch')
        baseline_valid=True
        source=data['source']
        if set(source)!={'case_id','source_hash','text'}:raise ValueError('Invalid source schema')
        raw=source['text'].encode('utf-8')
        if sha256(raw).hexdigest()!=source['source_hash']:raise ValueError('Query case source hash mismatch')
        def verify(row):
            if set(row)-{'role','text','span_bytes','source_hash','case_id','ref'}:raise ValueError('Unsupported source row')
            if row.get('case_id',source['case_id'])!=source['case_id'] or row.get('source_hash',source['source_hash'])!=source['source_hash']:raise ValueError('Foreign source row')
            span=row['span_bytes']
            if not isinstance(span,list) or len(span)!=2 or any(type(x)is not int for x in span) or not 0<=span[0]<span[1]<=len(raw):raise ValueError('Invalid source span')
            if raw[span[0]:span[1]].decode('utf-8')!=row['text']:raise ValueError('Source text mismatch')
            if not row['text'].strip():raise ValueError('Empty source row')
            if not isinstance(row.get('ref'),str) or not row['ref'].strip():raise ValueError('Missing source ref')
        proposition=data['proposition'];verify(proposition)
        supports=data.get('supports',[])
        refs={}
        def bind_ref(row):
            verify(row)
            ref=row['ref']
            identity=(row.get('case_id',source['case_id']),row.get('source_hash',source['source_hash']),tuple(row['span_bytes']),row['text'])
            if ref in refs and refs[ref]!=identity:raise ValueError('Conflicting duplicate ref')
            refs[ref]=identity
            return ref
        baseline_refs=[bind_ref(proposition)]
        if data.get('source_bound'):
            for row in supports:
                if row.get('role') in ('citation','group_member','attribution'):
                    ref=bind_ref(row)
                    if ref not in baseline_refs:baseline_refs.append(ref)
            from .source_gate import query_text
            canonical={'proposition':proposition,'a_supports':supports}
            if data.get('source_query_contract'):canonical['source_query_contract']=data['source_query_contract']
            if query_text(canonical)!=data.get('source_query_text') or baseline!=data.get('source_query_text'):raise ValueError('Source-bound canonical query mismatch')
        elif baseline!=proposition['text']:raise ValueError('Legacy query differs from canonical anchor')
        retrieval=data.get('retrieval_query')
        if not isinstance(retrieval,str) or not retrieval.strip():raise LookupError('Approved retrieval query unavailable')
        def order(row):
            span=row.get('span_bytes')
            valid=isinstance(span,list) and len(span)==2 and all(type(x)is int for x in span)
            return (span if valid else [10**30,10**30],str(row.get('role','')),str(row.get('ref','')))
        ordered=sorted(supports,key=order)
        query=retrieval;used=[]
        added_chars=0
        def append(row):
            nonlocal query,added_chars
            ref=bind_ref(row)
            if ref and ref not in used:used.append(ref)
            if normalized(row['text']) in normalized(query):return
            if added_chars+len(row['text'])>MAX_SUPPORT_CHARS:raise LookupError('Additions exceed fixed CPU length guard')
            added_chars+=len(row['text'])
            query+='\n'+row['text']
        values={'BASELINE':(baseline,baseline_refs)}
        errors={};blocked=None
        for variant in VARIANTS[1:]:
            if blocked:errors[variant]=blocked;continue
            try:
                additions=([proposition] if variant=='PROPOSITION' else
                    [r for r in ordered if r.get('role') in ('citation','group_member','context','legal_context')][:2] if variant=='CONTEXT' else
                    [r for r in ordered if r.get('role')=='attribution'][:2])
                for row in additions:append(row)
                if len(query)>MAX_QUERY_CHARS:raise LookupError('Query exceeds fixed CPU length guard')
                values[variant]=(query,list(used))
            except (KeyError,TypeError,ValueError,UnicodeError,LookupError) as error:
                blocked=('UNKNOWN' if isinstance(error,(KeyError,LookupError)) else 'INVALID',str(error));errors[variant]=blocked
        seen={}
        for variant in VARIANTS:
            if variant in errors:
                state,reason=errors[variant];results.append({'variant':variant,'status':state,'reason':reason,'rerank_query':None,'query_sha256':None,'source_refs':[]});continue
            text,selected=values[variant]
            if len(text)>MAX_QUERY_CHARS:
                results.append({'variant':variant,'status':'UNKNOWN','reason':'Query exceeds fixed CPU length guard','rerank_query':None,'source_refs':selected});continue
            norm=normalized(text);same=seen.get(norm)
            status='IDENTICAL' if same else 'READY'
            results.append({'variant':variant,'status':status,'reason':'Identical to '+same if same else 'Verified query-case inputs',
                            'rerank_query':text,'query_sha256':digest(text),'source_refs':selected,'identical_to':same})
            seen.setdefault(norm,variant)
        return results
    except (KeyError,TypeError,ValueError,UnicodeError,LookupError,HarnessError) as error:
        status='UNKNOWN' if isinstance(error,(KeyError,LookupError)) else 'INVALID'
        failed=[{'variant':variant,'status':status,'reason':str(error),'rerank_query':None,'query_sha256':None,'source_refs':[]} for variant in VARIANTS]
        if baseline_valid:failed[0]={'variant':'BASELINE','status':'READY','reason':'Verified actual admission independent of construction failure','rerank_query':baseline,'query_sha256':digest(baseline),'source_refs':[]}
        return failed
