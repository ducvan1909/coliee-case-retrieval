"""One-shot B, full mock oracle, public CLI and accounting rehearsal."""
import argparse,json,shutil,sqlite3,subprocess,sys
from pathlib import Path
from unittest.mock import patch
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_controlled_rerank import continuation as c
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import read
from pipeline_v2.experiments.cm4_controlled_rerank.legacy_snapshot import file_inventory
from pipeline_v2.experiments.cm4_controlled_rerank.transport import MockTransport,RealTransport
from pipeline_v2.reviews.cm4_quality_r2_7e.make_fixture import driver,write
from pipeline_v2.reviews.cm4_quality_r2_7e1.fixture import create_fixture,configure

def logical_scores(root):
    db=sqlite3.connect((root/'measurement/journal.sqlite3').as_uri()+'?mode=ro',uri=True);db.row_factory=sqlite3.Row
    try:
        attempts={r['id']:r for r in db.execute('SELECT * FROM attempts')}
        result={r['logical']:read(root/'measurement/attempts'/r['id']/'raw_receipt.json')['scores'] for r in attempts.values() if r['state']=='SUCCESS'}
        for alias in db.execute('SELECT * FROM aliases'):result[alias['logical']]=result[attempts[alias['source_attempt']]['logical']]
        return result,len(attempts),db.execute('SELECT count(*) FROM aliases').fetchone()[0]
    finally:db.close()

def run(root):
    root=Path(root).resolve()
    if root.exists():raise ValueError('Fresh synthetic root required')
    fixture=root/'f';create_fixture(fixture);config=configure(fixture);child=root/'child'
    before=file_inventory(fixture/'parent');calls=[];submit=MockTransport.submit
    def counted(self,arm,logical,attempt,directory,scorer):
        calls.append((logical,attempt));return submit(self,arm,logical,attempt,directory,scorer)
    forbidden=AssertionError('Real provider forbidden')
    with patch.object(RealTransport,'submit',side_effect=forbidden),patch.object(RealTransport,'collect',side_effect=forbidden),patch('socket.socket.connect',side_effect=forbidden),patch('socket.create_connection',side_effect=forbidden),patch.object(MockTransport,'submit',counted):
        _,state,resolution=c.load_context(config);forecast=c.forecast(state,resolution)
        assert forecast['raw_tokens']==765476
        c.initialize(config,child);status=c.execute(config,child);c.execute(config,child)
        assert len(calls)==24 and status['merged_arms']==153 and status['unknown_usage']==1
        assert status['known_raw_tokens']==3590028 and status['accounted_padded_tokens']==4896535
        assert status['parent_original_reservations']['tokens']==3930998
        assert status['initial_child_allowance']['total_historical_intents']==125
        db,state,_,rows,result,_=c.open_child(config,child);db.close()
        assert calls[0][0]==state['unresolved'][0]['logical']
        assert sum(logical==calls[0][0] for logical,attempt in calls)==1
        vectors={logical:value['receipt']['scores'] for logical,value in result.items()}
        oracle=root/'oracle';oracle.mkdir();shutil.copyfile(fixture/'parent/bundle.json',oracle/'bundle.json')
        driver(oracle,oracle/'backend',None,fixture/'legacy_identity.json')
        oracle_vectors,physical,aliases=logical_scores(oracle)
        assert len(vectors)==153 and vectors==oracle_vectors and physical==124 and aliases==29
        gold={arm['query_case_id']:['mock_candidate_01.txt'] for arm in state['bundle']['arms']}
        write(root/'synthetic_gold.json',gold)
        evaluation=c.evaluate(config,child,root/'synthetic_gold.json');assert evaluation['merged_complete']
    smoke=[]
    for operation in ('audit','dry-run','init','status','execute','evaluate'):
        args=[sys.executable,'-X','utf8','-B','-m','pipeline_v2.experiments.cm4_controlled_rerank.continuation_cli',operation,'--config',str(config),'--child',str(child)]
        if operation=='evaluate':args+=['--gold',str(root/'synthetic_gold.json')]
        completed=subprocess.run(args,capture_output=True,text=True,encoding='utf-8',timeout=180)
        assert completed.returncode==0,(operation,completed.stdout,completed.stderr)
        smoke.append(dict(operation=operation,exit_code=0))
    assert file_inventory(fixture/'parent')==before
    report=dict(status='B_MOCK_ORACLE_PASS',all153_ids_and_vectors_match=True,physical_receipts=124,aliases=29,new_requests=24,replacement_submissions=1,historical_intents=125,selected_raw_tokens=3590028,selected_padded_tokens=4896535,original_unknown_raw_reservation=25219,original_unknown_padded_reservation=39735,parent_bytes_unchanged=True,provider_calls=0,public_cli=smoke,source='SYNTHETIC_NOT_ACTUAL_B2',vectors_binding=fingerprint(vectors))
    write(root/'VALIDATION.json',report);write(root/'DRY_RUN_EXAMPLE.json',forecast)
    print(json.dumps(report,indent=2))
    return report
if __name__=='__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--fresh-root',required=True,type=Path);run(parser.parse_args().fresh_root)
