"""Main-owned post-build audit, no gold/verdict/score or ranking evaluation."""
import argparse
from collections import Counter,defaultdict
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys

ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.reviews.cm4_quality_r2_5.audit_data import raw_bytes
from pipeline_v2.reviews.cm4_quality_r2_7b.build_inputs import documents_digest,no_duplicate_keys
from pipeline_v2.experiments.context_manager_v2.reranker_input_builder import normalized,VARIANTS
from pipeline_v2.experiments.context_manager_v2.reranker_protocol import MODEL,REVISION,MAX_TOKENS
HERE=Path(__file__).parent

def read(path):return json.loads(raw_bytes(path).decode('utf-8'))
def lines(path):
    return [json.loads(line,object_pairs_hook=no_duplicate_keys) for line in raw_bytes(path).decode('utf-8').splitlines() if line.strip()]
def key(row):return tuple(row[k] for k in ('run_id','query_case_id','search_query_id'))
def digest(text):return sha256(text.encode('utf-8')).hexdigest()
def file_hash(path):return sha256(raw_bytes(path)).hexdigest()
def write_csv(name,rows):
    with (HERE/(name+'.csv')).open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for row in rows for k in row)))
        writer.writeheader();writer.writerows(rows)

def cohort(run_id):
    if run_id.startswith('E1_'):return 'E1_complete'
    if run_id=='PROD_CONTINUE_C74BFD_PARTIAL':return '006926_partial_audit'
    return 'Production_complete'

