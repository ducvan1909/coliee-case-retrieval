"""Offline CLI for immutable historical reranker input variants."""
import argparse,csv,json,sys,time
from pathlib import Path
from hashlib import sha256
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.context_manager_v2.reranker_input_builder import build_variants,VERSION,VARIANTS
from pipeline_v2.experiments.context_manager_v2.reranker_protocol import MODEL,REVISION,INSTRUCTION,MAX_TOKENS
from pipeline_v2.reviews.cm4_quality_r2_7b.token_limits import load_local,check

def documents_digest(documents):
    return sha256(json.dumps(documents,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()

def no_duplicate_keys(pairs):
    result={}
    for key,value in pairs:
        if key in result:raise ValueError('Duplicate JSON key: '+key)
        result[key]=value
    return result

def run(input_path,output,report,tokenizer_dir=None):
    sidecar=output.with_suffix(output.suffix+'.sidecar.jsonl')
    if len({path.resolve() for path in (input_path,output,report,sidecar)})!=4:raise ValueError('Input/output/report/sidecar paths must be distinct')
    for path in (output,report,sidecar):
        if path.exists():raise FileExistsError('Refusing output overwrite: '+str(path))
    wall=time.perf_counter();cpu=time.process_time();rows=[];host=[];seen=set();tokenizer=load_local(tokenizer_dir)
    for line in input_path.read_text(encoding='utf-8').splitlines():
        history=json.loads(line,object_pairs_hook=no_duplicate_keys)
        ids={key:history[key] for key in ('run_id','query_case_id','search_query_id','need_id')}
        key=tuple(ids[k] for k in ('run_id','query_case_id','search_query_id'))
        if key in seen:raise ValueError('Duplicate historical record key')
        seen.add(key)
        docs=history.get('documents');mapping=history.get('document_mapping')
        valid_docs=isinstance(docs,list) and all(isinstance(d,str) for d in docs) and isinstance(mapping,list) and len(mapping)==len(docs)
        if history.get('export_status')=='READY' and valid_docs:
            variants=build_variants(history['builder_input'])
        else:variants=[{'variant':v,'status':'INVALID' if history.get('export_status')=='INVALID' else 'UNKNOWN','reason':history.get('reason','Missing verified documents'),'rerank_query':None,'source_refs':[]} for v in VARIANTS]
        for variant in variants:
            row=dict(**ids,**variant,builder_version=VERSION,documents_sha256=documents_digest(docs) if valid_docs else None,document_count=len(docs) if valid_docs else None)
            row.setdefault('query_sha256',None)
            row.update(check(variant['rerank_query'],docs,tokenizer) if valid_docs and variant['rerank_query'] is not None else {'token_status':'UNKNOWN','token_reason':'Content unavailable','pair_tokens':None,'over_limit_indices':[]})
            rows.append(row)
            host.append(dict(**ids,variant=variant['variant'],document_mapping=mapping if valid_docs else None,
                documents=docs if valid_docs else None,original_preparation_binding=history.get('original_preparation_binding'),
                historical_mapping_status=history.get('historical_mapping_status','UNKNOWN'),
                scorer_payload={'query':variant['rerank_query'],'documents':docs} if valid_docs and variant['rerank_query'] is not None else None))
    if not seen:raise ValueError('Empty history input')
    for path in (output,report,sidecar):path.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in rows),encoding='utf-8')
    sidecar.write_text(''.join(json.dumps(r,ensure_ascii=False)+'\n' for r in host),encoding='utf-8')
    result={'records':len(seen),'rows':len(rows),'expected_rows':len(seen)*4,
        'statuses':{s:sum(r['status']==s for r in rows) for s in ('READY','IDENTICAL','UNKNOWN','INVALID')},
        'token_status':'INVALID' if any(r['token_status']=='INVALID' for r in rows) else 'UNKNOWN' if any(r['token_status']=='UNKNOWN' for r in rows) else 'READY',
        'token_verified_pairs':sum(len(r.get('pair_tokens') or []) for r in rows),'over_limit_pairs':sum(len(r.get('over_limit_indices') or []) for r in rows),
        'model':MODEL,'revision':REVISION,'max_pair_tokens':MAX_TOKENS,
        'input_sha256':sha256(input_path.read_bytes()).hexdigest(),'output_sha256':sha256(output.read_bytes()).hexdigest(),
        'sidecar_path':str(sidecar),'sidecar_sha256':sha256(sidecar.read_bytes()).hexdigest(),
        'wall_seconds':time.perf_counter()-wall,'cpu_seconds':time.process_time()-cpu,'new_calls':0}
    report.write_text(json.dumps(result,indent=2),encoding='utf-8');return result

def main():
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--input',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True);parser.add_argument('--report',type=Path,required=True);parser.add_argument('--tokenizer-dir',type=Path)
    args=parser.parse_args()
    try:
        result=run(args.input,args.output,args.report,args.tokenizer_dir);print(json.dumps(result,indent=2))
        return 2 if result['statuses']['INVALID'] or result['token_status']=='INVALID' else 0
    except (ValueError,KeyError,OSError) as error:print(str(error),file=sys.stderr);return 3
if __name__=='__main__':raise SystemExit(main())
