"""Read-only prefix reconciliation CLI. No campaign/controller entry point."""
import argparse,csv,hashlib,json,re,sqlite3,subprocess,sys,time
from pathlib import Path
from .checks import verify_prefix,validate_binding,inspect_budget,isolation,guard_output
TARGETS=[('016438.txt',5,723,'9c2bfca1a66c655be33b528136effe17738dcec0df484dc9fcf0b8af912c1ab6','exa25'),('053591.txt',3,385,'32d2cd7cad0cc0b2d228d70d3b3cc3fb8cccfdcceecdb827b8adea796b8fcdf5','ex638'),('053591.txt',8,957,'e7cd20a8193e5cb42309fbadbe8d589cdbd966c03371bffbd8a3bcbd014e523a','ex638')]
def digest(path):
 h=hashlib.sha256()
 with Path(path).open('rb') as stream:
  for block in iter(lambda:stream.read(1048576),b''):h.update(block)
 return h.hexdigest()
def load(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def csvrows(path):
 with Path(path).open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))
def layer(status,reason,**fields):return dict(status=status,reason=reason,**fields)
def main():
 ap=argparse.ArgumentParser();ap.add_argument('--assets-root',type=Path,default=Path('E:/Git/coliee-case-retrieval'));ap.add_argument('--output',type=Path,default=Path('pipeline_v2/reviews/cm4_r36a_replay'));ap.add_argument('--skip-native',action='store_true');args=ap.parse_args();root=args.assets_root;out=guard_output(args.output,[root/'cache/ag_r32a1_20261219',root/'cache/cm4-runs',root/'pipeline_v2/reviews/cm4_r27e_reconciliation_20261218',root/'pipeline_v2/reviews/cm4_r351_prefix_reconciliation_20261222',Path('E:/r3b/p')]);out.mkdir(parents=True,exist_ok=True);hashes={};wall=time.perf_counter();cpu=time.process_time()
 capture=root/'cache/ag_r32a1_20261219';manifest=capture/'adapter_manifest.json';hashes[str(manifest)]=digest(manifest);assert hashes[str(manifest)]=='b4ff09521af9dc5c17a29f3abd3620b1eb7459cb4a8e75f5cff41583e5fb592e';m=load(manifest);guard_output(out,[m['original_inventory']['root'],m['capture_inventory']['root']]);ledgerchecks=[]
 for name,h in m['capture_inventory']['files'].items():
  if name.startswith('ledgers/'):
   p=capture/'capture_root'/name;actual=digest(p);assert actual==h;hashes[str(p)]=actual;ledgerchecks.append(dict(path=str(p),sha256=actual,status='PASS'))
 base=root/'pipeline_v2/reviews';conditions=base/'cm4_r351_prefix_reconciliation_20261222/R351_PREFIX_CONDITIONS.csv';inventory=base/'cm4_r31_ag_independent_audit_20261219/PRE_REVIEW_SOURCES_51_GROUPS.csv';bundle=base/'cm4_r27e_reconciliation_20261218/snapshot/b2_bundle.json';evaluation=base/'cm4_r27e1_b2_run_20261218/evaluation_output.json'
 for p in (conditions,inventory,bundle,evaluation):hashes[str(p)]=digest(p)
 cond=csvrows(conditions);inv=csvrows(inventory);arms=load(bundle)['arms'];ranks=load(evaluation)['per_search_query'];scopes=[];sessions=[]
 for case,order,last,expected,runtime_name in TARGETS:
  selected=next(x for x in cond if x['query_case_id']==case and int(x['sq_order'])==order);info=next(x for x in inv if x['query_case']==case and int(x['sq_order_in_case'])==order);request=re.search(r'request_id=([0-9a-f]+)',selected['boundary_evidence']).group(1);scope=dict(query_case_id=case,search_query_id=info['search_query_id'],need_id=info['need_id'],run_id=info['run_id'],request_id=request);assert scope['search_query_id']==selected['search_query_id'];ledger=capture/'capture_root/ledgers'/f'{case}.jsonl';raw=[]
  with ledger.open('rb') as stream:
   for line in stream:
    raw.append(line)
    if line.strip() and json.loads(line)['seq']>=last+3:break
  prefix,events,admission=verify_prefix(b''.join(raw),last,expected,last+1);validate_binding(events,admission,scope,next((json.loads(line) for line in raw if line.strip() and json.loads(line).get('action_id')==scope['search_query_id'] and json.loads(line).get('kind')=='action_started'),None))
  plan=events[0]['config']['cm23']['run_binding']['local_plan'];case_dir=root/'cache/cm4-runs/selected10-evidencefix-20261213/cases'/('0003-016438' if case=='016438.txt' else '0002-053591');planpath=case_dir/'PLAN.json';dbpath=case_dir/'work/native/session/events.sqlite3'
  for p in (planpath,dbpath):hashes[str(p)]=digest(p)
  assert load(planpath)==plan,'Source PLAN differs'
  with sqlite3.connect(dbpath.resolve().as_uri()+'?mode=ro',uri=True) as db:dbrows=[dict(seq=n,**json.loads(r)) for n,r in db.execute('SELECT seq,record FROM events WHERE seq<=? ORDER BY seq',(last+1,))]
  assert dbrows==events+[admission],'SQLite semantic linkage differs'
  runtime_root=Path('E:/r3b')/runtime_name;runtime_head=subprocess.check_output(['git','-C',str(runtime_root),'rev-parse','HEAD'],text=True).strip();pins=plan.get('manifest',{}).get('code',{});pin_mismatches=[name for name,h in pins.items() if not (runtime_root/name).is_file() or digest(runtime_root/name)!=h]
  runtime_pins=layer('PASS' if pins and not pin_mismatches and runtime_head==selected['runtime_commit'] else 'FAIL','Pinned executing runtime checkout and original PLAN code pins',runtime_head=runtime_head,pins_checked=len(pins),mismatches=pin_mismatches)
  context=next((e['cm_context'] for e in reversed(events) if 'cm_context' in e),{});usage=inspect_budget(events);native=layer('UNKNOWN','Native RunState worker disabled')
  if not args.skip_native:
   command=[sys.executable,'-I','-B',str(Path(__file__).with_name('native_worker.py').resolve()),'--runtime-root','E:/r3b/'+runtime_name,'--ledger',str(ledger),'--last-seq',str(last)];r=subprocess.run(command,capture_output=True,text=True,encoding='utf8',timeout=180)
   native=layer('PASS' if r.returncode==0 else 'FAIL','Pinned runtime native RunState.apply only',worker=json.loads(r.stdout) if r.returncode==0 else None,error=r.stderr[-3000:] if r.returncode else None)
  layers=dict(runtime_pins=runtime_pins,original_prefix=layer('PASS','Approved original byte-prefix digest',sha256=expected,last_seq=last),sqlite_lineage=layer('PASS','All original objects through admission equal read-only SQLite; original PLAN equals lineage'),compat_boundary=layer('FAIL','Old compat.boundary first-search-only constraint retained'),native_ledger_state=native,simulated_isolation=isolation(context),native_engine=layer('UNKNOWN','Full Engine reconstruction/application requires separate native engine fixture'),authority=layer('UNKNOWN','Source Gate/read/cite authority not inferred from excerpt counts'),accounting=layer('UNKNOWN','Observed historical usage; remaining budget enforcement unproven',usage=usage),native_isolation=layer('UNKNOWN','Native two-variant/cross-SQ mutation proof required'))
  scopes.append(dict(scope=scope,sq_order=order,runtime=selected['runtime_commit'],prefix_sha256=expected,layers=layers))
  ranking=next(x for x in ranks if x['search_query_id']==scope['search_query_id'] and x['variant']=='CONTEXT')
  for variant,key in [('BASELINE','baseline_refs'),('CONTEXT','variant_refs')]:
   arm=next(x for x in arms if x['search_query_id']==scope['search_query_id'] and x['variant']==variant);passages={x['hit_ref']:x for x in arm['passages']};hits=[dict(ref=ref,candidate_case_id=passages[ref]['case_id']) for ref in ranking[key]];sessions.append(dict(**scope,variant=variant,sq_order=order,prefix_sha256=expected,hits=hits,candidate_visits=len({h['candidate_case_id'] for h in hits}),native_observation_application='UNKNOWN'))
 for p,h in hashes.items():assert digest(p)==h,'Source changed: '+p
 result=dict(status='BLOCKED_MANDATORY_UNKNOWN',scopes=scopes,sessions=sessions,ledger_checks=ledgerchecks,total_candidate_visits=sum(x['candidate_visits'] for x in sessions),nested_prefix=dict(status='PASS',ledger='053591.txt',earlier_last_seq=385,later_last_seq=957,scope='Historical original SQ8, never new SQ3 results'),resources=dict(wall_seconds=time.perf_counter()-wall,cpu_seconds=time.process_time()-cpu,ram_bytes=None),r36b_allowed=False,external_ag_same_commit='NOT_RECEIVED')
 for name,value in [('MATRIX.json',result),('INPUT_HASHES.json',hashes)]: (out/name).write_text(json.dumps(value,indent=2)+'\n',encoding='utf8',newline='\n')
 print(json.dumps(dict(status=result['status'],scopes=len(scopes),sessions=len(sessions),candidate_visits=result['total_candidate_visits'])))
if __name__=='__main__':main()
