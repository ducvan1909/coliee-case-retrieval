"""Isolated six-session native Engine probes; no operational controller/campaign."""
import argparse,hashlib,json,subprocess,sys,tempfile,time
from pathlib import Path
from .observations import synthesize_observation
from .__main__ import TARGETS,load,digest
from .checks import guard_output
from .preflight import validate_fixture

def write(path,value):path.write_text(json.dumps(value,ensure_ascii=False)+'\n',encoding='utf8',newline='\n')
def prepare_scope_fixture(scope,variant,directory,assets_root=Path('E:/Git/coliee-case-retrieval')):
    directory=Path(directory).resolve();root=Path(assets_root)
    if not directory.is_relative_to(Path(tempfile.gettempdir()).resolve()):raise ValueError('Fixture directory must be inside isolated system temp')
    guard_output(directory,[root/'cache',root/'pipeline_v2/reviews',Path('E:/r3b/p')]);directory.mkdir(parents=True,exist_ok=False)
    identity={k:scope[k] for k in ('run_id','query_case_id','search_query_id','need_id')}
    target=next(t for t in TARGETS if t[0]==scope['query_case_id'] and t[1]==scope['sq_order'])
    case,order,last,expected,runtime_name=target;ledger=root/'cache/ag_r32a1_20261219/capture_root/ledgers'/f'{case}.jsonl';chunks=[];header=None;admission=None;selected_action=None
    with ledger.open('rb') as stream:
        for line in stream:
            if not line.strip():chunks.append(line);continue
            event=json.loads(line)
            if header is None:header=event
            if event['seq']>last:
                if event.get('kind')=='request_admitted' and admission is None:admission=event
                if event.get('kind')=='action_started' and event.get('action_id')==identity['search_query_id']:
                    selected_action=event;break
                continue
            chunks.append(line)
    raw=b''.join(chunks)
    if hashlib.sha256(raw).hexdigest()!=expected:raise ValueError('Approved prefix byte hash mismatch')
    observation,proof=synthesize_observation(root,identity,variant)
    (directory/'prefix.jsonl').write_bytes(raw)
    write(directory/'PLAN.json',header['config']['cm23']['run_binding']['local_plan'])
    write(directory/'mapping.json',dict(ledger_run_id=header['config']['identity']['run_id']))
    write(directory/'observation.json',observation)
    runtime='E:/r3b/'+runtime_name;asset='E:/r3b/'+('asa25' if runtime_name=='exa25' else 'as638')
    request=dict(fixture=True,runtime_root=runtime,assets_root=asset,adapter_root=str(Path(__file__).resolve().parents[3]),directory=str(directory),scope=identity,variant=variant,prefix_sha256=expected,expected_request_id=scope['request_id'])
    plan=header['config']['cm23']['run_binding']['local_plan']
    actual_commit=subprocess.check_output(['git','-C',runtime,'rev-parse','HEAD'],text=True).strip()
    request.update(prefix_last_seq=last,admission_proof=admission,selected_action_proof=selected_action,expected_plan_sha256=hashlib.sha256(json.dumps(plan,sort_keys=True,separators=(',',':')).encode()).hexdigest(),expected_runtime_commit=('a250c887cd636630c6b33bcf67c2e17d1c06d528' if runtime_name=='exa25' else '638ebda3692a0a97057db63a38004526883d7a71'),runtime_commit=actual_commit,observation_provenance=proof)
    pins={str(Path(base)/name):digest(Path(base)/name)==h for base in (runtime,asset) for name,h in plan['manifest']['code'].items()}
    request['preflight']=validate_fixture(request,plan,observation,raw,selected_action,pins)
    write(directory/'request.json',request)
    return request,proof

def main():
    ap=argparse.ArgumentParser();ap.add_argument('--resume',action='store_true');ap.add_argument('--assets-root',type=Path,default=Path('E:/Git/coliee-case-retrieval'));ap.add_argument('--output',type=Path,default=Path('pipeline_v2/reviews/cm4_r36a_replay'));args=ap.parse_args();guard_output(args.output,[args.assets_root/'cache/ag_r32a1_20261219',args.assets_root/'cache/cm4-runs',args.assets_root/'pipeline_v2/reviews/cm4_r27e_reconciliation_20261218',args.assets_root/'pipeline_v2/reviews/cm4_r351_prefix_reconciliation_20261222',Path('E:/r3b/p')]);matrix=load(args.output/'MATRIX.json');results=load(args.output/'ENGINE_MATRIX.json')['sessions'] if args.resume and (args.output/'ENGINE_MATRIX.json').exists() else [];started=time.perf_counter()
    with tempfile.TemporaryDirectory(prefix='r36a-') as temporary:
        for index,item in enumerate(matrix['scopes']):
            for variant in ('BASELINE','CONTEXT'):
                if any(r.get('scope',{}).get('search_query_id')==item['scope']['search_query_id'] and r.get('variant')==variant and r.get('status')=='PASS' for r in results):continue
                scope=dict(item['scope'],sq_order=item['sq_order']);directory=Path(temporary)/(str(index)+variant[0]);request,proof=prepare_scope_fixture(scope,variant,directory,args.assets_root)
                observation=load(directory/'observation.json');expected=next(s for s in matrix['sessions'] if s['search_query_id']==scope['search_query_id'] and s['variant']==variant)
                actual_refs=[h['hit_ref'] for h in observation['hits']]
                expected_refs=[h['ref'] for h in expected['hits']]
                if actual_refs!=expected_refs:raise ValueError('Synthesized observation hit order differs from locked B2 ranking')
                try:
                    run=subprocess.run([sys.executable,'-I','-B',str(Path(__file__).with_name('native_engine_worker.py').resolve()),'--request',str(directory/'request.json')],capture_output=True,text=True,encoding='utf8',timeout=240)
                    result=json.loads(run.stdout) if run.returncode==0 else dict(status='UNKNOWN',blocker='Native child process failed',exit_code=run.returncode,stderr=run.stderr[-3000:])
                except subprocess.TimeoutExpired:result=dict(status='UNKNOWN',blocker='Native reconstruction timeout; no provider request was authorized')
                result.update(scope=request['scope'],variant=variant,sq_order=item['sq_order'],observation_provenance=proof,observation_hit_order_exact=True)
                expected_candidates=list(dict.fromkeys(h['case_id'] for h in observation['hits']))
                result['native_candidate_order_exact']=result.get('candidate_ids')==expected_candidates
                if result.get('status')=='PASS' and not result['native_candidate_order_exact']:result['status']='FAIL'
                results.append(result);write(args.output/'ENGINE_MATRIX.json',dict(profile='PINNED_NATIVE_ENGINE_FIXTURE_PROBES',sessions=results,complete=len(results)==6,all_session_engine_checks_pass=len(results)==6 and all(r['status']=='PASS' for r in results),mandatory_full_authority_and_isolation='UNKNOWN_PENDING_SEPARATE_PROOF',r36b_allowed=False))
                print(json.dumps(dict(scope=scope['search_query_id'],variant=variant,status=result['status'])),flush=True)
    print(json.dumps(dict(sessions=len(results),wall_seconds=time.perf_counter()-started)))
if __name__=='__main__':main()
