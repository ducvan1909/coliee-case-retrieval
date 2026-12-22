"""Read-only validation of committed native fixtures after host interruption."""
import argparse,hashlib,json,sqlite3,sys,tempfile
from pathlib import Path

def main():
 ap=argparse.ArgumentParser();ap.add_argument('--request',type=Path,required=True);args=ap.parse_args();request=json.loads(args.request.read_text(encoding='utf8'));directory=Path(request['directory']).resolve()
 if request.get('fixture') is not True or not directory.is_relative_to(Path(tempfile.gettempdir()).resolve()):raise ValueError('Recovery requires isolated temp fixture')
 sys.addaudithook(lambda event,arguments:(_ for _ in ()).throw(RuntimeError('Recovery forbids network')) if event in ('socket.connect','socket.connect_ex','socket.getaddrinfo','socket.bind') else None)
 sys.path.insert(0,request['runtime_root']);import pipeline_v2,pipeline_v2.experiments
 if Path(pipeline_v2.__file__).resolve().parent.parent!=Path(request['runtime_root']).resolve():raise ValueError('Wrong runtime')
 pipeline_v2.experiments.__path__.append(str(Path(request['adapter_root'])/'pipeline_v2/experiments'))
 from pipeline_v2.agent_harness.ledger import RunState
 from pipeline_v2.agent_harness.contracts import fingerprint
 from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pool.state import initial_state_binding
 from pipeline_v2.experiments.context_manager_v2 import query_review
 raw=(directory/'prefix.jsonl').read_bytes();prefix=[json.loads(s) for s in raw.splitlines() if s.strip()]
 if hashlib.sha256(raw).hexdigest()!=request['prefix_sha256']:raise ValueError('Prefix digest differs')
 plan=json.loads((directory/'PLAN.json').read_text(encoding='utf8'))
 for name,h in plan['manifest']['code'].items():
  for root in (request['runtime_root'],request['assets_root']):
   if hashlib.sha256((Path(root)/name).read_bytes()).hexdigest()!=h:raise ValueError('Runtime/asset pin differs')
 dbpath=directory/'native/events.sqlite3';before=hashlib.sha256(dbpath.read_bytes()).hexdigest()
 with sqlite3.connect(dbpath.resolve().as_uri()+'?mode=ro',uri=True) as db:events=[dict(seq=n,**json.loads(s)) for n,s in db.execute('SELECT seq,record FROM events ORDER BY seq')]
 if events[:len(prefix)]!=prefix:raise ValueError('Native prefix objects differ')
 suffix=events[len(prefix):]
 if [s['kind'] for s in suffix]!=['action_started','action_result','request_admitted']:raise ValueError('Native suffix incomplete or unexpected')
 if [s['seq'] for s in events]!=list(range(1,len(events)+1)):raise ValueError('Native sequence differs')
 if suffix[0]['action_id']!=request['scope']['search_query_id'] or suffix[1]['action_id']!=suffix[0]['action_id'] or suffix[1].get('status')!='success':raise ValueError('Published action binding differs')
 initial=RunState(prefix);current=RunState(events);initial_context=next(s['cm_context'] for s in reversed(prefix) if 'cm_context' in s);context=suffix[1]['cm_context'];query=query_review.active(events,context)
 observation=json.loads((directory/'observation.json').read_text(encoding='utf8'));expected=list(dict.fromkeys(h['case_id'] for h in observation['hits']))
 if not query or query['query_id']!=request['scope']['search_query_id'] or query['need_id']!=request['scope']['need_id'] or query['candidate_ids']!=expected:raise ValueError('Recovered observation/query binding differs')
 if current.usage()['requests']!=initial.usage()['requests']+1 or current.in_flight is None:raise ValueError('Expected one unsent fixture admission')
 after=hashlib.sha256(dbpath.read_bytes()).hexdigest()
 if before!=after:raise ValueError('Read-only recovery changed DB')
 print(json.dumps(dict(profile='RECOVERED_COMMITTED_NATIVE_FIXTURE_STATE_ONLY',initial_state_sha256=initial_state_binding(initial),initial_context_sha256=fingerprint(initial_context),after_context_sha256=fingerprint(context),candidate_ids=query['candidate_ids'],native_prepared_request_id=suffix[2]['request_id'],source_prefix_sha256=request['prefix_sha256'],db_sha256=before,db_unchanged=True,events=len(events),suffix_kinds=[s['kind'] for s in suffix],status='PASS',lost_stdout_native_negative_results='NOT_RECREATED_FROM_SUFFIX',initial_usage=initial.usage(),current_usage=current.usage())))
if __name__=='__main__':main()
