"""Read-only R3.6b.2 benchmark analysis. Never imports runner/runtime code.
CLI: --group DIR [--group DIR ...] --output NEW.json; --self-test is synthetic.
"""
import argparse,hashlib,json,math,statistics,tempfile
from collections import Counter
from pathlib import Path
KEYS=('session_id','query_case_id','search_query_id','need_id','candidate_case_id','variant')
STATE_FIELDS=('candidate_rows','final_head','final_usage','query_concluded','native_pending')
def read(path):return json.loads(Path(path).read_text(encoding='utf-8-sig'))
def digest(value):return hashlib.sha256(json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
def number(v):return type(v) in (int,float) and math.isfinite(v) and v>=0
def option(extra,name):
 try:return extra[extra.index(name)+1]
 except (ValueError,IndexError):return None
def population(rows,field='parent_wall_seconds'):
 values=[r.get(field) for r in rows if number(r.get(field))];n=len(values);ordered=sorted(values)
 return dict(n_expected=len(rows),n_observed=n,n_missing=len(rows)-n,status_counts=dict(Counter(r['status'] for r in rows)),observed_median=statistics.median(values) if n else None,observed_min=min(values) if n else None,observed_max=max(values) if n else None,observed_sum=sum(values) if n else None,p95=ordered[math.ceil(.95*n)-1] if n>=20 else None,p95_status='AVAILABLE_NEAREST_RANK' if n>=20 else 'UNKNOWN_FEWER_THAN_20_OBSERVED',complete_population=n==len(rows) and all(r['status']=='PASS' for r in rows),scope=field+'; observed statistics include failed/unknown commands with available timing; missing samples are not zeros')
def candidate_map(rows):
 result={};errors=[]
 for row in rows:
  key=tuple(row.get(k) for k in KEYS)
  if any(v is None for v in key):errors.append('MISSING_CANDIDATE_KEY');continue
  if key in result:errors.append('DUPLICATE_CANDIDATE_KEY')
  result[key]=row
 return result,errors
def check_fast(value,baseline,sid=None):
 if not baseline:return dict(status='UNKNOWN',reason='BASELINE_58 missing')
 expected,errors=candidate_map(baseline.get('candidate_rows',[]));reference={r['session_id']:r.get('state',{}) for r in baseline.get('sessions',[])}
 if len(expected)!=58 or errors or len(reference)!=6 or len(baseline.get('sessions',[]))!=6:return dict(status='FAIL',reason='Full reference requires58unique keys and6sessions',errors=errors)
 expected_sessions={sid} if sid else set(reference)
 if not expected_sessions<=set(reference):return dict(status='FAIL',reason='Selected session outside full reference')
 selected={k:v for k,v in expected.items() if k[0] in expected_sessions};actual,bad=candidate_map(value.get('candidate_rows',[]));seen={};checks={}
 for row in value.get('sessions',[]):
  current=row.get('session_id')
  if current in seen:bad.append('DUPLICATE_SESSION')
  seen[current]=row
 for current in expected_sessions:
  state=seen.get(current,{}).get('state',{});checks[current]={k:k in state and k in reference[current] and state[k]==reference[current][k] for k in STATE_FIELDS}
 okay=value.get('status')=='FAST_STATUS' and not bad and set(seen)==expected_sessions and set(actual)==set(selected) and actual==selected and all(all(c.values()) for c in checks.values()) and all(seen[s].get('freshness')=='FRESH_LEDGER_SNAPSHOT' for s in expected_sessions)
 return dict(status='PASS' if okay else 'FAIL',selected_session=sid,expected_candidate_keys=len(selected),actual_unique_candidate_keys=len(actual),candidate_keys_and_rows_equal=actual==selected,expected_sessions=sorted(expected_sessions),actual_sessions=sorted(str(s) for s in seen),state_field_checks=checks,errors=bad)
def command_record(directory,entry):
 record=dict(index=entry.get('index'),command=entry.get('command'),phase=entry.get('phase','baseline'),output=entry.get('output'),status='UNKNOWN',recorded_status=entry.get('status'),exit_code=entry.get('exit_code'),session_id=option(entry.get('extra',[]),'--session'),parent_wall_seconds=entry.get('wall_seconds'),sampled_process_cpu_delta_seconds=entry.get('observed_cpu_delta_seconds'),sampled_process_tree_peak_rss_bytes=entry.get('peak_observed_process_rss_bytes'))
 value={}
 try:
  relative=Path(entry['output']);path=(directory/relative).resolve()
  if not path.is_relative_to(directory.resolve()):raise ValueError('Output escapes group')
  value=read(path)
 except Exception as exc:record['read_error']=type(exc).__name__+': '+str(exc)
 if entry.get('status')=='RUNNING' or entry.get('exit_code') is None:record['reason']='Command not recorded complete'
 elif not value:record['reason']='Missing/unreadable result'
 elif entry['exit_code']!=0:record.update(status='UNKNOWN' if value.get('status') in ('UNKNOWN','BLOCKED_UNKNOWN') else 'FAIL',reason='Nonzero command exit')
 elif value.get('status') in ('UNKNOWN','BLOCKED_UNKNOWN','STALE'):record.update(reason='Result outcome '+value['status'])
 elif value.get('status') in ('FAIL','BLOCKED') or str(value.get('status','')).startswith('FAIL'):record.update(status='FAIL',reason='Command failed or blocked')
 else:
  expected={'prepare':'PREPARED_FIXTURE','preflight':'PREFLIGHT_PASS','verify':'VERIFIED_FIXTURE','seal':'SEALED_FIXTURE_ONLY','execute':'PASS','status':'FIXTURE_STATUS','status-fast':'FAST_STATUS','worker-stop':'RETIRED'}.get(record['command'])
  if expected is not None and value.get('status')==expected:record['status']='PASS'
  else:record['reason']='Unrecognized result status for command'
 if record['command']=='status' and record['status']=='PASS':
  mapped,bad=candidate_map(value.get('candidate_rows',[]))
  if len(mapped)!=58 or bad or len(value.get('sessions',[]))!=6:record.update(status='FAIL',reason='Full status lacks58unique candidate keys/6sessions')
 for name in ('controller_cli_wall_seconds','controller_cli_cpu_seconds','command_wall_seconds','command_cpu_seconds','post_main_gc_wall_seconds','generation_startup','cache_reused','cache_miss_reason','idle_memory_after_main_gc','cache_components','new_http_mock_calls','http_mock_calls','executed_worker_sha256','executed_policy_sha256'):
  record[name]=value.get(name)
 memory=value.get('idle_memory_after_main_gc') or {};record['worker_rss_after_gc_bytes']=memory.get('current_working_set_bytes');record['worker_lifetime_peak_rss_bytes']=memory.get('lifetime_peak_working_set_bytes')
 if record['command']=='execute':
  record['session_id']=record['session_id'] or value.get('session_id');rows=value.get('rows',[]);record['action_names']=[r.get('action') for r in rows];record['row_usage']=[{k:r.get(k) for k in ('input_tokens','output_tokens')} for r in rows]
  if record['status']=='PASS' and (value.get('status')!='PASS' or value.get('new_http_mock_calls')!=1 or len(rows)!=1 or rows[0].get('committed') is not True or rows[0].get('native_action_status') not in ('success','duplicate')):record.update(status='FAIL',reason='Execute lacks one known committed native request')
  try:
   aid=rows[0]['attempt_id'];sid=record['session_id'];root=Path(read(directory/'BENCHMARK_MATRIX.json')['root']);attempt=root/'sessions'/sid/'attempts'/aid
   if any(Path(v).name!=v for v in (sid,aid)):raise ValueError('Unsafe attempt/session id')
   prepared=read(attempt/'prepared.json');receipt=read(attempt/'receipt.json');action=receipt['action'];action=json.loads(action) if isinstance(action,str) else action
   native_id=rows[0]['native_request_id']
   if receipt.get('attempt_id')!=aid or receipt.get('session_id')!=sid or receipt.get('native_request_id')!=native_id or prepared.get('manifest',{}).get('request_id')!=native_id or action.get('action')!=rows[0].get('action'):raise ValueError('Prepared/receipt/result binding differs')
   record.update(action_sha256=digest(action),payload_sha256=digest(prepared['payload']),action_proof='DURABLE_PREPARED_AND_RECEIPT',source_attempt_id=aid)
  except Exception as exc:record.update(action_proof='UNKNOWN_ACTION_ARGS_OR_PAYLOAD',action_proof_reason=type(exc).__name__+': '+str(exc))
 return record,value
def expected_sessions():
 catalog=Path(__file__).resolve().parents[2]/'experiments/cm4_r36_runner/approved.json'
 rows=read(catalog);return [hashlib.sha256(json.dumps(r,sort_keys=True,separators=(',',':')).encode()).hexdigest() for r in rows]
def analyze_group(directory):
 directory=Path(directory).resolve();matrix=read(directory/'BENCHMARK_MATRIX.json');commands=[];values={};baseline=None
 try:baseline=read(directory/'BASELINE_58.json')
 except Exception:pass
 for entry in matrix.get('commands',[]):
  row,value=command_record(directory,entry);commands.append(row);values[row['index']]=value
  if row['command']=='status-fast':row['parity']=check_fast(value,baseline,row['session_id']) if value else dict(status='UNKNOWN',reason='Missing fast result')
 sessions=expected_sessions();counts=Counter();baseline_exec=[]
 for row in commands:
  if row['phase']=='baseline' and row['command']=='execute':counts[row['session_id']]+=1;row['step']=counts[row['session_id']];baseline_exec.append(row)
 for sid in sessions:
  for step in range(1,4):
   if not any(r['session_id']==sid and r['step']==step for r in baseline_exec):baseline_exec.append(dict(status='UNKNOWN',reason='Expected execute not recorded',command='execute',phase='baseline',session_id=sid,step=step,parent_wall_seconds=None))
 statuses=[r for r in commands if r['phase']=='baseline' and r['command']=='status'];missing=max(0,3-len(statuses));statuses+= [dict(status='UNKNOWN',reason='Expected full status not recorded',parent_wall_seconds=None) for _ in range(missing)]
 initialization=[r for r in commands if r['command'] in ('prepare','preflight','verify','seal')]
 for cmd in ('prepare','preflight','verify','seal'):
  if not any(r['command']==cmd for r in initialization):initialization.append(dict(command=cmd,status='UNKNOWN',reason='Expected initialization not recorded',parent_wall_seconds=None))
 baseline_rows_ok=False
 if baseline:
  mapped,bad=candidate_map(baseline.get('candidate_rows',[]));baseline_rows_ok=len(mapped)==58 and not bad and len(baseline.get('registry',{}).get('attempts',[]))==18 and all(a.get('state')=='COMMITTED' for a in baseline.get('registry',{}).get('attempts',[]))
 complete=all(r['status']=='PASS' for r in initialization) and len(initialization)==4 and len(baseline_exec)==18 and len(statuses)==3 and all(r['status']=='PASS' for r in baseline_exec+statuses) and baseline_rows_ok and matrix.get('phases',{}).get('baseline',{}).get('status')=='PASS'
 metrics=('parent_wall_seconds','controller_cli_cpu_seconds','command_wall_seconds','command_cpu_seconds','worker_rss_after_gc_bytes','worker_lifetime_peak_rss_bytes','sampled_process_cpu_delta_seconds','sampled_process_tree_peak_rss_bytes')
 slices={'all18_including_cache_misses_and_failures':baseline_exec,'first_per_session':[r for r in baseline_exec if r['step']==1],'cache_hits':[r for r in baseline_exec if r.get('cache_reused') is True],'cache_misses':[r for r in baseline_exec if r.get('cache_reused') is False],'cache_state_unknown':[r for r in baseline_exec if r.get('cache_reused') is None]}
 fast=[r for r in commands if r['command']=='status-fast'];extras=[r for r in commands if r['phase']!='baseline'];unknown=any(r['status']=='UNKNOWN' for r in initialization+baseline_exec+statuses+extras);failed=any(r['status']=='FAIL' or r.get('parity',{}).get('status')=='FAIL' for r in commands)
 return dict(group=str(directory),backend=matrix.get('backend'),schedule=matrix.get('schedule'),recorded_matrix_status=matrix.get('status'),status='FAIL' if failed or str(matrix.get('status','')).startswith('FAIL') else 'PASS' if complete and matrix.get('status')=='PASS_CONTROLLED_BENCHMARK' and not unknown else 'UNKNOWN',baseline_complete=complete,baseline_58_and_18_commits=baseline_rows_ok,worker_sha256=matrix.get('worker_sha256'),code_pins=matrix.get('code_pins'),baseline_accounting=baseline.get('accounting') if baseline else None,initialization=population(initialization),baseline_execute_and_three_full_status=population(baseline_exec+statuses),baseline_execute={label:{metric:population(rows,metric) for metric in metrics} for label,rows in slices.items()},baseline_full_status=population(statuses),fast_aggregate=population([r for r in fast if r['session_id'] is None]),fast_selected={sid:population([r for r in fast if r['session_id']==sid]) for sid in sessions},extras_by_phase={phase:population([r for r in extras if r['phase']==phase]) for phase in sorted({r['phase'] for r in extras})},executions=baseline_exec,commands=commands,metric_limits=['No sum of nested component timers','Worker lifetime peak differs from after-main-GC retained RSS','Generation startup repeated in replies must be counted once per generation','Missing process samples remain UNKNOWN; sampled CPU deltas are not full process CPU','Initialization excluded from18execute+3fullstatus population; extra fast/restart/cleanup excluded','18-sample p95 remains UNKNOWN; partial/failed timings retained as observed diagnostics'])
def comparisons(groups):
 result=[]
 for cold in groups:
  if cold['backend']!='cold':continue
  for warm in groups:
   if warm['backend']!='warm' or warm['schedule']!=cold['schedule']:continue
   c={(r['session_id'],r['step']):r for r in cold['executions']};w={(r['session_id'],r['step']):r for r in warm['executions']};rows=[]
   for key in sorted(set(c)|set(w)):
    a=c.get(key,{});b=w.get(key,{});checks=dict(both_success=a.get('status')==b.get('status')=='PASS',full_action_proof=bool(a.get('action_sha256')) and a.get('action_sha256')==b.get('action_sha256'),payload_equal=bool(a.get('payload_sha256')) and a.get('payload_sha256')==b.get('payload_sha256'),usage_equal=a.get('row_usage')==b.get('row_usage') and a.get('row_usage') is not None)
    rows.append(dict(session_id=key[0],step=key[1],status='PASS' if all(checks.values()) else 'UNKNOWN' if a.get('status')=='UNKNOWN' or b.get('status')=='UNKNOWN' or not a.get('action_sha256') or not b.get('action_sha256') else 'FAIL',checks=checks,cold_wall_seconds=a.get('parent_wall_seconds'),warm_wall_seconds=b.get('parent_wall_seconds')))
   proven=len(rows)==18 and all(r['status']=='PASS' and number(r['cold_wall_seconds']) and number(r['warm_wall_seconds']) for r in rows) and cold['status']==warm['status']=='PASS' and bool(cold['code_pins']) and cold['code_pins']==warm['code_pins'] and bool(cold['worker_sha256']) and cold['worker_sha256']==warm['worker_sha256'] and all(r.get('executed_worker_sha256')==cold['worker_sha256'] and r.get('executed_policy_sha256')==cold['code_pins'].get('action_policy.py') for r in cold['executions']+warm['executions'])
   cm=statistics.median([r['cold_wall_seconds'] for r in rows]) if proven else None;wm=statistics.median([r['warm_wall_seconds'] for r in rows]) if proven else None;reduction=1-wm/cm if proven and cm else None
   result.append(dict(schedule=cold['schedule'],cold_group=cold['group'],warm_group=warm['group'],status='PASS' if proven else 'FAIL' if any(r['status']=='FAIL' for r in rows) or (bool(cold['code_pins']) and bool(warm['code_pins']) and cold['code_pins']!=warm['code_pins']) else 'UNKNOWN',matched_samples=rows,all18_parent_median_cold=cm,all18_parent_median_warm=wm,measured_median_reduction_fraction=reduction,target70percent='MET_OBSERVED_MATCHED_WORKLOAD' if reduction is not None and reduction>=.70 else 'NOT_MET_OBSERVED_MATCHED_WORKLOAD' if reduction is not None else 'UNKNOWN',savings_proven=False,limits=['Same schedule/session/step/full action/payload and usage required; no action-name-only speed claim','No comparison across schedules; ordering benefit is separate','Hardware identity is not recorded by matrix; external run provenance required for hardware equivalence','This is fixture latency, not live cost or quality savings']))
 return result
def main():
 parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--group',type=Path,action='append');parser.add_argument('--output',type=Path);parser.add_argument('--self-test',action='store_true');args=parser.parse_args()
 if args.self_test:self_test();return
 if not args.group or args.output is None:parser.error('--group and --output required')
 if args.output.exists():parser.error('--output must be a new file')
 groups=[]
 for directory in args.group:
  try:groups.append(analyze_group(directory))
  except Exception as exc:groups.append(dict(group=str(directory),status='UNKNOWN',error=type(exc).__name__+': '+str(exc),backend=None,schedule=None))
 pairs=comparisons(groups);schedules={p['schedule'] for p in pairs if p['status']=='PASS'}
 result=dict(profile='R36B2_READ_ONLY_BENCHMARK_ANALYSIS',groups=groups,comparisons=pairs,all_four_backend_schedule_groups_proven=schedules=={'contiguous','alternating'},overall_target70percent='MET_OBSERVED_BOTH_MATCHED_SCHEDULES' if schedules=={'contiguous','alternating'} and all(p['target70percent']=='MET_OBSERVED_MATCHED_WORKLOAD' for p in pairs) else 'NOT_MET' if schedules=={'contiguous','alternating'} else 'UNKNOWN_MISSING_PROVEN_SCHEDULE_PAIR',savings_proven=False)
 with args.output.open('x',encoding='utf8') as stream:json.dump(result,stream,ensure_ascii=False,indent=2);stream.write('\n')
def self_test():
 rows=[dict(zip(KEYS,('session'+str(i%6),'q','sq','need','candidate'+str(i),'BASELINE'))) for i in range(58)];sessions=[]
 for i in range(6):
  sid='session'+str(i);state=dict(candidate_rows=[r for r in rows if r['session_id']==sid],final_head='h',final_usage={'requests':1},query_concluded=False,native_pending=False);sessions.append(dict(session_id=sid,state=state))
 baseline=dict(candidate_rows=rows,sessions=sessions);fast=dict(status='FAST_STATUS',candidate_rows=rows,sessions=[dict(s,freshness='FRESH_LEDGER_SNAPSHOT') for s in sessions]);assert check_fast(fast,baseline)['status']=='PASS'
 fast['candidate_rows']=rows[:-1]+[rows[0]];assert check_fast(fast,baseline)['status']=='FAIL'
 fast['candidate_rows']=rows;fast['sessions'][0]['state']=dict(sessions[0]['state'],final_head='wrong');assert check_fast(fast,baseline)['status']=='FAIL'
 assert population([dict(status='PASS',parent_wall_seconds=i) for i in range(18)])['p95'] is None
 assert population([dict(status='PASS',parent_wall_seconds=i) for i in range(20)])['p95']==18
 with tempfile.TemporaryDirectory(prefix='b2-analyze-') as tmp:
  directory=Path(tmp);entry=dict(index=0,command='execute',phase='baseline',status='RUNNING',output='missing.json');row,_=command_record(directory,entry);assert row['status']=='UNKNOWN'
 with tempfile.TemporaryDirectory(prefix='b2-partial-') as tmp:
  directory=Path(tmp);sid=expected_sessions()[0];matrix=dict(status='STARTED',backend='warm',schedule='contiguous',commands=[dict(index=0,command='execute',phase='baseline',status='RUNNING',output='missing.json',extra=['--session',sid])]);(directory/'BENCHMARK_MATRIX.json').write_text(json.dumps(matrix));group=analyze_group(directory);assert group['status']=='UNKNOWN';assert len(group['executions'])==18;assert group['baseline_execute']['all18_including_cache_misses_and_failures']['parent_wall_seconds']['n_missing']==18
 assert not population([dict(status='PASS',parent_wall_seconds=1),dict(status='UNKNOWN',parent_wall_seconds=None)])['complete_population'];print('self-test PASS')
if __name__=='__main__':main()
