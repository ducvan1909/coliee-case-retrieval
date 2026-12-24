"""Collect new dependency-aware witnesses and compare42 paired steps. AG launches.
Inputs are existing artifacts/retired roots; no Engine/native request or benchmark.
"""
import argparse,ast,hashlib,json,re,subprocess,sys
from pathlib import Path
HERE=Path(__file__).resolve().parent
sys.path.insert(0,str(HERE));from verify_session import read,require,sha,fp,CATALOG_SHA256
DERIVED={'full_state_semantic_sha256','normalized_events_sha256'}
SUPPORTED_COMPARATOR_SHA256='a66c661cd91f456814b1a3d5964ef07cc13210acb0f9717e53f4f2328667dd8a'
def load_comparator(repo,source):
 require(bool(re.fullmatch(r'[0-9a-f]{40}',source)),'Full source commit required')
 raw=subprocess.check_output(['git','-C',str(repo),'show',source+':pipeline_v2/reviews/cm4_r36b_2_runner/compare_parity.py'])
 require(hashlib.sha256(raw).hexdigest()==SUPPORTED_COMPARATOR_SHA256,'Unsupported old comparator source')
 values={}
 for node in ast.parse(raw).body:
  if isinstance(node,ast.Assign):
   for target in node.targets:
    if isinstance(target,ast.Name) and target.id in ('SESSION_FIELDS','STEP_FIELDS'):
     value=ast.literal_eval(node.value);require(type(value) is tuple and all(type(k) is str for k in value) and len(value)==len(set(value)),'Invalid frozen comparator fields');values[target.id]=value
 require(set(values)=={'SESSION_FIELDS','STEP_FIELDS'} and DERIVED<=set(values['STEP_FIELDS']),'Missing frozen comparator fields')
 return values