def run(locators_path,history_path,inputs_path,report_path):
    locators=lines(locators_path);history=lines(history_path);output=lines(inputs_path)
    cli=read(report_path);sidecar_path=inputs_path.with_suffix(inputs_path.suffix+'.sidecar.jsonl');sidecars=lines(sidecar_path)
    assert file_hash(history_path)==cli['input_sha256'] and file_hash(inputs_path)==cli['output_sha256']
    assert file_hash(sidecar_path)==cli['sidecar_sha256']
    assert len(locators)==len(history)==86 and len(output)==len(sidecars)==344
    assert len({key(row) for row in history})==86
    assert len({(*key(row),row['variant']) for row in output})==344
    by_key={key(row):row for row in history};locations={key(row):row for row in locators}
    variants=defaultdict(list)
    for row,sidecar in zip(output,sidecars,strict=True):
        assert (*key(row),row['variant'])==(*key(sidecar),sidecar['variant'])
        variants[key(row)].append((row,sidecar))
    diffs,tokens=[] ,[]
    source_hashes=set();source_rows=set();mappings=Counter();duplicates=0;documents=0
    support_roles=Counter();cohorts=Counter();bindings=[]
    from jsonschema import Draft202012Validator
    schema=read(HERE/'INPUT_SCHEMA.json');Draft202012Validator.check_schema(schema);validator=Draft202012Validator(schema)
    for scope,h in by_key.items():
        errors=list(validator.iter_errors(h))
        if errors:raise ValueError('History schema mismatch at '+str(scope)+': '+errors[0].message[:200])
        assert h['export_status']=='READY'
        locator=locations[scope];prepared=read(locator['prepared_path']);admission=read(locator['admission_path'])
        assert file_hash(locator['admission_path'])==locator['admission_sha256']
        assert prepared['binding']==locator['prepared_binding']==h['original_preparation_binding']
        assert h['admission_request_id']==locator['request_id']==admission['request_id']
        original_query=admission['payload']['query'];original_docs=admission['payload']['documents']
        assert original_query==prepared['query']==h['builder_input']['baseline_query']
        assert original_docs==prepared['documents']==h['documents']
        mapping=[{k:p[k] for k in ('hit_ref','case_id','source_hash','span_bytes')} for p in prepared['passages']]
        assert mapping==h['document_mapping'] and len(mapping)==len(original_docs)
        assert h['retrieval_query']==prepared['need'].get('retrieval_query')==h['builder_input']['retrieval_query']
        b=h['builder_input'];source=b['source'];raw=source['text'].encode('utf-8')
        assert sha256(raw).hexdigest()==source['source_hash'];source_hashes.add(source['source_hash'])
        for source_row in [b['proposition'],*b['supports']]:
            a,z=source_row['span_bytes'];assert raw[a:z].decode('utf-8')==source_row['text']
            assert source_row['source_hash']==source['source_hash'] and source_row['case_id']==source['case_id']
            assert isinstance(source_row.get('ref'),str) and source_row['ref']
            source_rows.add((source_row['source_hash'],a,z,source_row['ref']))
            if 'role' in source_row:support_roles[source_row['role']]+=1
        assert [row['variant'] for row,_ in variants[scope]]==list(VARIANTS)
        baseline=variants[scope][0][0];assert baseline['rerank_query']==original_query and baseline['status']=='READY'
        documents+=len(original_docs);duplicates+=len(original_docs)-len(set(original_docs))
        mappings[h['historical_mapping_status']]+=1;cohorts[cohort(scope[0])]+=1
        doc_hash=documents_digest(original_docs);seen={};bindings.append({'scope':scope,'binding':prepared['binding'],'documents_sha256':doc_hash})
        allowed_refs={r['ref'] for r in [b['proposition'],*b['supports']]}
        for row,sidecar in variants[scope]:
            text=row['rerank_query'];assert row['documents_sha256']==doc_hash and row['document_count']==len(original_docs)
            assert sidecar['document_mapping']==mapping and sidecar['documents']==original_docs
            assert sidecar['historical_mapping_status']==h['historical_mapping_status']
            if text is not None:
                assert row['query_sha256']==digest(text)
                assert sidecar['scorer_payload']=={'query':text,'documents':original_docs}
                norm=normalized(text)
                if row['status']=='IDENTICAL':assert norm in seen and row['identical_to']==seen[norm]
                if row['status']=='READY':assert norm not in seen
                seen.setdefault(norm,row['variant'])
            else:assert sidecar['scorer_payload'] is None
            assert set(row['source_refs'])<=allowed_refs
            ids={name:row[name] for name in ('run_id','query_case_id','search_query_id','need_id','variant')}
            diffs.append(dict(**ids,cohort=cohort(scope[0]),status=row['status'],reason=row['reason'],
                identical_to=row.get('identical_to'),different_from_baseline=normalized(text)!=normalized(original_query) if text is not None else 'UNKNOWN',
                byte_identical_to_baseline=text.encode('utf-8')==original_query.encode('utf-8') if text is not None else 'UNKNOWN',
                baseline_query_sha256=digest(original_query),query_sha256=row['query_sha256'],
                approved_retrieval_query_sha256=digest(h['retrieval_query']),baseline_chars=len(original_query),
                variant_chars=len(text) if text is not None else 'UNKNOWN',char_delta=len(text)-len(original_query) if text is not None else 'UNKNOWN',
                source_ref_count=len(row['source_refs']),source_refs='|'.join(row['source_refs']),
                document_count=len(original_docs),documents_sha256=doc_hash,documents_and_order_exact=True))
            pair_tokens=row.get('pair_tokens');verified=len(pair_tokens) if pair_tokens is not None else 0
            assert pair_tokens is None or len(pair_tokens)==len(original_docs)
            tokens.append(dict(**ids,content_status=row['status'],token_status=row['token_status'],reason=row['token_reason'],
                document_count=len(original_docs),verified_pairs=verified,unknown_pairs=len(original_docs)-verified,
                over_limit_pairs=len(row.get('over_limit_indices',[])),over_limit_indices=json.dumps(row.get('over_limit_indices',[])),
                min_pair_tokens=min(pair_tokens) if pair_tokens else 'UNKNOWN',max_pair_tokens=max(pair_tokens) if pair_tokens else 'UNKNOWN',
                model=MODEL,revision=REVISION,max_allowed_pair_tokens=MAX_TOKENS,
                inference_authorized=False,scorer_calls_executed=0))
    assert documents==6354 and mappings=={'EXACT':73,'UNKNOWN':13}
    write_csv('VARIANT_DIFF',diffs);write_csv('TOKEN_LIMITS',tokens)
    summary={}
    for variant in VARIANTS:
        rows=[r for r in diffs if r['variant']==variant]
        summary[variant]={'statuses':dict(Counter(r['status'] for r in rows)),
            'different_from_baseline':sum(r['different_from_baseline'] is True for r in rows),
            'distinct_new_experiments':sum(r['status']=='READY' for r in rows) if variant!='BASELINE' else 0,
            'measured_char_deltas':sum(isinstance(r['char_delta'],int) for r in rows),
            'mean_char_delta':sum(r['char_delta'] for r in rows if isinstance(r['char_delta'],int))/sum(isinstance(r['char_delta'],int) for r in rows) if any(isinstance(r['char_delta'],int) for r in rows) else 'UNKNOWN',
            'max_chars':max(r['variant_chars'] for r in rows if isinstance(r['variant_chars'],int))}
    result={'status':'PASS_OFFLINE_CONTENT_BINDING_TOKEN_ASSET_UNKNOWN','history_records':86,'output_rows':344,
        'cohorts':dict(cohorts),'baseline_query_exact':86,'ordered_documents_exact':86,'baseline_document_instances':documents,
        'duplicate_text_document_instances_preserved':duplicates,'historical_mapping_status':dict(mappings),
        'query_case_source_versions':len(source_hashes),'verified_query_source_rows':len(source_rows),'support_role_instances':dict(support_roles),
        'source_bound_history_records':sum(bool(h['builder_input']['source_bound']) for h in history),
        'legacy_history_records':sum(not h['builder_input']['source_bound'] for h in history),
        'legacy_coverage':'FIXTURE_ONLY','variants':summary,
        'token_pairs_expected':sum(r['document_count'] for r in tokens),'token_pairs_verified':sum(r['verified_pairs'] for r in tokens),
        'token_pairs_unknown':sum(r['unknown_pairs'] for r in tokens),'new_calls':0,
        'input_hashes':{str(path):file_hash(path) for path in (locators_path,history_path,inputs_path,sidecar_path,report_path)},
        'binding_rows':bindings}
    (HERE/'BINDING_CHECK.json').write_text(json.dumps(result,indent=2,ensure_ascii=False),encoding='utf-8')
    return {key:value for key,value in result.items() if key not in ('binding_rows','input_hashes')}

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--locators',type=Path,required=True);p.add_argument('--history',type=Path,required=True)
    p.add_argument('--inputs',type=Path,required=True);p.add_argument('--cli-report',type=Path,required=True)
    a=p.parse_args();print(json.dumps(run(a.locators,a.history,a.inputs,a.cli_report),indent=2))
