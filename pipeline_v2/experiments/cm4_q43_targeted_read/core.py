"""Offline need-scoped targeted read; simulated delivery never runtime authority."""
import re,json
from hashlib import sha256
from copy import deepcopy
from pipeline_v2.experiments.context_manager_v2.whole_case_source_index import build_index

VERSION='cm4-q43-targeted-read-v1'
SCOPE=('query_case_id','need_id','search_query_id','candidate_case_id','variant','session_id','cutoff_seq')

def digest(raw):return sha256(raw).hexdigest()
def strict(value,keys):
    if not isinstance(value,dict) or set(value)!=set(keys):raise ValueError('Unexpected or missing fields')
def interval(value,raw):
    if not isinstance(value,list) or len(value)!=2 or any(type(v)is not int for v in value) or not 0<=value[0]<value[1]<=len(raw):raise ValueError('Invalid byte span')
    try:raw[:value[0]].decode('utf-8');raw[:value[1]].decode('utf-8')
    except UnicodeDecodeError as error:raise ValueError('Offset splits UTF8') from error

def locate(index,marker):
    raw=index.raw_bytes;text=raw.decode('utf-8');a,b=marker['span_bytes'];start=len(raw[:a].decode('utf-8'));end=len(raw[:b].decode('utf-8'))
    if marker['kind']=='footnote':
        number=re.search(r'(?i)\b(?:footnote|note)\s*(\d+)\b',marker['text'])
        if not number:return dict(status='UNKNOWN',reason='NO_EXPLICIT_FOOTNOTE_NUMBER',targets=[])
        number=int(number[1]);entries=[]
        # Labelled body declarations, not arbitrary occurrences in prose.
        pattern=r'(?im)^\s*(?:\[\s*)?(?:Footnote|Note)\s+(\d+)\s*(?:\]|[.:])?[^\S\r\n]*(.*)$'
        labels=list(re.finditer(pattern,text))
        for n,label in enumerate(labels):
            if int(label[1])!=number:continue
            high=labels[n+1].start() if n+1<len(labels) else len(text)
            body_start=label.start(2)
            body=text[body_start:high]
            # Explicit document terminators do not become footnote body.
            stop=re.search(r'(?im)^\s*(?:\[End of document\]|Solicitors of record|Counsel of record)(?:\s|$)',body)
            if stop:high=body_start+stop.start();body=text[body_start:high]
            low=body_start+len(body)-len(body.lstrip());high=body_start+len(body.rstrip())
            if low<high:entries.append([len(text[:low].encode('utf-8')),len(text[:high].encode('utf-8'))])
        # Numbered entries are accepted only below an explicit Footnote(s)
        # section heading. SourceIndex supplies the corresponding structural cue.
        headings=list(re.finditer(r'(?im)^[ \t]*(?:Footnotes?|Notes? de bas de page)[ \t]*:?[ \t]*\r?$',text))
        for hpos,heading in enumerate(headings):
            section_end=headings[hpos+1].start() if hpos+1<len(headings) else len(text)
            section=text[heading.end():section_end]
            end_marker=re.search(r'(?im)^\s*(?:\[End of document\]|Solicitors of record|Counsel of record)(?:\s|$)',section)
            if end_marker:section_end=heading.end()+end_marker.start();section=text[heading.end():section_end]
            numbered=list(re.finditer(r'(?m)^[ \t]*(\d+)[.)][ \t]*(.*)\r?$',section))
            for n,label in enumerate(numbered):
                if int(label[1])!=number:continue
                body_start=heading.end()+label.start(2)
                body_end=heading.end()+numbered[n+1].start() if n+1<len(numbered) else section_end
                body=text[body_start:body_end];lo=body_start+len(body)-len(body.lstrip());hi=body_start+len(body.rstrip())
                if lo<hi:entries.append([len(text[:lo].encode('utf-8')),len(text[:hi].encode('utf-8'))])
        entries=list(dict.fromkeys(tuple(span) for span in entries))
        entries=[list(span) for span in entries]
        if len(entries)>1:return dict(status='UNKNOWN',reason='AMBIGUOUS_DUPLICATE_FOOTNOTE_BODIES',targets=entries)
        if not entries:return dict(status='UNKNOWN',reason='NO_BODY_OR_UNSUPPORTED_GRAMMAR',targets=[])
        return dict(status='FOUND',reason='EXPLICIT_FOOTNOTE_BODY_GRAMMAR',targets=entries)
    if marker['kind'] in ('citation_introduction','antecedent'):
        paragraphs=[p for p in index.lookup(a,b,kinds='paragraph') if p.span_bytes[0]<=a and b<=p.span_bytes[1]]
        if len(paragraphs)>1:return dict(status='UNKNOWN',reason='AMBIGUOUS_CONTAINING_PARAGRAPH',targets=[])
        if paragraphs:
            low=paragraphs[0].span_bytes[0]
            prefix=raw[low:a].decode('utf-8')
            # Remove only the structural paragraph label, never select a name
            # or one of several semantic introductions by keyword matching.
            label=re.match(r'^\s*\[\d+\]\s*',prefix)
            if label:low+=len(prefix[:label.end()].encode('utf-8'))
            content=raw[low:a].decode('utf-8')
            low+=len(content[:len(content)-len(content.lstrip())].encode('utf-8'))
            if not raw[low:a].strip():return dict(status='UNKNOWN',reason='NO_PREFIX_IN_CONTAINING_PARAGRAPH',targets=[])
            if a-low>4096:return dict(status='UNKNOWN',reason='PARAGRAPH_CONTEXT_EXCEEDS_STRUCTURAL_BOUND',targets=[])
            relation='PARAGRAPH_PREFIX_CONTEXT_NOT_SEMANTIC_ATTRIBUTION' if marker['kind']=='citation_introduction' else 'PARAGRAPH_PREFIX_NOT_PROVEN_SUBJECT_IDENTITY'
            return dict(status='FOUND',reason=relation,targets=[[low,a]])
    if marker['kind']=='citation_introduction':
        low=text.rfind('\n',0,start)+1;fragment=text[low:start]
        if not fragment.strip():return dict(status='UNKNOWN',reason='NO_SAME_LINE_INTRODUCTION',targets=[])
        return dict(status='FOUND',reason='SAME_LINE_PRE_MARKER_CONTEXT_NOT_SEMANTIC_ATTRIBUTION',targets=[[len(text[:low].encode('utf-8')),a]])
    if marker['kind']=='antecedent':
        line_start=text.rfind('\n',0,start)+1;prior=text[:line_start].rstrip('\r\n')
        low=prior.rfind('\n')+1
        if not prior[low:].strip():return dict(status='UNKNOWN',reason='NO_ADJACENT_CONTEXT_LINE',targets=[])
        return dict(status='FOUND',reason='ADJACENT_PRECEDING_LINE_NOT_PROVEN_SUBJECT_IDENTITY',targets=[[len(text[:low].encode('utf-8')),len(prior.encode('utf-8'))]])
    raise ValueError('Unsupported target kind')

