"""Final mock-only reconciliation rehearsal; never use on operational B2."""
import argparse,json,shutil,sqlite3,sys
from pathlib import Path
from unittest.mock import patch
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_controlled_rerank import continuation as c
from pipeline_v2.experiments.cm4_controlled_rerank import engine
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import read,logical_id
from pipeline_v2.experiments.cm4_controlled_rerank.legacy_snapshot import file_inventory
from pipeline_v2.experiments.cm4_controlled_rerank.transport import MockTransport,RealTransport
from make_fixture import driver,write,LEGACY,INTERRUPTED

def logical_scores(root):
    db=sqlite3.connect((root/'measurement/journal.sqlite3').as_uri()+'?mode=ro',uri=True)
    db.row_factory=sqlite3.Row
    try:
        by_attempt={r['id']:r for r in db.execute('SELECT * FROM attempts')}
        result={}
        for row in by_attempt.values():
            if row['state']=='SUCCESS':result[row['logical']]=read(root/'measurement/attempts'/row['id']/'raw_receipt.json')['scores']
        for alias in db.execute('SELECT * FROM aliases'):
            result[alias['logical']]=result[by_attempt[alias['source_attempt']]['logical']]
        return result,len(by_attempt),db.execute('SELECT count(*) FROM aliases').fetchone()[0]
    finally:db.close()

def merged_scores(config,child):
    with engine.locked(child):
        db,state,resolution,rows,result,recovered=c.open_child(config,child)
        try:return {key:value['receipt']['scores'] for key,value in result.items()}
        finally:db.close()

