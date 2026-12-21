"""Read-only Q4.2 extraction. Standard library only; no runtime imports."""
import argparse,collections,hashlib,json,sqlite3,subprocess
from pathlib import Path

def sha(b): return hashlib.sha256(b).hexdigest()
def js(x): return json.dumps(x,ensure_ascii=False,sort_keys=True)
def union(xs):
 out=[]
 for a,b in sorted(xs):
  if out and a<=out[-1][1]:out[-1][1]=max(out[-1][1],b)
  else:out.append([a,b])
 return out
def size(xs):return sum(b-a for a,b in union(xs))
def walk(x,path=''):
 if isinstance(x,dict):
  yield path,x
  for k,v in x.items():yield from walk(v,path+'/'+k)
 elif isinstance(x,list):
  for i,v in enumerate(x):yield from walk(v,path+'/'+str(i))
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--pilot',type=Path,default=Path('E:/r3b/p'));args=ap.parse_args();root=args.pilot;out=Path(__file__).resolve().parent; hashes={}
 def read(p):
  b=p.read_bytes();hashes[str(p)]=sha(b);return json.loads(b)
 def write(n,x): (out/n).write_text(json.dumps(x,ensure_ascii=False,indent=2)+'\n',encoding='utf8',newline='\n')
 def gitfile(n):
  b=subprocess.check_output(['git','show','0d1d5b4:pipeline_v2/reviews/cm4_r32b3b_pilot_evaluation_20261221/'+n]);hashes['git:0d1d5b4:'+n]=sha(b);return json.loads(b)
 locked=gitfile('LOCKED_OUTPUTS.json');assert hashes['git:0d1d5b4:LOCKED_OUTPUTS.json']=='878bc044b7eb1e62d4bad3be04308128f40ea60e6b28c53dabc1056a7f527004'
 regaudit=gitfile('REGISTRY_AUDIT.json');eff=gitfile('EFFICIENCY.json');man=read(root/'MANIFEST.json');read(root/'SEALED.json');read(root/'PREFLIGHT.json')
 db=sqlite3.connect((root/'registry.sqlite3').resolve().as_uri()+'?mode=ro',uri=True);db.row_factory=sqlite3.Row; attempts=[dict(r) for r in db.execute('select * from attempts')];db.close();hashes[str(root/'registry.sqlite3')]=sha((root/'registry.sqlite3').read_bytes());assert {(x['id'],x['session_id'],x['native_id']) for x in attempts}=={(x['attempt_id'],x['session_id'],x['request_id']) for x in regaudit['requests']}
 timeline=[];intervals=[];sessions=[];prefixes={}
 for spec in man['sessions']:
  sid=spec['session_id'];base=root/'sessions'/sid;scope=spec['scope'];sources=read(base/'sources.json');src={k:(base/'sources'/v).read_bytes() for k,v in sources.items()}
  for k,v in sources.items():hashes[str(base/'sources'/v)]=sha(src[k])
  for name,h in spec['files'].items():assert sha((base/name).read_bytes())==h,(sid,name)
  assert locked['manifest_sha256']==hashes[str(root/'MANIFEST.json')]
  read(base/'observation.json');plan=read(base/'PLAN.json');prefix=(base/'prefix.jsonl').read_bytes();hashes[str(base/'prefix.jsonl')]=sha(prefix)
  prefixes.setdefault(spec['prefix_id'],dict(prefix_id=spec['prefix_id'],sha256=sha(prefix),events=spec['prefix_event_count'],sessions=[],usage_scope='historical prefix, counted once per prefix_id'))['sessions'].append(sid)
  ep=base/'native/events.sqlite3'; hashes[str(ep)]=sha(ep.read_bytes()); db=sqlite3.connect(ep.resolve().as_uri()+'?mode=ro',uri=True);events=[(n,json.loads(r)) for n,r in db.execute('select seq,record from events order by seq')];db.close()
  req={e['request_id']:(n,e) for n,e in events if e.get('kind')=='request_admitted' and n>spec['prefix_event_count']}; result={e['request_id']:(n,e) for n,e in events if e.get('kind')=='request_result' and n>spec['prefix_event_count']}; ars={e['action_id']:(n,e) for n,e in events if e.get('kind')=='action_result'}; starts={e['request_id']:(n,e) for n,e in events if e.get('kind')=='action_started' and e.get('request_id')}
  seen=collections.defaultdict(list);content_seen=collections.defaultdict(list);rows=[]; prev_action=None
  # Seed historical delivery using admitted excerpt records, separate from new usage.
  for n,e in events:
   if n>spec['prefix_event_count']:break
   if e.get('kind')=='request_admitted':
    for _,ex in walk(e.get('excerpts',[])):
     if all(k in ex for k in ('case_id','source_hash','span_bytes','text')) and ex['case_id'] in src and ex['source_hash']==sha(src[ex['case_id']]) and src[ex['case_id']][ex['span_bytes'][0]:ex['span_bytes'][1]]==ex['text'].encode('utf8'):
      seen[(ex['case_id'],ex['source_hash'],'historical_excerpt')].append(ex['span_bytes']);content_seen[(ex['case_id'],ex['source_hash'])].append(ex['span_bytes'])
  for ar in sorted([a for a in attempts if a['session_id']==sid],key=lambda a:req[a['native_id']][0]):
   aid=ar['id'];rid=ar['native_id'];folder=root/'attempts'/aid;p=read(folder/'prepared.json');ad=read(folder/'admission.json');receipt=read(folder/'receipt.json');n,re=result[rid];an,admitted=req[rid];assert receipt['request_id']==rid==p['manifest']['request_id']==ad['request_id'] # source file digests recorded; serializer-specific payload digest is not independently asserted
   sn,st=starts.get(rid,(None,{}));en,er=ars.get(st.get('action_id'),(None,{}));before=ad.get('cm_context',{});after=er.get('cm_context',before);action=re.get('action');meta=receipt['metadata'];usage=meta.get('api_usage',{});m=p['manifest'];payload=p['payload']; cand=m.get('context',{}).get('candidate_id');keys=['candidate_conclusions','query_conclusions','pair_progress','source_gate','citation_edges','source_hypotheses','passage_session','need_id','stage','mode'];delta={k:dict(before_sha256=sha(js(before.get(k)).encode()),after_sha256=sha(js(after.get(k)).encode())) for k in keys if before.get(k)!=after.get(k)}
   permission_by_ref=collections.defaultdict(list)
   for branch in m.get('schema',{}).get('anyOf',[]):
    if branch.get('properties',{}).get('action',{}).get('const')=='conclude_candidate':
     for schema_path,sd in walk(branch.get('properties',{}).get('args',{})):
      if 'enum' in sd:
       for value in sd['enum']:
        if isinstance(value,str) and value in m.get('wire_aliases',{}):permission_by_ref[value].append(schema_path)
   visible=collections.defaultdict(list); proof_missing=0;exrows=[];host_index=collections.defaultdict(list)
   for _,host_record in walk(m):
    if 'source_hash' in host_record and 'span_bytes' in host_record and 'text' in host_record:host_index[(js(host_record['span_bytes']),host_record['text'])].append(host_record)
   # Only actual post-fit excerpt/preview text: preserve subject and separate lead-only rights.
   for path,ex in walk(payload):
    if not ('text' in ex and 'span_bytes' in ex):continue
    hosts=host_index.get((js(ex['span_bytes']),ex['text']),[]);bound_ref=m.get('wire_aliases',{}).get(ex.get('ref'),ex.get('ref'));hosts=[h for h in hosts if (not ex.get('case_id') or h.get('case_id')==ex['case_id']) and (not ex.get('source_hash') or h.get('source_hash')==ex['source_hash'])];ref_hosts=[h for h in hosts if h.get('ref')==bound_ref];hosts=ref_hosts or hosts;identities={(h.get('case_id'),h.get('source_hash')) for h in hosts};host=hosts[0] if hosts and len(identities)==1 else None
    case=ex.get('case_id') or (host or {}).get('case_id');h=(host or {}).get('source_hash');span=ex['span_bytes'];proof=bool(case in src and h==sha(src[case]) and isinstance(span,list) and len(span)==2 and src[case][span[0]:span[1]]==ex['text'].encode('utf8'))
    right='lead_only' if ex.get('lead_only') else ('excerpt_cite_status_unknown' if '/excerpts/' in path else 'context_cite_status_unknown');right += '|conclusion_schema_roles:'+','.join(sorted(set(permission_by_ref.get(ex.get('ref'),[]))))
    key=(case,h,right)
    if proof:visible[key].append(span)
    else:proof_missing+=1
    exrows.append(dict(session_id=sid,attempt_id=aid,request_id=rid,path=path,case_id=case,source_hash=h,span_bytes=span,ref=ex.get('ref'),host_ref=(host or {}).get('ref'),rights=right,proof='EXACT_UTF8_SOURCE' if proof else 'UNKNOWN_OR_OVERLAY',text_sha256=sha(ex['text'].encode('utf8'))))
   content_visible=collections.defaultdict(list)
   for (case,h,right),spans in visible.items():content_visible[(case,h)].extend(spans)
   content_new=sum(size(content_seen[k]+v)-size(content_seen[k]) for k,v in content_visible.items());content_dup=sum(size(v) for v in content_visible.values())-content_new;content_absent=sum(size(v) for v in content_seen.values())-sum(size(v)+size(content_seen[k])-size(v+content_seen[k]) for k,v in content_visible.items())
   for k,v in content_visible.items():content_seen[k]=union(content_seen[k]+v)
   new=dup=prior=0;vh={}
   for key,spans in visible.items():
    count=size(spans);old=size(seen[key]);combined=size(seen[key]+spans);new+=combined-old;dup+=count-(combined-old);prior+=old;vh[js(key)]=union(spans);seen[key]=union(seen[key]+spans)
   classification='no_visible_proven_bytes' if not visible else ('entirely_new' if dup==0 else 'entirely_previous' if new==0 else 'partially_new')
   state_progress=any(k in delta for k in ['candidate_conclusions','query_conclusions','pair_progress','source_gate','citation_edges','source_hypotheses']);row=dict(**scope,variant=spec['variant'],session_id=sid,attempt_id=aid,native_request_id=rid,call_id=meta.get('call_id'),ordinal=len(rows)+1,registry_state=ar['state'],admitted_seq=an,result_seq=n,action_started_seq=sn,action_result_seq=en,admitted_at_utc=admitted.get('at_utc'),received_at_utc=re.get('at_utc'),action=action,previous_action=prev_action,feedback=payload.get('last_action_feedback'),candidate_case_id=cand or 'UNKNOWN_navigation',input_tokens=receipt['input_tokens'],output_tokens=receipt['output_tokens'],cached_tokens=usage.get('prompt_tokens_details',{}).get('cached_tokens'),cost_usd=usage.get('cost'),http_elapsed_ms=meta.get('http_elapsed_ms'),provider_latency_ms=receipt.get('latency_ms'),cpu_ms=None,ram_bytes=None,retries=meta.get('retry_count'),visible_proven_intervals=vh,new_visible_proven_bytes=new,repeated_visible_proven_bytes=dup,prior_delivered_not_visible_proven_bytes=sum(size(v) for v in seen.values())-sum(size(v) for v in visible.values()),missing_proof_records=proof_missing,evidence_class=classification,state_delta=delta,state_progress=state_progress,menu_tools=[t.get('name') for t in payload.get('available_tools',[])],menu_sha256=sha(js(payload.get('available_tools')).encode()),navigation=payload.get('m6',{}).get('candidate_navigation'),context_before_sha256=sha(js(before).encode()),context_after_sha256=sha(js(after).encode()),prepared_path=str(folder/'prepared.json'),receipt_path=str(folder/'receipt.json'),journal_path=str(ep))
   row['content_new_bytes_ignoring_rights']=content_new;row['content_repeated_bytes_ignoring_rights']=content_dup;row['content_previously_delivered_absent_bytes']=content_absent
   row['canonical_progress']={}
   for field in ['candidate_conclusions','query_conclusions','pair_progress','citation_edges','source_hypotheses']:
    bv=before.get(field,{});av=after.get(field,{})
    if bv!=av:row['canonical_progress'][field]={'before':bv,'after':av}
   row['passage_progress_delta']={k:dict(before=before.get('passage_session',{}).get(k),after=after.get('passage_session',{}).get(k)) for k in sorted(set(before.get('passage_session',{}))|set(after.get('passage_session',{}))) if before.get('passage_session',{}).get(k)!=after.get('passage_session',{}).get(k)}
   row['offered_schema_sha256']=sha(js(m.get('schema')).encode());row['offered_actions']=sorted({d['const'] for path,d in walk(m.get('schema',{})) if path.endswith('/properties/action') and 'const' in d});row['chosen_action_offered']=action.get('action') in row['offered_actions']
   aliases=m.get('wire_aliases',{});row['reading_options']=[dict(wire_ref=ref,canonical_ref=aliases.get(ref),**value) for ref,value in payload.get('m6',{}).get('reading_options',{}).items()];row['candidate_progress']=m.get('dispatch_m6',{}).get('candidate_progress');row['query_source_context']=payload.get('m6',{}).get('query_source_context');row['unproven_display_records']=[dict(path=path,fields=sorted(d),representation_sha256=sha(js(d).encode())) for path,d in walk(payload) if ('preview' in d or 'source_span' in d or 'spans' in d) and not ('text' in d and 'span_bytes' in d)]
   row['cite_permissions']=[]
   for branch in m.get('schema',{}).get('anyOf',[]):
    if branch.get('properties',{}).get('action',{}).get('const')=='conclude_candidate':
     for path,d in walk(branch.get('properties',{}).get('args',{})):
      if 'enum' in d:row['cite_permissions'].append(dict(schema_path=path,values=d['enum'],canonical_values=[aliases.get(v,v) for v in d['enum']]))
   for exrow in exrows:
    exrow['cite_schema_paths']=[perm['schema_path'] for perm in row['cite_permissions'] if exrow.get('ref') in perm['values'] or exrow.get('host_ref') in perm['canonical_values']];exrow['cite_permission_proof']='OFFERED_CONCLUSION_SCHEMA' if exrow['cite_schema_paths'] else 'NOT_OFFERED_OR_UNKNOWN'
   row['fit_comparison']={'admission_excerpts_sha256':sha(js(ad.get('excerpts')).encode()),'fitted_manifest_excerpts_sha256':sha(js(m.get('excerpts')).encode()),'admission_payload_sha256':sha(js(ad.get('payload')).encode()),'prepared_payload_sha256':sha(js(payload).encode()),'interpretation':'admission may already contain fitted payload; difference alone is not fit eviction proof'}
   rows.append(row);intervals.extend(exrows);prev_action=action
  for i,row in enumerate(rows):row['next_action']=rows[i+1]['action'] if i+1<len(rows) else None
  prefix_results=[e for n,e in events if n<=spec['prefix_event_count'] and e.get('kind')=='request_result']
  prefixes[spec['prefix_id']]['usage']={k:sum(e.get(k,0) or 0 for e in prefix_results) for k in ['input_tokens','output_tokens']};prefixes[spec['prefix_id']]['usage']['requests']=len(prefix_results);prefixes[spec['prefix_id']]['usage']['http_elapsed_ms']=sum((e.get('transport_metadata') or {}).get('http_elapsed_ms',0) or 0 for e in prefix_results);prefixes[spec['prefix_id']]['usage']['cached_tokens']=sum(((e.get('transport_metadata') or {}).get('api_usage') or {}).get('prompt_tokens_details',{}).get('cached_tokens',0) or 0 for e in prefix_results);prefixes[spec['prefix_id']]['usage']['cost_usd']=sum(((e.get('transport_metadata') or {}).get('api_usage') or {}).get('cost',0) or 0 for e in prefix_results);prefixes[spec['prefix_id']]['usage']['retries']=sum(bool(e.get('retry_of')) for n,e in events if n<=spec['prefix_event_count'] and e.get('kind')=='request_admitted')
  for metric,getter in [('cached_tokens',lambda e:((e.get('transport_metadata') or {}).get('api_usage') or {}).get('prompt_tokens_details',{}).get('cached_tokens')),('cost_usd',lambda e:((e.get('transport_metadata') or {}).get('api_usage') or {}).get('cost')),('http_elapsed_ms',lambda e:(e.get('transport_metadata') or {}).get('http_elapsed_ms')),('transport_elapsed_ms',lambda e:e.get('transport_elapsed_ms'))]:
   vals=[getter(e) for e in prefix_results];known=[v for v in vals if v is not None];prefixes[spec['prefix_id']]['usage'][metric]=sum(known) if len(known)==len(vals) else None;prefixes[spec['prefix_id']]['usage'][metric+'_coverage']={'known_count':len(known),'unknown_count':len(vals)-len(known),'known_subtotal':sum(known)}
  final=next(e for _,e in reversed(events) if 'cm_context' in e)['cm_context'];complete=next(s for s in locked['sessions'] if s['session_id']==sid)['complete'];summary=dict(session_id=sid,**scope,variant=spec['variant'],complete=complete,requests=len(rows),input_tokens=sum(r['input_tokens'] for r in rows),output_tokens=sum(r['output_tokens'] for r in rows),cached_tokens=sum(r['cached_tokens'] or 0 for r in rows),cost_usd=sum(r['cost_usd'] or 0 for r in rows),http_elapsed_ms=sum(r['http_elapsed_ms'] or 0 for r in rows),first_no_new_visible_or_state_progress=next((r['ordinal'] for r in rows if r['new_visible_proven_bytes']==0 and not r['state_progress']),None),no_new_visible_or_state_progress=sum(r['new_visible_proven_bytes']==0 and not r['state_progress'] for r in rows),action_counts=dict(collections.Counter(r['action']['action'] for r in rows)),final_conclusions=final.get('candidate_conclusions',{}),last_action=rows[-1]['action'],policy=man.get('policy'),operational_limits=plan.get('operational_limits'),budget=plan.get('settings',{}).get('budget'),last_events=[dict(seq=n,kind=e.get('kind'),status=e.get('status'),reason=e.get('reason'),at_utc=e.get('at_utc')) for n,e in events[-4:]])
  expected=next(e for e in eff['sessions'] if e['query_case_id']==scope['query_case_id'] and e['variant']==spec['variant']);assert all(abs(summary[k]-expected[k])<1e-8 for k in ['requests','input_tokens','output_tokens','cached_tokens','cost_usd']);sessions.append(summary);timeline.extend(rows)
 for name,data in [('TIMELINE.jsonl',timeline),('INTERVALS.jsonl',intervals)]: (out/name).write_text(''.join(js(x)+'\n' for x in data),encoding='utf8',newline='\n')
 totals={k:sum(s[k] for s in sessions) for k in ['requests','input_tokens','output_tokens','cached_tokens','cost_usd','http_elapsed_ms']};assert totals['requests']==270 and totals['input_tokens']==1086810 and totals['output_tokens']==18224 and totals['cached_tokens']==121600 and abs(totals['cost_usd']-.10330083)<1e-9
 write('SESSIONS.json',sessions);write('PREFIXES.json',list(prefixes.values()));write('SUMMARY.json',dict(totals=totals,completed=sum(s['complete'] for s in sessions),paired_complete_query_cases=['053591.txt','038947.txt','028250.txt'],observational_only=True,proven_savings_usd=0,field_definitions={
 'visible_proven_intervals':'Exact UTF-8 source slice proof only; a conservative lower bound, not all displayed text. Key: case_id, source_hash, display kind and offered conclusion schema roles. Attribution/speaker remains unverified.',
 'new_visible_proven_bytes':'New under the current source/subject/permission-display key. A permission or display-kind transition can count as new here without globally new content.',
 'repeated_visible_proven_bytes':'Current proven union minus new bytes under the same display/permission key; repeated host content is not itself a model reread.',
 'content_new_bytes_ignoring_rights':'New exact source bytes against validated historical and previous deliveries, keyed only by case_id/source_hash; ignores read/cite permission and display kind.',
 'content_repeated_bytes_ignoring_rights':'Current proven exact source union overlapping validated earlier deliveries irrespective of rights.',
 'content_previously_delivered_absent_bytes':'Validated delivered source union absent from the current proven exact-text union; not proof of context-fitting eviction.',
 'prior_delivered_not_visible_proven_bytes':'Rights/display-key history absent from current exact interval set; historical rights are unknown and kept separate.',
 'reading_options':'Host menu flags and canonical alias binding at this request, not independently proven visibility or delivery.',
 'cite_permissions':'Offered conclude_candidate schema enum authorities, with canonical alias mapping. Paths may retain legacy protocol keys solely for compatibility.',
 'fit_comparison':'Fingerprints of saved admission and prepared representations. Admission can already be fitted; differences do not prove a particular eviction.',
 'state_progress':'Mechanical selected state-field change; canonical_progress and passage_progress_delta retain actual before/after changes. No semantic progress guarantee.',
 'missing_proof_records':'Text+span_bytes records failing exact source proof; unproven_display_records inventories other previews/source_span/spans representations.',
 'cost_usd':'Observed provider receipt cost, including unsuccessful/retry receipts when present; no counterfactual avoided cost is established.',
 'historical_prefix':'Each prefix_id counted once across its two variants, separately from all new request usage.',
 'permission_transition_examples':'024310 CONTEXT request10=147 and 016438 CONTEXT request27=106 newly represented bytes under display/permission key; both have zero globally new source content.'},limitations=['Missing proof does not mean missing evidence. Overlay excerpts are excluded from exact-byte totals.','Historical rights keyed separately; no unsupported proof of historical cite permission.','No causal attribution from mechanical no-new-byte flag alone.','Provider latency, CPU and RAM unknown; HTTP elapsed is not total wall time.']))
 # Verify each source remains unchanged after extraction.
 for path,h in hashes.items():
  if not path.startswith('git:'):assert sha(Path(path).read_bytes())==h,path
 write('SOURCE_HASHES.json',hashes)
 print(js(totals))
if __name__=='__main__':main()
