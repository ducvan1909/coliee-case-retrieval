"""Pure artifact validation and Top 10 passage reconstruction."""
import csv,json,sys
from pathlib import Path
from hashlib import sha256
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_controlled_rerank.contracts import read,validate,logical_id,scores_valid,no_duplicate_keys
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_controlled_rerank.engine import signature
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_controlled_rerank.replacement import APPROVED,DECISION_COMMIT
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_controlled_rerank.legacy_snapshot import validate_receipt
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.shortlist_policy import select_baseline_shortlist
ORIGINAL='4266aac9d0fc42a1aabe0a30dd512143'
SCOPE=('run_id','query_case_id','search_query_id','need_id')

def digest(path):return sha256(Path(path).read_bytes()).hexdigest()
def read_evaluation(path,expected_sha256=None):
    """Decode one optional leading BOM after checking the original byte digest."""
    raw=Path(path).read_bytes()
    raw_sha256=sha256(raw).hexdigest()
    if expected_sha256 is not None and raw_sha256!=expected_sha256:
        raise ValueError('Evaluation byte digest mismatch')
    value=json.loads(raw.decode('utf-8-sig'),object_pairs_hook=no_duplicate_keys)
    return value,raw_sha256

def scope(arm):return tuple(arm[k] for k in SCOPE)
def safe(root,name):
    p=Path(name)
    if any(':' in part for part in p.parts):raise ValueError('Alternate stream or colon source paths forbidden')
    if p.is_absolute() or '..' in p.parts or not (root/p).resolve().is_relative_to(root):raise ValueError('Unsafe source path')
    return root/p

def bound(root,name,files):
    path=safe(root,name)
    if path.relative_to(root).as_posix() not in files:raise ValueError('Artifact reference missing from source inventory')
    return path

def inventory(root):
    files={}
    for p in root.rglob('*'):
        if p.is_symlink() or (hasattr(p,'is_junction') and p.is_junction()) or not p.resolve().is_relative_to(root):raise ValueError('Source links or outside-root files forbidden')
        if p.is_file():files[p.relative_to(root).as_posix()]=digest(p)
    return files

def output_new(output,root):
    output=Path(output).resolve()
    if output==root or output.is_relative_to(root) or root.is_relative_to(output):raise ValueError('Output overlaps source')
    if output.exists():raise ValueError('New output directory required')
    return output

def read_metadata(root,manifest,arms):
    if not manifest.get('passage_metadata'):return {}
    value=read(bound(root,manifest['passage_metadata'],manifest['files']))
    def clean(v):
        if isinstance(v,dict):
            for k,item in v.items():
                if any(term in k.lower() for term in ('gold','verdict','audit','label')):raise ValueError('Forbidden evaluation metadata')
                clean(item)
        elif isinstance(v,list):
            for item in v:clean(item)
    clean(value)
    if set(value)!={'rows'} or not isinstance(value['rows'],list):raise ValueError('Invalid passage metadata schema')
    result={}
    for row in value['rows']:
        if set(row)-{'logical_id','hit_ref','candidate_case_id','source_hash','span_bytes','attribution','origins','open_ref'}:raise ValueError('Unknown metadata field')
        key=(row['logical_id'],row['hit_ref'])
        if key in result or key[0] not in arms:raise ValueError('Duplicate/foreign metadata identity')
        passage=next((p for p in arms[key[0]]['passages'] if p['hit_ref']==key[1]),None)
        if passage is None or any(row[k]!=passage[p] for k,p in [('candidate_case_id','case_id'),('source_hash','source_hash'),('span_bytes','span_bytes')]):raise ValueError('Metadata passage binding mismatch')
        if 'origins' in row and (not isinstance(row['origins'],list) or any(not isinstance(o,dict) for o in row['origins'])):raise ValueError('Invalid metadata origins')
        for ref in ([row['open_ref']] if 'open_ref' in row else [])+[o.get('open_ref') for o in row.get('origins',[])]:
            if not isinstance(ref,dict) or ref.get('case_id')!=passage['case_id'] or ref.get('source_hash')!=passage['source_hash']:raise ValueError('Metadata source reference mismatch')
        result[key]={k:row[k] for k in ('attribution','origins','open_ref') if k in row}
    return result