def compare_groups(groups,old,catalog):
 require(type(catalog) is list and len(catalog)==6,'Six approved descriptors required')
 approved={hashlib.sha256(json.dumps(d,sort_keys=True,separators=(',',':')).encode()).hexdigest():d for d in catalog}
 require(len(approved)==6,'Duplicate approved descriptor')
 require(set(groups)=={'cold_contiguous','warm_contiguous','cold_alternating','warm_alternating'},'Four exact groups required')
 pairs=[]
 for schedule,steps in (('contiguous',4),('alternating',3)):
  left=groups['cold_'+schedule];right=groups['warm_'+schedule]
  require(set(left)==set(right)==set(approved),'Session inventory mismatch');keys=[]
  for sid in sorted(left):
   a,an=left[sid];b,bn=right[sid];desc=approved[sid]
   for previous,new in ((a,an),(b,bn)):
    require(previous.get('profile')=='R36B2_READ_ONLY_NATIVE_PARITY_WITNESS' and previous.get('status')=='PASS','Unproven old witness')
    require(new.get('profile')=='DERIVED_HASH_PARITY_V2_WITNESS' and new.get('status')=='PASS','Unproven new witness')
    require(previous.get('session_id')==new.get('session_id')==sid,'Wrong witness session binding')
    require(new.get('old_witness_object_sha256')==fp(previous) and new.get('freeze_sha256')==previous.get('provenance',{}).get('code_freeze_sha256'),'New witness provenance differs')
    require(all(k in previous for k in (*old['SESSION_FIELDS'],'normalization','steps')),'Missing required old session field')
    for key in ('scope','variant','runtime','prefix_sha256','prefix_last_seq'):
     require(previous[key]==desc[key] and new.get(key)==desc[key],'Witness descriptor differs')
    require(previous['historical_usage']==desc['inherited_usage'],'Historical accounting differs')
    rows=previous['candidate_rows'];require(new.get('candidate_rows')==rows and len(rows)==desc['candidate_visits'],'New candidate inventory differs')
    require(len({r['candidate_case_id'] for r in rows})==len(rows),'Duplicate candidate key')
    for row in rows:
     require(all(row.get(k)==v for k,v in dict(session_id=sid,query_case_id=desc['scope']['query_case_id'],search_query_id=desc['scope']['search_query_id'],need_id=desc['scope']['need_id'],variant=desc['variant']).items()),'Candidate scope differs')
     require(row.get('status') in ('PENDING','CONCLUDED') and 'citation_relation' in row,'Candidate verdict fields missing')
    require(len(previous['steps'])==len(new['steps'])==steps and [s['step'] for s in previous['steps']]==[s['step'] for s in new['steps']]==list(range(1,steps+1)),'Step inventory mismatch')
   require(a['normalization']==b['normalization'],'Old normalization policies differ');session_equal=all(a[k]==b[k] for k in old['SESSION_FIELDS'])
   keys.extend((r['session_id'],r['candidate_case_id']) for r in a['candidate_rows'])
   for old_a,old_b,new_a,new_b in zip(a['steps'],b['steps'],an['steps'],bn['steps']):
    for previous,new in ((old_a,new_a),(old_b,new_b)):
     require(all(k in previous for k in old['STEP_FIELDS']),'Missing old step field')
     require(all(k in new for k in ('step','native_request_id','registry_attempt_id','event_count','raw_events_sha256','raw_full_state_v2_sha256','normalized_events_v2_sha256','full_state_v2_sha256','legacy_full_state_sha256','legacy_events_sha256')),'Missing new step field')
     require(all(new[k]==previous[k] for k in ('step','native_request_id','registry_attempt_id','event_count')),'New request/endpoint binding differs')
     require(new['raw_events_sha256']==previous['native_head'] and new['legacy_full_state_sha256']==previous['full_state_semantic_sha256'] and new['legacy_events_sha256']==previous['normalized_events_sha256'],'New raw/legacy proof binding differs')
    differences=[key for key in old['STEP_FIELDS'] if old_a[key]!=old_b[key]]
    checks=dict(session_fields_equal=session_equal,unchanged_old_fields=all(old_a[key]==old_b[key] for key in old['STEP_FIELDS'] if key not in DERIVED),normalized_events_equal=new_a['normalized_events_v2_sha256']==new_b['normalized_events_v2_sha256'],full_state_equal=new_a['full_state_v2_sha256']==new_b['full_state_v2_sha256'])
    pairs.append(dict(schedule=schedule,session_id=sid,step=old_a['step'],status='PASS' if all(checks.values()) else 'FAIL',checks=checks,old_differences=differences,raw_left_events_sha256=new_a['raw_events_sha256'],raw_right_events_sha256=new_b['raw_events_sha256']))
  require(len(keys)==len(set(keys))==58,'58 unique candidate-session keys required per schedule')
 require(len(pairs)==42,'42 paired steps required')
 return pairs

