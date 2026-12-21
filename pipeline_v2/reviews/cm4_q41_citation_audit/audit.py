"""Read-only native citation audit. No runtime/controller imports."""
import argparse,csv,json,sqlite3,subprocess
from hashlib import sha256
from pathlib import Path

EXPECTED='878bc044b7eb1e62d4bad3be04308128f40ea60e6b28c53dabc1056a7f527004'
LOCKED='0d1d5b4:pipeline_v2/reviews/cm4_r32b3b_pilot_evaluation_20261221/LOCKED_OUTPUTS.json'

def digest(raw):return sha256(raw).hexdigest()
def encode(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':'),allow_nan=False).encode('utf-8')
def load(raw):return json.loads(raw.decode('utf-8-sig'))
def read_db(path,sql):
    connection=sqlite3.connect(path.resolve().as_uri()+'?mode=ro',uri=True)
    try:return connection.execute(sql).fetchall()
    finally:connection.close()

def scoped(root,path):
    p=Path(path)
    p=p.resolve() if p.is_absolute() else (root/p).resolve()
    if not p.is_relative_to(root.resolve()):raise ValueError('Input outside pilot root')
    if p.name in ('EVALUATION.json','p4_locked_final.json'):raise ValueError('Prohibited input')
    return p

def contains(value,key,target):
    if isinstance(value,dict):return value.get(key)==target or any(contains(v,key,target) for v in value.values())
    if isinstance(value,list):return any(contains(v,key,target) for v in value)
    return False

def wire_aliases(item,wire):
    return [w['ref'] for w in wire if all(w.get(k)==item.get(k) for k in ('case_id','span_bytes','text')) and ('source_hash' not in w or w['source_hash']==item['source_hash'])]

def host_proof(prepared,admission,provider,binding,request_id):
    if any(v.get('request_id')!=request_id for v in (admission,prepared['manifest'],provider)):raise ValueError('Attempt native request mismatch')
    admitted=load(admission['payload'].encode('utf-8')) if isinstance(admission['payload'],str) else admission['payload']
    manifest=prepared['manifest']
    values=dict(payload_admission_status='EXACT_ADMISSION_MATCH' if admitted==prepared['payload'] else 'UNKNOWN_PAYLOAD_MISMATCH',
        payload_hash_status='MATCH' if digest(encode(prepared['payload']))==manifest.get('payload_sha256') else 'UNKNOWN_SERIALIZATION_OR_HASH',
        manifest_hash_status='MATCH' if digest(encode(manifest))==admission.get('cm_manifest_sha256') else 'UNKNOWN_MANIFEST_HASH',
        excerpts_hash_status='MATCH' if digest(encode(manifest['excerpts']))==manifest.get('excerpts_sha256') else 'UNKNOWN_EXCERPTS_HASH',
        schema_hash_status='MATCH' if digest(encode(manifest['schema']))==manifest.get('schema_sha256') else 'UNKNOWN_SCHEMA_HASH',
        receipt_binding_status='MATCH_REGISTRY_BINDING' if provider.get('binding')==binding else 'UNKNOWN_BINDING_MISMATCH')
    values['host_payload_proof']='HOST_PREPARED_ADMITTED_RECEIPT_BOUND_NOT_NETWORK_CAPTURE' if values['payload_admission_status']=='EXACT_ADMISSION_MATCH' and values['receipt_binding_status']=='MATCH_REGISTRY_BINDING' and all(values[k]=='MATCH' for k in ('payload_hash_status','manifest_hash_status','excerpts_hash_status','schema_hash_status')) else 'UNKNOWN_INCOMPLETE_HOST_PROOF'
    return values

def packet_role_proof(conclusion,admission):
    packet=(admission.get('cm_context',{}).get('passage_session') or {}).get('review_evidence')
    if not isinstance(packet,dict):return 'UNKNOWN_NO_REVIEW_PACKET'
    if packet.get('binding')!=conclusion.get('source_binding'):return 'UNKNOWN_PACKET_SOURCE_BINDING'
    roles=packet.get('roles',{})
    if any(not set(conclusion.get(source,[]))<=set(roles.get(target,[])) for source,target in (('a_refs','a_refs'),('identity_refs','b_identity_refs'),('b_refs','b_rule_refs'))):return 'UNKNOWN_PACKET_SELECTED_ROLE_REFS'
    return 'PACKET_SOURCE_AND_ROLE_SUBSETS_MATCH_NOT_GATE_AUTHORITY'