def execute(request,sources):
    strict(request,('version','scope','source','need','marker','grants','old_evidence','mock'))
    if request['version']!=VERSION:raise ValueError('Version mismatch')
    scope=request['scope'];strict(scope,SCOPE)
    if type(scope['cutoff_seq'])is not int or scope['cutoff_seq']<1 or any(not isinstance(scope[k],str) or not scope[k] for k in SCOPE[:-1]):raise ValueError('Invalid scope')
    source=request['source'];strict(source,('case_id','source_hash','role'))
    if source['role'] not in ('query_case','candidate_case') or source['case_id']!=scope[source['role']+'_id']:raise ValueError('Source role mismatch')
    raw=sources[source['case_id']]
    if digest(raw)!=source['source_hash']:raise ValueError('Wrong source hash')
    index=build_index(source['case_id'],'q43-v1',source['source_hash'],raw)
    need=request['need'];strict(need,('anchor_refs','association'))
    if not isinstance(need['anchor_refs'],list) or any(not isinstance(r,str) for r in need['anchor_refs']) or need['association'] not in ('EXPLICIT','INFERRED'):raise ValueError('Invalid need anchor binding')
    marker=request['marker'];strict(marker,('kind','span_bytes','text','ref'));interval(marker['span_bytes'],raw)
    if not isinstance(marker['text'],str) or raw[slice(*marker['span_bytes'])]!=marker['text'].encode('utf-8'):raise ValueError('Marker differs from source bytes')
    mock=request['mock'];strict(mock,('max_utf8_bytes','drop_target','emit_receipt'))
    if type(mock['max_utf8_bytes'])is not int or mock['max_utf8_bytes']<0 or type(mock['drop_target'])is not bool or type(mock['emit_receipt'])is not bool:raise ValueError('Invalid mock fitter')
    if not isinstance(request['grants'],list) or not isinstance(request['old_evidence'],list):raise ValueError('Expected arrays')
    grants=[];ids=set()
    for grant in request['grants']:
        strict(grant,('id','scope','source','span_bytes','tool','target_ref','valid_from_seq','valid_through_seq'))
        if not isinstance(grant['id'],str) or not grant['id'] or grant['id'] in ids:raise ValueError('Duplicate/invalid grant ID')
        ids.add(grant['id']);strict(grant['scope'],SCOPE);strict(grant['source'],('case_id','source_hash','role'))
        if grant['source']!=source or grant['scope']!=scope:continue
        interval(grant['span_bytes'],raw)
        if type(grant['valid_from_seq'])is not int or type(grant['valid_through_seq'])is not int or not 0<grant['valid_from_seq']<=scope['cutoff_seq']<=grant['valid_through_seq']:continue
        expected=('read_query_citation_context',) if source['role']=='query_case' else ('read_passage_attribution','read_candidate_identity')
        if grant['tool'] in expected and isinstance(grant['target_ref'],str) and grant['target_ref']:grants.append(grant)
    old=deepcopy(request['old_evidence']);refs=set()
    for row in old:
        strict(row,('ref','text','role','case_id','source_hash','span_bytes'))
        rowraw=sources[row['case_id']]
        if row['role'] not in ('query_case','candidate_case') or row['case_id']!=scope[row['role']+'_id'] or digest(rowraw)!=row['source_hash']:raise ValueError('Old evidence wrong role/source')
        interval(row['span_bytes'],rowraw)
        if rowraw[slice(*row['span_bytes'])]!=row['text'].encode('utf-8'):raise ValueError('Old evidence text mutation')
        if not all(isinstance(row[k],str) and row[k] for k in ('ref','text')) or row['ref'] in refs:raise ValueError('Invalid old evidence')
        refs.add(row['ref'])
    anchor=next((r for r in old if r['ref']==marker['ref']),None)
    if anchor is None or marker['ref'] not in need['anchor_refs'] or any(anchor[k]!=source[k] for k in ('role','case_id','source_hash')) or not anchor['span_bytes'][0]<=marker['span_bytes'][0]<marker['span_bytes'][1]<=anchor['span_bytes'][1]:raise ValueError('Marker is not a visible need anchor')
    found=locate(index,marker)
    if index.lookup(*marker['span_bytes'],kinds='quotation'):found=dict(status='UNKNOWN',reason='QUOTED_MARKER_CONTAINER_OWNERSHIP_UNKNOWN',targets=[])
    if found['status']=='FOUND' and any(index.lookup(*span,kinds='quotation') for span in found['targets']):found=dict(status='UNKNOWN',reason='TARGET_QUOTATION_CONTAINER_OWNERSHIP_UNKNOWN',targets=[])
    if need['association']!='EXPLICIT':found=dict(status='UNKNOWN',reason='INFERRED_NEED_ASSOCIATION_NOT_TARGET_PROOF',targets=[])
    result=dict(version=VERSION,classification='OFFLINE_SIMULATED',scope=deepcopy(scope),source=deepcopy(source),marker=deepcopy(marker),locator=found,index_version=index.version,
        stages=dict(FOUND=found['status'],AUTHORIZED='UNKNOWN',FITTED='NOT_ATTEMPTED',SIMULATED_DELIVERED=False,CITABLE='UNKNOWN_REAL_GATE_NOT_REPLAYED'),
        model_payload=dict(excerpts=[{k:r[k] for k in ('ref','text')} for r in old]),host_target=None,simulated_receipt=None,exact_runtime_fitter='UNKNOWN',exact_tokens='UNKNOWN',runtime_authority=False)
    if found['status']!='FOUND':return result
    target=found['targets'][0];offers=[g for g in grants if g['span_bytes'][0]<=target[0] and target[1]<=g['span_bytes'][1]]
    if not offers:
        result['stages']['AUTHORIZED']='NO_PERMISSION';result['read_request_needed']=dict(source=source,span_bytes=target,purpose=marker['kind']);return result
    offer=min(offers,key=lambda g:g['span_bytes'][1]-g['span_bytes'][0]);result['stages']['AUTHORIZED']='AUTHORIZED_CONTEXT_WINDOW_ONLY'
    result['host_target']=dict(span_bytes=target,source_hash=source['source_hash'],grant_id=offer['id'],tool=offer['tool'],target_ref=offer['target_ref'],relation=found['reason'],actual_delivery_span=deepcopy(offer['span_bytes']))
    target_ref='targeted_context'
    while target_ref in refs:target_ref+='_'
    target_text=index.slice(*offer['span_bytes']).decode('utf-8');new=dict(ref=target_ref,text=target_text)
    old_bytes=sum(len(r['text'].encode('utf-8')) for r in old)
    if old_bytes>mock['max_utf8_bytes']:
        result['stages']['FITTED']='UNFIT_OLD_EVIDENCE_MOCK';return result
    total=old_bytes+len(target_text.encode('utf-8'))
    if mock['drop_target'] or total>mock['max_utf8_bytes']:
        result['stages']['FITTED']='DROPPED_NEW_FIRST_MOCK';return result
    result['model_payload']['excerpts'].append(new);result['stages']['FITTED']='FITTED_MOCK_ONLY'
    result['host_target'].update(model_ref=target_ref,offered_text_sha256=digest(target_text.encode('utf-8')),fitted_payload_sha256=object_hash(result['model_payload']))
    if mock['emit_receipt']:
        result['simulated_receipt']=dict(kind='ISOLATED_MOCK_RECEIPT',scope=deepcopy(scope),source_hash=source['source_hash'],span_bytes=deepcopy(offer['span_bytes']),text_sha256=digest(target_text.encode('utf-8')),ref=target_ref,grant_id=offer['id'],scope_sha256=object_hash(scope),fitted_payload_sha256=object_hash(result['model_payload']))
        result['stages']['SIMULATED_DELIVERED']=True
        validate_receipt(result,result['simulated_receipt'])
        result['stages']['CITABLE']='MOCK_CITABLE_UNDER_DECLARED_FIXTURE_POLICY'
    return result