def load(manifest_path):
    manifest=read(manifest_path)
    if set(manifest)-{'schema','profile','source_root','files','bundle','results_lock','selections','evaluation','parent_digest','expected_counts','passage_metadata'}:raise ValueError('Unknown manifest field')
    if manifest['schema']!='cm4-r31-v1':raise ValueError('Unknown manifest schema')
    parent_digest=manifest.get('parent_digest')
    if not isinstance(parent_digest,str) or len(parent_digest)!=64 or any(c not in '0123456789abcdef' for c in parent_digest):raise ValueError('Valid parent digest required')
    root=Path(manifest['source_root']).resolve()
    if Path(manifest_path).resolve().is_relative_to(root):raise ValueError('Manifest must be external to source root')
    if inventory(root)!=manifest['files']:raise ValueError('Source inventory digest/missing/extra mismatch')
    bundle=read(bound(root,manifest['bundle'],manifest['files']));validate(bundle)
    if (manifest.get('profile'),bundle['mode']) not in (('b2','real'),('synthetic','mock')):raise ValueError('Input mode and profile differ')
    arms={logical_id(a,bundle['scorer']):a for a in bundle['arms']}
    manifest['_passage_metadata']=read_metadata(root,manifest,arms)
    selections=manifest['selections'];selected={r['logical_id']:r for r in selections}
    if len(selected)!=len(selections) or set(selected)!=set(arms):raise ValueError('Logical coverage mismatch')
    count=manifest.get('expected_counts') if manifest.get('profile')=='synthetic' else {'scopes':51,'receipts':124,'aliases':29}
    if manifest.get('profile') not in ('b2','synthetic') or not count:raise ValueError('Explicit profile required')
    if set(count)!={'scopes','receipts','aliases'} or any(type(n) is not int or n<0 for n in count.values()):raise ValueError('Invalid expected counter types')
    if len(arms)!=3*count['scopes']:raise ValueError('Arm count mismatch')
    groups={}
    results={};attempts={};calls={};aliases=0
    for key,row in selected.items():
        if set(row)-{'logical_id','receipt','origin','attempt_id','alias_of','replacement_intent'}:raise ValueError('Unknown selection field')
        arm=arms[key]
        if any(not isinstance(arm.get(k),str) or not arm[k].strip() for k in SCOPE):raise ValueError('Nonempty scope identifiers required')
        if manifest['profile']=='b2' and key==APPROVED['logical_id'] and (row.get('alias_of') or row['origin']!='child' or not row.get('replacement_intent')):raise ValueError('Replacement winner cannot be an alias')
        groups.setdefault(scope(arm),{})[arm['variant']]=arm
        raw=read(bound(root,row['receipt'],manifest['files']));source=raw.get('logical_id');attempt=raw.get('attempt_id')
        if not isinstance(attempt,str) or len(attempt)!=32 or any(c not in '0123456789abcdef' for c in attempt):raise ValueError('Invalid physical attempt ID')
        if manifest['profile']=='b2' and key==APPROVED['logical_id'] and source!=key:raise ValueError('Wrong replacement source')
        if source not in arms or row['attempt_id']!=attempt or attempt==ORIGINAL:raise ValueError('Wrong source/winner attempt')
        if row['origin'] not in ('parent','child','recovered_parent'):raise ValueError('Unknown receipt origin')
        validate_receipt(raw,arms[source],source,attempt,bundle)
        if manifest['profile']=='b2' and key==APPROVED['logical_id'] and raw.get('request_id')!=APPROVED['request_id']:raise ValueError('Approved replacement request fingerprint differs')
        if signature(arm,bundle)!=signature(arms[source],bundle):raise ValueError('Alias signature/lineage differs')
        if source!=key:
            aliases+=1
            if row.get('alias_of')!=source or source not in selected or selected[source].get('alias_of'):raise ValueError('Alias source mismatch')
            if any(row[k]!=selected[source][k] for k in ('receipt','origin','attempt_id')):raise ValueError('Alias provenance mismatch')
        elif row.get('alias_of'):raise ValueError('Physical source marked alias')
        identity=(source,fingerprint(raw))
        if attempt in attempts and attempts[attempt]!=identity:raise ValueError('Conflicting physical attempt')
        call=raw.get('call_id')
        if not isinstance(call,str) or not call or (call in calls and calls[call]!=attempt):raise ValueError('Duplicate/invalid call')
        attempts[attempt]=identity;calls[call]=attempt
        if manifest['profile']=='b2' and source==APPROVED['logical_id'] and not row.get('replacement_intent'):raise ValueError('Replacement intent required for approved logical winner')
        if row.get('replacement_intent'):
            if row['origin']!='child':raise ValueError('Replacement must have child origin')

            intent=read(bound(root,row['replacement_intent'],manifest['files']))
            if manifest['profile']=='b2' and intent.get('decision_commit')!=DECISION_COMMIT:raise ValueError('Replacement decision lineage differs')
            if intent.get('replacement_for')!=ORIGINAL or intent.get('logical_id')!=source or intent.get('attempt_id')!=attempt or intent.get('signature')!=signature(arms[source],bundle):raise ValueError('Replacement binding mismatch')
        results[key]={'receipt':raw,'origin':row['origin'],'attempt_id':attempt}
    if len(groups)!=count['scopes'] or len(attempts)!=count['receipts'] or aliases!=count['aliases']:raise ValueError('Cohort counters mismatch')
    for variants in groups.values():
        if set(variants)!={'BASELINE','PROPOSITION','CONTEXT'}:raise ValueError('Missing arm')
        base=variants['BASELINE']
        for arm in variants.values():
            if any(arm[k]!=base[k] for k in ('documents','documents_sha256','passages','preparation','preparation_binding')):raise ValueError('Paired input mapping differs')
    if manifest['profile']=='b2' and APPROVED['logical_id'] not in selected:raise ValueError('Approved replacement logical missing')
    lock=read(bound(root,manifest['results_lock'],manifest['files']))
    if lock.get('binding')!=fingerprint(results) or lock.get('parent_digest')!=manifest['parent_digest']:raise ValueError('Results lock binding mismatch')
    return manifest,root,bundle,groups,results