def cite_schema_proof(prepared,provider):
    try:
        from jsonschema import Draft202012Validator
        action=load(provider['action'].encode('utf-8')) if isinstance(provider['action'],str) else provider['action']
        tools=[t for t in prepared['payload']['available_tools'] if t['name']==action['action']]
        if len(tools)!=1:return 'UNKNOWN_MISSING_TOOL'
        specs=prepared['payload'].get('m6',{}).get('tool_field_specs',{})
        def expand(value,trail=()):
            if isinstance(value,dict):
                if 'spec_ref' in value:
                    key=value['spec_ref']
                    if set(value)!=set(('spec_ref',)) or key not in specs or key in trail:raise ValueError('Unresolved spec')
                    return expand(specs[key],trail+(key,))
                return {k:expand(v,trail) for k,v in value.items()}
            if isinstance(value,list):return [expand(v,trail) for v in value]
            return value
        schema=expand(tools[0]['parameters']);Draft202012Validator.check_schema(schema)
        return 'CITE_SCHEMA_BRANCH_VALIDATED_NOT_SEMANTICS' if not list(Draft202012Validator(schema).iter_errors(action['args'])) else 'UNKNOWN_SCHEMA_MISMATCH'
    except (ValueError,KeyError,TypeError,ImportError):return 'UNKNOWN_SCHEMA_OR_SPEC_PROOF'
    except Exception as error:
        if error.__class__.__module__.startswith('jsonschema.'):return 'UNKNOWN_SCHEMA_OR_SPEC_PROOF'
        raise

def pair_inventory(locked):
    rows=[];seen=set()
    for session in locked['sessions']:
        scope=session['scope'];shortlist=session['shortlist'];conclusions=session['conclusions']
        if len(set(shortlist))!=len(shortlist) or set(conclusions)-set(shortlist):raise ValueError('Invalid shortlist/conclusion inventory')
        for candidate in shortlist:
            key=tuple(scope[k] for k in ('query_case_id','need_id','search_query_id'))+(candidate,session['variant'],session['session_id'])
            if key in seen:raise ValueError('Duplicate full pair scope')
            seen.add(key);conclusion=conclusions.get(candidate)
            row=dict(zip(('query_case_id','need_id','search_query_id','candidate_case_id','variant','session_id'),key))
            if conclusion:
                binding=conclusion['source_binding']
                expected=dict(query_case_id=scope['query_case_id'],need_id=scope['need_id'],query_id=scope['search_query_id'],candidate_id=candidate)
                if any(binding.get(k)!=v for k,v in expected.items()) or conclusion['candidate_id']!=candidate or conclusion['need_id']!=scope['need_id'] or conclusion['query_id']!=scope['search_query_id']:raise ValueError('Conclusion full scope mismatch')
                if conclusion['decision'] not in ('select','not_select'):raise ValueError('Unknown canonical decision')
            row.update(decision=conclusion['decision'] if conclusion else 'PENDING',native_request_id=conclusion.get('request_id') if conclusion else None,action_id=conclusion.get('action_id') if conclusion else None)
            row['pair_id']=digest(encode(row));rows.append(row)
    return rows

