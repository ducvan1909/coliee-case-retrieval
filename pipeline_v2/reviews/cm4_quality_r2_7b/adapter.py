"""Export neutral history from exact pre-rerank artifacts; no label/score access."""
import argparse,json,sys
from pathlib import Path
from hashlib import sha256
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.reviews.cm4_quality_r2_5.audit_data import read,raw_bytes
from pipeline_v2.agent_harness.contracts import fingerprint

def export(locators,root,output):
    if output.exists():raise FileExistsError('History output exists')
    records=[]
    for line in locators.read_text(encoding='utf-8').splitlines():
        locator=json.loads(line);ids={k:locator[k] for k in ('run_id','query_case_id','search_query_id','need_id')}
        try:
            p=read(locator['prepared_path']);copy=dict(p);binding=copy.pop('binding')
            if fingerprint(copy)!=binding:raise ValueError('Preparation binding mismatch')
            if binding!=locator['prepared_binding']:raise ValueError('Preparation differs from externally frozen B0 binding')
            if sha256(raw_bytes(locator['admission_path'])).hexdigest()!=locator['admission_sha256']:raise ValueError('Admission hash mismatch')
            admission=read(locator['admission_path']);payload=admission['payload'];docs=payload['documents'];query=payload['query']
            if admission.get('request_id')!=locator['request_id']:raise ValueError('Admission request mismatch')
            if docs!=p['documents'] or query!=p['query']:raise ValueError('Actual admission ordered input mismatch')
            need=p['need'];source=need['a_sources'][0]
            if need.get('source_need_id')!=ids['need_id']:raise ValueError('Need binding mismatch')
            retrieval_proof=(need.get('retrieval_query_provenance') or {}).get('retrieval_query_sha256')
            if retrieval_proof and retrieval_proof!=sha256(need.get('retrieval_query','').encode()).hexdigest():raise ValueError('Approved retrieval query hash mismatch')
            if need.get('source_query_sha256') and need['source_query_sha256']!=sha256(query.encode()).hexdigest():raise ValueError('Source-bound query hash mismatch')
            if source['case_id']!=ids['query_case_id']:raise ValueError('Query case binding mismatch')
            raw=raw_bytes(root/'data/task1_train_files_2026/cases'/source['case_id'])
            if sha256(raw).hexdigest()!=source['source_hash']:raise ValueError('Query source changed')
            anchor=need['a_anchor'];prop={'text':raw[slice(*anchor['span_bytes'])].decode('utf-8'),'span_bytes':anchor['span_bytes'],
                'ref':anchor['source_ref'],'case_id':source['case_id'],'source_hash':source['source_hash']}
            supports=[{k:r[k] for k in ('role','text','span_bytes','source_hash','case_id','ref') if k in r} for r in need.get('a_supports',[])]
            for row,original in zip(supports,need.get('a_supports',[])):row['ref']=original.get('ref',original.get('source_ref'))
            context=need.get('query_source_context') or {};paragraph=need.get('a_paragraph') or {}
            bound=paragraph.get('paragraph_span_bytes');span=anchor['span_bytes']
            if (bound and context.get('source_hash')==source['source_hash'] and context.get('writer_request_id')
                and context.get('query_case')==source['case_id']):
                eligible=[r for r in context.get('rows',[]) if r.get('source_hash')==source['source_hash']
                    and r.get('case_id')==source['case_id'] and bound[0]<=r['span_bytes'][0]<r['span_bytes'][1]<=bound[1]
                    and (r['span_bytes'][1]<=span[0] or r['span_bytes'][0]>=span[1])]
                eligible.sort(key=lambda r:(min(abs(r['span_bytes'][1]-span[0]),abs(r['span_bytes'][0]-span[1])),r['span_bytes']))
                for row in eligible[:2]:supports.append({k:v for k,v in dict(row,role='context').items() if k in ('role','text','span_bytes','source_hash','case_id','ref')})
            # Existing scoped context rows are provenance-bound pre-rerank evidence,
            # but untyped rows are not silently promoted into legal context.
            builder={'baseline_query':query,'baseline_query_sha256':sha256(query.encode()).hexdigest(),
                'retrieval_query':need.get('retrieval_query'),'source_bound':bool(need.get('source_bound')),
                'source_query_contract':need.get('source_query_contract'),'source_query_text':need.get('source_query_text'),
                'source':{'case_id':source['case_id'],'source_hash':source['source_hash'],'text':raw.decode('utf-8')},
                'proposition':prop,'supports':supports}
            mapping=[]
            for index,(passage,doc) in enumerate(zip(p['passages'],docs,strict=True)):
                candidate=raw_bytes(root/'data/task1_train_files_2026/cases'/passage['case_id']);a,b=passage['span_bytes']
                if sha256(candidate).hexdigest()!=passage['source_hash'] or candidate[a:b].decode('utf-8')!=doc:raise ValueError('Document source mismatch')
                mapping.append({k:passage[k] for k in ('hit_ref','case_id','source_hash','span_bytes')})
            records.append(dict(**ids,builder_input=builder,documents=docs,document_mapping=mapping,
                historical_mapping_status=locator.get('mapping_status','UNKNOWN'),admission_request_id=admission.get('request_id'),
                original_preparation_binding=binding,retrieval_query=need.get('retrieval_query'),export_status='READY'))
        except (OSError,KeyError,ValueError,TypeError) as error:
            records.append(dict(**ids,export_status='INVALID' if isinstance(error,(ValueError,TypeError)) else 'UNKNOWN',reason=str(error)))
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in records),encoding='utf-8')
    return {'records':len(records),'ready':sum(r['export_status']=='READY' for r in records)}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--locators',type=Path,required=True);p.add_argument('--artifact-root',type=Path,required=True);p.add_argument('--output',type=Path,required=True)
    a=p.parse_args();print(export(a.locators,a.artifact_root,a.output))