def evaluation_rows(value):
    rows={}
    for row in value['per_search_query']:
        if row['variant']!='CONTEXT':continue
        key=tuple(row[k] for k in SCOPE[:3])
        if key in rows:raise ValueError('Duplicate evaluation scope')
        refs={k:row[k] for k in ('baseline_refs','variant_refs')}
        for seq in refs.values():
            if not isinstance(seq,list) or any(not isinstance(r,str) for r in seq) or len(set(seq))!=len(seq):raise ValueError('Invalid expected refs')
        rows[key]=refs
    return rows

def readiness(status):
    return {'shortlist':{'status':status},'reranker_receipt':{'status':'VERIFIED' if status=='REPLAYED' else 'UNKNOWN'},'observation':{'status':'UNKNOWN','reason':'Exact observation and attribution/preview construction not supplied'},'read_permissions':{'status':'UNKNOWN','reason':'Source access ledger and granted capabilities unavailable'},'fitted_bytes':{'status':'UNKNOWN','reason':'Post-fitting request bytes and common state unavailable'},'review_receipt':{'status':'UNKNOWN','reason':'No Review receipt reuse authorized'},'pre_review_state':{'status':'UNKNOWN','reason':'Scheduler order, prior results, caches and state before divergence required'},'reuse':{'status':'UNKNOWN','reason':'Same shortlist is insufficient: Review feedback can alter subsequent search queries, permissions, memory and scheduling; verdict reuse prohibited'}}