def object_hash(value):return digest(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8'))

def validate_receipt(result,receipt):
    strict(receipt,('kind','scope','source_hash','span_bytes','text_sha256','ref','grant_id','scope_sha256','fitted_payload_sha256'))
    target=result.get('host_target')
    if result['stages']['SIMULATED_DELIVERED'] is not True or result.get('simulated_receipt')!=receipt:raise ValueError('No matching isolated simulated receipt was emitted')
    if not target or result['stages']['FITTED']!='FITTED_MOCK_ONLY' or result['stages']['AUTHORIZED']!='AUTHORIZED_CONTEXT_WINDOW_ONLY':raise ValueError('Receipt for unfitted/unauthorized evidence')
    if receipt['kind']!='ISOLATED_MOCK_RECEIPT' or receipt['scope']!=result['scope'] or receipt['scope_sha256']!=object_hash(result['scope']) or receipt['source_hash']!=result['source']['source_hash'] or receipt['span_bytes']!=target['actual_delivery_span'] or receipt['grant_id']!=target['grant_id']:raise ValueError('Receipt binding mismatch')
    if receipt['ref']!=target['model_ref'] or receipt['text_sha256']!=target['offered_text_sha256'] or receipt['fitted_payload_sha256']!=target['fitted_payload_sha256']:raise ValueError('Receipt does not bind the newly fitted target')
    rows=[r for r in result['model_payload']['excerpts'] if r['ref']==receipt['ref']]
    if len(rows)!=1 or digest(rows[0]['text'].encode('utf-8'))!=receipt['text_sha256'] or object_hash(result['model_payload'])!=receipt['fitted_payload_sha256']:raise ValueError('Receipt fitted bytes mismatch')
    return True
