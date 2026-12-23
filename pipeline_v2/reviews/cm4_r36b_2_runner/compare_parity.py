"""Compare read-only native witnesses by exact session/step; no native execution."""
import argparse,hashlib,json
from pathlib import Path
STEP_FIELDS=('native_request_id','registry_attempt_id','action','wire_sha256','sdk_body_sha256','payload_sha256','schema_sha256','canonical_evidence_sha256','aliases_sha256','raw_action_sha256','canonical_action_sha256','input_tokens','output_tokens','reservation','full_state_semantic_sha256','context_semantic_sha256','normalized_events_sha256','current_records_semantic_sha256','delivered','current','candidate_conclusions_semantic_sha256','usage_semantic_sha256','native_action_status','all_literal_spans_verified','guard_binding_verified','event_count')
SESSION_FIELDS=('session_id','scope','variant','runtime','prefix_sha256','prefix_last_seq','candidate_rows','workflow_terminal','historical_usage')
def load_group(directory):
 result={}
 for p in sorted(Path(directory).glob('*.json')):
  v=json.loads(p.read_text(encoding='utf8'))
  if v.get('profile')!='R36B2_READ_ONLY_NATIVE_PARITY_WITNESS':continue
  assert v['status']=='PASS' and v.get('provenance'), 'Unproven collector output: '+str(p)
  sid=v['session_id'];assert sid not in result,'Duplicate session witness'
  result[sid]=(p,v)
 return result
def compare(left,right,expected_steps=3,freeze_file=None):
 a=load_group(left);b=load_group(right);diff=[];rows=[]
 here=Path(__file__).resolve().parent;freeze_path=Path(freeze_file) if freeze_file is not None else here/'BENCH_CODE_FREEZE.json';freeze=json.loads(freeze_path.read_text());catalog=json.loads((here.parents[1]/'experiments/cm4_r36_runner/approved.json').read_text());approved={hashlib.sha256(json.dumps(d,sort_keys=True,separators=(',',':')).encode()).hexdigest():d for d in catalog}
 expected=set(range(1,expected_steps+1));sha=lambda p:hashlib.sha256(p.read_bytes()).hexdigest()
 for label,group in [('left',a),('right',b)]:
  if set(group)!=set(approved):diff.append(dict(group=label,field='approved_session_inventory'))
  allkeys=[]
  for sid,(_,v) in group.items():
   missing=[k for k in (*SESSION_FIELDS,'normalization','provenance','steps') if k not in v]
   if missing:diff.append(dict(group=label,session_id=sid,missing=missing));continue
   proof=v['provenance']
   if proof.get('code_pins')!=freeze['code'] or proof.get('code_freeze_sha256')!=sha(freeze_path) or proof.get('collector_sha256')!=sha(here/'collect_native_session.py') or proof.get('stability')!='COORDINATOR_OPERATION_OWNER_LEASES_HELD_AND_END_DB_REGISTRY_RECHECK' or not all(proof.get(k) for k in ('root_manifest_sha256','root_seal_sha256')):diff.append(dict(group=label,session_id=sid,field='provenance'))
   desc=approved.get(sid,{})
   for key in ('scope','variant','runtime','prefix_sha256','prefix_last_seq'):
    if v[key]!=desc.get(key):diff.append(dict(group=label,session_id=sid,field='approved_'+key))
   if len(v['candidate_rows'])!=desc.get('candidate_visits'):diff.append(dict(group=label,session_id=sid,field='candidate_count'))
   allkeys.extend((r['session_id'],r['candidate_case_id']) for r in v['candidate_rows'])
   if len(v['steps'])!=expected_steps or {x['step'] for x in v['steps']}!=expected:diff.append(dict(group=label,session_id=sid,field='required_step_inventory'))
  if len(allkeys)!=58 or len(set(allkeys))!=58:diff.append(dict(group=label,field='unique_58_candidate_session_keys'))
 if set(a)!=set(b) or len(a)!=6:diff.append(dict(field='six_session_inventory',left=sorted(a),right=sorted(b)))
 for sid in sorted(set(a)&set(b)):
  ap,av=a[sid];bp,bv=b[sid]
  for key in (*SESSION_FIELDS,'normalization'):
   if av.get(key)!=bv.get(key):diff.append(dict(session_id=sid,field=key))
  ast={s['step']:s for s in av['steps']};bst={s['step']:s for s in bv['steps']}
  if set(ast)!=set(bst):diff.append(dict(session_id=sid,field='step_inventory',left=sorted(ast),right=sorted(bst)))
  for step in sorted(set(ast)&set(bst)):
   missing=[k for k in STEP_FIELDS if k not in ast[step] or k not in bst[step]]
   bad=[k for k in STEP_FIELDS if ast[step].get(k)!=bst[step].get(k)]
   if missing or bad:diff.append(dict(session_id=sid,step=step,missing=missing,different=bad))
   rows.append(dict(session_id=sid,step=step,status='PASS' if not missing and not bad else 'FAIL',left=str(ap),right=str(bp)))
 total_rows=sum(len(v['candidate_rows']) for _,v in a.values())
 if total_rows!=58:diff.append(dict(field='58_candidate_session_inventory',observed=total_rows))
 return dict(status='PASS' if not diff else 'FAIL',left=str(left),right=str(right),session_count=len(a),candidate_session_rows=total_rows,matched_steps=rows,differences=diff,fields_compared=list(STEP_FIELDS),excluded_cross_run=['native_head','native_db_sha256','wall_seconds','provenance'],reason='Raw native heads/database bytes contain independently preserved timestamp and latency fields. Normalized full event/state/context hashes compare all other fields.',operational_ready=False)
def main():
 ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--left',type=Path,required=True);ap.add_argument('--right',type=Path,required=True);ap.add_argument('--output',type=Path,required=True);ap.add_argument('--steps',type=int,choices=(3,4),default=3);ap.add_argument('--freeze',type=Path);args=ap.parse_args();assert not args.output.exists();v=compare(args.left,args.right,args.steps,args.freeze);v['comparator_sha256']=hashlib.sha256(Path(__file__).read_bytes()).hexdigest();args.output.write_text(json.dumps(v,indent=2)+'\n',encoding='utf8');print(json.dumps(dict(status=v['status'],sessions=v['session_count'],matched_steps=len(v['matched_steps']))));raise SystemExit(0 if v['status']=='PASS' else 2)
if __name__=='__main__':main()