def run(fixtures,out):
    if out.exists():raise FileExistsError('Fresh report output directory required')
    out.mkdir(parents=True)
    roots={name:Path(fixtures)/name for name in ('u2','c2','s2')}
    for root in roots.values():
        if read(root/'parent/bundle.json')['mode']!='mock':raise ValueError('Mock fixture required')
    before={key:file_inventory(root/'parent') for key,root in roots.items()}
    scenarios={};dry={}
    real_forbidden=AssertionError('Network/real provider forbidden in Codex rehearsal')
    with patch('socket.socket.connect',side_effect=real_forbidden),patch('socket.create_connection',side_effect=real_forbidden),patch.object(RealTransport,'submit',side_effect=real_forbidden),patch.object(RealTransport,'collect',side_effect=real_forbidden):
        unknown_config=roots['u2']/'config_unknown.json'
        result=c.initialize(unknown_config,roots['u2']/'blocked_child')
        assert result['status']=='BLOCKED_UNKNOWN' and not (roots['u2']/'blocked_child').exists()
        dry['insufficient_evidence']=result
        for label,config in [('proven_before_spawn',roots['u2']/'config_unsent.json'),('complete_backend_negative',roots['u2']/'config_negative.json')]:
            _,state,resolution=c.load_context(config);plan=c.forecast(state,resolution)
            assert plan['remaining_reservations']==dict(requests=24,pairs=1827,batches=242,tokens=1005272,attempts=24,retries=0)
            dry[label]={k:v for k,v in plan.items() if k!='missing'}
        original_submit=MockTransport.submit;calls=[]
        def counted(self,arm,logical,attempt,directory,scorer):
            calls.append((logical,attempt))
            return original_submit(self,arm,logical,attempt,directory,scorer)
        with patch.object(MockTransport,'submit',counted):
            config=roots['u2']/'config_unsent.json';child=roots['u2']/'child'
            c.initialize(config,child);first=c.execute(config,child);repeat=c.execute(config,child)
            assert len(calls)==24 and first['status']==repeat['status']=='COMPLETE'
            assert first['child_success']==24 and first['merged_arms']==153
            assert first['accounted_padded_tokens']==4896535 and first['known_raw_tokens']==3449552
            assert first['current_child_remaining']['requests']==0
            assert first['initial_child_allowance']['total_historical_intents']==125
            scores_unsent=merged_scores(config,child)
            scenarios['proven_unsent']={'status':'PASS','new_physical_sends':len(calls),'merged_arms':153,'historical_intents':125,'status_output':first}
        write(out/'unsent_status.json',first)
        calls=[]
        with patch.object(MockTransport,'submit',counted):
            config=roots['c2']/'config_collect.json';child=roots['c2']/'child'
            c.initialize(config,child)
            _,state,resolution=c.load_context(config);dry['verified_call_before_collect']=c.forecast(state,resolution)
            receipt=roots['c2']/'backend'/(INTERRUPTED+'.json')
            c.collect(config,child,receipt_path=receipt);c.collect(config,child,receipt_path=receipt)
            after=c.status(config,child)
            assert after['initial_child_allowance']['remaining_reservations']==dict(requests=23,pairs=1738,batches=230,tokens=965537,attempts=23,retries=0)
            dry['receipt_recovered']={k:v for k,v in after['initial_child_allowance'].items() if k!='missing'}
            recovered=c.execute(config,child);c.execute(config,child)
            assert len(calls)==23 and recovered['status']=='COMPLETE' and recovered['merged_arms']==153
            assert recovered['accounted_padded_tokens']==4896535 and recovered['known_raw_tokens']==3449552
            scores_recovered=merged_scores(config,child);assert scores_recovered==scores_unsent
            scenarios['receipt_recovered']={'status':'PASS','new_physical_sends':23,'collect_new_submissions':0,'merged_arms':153,'historical_intents':124,'status_output':recovered}
        write(out/'recovered_status.json',recovered)
        for proof in ('unsent','negative'):
            try:c.load_context(roots['s2']/('config_'+proof+'.json'))
            except ValueError:pass
            else:raise AssertionError('Post-spawn contradictory/positive evidence accepted as unsent')
        _,state,resolution=c.load_context(roots['s2']/'config_collect.json')
        assert resolution['status']=='COLLECT_ONLY'
        scenarios['after_spawn_before_call_id']={'no_proof':'BLOCKED_UNKNOWN','false_before_spawn':'REJECTED','backend_contains_call':'REJECTED_AS_NEGATIVE','verified_call':'COLLECT_ONLY','new_submissions':0}
        # The oracle is a wholly separate MOCK uninterrupted legacy execution.
        oracle=Path(fixtures)/'oracle'
        if oracle.exists():raise FileExistsError('Fresh mock oracle required')
        oracle.mkdir()
        shutil.copyfile(roots['u2']/'parent/bundle.json',oracle/'bundle.json')
        driver(oracle,oracle/'backend',None,roots['u2']/'legacy_identity.json')
        oracle_scores,physical,aliases=logical_scores(oracle)
        assert len(oracle_scores)==153 and physical==124 and aliases==29
        assert oracle_scores==scores_unsent==scores_recovered
        dry['uninterrupted_oracle']={'logical_arms':153,'physical_receipts':physical,'aliases':aliases,'score_vectors_binding':fingerprint(oracle_scores)}
        # Only synthetic labels, opened after the complete merge and result lock.
        bundle=read(roots['u2']/'parent/bundle.json')
        gold={arm['query_case_id']:['mock_candidate_01.txt','mock_candidate_11.txt'] for arm in bundle['arms']}
        write(out/'SYNTHETIC_GOLD.json',gold)
        evaluations={}
        for label,root,kind in [('unsent',roots['u2'],'unsent'),('recovered',roots['c2'],'collect')]:
            value=c.evaluate(root/('config_'+kind+'.json'),root/'child',out/'SYNTHETIC_GOLD.json')
            assert value['merged_complete'] is True
            evaluations[label]=value
        assert evaluations['unsent']['cohorts']==evaluations['recovered']['cohorts']
        write(out/'SYNTHETIC_EVALUATIONS.json',evaluations)
    for key,root in roots.items():assert file_inventory(root/'parent')==before[key]
    result=dict(status='FINAL_MOCK_ORACLE_PASS',scenarios=scenarios,dry_run_examples=dry,parent_bytes_unchanged=True,
        all153_logical_score_vectors_match_oracle=True,final_physical_receipts=124,final_aliases=29,provider_calls=0,
        token_vectors='SYNTHETIC_ENGINEERED_FIXTURE_NOT_ACTUAL_B2_RESULTS',
        no_real_B2_bundle_journal_receipt_or_gold_read=True)
    write(out/'VALIDATION.json',result);write(out/'DRY_RUN_EXAMPLES.json',dry)
    print(json.dumps({k:v for k,v in result.items() if k not in ('scenarios','dry_run_examples')},indent=2))
    return result

if __name__=='__main__':
    p=argparse.ArgumentParser();p.add_argument('--fixtures-root',type=Path,required=True);p.add_argument('--output-dir',type=Path,required=True);args=p.parse_args()
    run(args.fixtures_root.resolve(),args.output_dir.resolve())