def emit(output,hits,deltas,summary,ready):
    output.mkdir(parents=True)
    for name,rows,fields in [('HITS.csv',hits,['run_id','query_case_id','search_query_id','need_id','variant','candidate_case_id','rank','hit_ref','score','source_hash','span_bytes','document_index','attribution','origins','open_ref','origin','attempt_id']),('PAIR_DELTA.csv',deltas,['run_id','query_case_id','search_query_id','need_id','candidate_case_id','change','baseline_refs','context_refs','refs_changed','order_changed','score_changed','evidence_metadata_status','metadata_changed'])]:
        with (output/name).open('x',encoding='utf-8',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=fields,lineterminator='\n');writer.writeheader()
            for row in rows:writer.writerow({k:json.dumps(v,ensure_ascii=False,sort_keys=True) if isinstance(v,(list,dict)) else v for k,v in row.items()})
    for name,value in [('SUMMARY.json',summary),('REPLAY_READINESS.json',ready)]:
        with (output/name).open('x',encoding='utf-8') as stream:json.dump(value,stream,ensure_ascii=False,sort_keys=True,indent=2,allow_nan=False)


def reconstruct(manifest_path,output_path):
    manifest_sha=digest(manifest_path)
    manifest,root,bundle,groups,results=load(manifest_path);output=output_new(output_path,root)
    expected=None;evaluation_sha='UNKNOWN'
    if manifest.get('evaluation'):
        evaluation_path=bound(root,manifest['evaluation'],manifest['files'])
        evaluation,evaluation_sha=read_evaluation(evaluation_path,manifest['files'][evaluation_path.relative_to(root).as_posix()])
        if evaluation.get('merged_complete') is not True:raise ValueError('Evaluation must be complete')
        if evaluation.get('continuation_result_binding')!=fingerprint(results):raise ValueError('Evaluation result binding mismatch')
        seal=fingerprint({'continuation_result_binding':fingerprint(results),'bundle':fingerprint(bundle),'receipts':{k:v['receipt'] for k,v in results.items()}})
        if evaluation.get('results_binding')!=seal:raise ValueError('Evaluation complete results seal mismatch')
        expected=evaluation_rows(evaluation)
        if set(expected)!={s[:3] for s in groups}:raise ValueError('Evaluation scope coverage mismatch')
    hits=[];deltas=[];mismatches=[];removed=0
    for key,variants in sorted(groups.items()):
        ranked={};by_case={}
        for variant in ('BASELINE','CONTEXT'):
            arm=variants[variant];logical=logical_id(arm,bundle['scorer']);raw=results[logical]['receipt']
            shortlist=select_baseline_shortlist([dict(p,score=s) for p,s in zip(arm['passages'],raw['scores'],strict=True)],review_limit=10)
            ranked[variant]=shortlist.hits;by_case[variant]={}
            refs=[h['hit_ref'] for h in shortlist.hits]
            if expected is not None and refs!=expected[key[:3]]['baseline_refs' if variant=='BASELINE' else 'variant_refs']:
                mismatches.append(dict(zip(SCOPE,key),variant=variant,actual_refs=refs,expected_refs=expected[key[:3]]['baseline_refs' if variant=='BASELINE' else 'variant_refs']))
            for h in shortlist.hits:
                by_case[variant].setdefault(h['case_id'],[]).append(h)
                metadata=manifest['_passage_metadata'].get((logical,h['hit_ref']),{})
                hits.append(dict(zip(SCOPE,key),variant=variant,candidate_case_id=h['case_id'],rank=h['rank'],hit_ref=h['hit_ref'],score=h['score'],source_hash=h['source_hash'],span_bytes=h['span_bytes'],document_index=h['document_index'],attribution=metadata.get('attribution','UNKNOWN'),origins=metadata.get('origins','UNKNOWN'),open_ref=metadata.get('open_ref','UNKNOWN'),origin=results[logical]['origin'],attempt_id=results[logical]['attempt_id']))
        removed+=len({h['hit_ref'] for h in ranked['BASELINE']}-{h['hit_ref'] for h in ranked['CONTEXT']})
        for candidate in sorted(set(by_case['BASELINE'])|set(by_case['CONTEXT'])):
            left=by_case['BASELINE'].get(candidate,[]);right=by_case['CONTEXT'].get(candidate,[])
            lrefs=[h['hit_ref'] for h in left];rrefs=[h['hit_ref'] for h in right]
            order_changed=[(h['rank'],h['hit_ref']) for h in left]!=[(h['rank'],h['hit_ref']) for h in right]
            score_changed={h['hit_ref']:h['score'] for h in left}!={h['hit_ref']:h['score'] for h in right}
            change='ADDED' if not left else 'LOST' if not right else 'REFS_CHANGED' if set(lrefs)!=set(rrefs) else 'ORDER_AND_SCORE_CHANGED' if order_changed and score_changed else 'ORDER_ONLY' if order_changed else 'SCORE_ONLY' if [h['score'] for h in left]!=[h['score'] for h in right] else 'IDENTICAL'
            left_metadata={h['hit_ref']:manifest['_passage_metadata'].get((logical_id(variants['BASELINE'],bundle['scorer']),h['hit_ref'])) for h in left}
            right_metadata={h['hit_ref']:manifest['_passage_metadata'].get((logical_id(variants['CONTEXT'],bundle['scorer']),h['hit_ref'])) for h in right}
            metadata_status='UNKNOWN' if not left or not right or set(lrefs)!=set(rrefs) or any(v is None for v in list(left_metadata.values())+list(right_metadata.values())) else 'UNCHANGED' if left_metadata==right_metadata else 'CHANGED'
            if change=='IDENTICAL' and metadata_status=='CHANGED':change='EVIDENCE_METADATA_ONLY'
            deltas.append(dict(zip(SCOPE,key),candidate_case_id=candidate,change=change,baseline_refs=lrefs,context_refs=rrefs,refs_changed=set(lrefs)!=set(rrefs),order_changed=order_changed,score_changed=score_changed,evidence_metadata_status=metadata_status,metadata_changed='UNKNOWN' if metadata_status=='UNKNOWN' else metadata_status=='CHANGED'))
    totals={}
    for variant in ('BASELINE','CONTEXT'):
        rows=[h for h in hits if h['variant']==variant]
        totals[variant]={'hits':len(rows),'candidate_cases_per_search_query':len({tuple(h[k] for k in SCOPE)+ (h['candidate_case_id'],) for h in rows}),'unique_need_candidate_pairs':len({(h['run_id'],h['query_case_id'],h['need_id'],h['candidate_case_id']) for h in rows}),'unique_query_case_candidate_pairs':len({(h['run_id'],h['query_case_id'],h['candidate_case_id']) for h in rows})}
    summary={'identity_scope':'ranked_refs_and_scores; evidence metadata reported separately','mode':'SCORE_RECONSTRUCTION','profile':manifest['profile'],'groups':len(groups),'totals':totals,'baseline_refs_removed':removed,'ordered_refs_status':'UNKNOWN_NO_EVALUATION' if expected is None else 'MISMATCH' if mismatches else 'MATCH','mismatches':mismatches,'gold_used':False,'classification':'REPLAYED','by_query_case':{q:{v:len([h for h in hits if h['query_case_id']==q and h['variant']==v]) for v in totals} for q in sorted({h['query_case_id'] for h in hits})}}
    summary['provenance']={'manifest_sha256':manifest_sha,'source_inventory_fingerprint':fingerprint(manifest['files']),'bundle_sha256':digest(bound(root,manifest['bundle'],manifest['files'])),'results_lock_sha256':digest(bound(root,manifest['results_lock'],manifest['files'])),'results_binding':fingerprint(results),'parent_digest':manifest['parent_digest'],'evaluation_sha256':evaluation_sha,'passage_metadata_sha256':digest(bound(root,manifest['passage_metadata'],manifest['files'])) if manifest.get('passage_metadata') else 'UNKNOWN','policy_sha256':digest(sys.modules[select_baseline_shortlist.__module__].__file__),'review_limit':10,'scorer_binding':fingerprint(bundle['scorer'])}
    summary['integrity']={'logical_arms':len(results),'selected_receipts':len({v['attempt_id'] for v in results.values()}),'aliases':sum(v['receipt']['logical_id']!=k for k,v in results.items())}
    summary['by_query_case']=[dict(run_id=run,query_case_id=query,variants={variant:{'hits':len([h for h in hits if h['run_id']==run and h['query_case_id']==query and h['variant']==variant]),'candidate_cases_per_search_query':len({(h['search_query_id'],h['need_id'],h['candidate_case_id']) for h in hits if h['run_id']==run and h['query_case_id']==query and h['variant']==variant}),'unique_need_candidate_pairs':len({(h['need_id'],h['candidate_case_id']) for h in hits if h['run_id']==run and h['query_case_id']==query and h['variant']==variant}),'unique_query_case_candidate_pairs':len({h['candidate_case_id'] for h in hits if h['run_id']==run and h['query_case_id']==query and h['variant']==variant})} for variant in totals}) for run,query in sorted({(h['run_id'],h['query_case_id']) for h in hits})]
    if inventory(root)!=manifest['files'] or digest(manifest_path)!=manifest_sha:raise ValueError('Source or manifest changed during reconstruction')
    ready=readiness('REPLAYED');ready['ordered_refs_status']=summary['ordered_refs_status'];ready['review_replay_ready']=False
    emit(output,hits,deltas,summary,ready)
    return summary

