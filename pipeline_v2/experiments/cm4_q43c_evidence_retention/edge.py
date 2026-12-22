"""Separate forced native-window proposal fixture; no primary harness edits."""
import argparse,json,hashlib,sqlite3,subprocess,sys,time
from pathlib import Path
from pipeline_v2.experiments.cm4_q43c_evidence_retention.core import read,write,probe,sha

def run_edge(spec,output):
    package=Path(__file__).resolve().parent;output=Path(output).resolve();report=package.parents[1]/'reviews/cm4_q43c_evidence_retention'
    if output.exists() or not any(output.is_relative_to(root) for root in (package,report)):raise ValueError('New edge output must stay in Q43c folders')
    if spec.get('arm')!='B_Q43B':raise ValueError('Edge needs a completed unchanged B arm')
    proof=probe(spec)
    if proof['blockers']:raise ValueError('Historical asset proof incomplete')
    source=Path(spec['fixture_root']).resolve();native=read(source/'NATIVE.json')
    if native['status']!='NATIVE_HTTP_MOCK_COMMITTED' or native['layers'].get('baseline_payload')!='VERIFIED':raise ValueError('Completed baseline native parity required')
    database=source/'native_fixture/native/events.sqlite3';database_hash=sha(database)
    connection=sqlite3.connect(database.as_uri()+'?mode=ro&immutable=1',uri=True)
    try:events=[dict(json.loads(record),seq=seq) for seq,record in connection.execute('SELECT seq,record FROM events ORDER BY seq')]
    finally:connection.close()
    prior=read(Path(spec['pilot_root'])/'attempts'/spec['attempt_id']/'prior_events.json')['events']
    if events[:len(prior)]!=prior:raise ValueError('B fixture historical prefix differs')
    suffix=events[len(prior):]
    if len(suffix)<4 or [e['kind'] for e in suffix[:4]]!=['request_admitted','request_result','action_started','action_result']:raise ValueError('Missing committed first native read')
    if suffix[2]['action']['action']!='read_query_citation_context' or suffix[3]['status']!='success':raise ValueError('First native modeled action differs')
    prefix=events[:len(prior)+4]
    root=package/'local'/('edge_'+hashlib.sha256(str(output).encode()).hexdigest()[:10])
    if root.exists():raise ValueError('New edge fixture root required')
    root.mkdir(parents=True)
    for name,expected in proof['code_binding'].items():
        if sha(source/'code'/name)!=expected:raise ValueError('Verified B code view changed')
    payload=dict(spec=spec,code_view=str(source/'code'),edge_root=str(root),prefix=prefix,expected_offered_span=read(source/'SPEC.json')['expected_offered_span'])
    write(root/'EDGE_INPUT.json',payload)
    started=time.perf_counter()
    try:
        done=subprocess.run([sys.executable,'-B',str(package/'edge_worker.py'),str(root/'EDGE_INPUT.json'),str(root/'EDGE_RESULT.json')],cwd=source/'code',capture_output=True,text=True,timeout=600)
        result=read(root/'EDGE_RESULT.json') if (root/'EDGE_RESULT.json').exists() else {'classification':'FORCED_NATIVE_WINDOW_PROPOSAL_NOT_ADAPTIVE_SELECTION','blocker':{'type':'WorkerFailure','returncode':done.returncode,'stderr':done.stderr[-2000:]}}
    except subprocess.TimeoutExpired:
        result={'classification':'FORCED_NATIVE_WINDOW_PROPOSAL_NOT_ADAPTIVE_SELECTION','blocker':{'type':'TimeoutExpired','timeout_seconds':600}}
    result['parent_wall_seconds']=time.perf_counter()-started
    result['input_hashes']=proof['input_hashes'];result['source_b_fixture_db_sha256']=database_hash;result['edge_code_binding']={p.name:sha(p) for p in (package/'edge.py',package/'edge_worker.py')}
    if sha(database)!=database_hash or any(sha(path)!=expected for path,expected in proof['input_hashes'].items()):raise ValueError('Read-only edge source changed')
    result['source_unchanged']=True;write(output,result);return result

def main(argv=None):
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--spec',required=True);p.add_argument('--output',required=True);args=p.parse_args(argv)
    run_edge(read(args.spec),args.output);return 0
if __name__=='__main__':raise SystemExit(main())