def run(args):
 require(not args.output.exists(),'New output directory required');args.output.mkdir(parents=True);args._owns_output=True;tool_hashes={p.name:sha(p) for p in HERE.glob('*.py')};freeze=read(args.freeze);source=freeze['source_commit'];old=load_comparator(args.source_repo,source);report=dict(profile='DERIVED_HASH_PARITY_V2',status='STARTED',operational_ready=False,source_commit=source,freeze_sha256=sha(args.freeze),tool_hashes=tool_hashes,sessions=[],pairs=[],normalization_policy='Path-scoped event timestamps/receipt latency; recompute source_revision -> cm_manifest_sha256, never omit derived fields')
 def save():
  (args.output/'CHECKPOINT.json').write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
 catalog_bytes=subprocess.check_output(['git','-C',str(args.source_repo),'show',source+':pipeline_v2/experiments/cm4_r36_runner/approved.json']);require(hashlib.sha256(catalog_bytes).hexdigest()==CATALOG_SHA256,'Unsupported catalog');catalog=json.loads(catalog_bytes);approved={hashlib.sha256(json.dumps(d,sort_keys=True,separators=(',',':')).encode()).hexdigest():d for d in catalog};groups={};save()
 for name in ('warm_contiguous','cold_contiguous','cold_alternating','warm_alternating'):
  witness_dir=args.ag_package/'native_witnesses'/name;witnesses=sorted(witness_dir.glob('*.json'));require(len(witnesses)==6,'Six old witnesses required');matrix_path=args.ag_package/('benchmark_'+name+'_r1')/'BENCHMARK_MATRIX.json';matrix=read(matrix_path);require(matrix['status']=='PASS_CONTROLLED_BENCHMARK' and matrix['code_pins']==freeze['code'],'Benchmark provenance differs');root=Path(matrix['root']);groups[name]={}
  for path in witnesses:
   witness=read(path);sid=witness['session_id'];require(sid in approved and sid not in groups[name],'Unknown or duplicate witness session');require(all(witness[k]==approved[sid][k] for k in ('scope','variant','runtime','prefix_sha256','prefix_last_seq')),'Witness descriptor differs');target=args.output/(name+'-'+sid+'.json');row=dict(group=name,session_id=sid,status='STARTING',old_witness=str(path),output=str(target));report['sessions'].append(row);save()
   require({p.name:sha(p) for p in HERE.glob('*.py')}==tool_hashes,'Verification tool changed');old_witness_hash=sha(path)
   command=[sys.executable,'-B',str(HERE/'verify_session.py'),'--root',str(root),'--witness',str(path),'--freeze',str(args.freeze),'--source-repo',str(args.source_repo),'--output',str(target)]
   with (args.output/(name+'-'+sid+'.stdout.txt')).open('x') as stdout,(args.output/(name+'-'+sid+'.stderr.txt')).open('x') as stderr:
    child=subprocess.Popen(command,stdout=stdout,stderr=stderr);row.update(pid=child.pid,status='RUNNING');save()
    try:code=child.wait(timeout=1800)
    except subprocess.TimeoutExpired:row['status']='UNKNOWN_CHILD_RETAINED';save();raise
   require(code==0,'Verification child failed; preserve artifacts, no retry');new=read(target);require(new['status']=='PASS' and new['session_id']==sid and new['old_witness_sha256']==old_witness_hash==sha(path) and new['freeze_sha256']==sha(args.freeze) and new['source_commit']==source and new['tool_sha256']==tool_hashes['verify_session.py'],'New witness failed or provenance differs');row['status']='PASS';groups[name][sid]=(witness,new);save()
 require({p.name:sha(p) for p in HERE.glob('*.py')}==tool_hashes,'Verification tool changed before comparison')
 report['pairs']=compare_groups(groups,old,catalog);save()
 require(len(report['sessions'])==24 and len(report['pairs'])==42,'Incomplete verified comparison inventory');report['status']='PASS_DERIVED_HASH_PARITY_V2' if all(r['status']=='PASS' for r in report['pairs']) else 'FAIL_DERIVED_HASH_PARITY_V2';save()
 with (args.output/'RESULT.json').open('x',encoding='utf8') as stream:json.dump(report,stream,indent=2)
 return report
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--ag-package',type=Path,required=True);parser.add_argument('--freeze',type=Path,required=True);parser.add_argument('--source-repo',type=Path,required=True);parser.add_argument('--output',type=Path,required=True);args=parser.parse_args();require(args.output.resolve().is_relative_to(HERE),'Output must stay under correction tool directory');
 def deny(event,_):
  if event in ('socket.connect','socket.connect_ex','socket.getaddrinfo','socket.bind'):raise RuntimeError('Offline verifier network denied')
 sys.addaudithook(deny)
 try:
  report=run(args);print(json.dumps(dict(status=report['status'],sessions=len(report['sessions']),pairs=len(report['pairs']))));raise SystemExit(0 if report['status']=='PASS_DERIVED_HASH_PARITY_V2' else 2)
 except SystemExit:raise
 except BaseException as exc:
  checkpoint=args.output/'CHECKPOINT.json'
  if getattr(args,'_owns_output',False) and checkpoint.exists():
   report=read(checkpoint);report.update(status='BLOCKED_EVIDENCE_RETAINED',error_type=type(exc).__name__,no_retry=True);checkpoint.write_text(json.dumps(report,indent=2)+'\n',encoding='utf8')
  raise
if __name__=='__main__':main()