def audit_refs(evaluation_path,output_path):
    path=Path(evaluation_path).resolve();evaluation,before=read_evaluation(path);rows=evaluation_rows(evaluation);output=output_new(output_path,path.parent)
    hits=[];removed=0
    for key,row in sorted(rows.items()):
        for variant,column in [('BASELINE','baseline_refs'),('CONTEXT','variant_refs')]:
            for rank,ref in enumerate(row[column],1):hits.append(dict(zip(SCOPE[:3],key),need_id='UNKNOWN',variant=variant,candidate_case_id='UNKNOWN',rank=rank,hit_ref=ref,score='UNKNOWN',source_hash='UNKNOWN',span_bytes='UNKNOWN',document_index='UNKNOWN',attribution='UNKNOWN',origins='UNKNOWN',open_ref='UNKNOWN',origin='UNKNOWN',attempt_id='UNKNOWN'))
        removed+=len(set(row['baseline_refs'])-set(row['variant_refs']))
    if digest(path)!=before:raise ValueError('Evaluation changed')
    summary={'mode':'REFS_AUDIT_ONLY','classification':'UNKNOWN','evidence_level':'REFS_AUDIT_ONLY','hits':{v:sum(h['variant']==v for h in hits) for v in ('BASELINE','CONTEXT')},'candidate_pair_counts':'UNKNOWN','groups':len(rows),'score_reproduced':False,'baseline_refs_removed':removed,'gold_used':False,'candidate_case_and_need':'UNKNOWN_WITHOUT_BOUND_BUNDLE'}
    summary['provenance']={'evaluation_sha256':before,'score_binding':'UNKNOWN'}
    emit(output,hits,[],summary,readiness('REFS_AUDIT_ONLY_NOT_SCORE_REPLAY'))
    return summary