def audit(root,locked,locked_raw_sha,locked_raw=None):
    if locked_raw is None:locked_raw=subprocess.check_output(['git','show',LOCKED])
    if locked_raw_sha!=EXPECTED or digest(locked_raw)!=EXPECTED or load(locked_raw)!=locked:raise ValueError('Untrusted locked outputs bytes or parsed object')
    root=Path(root).resolve();inventory={};local={};rows=pair_inventory(locked);decisions=[];attempts=[];evidence=[];events_cache={}
    def read(path):
        path=scoped(root,path);raw=path.read_bytes();actual=digest(raw)
        if str(path) in inventory and inventory[str(path)]!=actual:raise ValueError('Input changed during audit')
        inventory[str(path)]=actual;return raw
    for path,expected in locked['input_hashes'].items():
        if digest(read(path))!=expected:raise ValueError('Locked source digest mismatch: '+str(path))
    registry=root/'registry.sqlite3';read(registry)
    registryrows=read_db(registry,'select id,session_id,native_id,binding,state,reservation,receipt from attempts')
    byrequest={}
    for ident,session,native,binding,state,reservation,receipt in registryrows:
        byrequest.setdefault((session,native),[]).append((ident,binding,state,receipt))
    for session in locked['sessions']:
        sid=session['session_id'];path=root/'sessions'/sid/'native/events.sqlite3';read(path)
        eventrows=[]
        for seq,record in read_db(path,'select seq,record from events order by seq'):
            if seq>session['final_seq']:continue
            raw=record.encode('utf-8') if isinstance(record,str) else record
            value=load(raw);kind=value['kind']
            if kind not in ('request_admitted','action_started','action_result'):continue
            slim={k:value[k] for k in ('kind','request_id','action_id','action','at_utc','status','reason') if k in value}
            slim['record_sha256']=digest(raw)
            if kind=='request_admitted':slim['cm_context']={k:value.get('cm_context',{}).get(k) for k in ('candidate_id','need_id')}
            eventrows.append((seq,slim))
        events_cache[sid]=eventrows
    for row in rows:
        if row['decision']=='PENDING':continue
        session=next(s for s in locked['sessions'] if s['session_id']==row['session_id']);conclusion=session['conclusions'][row['candidate_case_id']]
        key=(row['session_id'],row['native_request_id']);matches=byrequest.get(key,[])
        decision=dict(row,reason=conclusion['reason'],source_binding=conclusion['source_binding'],query_refs=conclusion.get('a_refs',[]),candidate_refs=conclusion.get('b_refs',[]),identity_refs=conclusion.get('identity_refs',[]),identity_packet_id=conclusion.get('identity_packet_id'),attempt_ids=[x[0] for x in matches],trace_status='UNKNOWN',cite_authority='UNKNOWN_REQUIRES_PACKET_AND_GATE_VALIDATION')
        events=events_cache[row['session_id']]
        decision['native_action_event_seqs']=[seq for seq,v in events if v.get('kind') in ('action_started','action_result') and v.get('action_id')==row['action_id'] and (v.get('kind')!='action_started' or v.get('request_id')==row['native_request_id'])]
        local[row['pair_id']]={'canonical_conclusion':conclusion,'native_action_events':[(seq,v) for seq,v in events if seq in decision['native_action_event_seqs']]}
        for ident,binding,state,receipt in matches:
            base=root/'attempts'/ident
            missing=[name for name in ('prepared.json','admission.json','receipt.json') if not (base/name).is_file()]
            if missing:
                attempts.append(dict(pair_id=row['pair_id'],attempt_id=ident,session_id=row['session_id'],native_request_id=row['native_request_id'],registry_state=state,trace_status='UNKNOWN_MISSING_ATTEMPT_FILES',missing=missing))
                continue
            prepared=load(read(base/'prepared.json'));admission=load(read(base/'admission.json'));provider=load(read(base/'receipt.json'))
            proof=host_proof(prepared,admission,provider,binding,row['native_request_id'])
            payload_status=proof['payload_admission_status'];receipt_status=proof['receipt_binding_status']
            context=admission['cm_context'];candidate=context.get('candidate_id')
            need=context.get('need_id');search=admission.get('cm_search_query_id')
            scope_ok=candidate==row['candidate_case_id'] and need==row['need_id'] and search==row['search_query_id']
            native_admissions=[seq for seq,v in events if v.get('kind')=='request_admitted' and v.get('request_id')==row['native_request_id'] and v.get('cm_context',{}).get('candidate_id')==candidate and v.get('cm_context',{}).get('need_id')==need]
            attempt=dict(pair_id=row['pair_id'],attempt_id=ident,session_id=row['session_id'],native_request_id=row['native_request_id'],registry_state=state,registry_binding=binding,scope_status='MATCH' if scope_ok else 'UNKNOWN_SCOPE',native_admission_seqs=native_admissions,payload_sha256=prepared['manifest'].get('payload_sha256'),prepared_sha256=inventory[str((base/'prepared.json').resolve())],receipt_sha256=inventory[str((base/'receipt.json').resolve())],provider_receipt_status='PRESENT_NOT_SEMANTIC_VALIDATION')
            attempt.update(proof);attempt['cite_schema_proof']=cite_schema_proof(prepared,provider);attempt['packet_role_proof']=packet_role_proof(conclusion,admission)
            attempts.append(attempt)
            local[row['pair_id']][ident]={'prepared_path':str(base/'prepared.json'),'admission_path':str(base/'admission.json'),'receipt_path':str(base/'receipt.json'),'postfit_excerpts':prepared['payload'].get('excerpts',[]),'available_tools':prepared['payload'].get('available_tools',[]),'manifest_wire_aliases':prepared['manifest'].get('wire_aliases'),'receipt_action':provider.get('action'),'receipt_binding':provider.get('binding'),'receipt_metadata':provider.get('metadata'),'frozen_source_gate':admission.get('cm_context',{}).get('source_gate'),'frozen_review_evidence':(admission.get('cm_context',{}).get('passage_session') or {}).get('review_evidence')}
            manifest=prepared['manifest'];wire=prepared['payload'].get('excerpts',[])
            for item in manifest['excerpts']:
                raw=item['text'].encode('utf-8');lo,hi=item['span_bytes']
                if len(raw)!=hi-lo or ('text_sha256' in item and digest(raw)!=item['text_sha256']):raise ValueError('Bad UTF8 evidence span/hash')
                aliases=wire_aliases(item,wire)
                used=any(item['ref'] in conclusion.get(k,[]) for k in ('a_refs','b_refs','identity_refs'))
                evidence.append(dict(pair_id=row['pair_id'],attempt_id=ident,session_id=row['session_id'],native_request_id=row['native_request_id'],ref=item['ref'],wire_aliases=aliases,case_id=item['case_id'],source_hash=item['source_hash'],span_bytes=item['span_bytes'],text_sha256=digest(raw),used_by_canonical_conclusion=used,postfit='EXACT_WIRE_MATCH' if aliases else 'UNKNOWN_NOT_IN_WIRE',cite_authority='UNKNOWN_PACKET_GATE_PROOF_NOT_IMPLIED_BY_VISIBILITY'))
            decision['trace_status']='ATTEMPT_FILES_LINKED_NOT_AUTHORITY_PROOF' if scope_ok and native_admissions and payload_status=='EXACT_ADMISSION_MATCH' and receipt_status=='MATCH_REGISTRY_BINDING' else 'UNKNOWN_SCOPE_OR_ADMISSION'
        decisions.append(decision)
    for path,expected in inventory.items():
        if digest(Path(path).read_bytes())!=expected:raise ValueError('Source changed after audit')
    return dict(schema='cm4-q41-audit-v1',locked_sha256=locked_raw_sha,pair_rows=rows,decision_rows=decisions,attempt_rows=attempts,evidence_rows=evidence,input_inventory=inventory,source_unchanged=True),local

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--pilot-root',required=True);parser.add_argument('--output',required=True);args=parser.parse_args(argv)
    output=Path(args.output).resolve();allowed=Path(__file__).resolve().parent/'local'
    if not output.is_relative_to(allowed) or output.exists():raise ValueError('Output must be new path within audit directory')
    raw=subprocess.check_output(['git','show',LOCKED]);locked=load(raw)
    result,local=audit(Path(args.pilot_root),locked,digest(raw),raw);output.mkdir(parents=True)
    (output/'AUDIT.json').write_bytes(encode(result)+b'\n');(output/'LOCAL_EVIDENCE.json').write_bytes(encode(local)+b'\n')
    for key in ('pair_rows','decision_rows','attempt_rows','evidence_rows'):
        values=result[key]
        with (output/(key.upper()+'.csv')).open('w',encoding='utf-8',newline='') as stream:
            writer=csv.DictWriter(stream,fieldnames=list(dict.fromkeys(k for row in values for k in row)));writer.writeheader();writer.writerows({k:json.dumps(v,ensure_ascii=False) if isinstance(v,(list,dict)) else v for k,v in row.items()} for row in values)
    (output/'CHECKSUMS.json').write_bytes(encode({p.name:digest(p.read_bytes()) for p in output.iterdir()})+b'\n')
    print(json.dumps(dict(pairs=len(result['pair_rows']),decisions=len(result['decision_rows']),attempts=len(result['attempt_rows']),evidence=len(result['evidence_rows']),source_unchanged=True)))
    return 0

if __name__=='__main__':raise SystemExit(main())
