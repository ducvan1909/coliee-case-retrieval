"""Read-only historical channel adapter. No retrieval or scorer calls."""
import csv,json,sys
from pathlib import Path
from copy import deepcopy
from hashlib import sha256
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.reviews.cm4_quality_r2_5.audit_data import read,raw_bytes
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.m6_hybrid import fuse_m6_channels,observation
from pipeline_v2.experiments.context_manager_v2.dual_search import _add_lead
from pipeline_v2.reviews.cm4_quality_r2_6.fusion import bind,rank
HERE=Path(__file__).parent
SOURCE_DIR=Path('E:/Git/coliee-case-retrieval/data/task1_train_files_2026/cases')
LEAD_KEYS={'case_id','rank','score','source_hash','span_bytes','passage_ids','passage_id'}

def projected(rows):
    return [{'case_id':r['case_id'],'score':r['score'],'channels':{c:{k:v for k,v in lead.items() if k in LEAD_KEYS} for c,lead in r['channels'].items()}} for r in rows]

def leads_for(branches,order,prepared):
    output=[];missing=[]
    for case_rank,case in enumerate(order,1):
        leads={}
        for branch,rows in branches.items():
            for row in rows:
                if row['case_id']==case:
                    for channel,lead in row['channels'].items():_add_lead(leads,case,lead,branch,channel)
        if not leads:
            # Only reuse actual frozen fallback; never invent new fallback.
            prior=[deepcopy(p) for p in prepared['passages'] if p['case_id']==case]
            if not prior:missing.append(case)
            for p in prior:p['case_rank']=case_rank;p.pop('preview',None);output.append(p)
        for lead in leads.values():lead['case_rank']=case_rank;output.append(lead)
    return output,missing

def document_evidence(passages):
    output=[]
    for row in passages:
        raw=raw_bytes(SOURCE_DIR/row['case_id']);start,end=row['span_bytes']
        if sha256(raw).hexdigest()!=row['source_hash'] or not 0<=start<end<=len(raw):raise ValueError('Canonical source mismatch')
        text=raw[start:end].decode('utf-8')
        output.append({'hit_ref':row['hit_ref'],'text_sha256':sha256(text.encode()).hexdigest(),'chars':len(text),'bytes':end-start})
    return output

def extract(pack_path):
    pack=read(pack_path);items=[];diff=[]
    allowed={'run_id','query_case','search_query_id','need_id','db_path','event_seq','status','observation'}
    if any(set(r)-allowed for r in pack['records']):raise ValueError('Labelled or unsupported adapter record')
    for record in pack['records']:
        item={'search_query_id':record['search_query_id'],'query_case':record['query_case'],'run_id':record['run_id']}
        try:
            work=Path(record['db_path']).parents[2];expected=record['observation']['dual_retrieval']
            matches=[]
            for path in (work/'waves').glob('*/items/*/prepared.json'):
                p=read(path)
                if p['need'].get('source_need_id')==record['need_id'] and fingerprint(p['branch_records'])==fingerprint(expected['branches']):matches.append((path,p))
            if not matches:raise ValueError('Missing exact preparation')
            if len({fingerprint(p) for _,p in matches})!=1:raise ValueError('Ambiguous preparations')
            path,prepared=matches[0];payload=deepcopy(prepared);binding=payload.pop('binding')
            if fingerprint(payload)!=binding:raise ValueError('Preparation binding mismatch')
            branches={};fullbranches={};checks=[];receipts=[]
            for name,meta in prepared['branch_records'].items():
                if 'reused_branch' in meta:continue
                hp=path.parent/'branches'/name/'hybrid.json';hybrid=read(hp)
                raw=hybrid['channels']
                if set(raw)!={'case_bm25','passage_bm25','dense_passage'}:raise ValueError('Missing raw channels')
                raw={c:raw[c] for c in ('case_bm25','passage_bm25','dense_passage')}
                fused=fuse_m6_channels(raw,50)
                checks.append(fingerprint(fused)==fingerprint(hybrid['hits']))
                if [r['case_id'] for r in fused]!=meta['cases']:raise ValueError('Branch order mismatch')
                fullbranches[name]=observation({'hits':fused},{}).observation['hits']
                branches[name]=projected(fused)
                receipts.append({'path':str(hp),'sha256':sha256(raw_bytes(hp)).hexdigest(),'raw_counts':{c:len(v) for c,v in raw.items()}})
            order=rank(branches,60);passages,missing=leads_for(fullbranches,order[:50],prepared)
            canonical=lambda ps:[{k:v for k,v in p.items() if k!='preview'} for p in ps]
            # Preserve raw mismatch evidence; do not turn an ordering failure into PASS.
            lead_match=fingerprint(passages)==fingerprint(canonical(prepared['passages']))
            scores={}
            for rows in branches.values():
                for pos,row in enumerate(rows,1):scores[row['case_id']]=scores.get(row['case_id'],0.)+1/(60+pos)
            docs=document_evidence(prepared['passages'])
            document_match=len(docs)==len(prepared['documents']) and all(d['text_sha256']==sha256(text.encode()).hexdigest() for d,text in zip(docs,prepared['documents']))
            item.update(status='RECONSTRUCTED',input=bind(branches),fullbranch_evidence=fullbranches,prepared=prepared,receipts=receipts,
                baseline_passages=passages,baseline_missing=missing,prepared_path=str(path))
            diff.append(dict(**{k:item[k] for k in ('run_id','query_case','search_query_id')},raw_branch_exact=all(checks),
                dual_union_exact=order==expected['case_union'] and order==prepared['case_order'],pool_exact=order[:50]==expected['rerank_pool'],
                passage_exact=lead_match,missing_exact=missing==prepared['missing'],pool_size=len(order[:50]),
                dual_scores_exact=scores==prepared['case_scores'] and scores==expected['case_rrf'],documents_exact=document_match,
                passages=len(passages),prepared_binding=prepared['binding']))
        except (OSError,KeyError,TypeError,ValueError) as error:
            item.update(status='UNKNOWN',reason=str(error));diff.append(dict(**item))
        items.append(item)
    return items,diff
