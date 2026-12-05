"""Synthetic protocol fixtures, never model/legal or actual-cloud evidence."""
from copy import deepcopy
from contextlib import closing
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
from unittest import TestCase,main
import sqlite3

from pipeline_v2.agent_harness.contracts import HarnessError,encode,fingerprint
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.experiments.cm4_modal_runtime import survey_b_resume as core,historical_fresh_case as fresh_case,survey_ab
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once,digest
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot,default_context
from pipeline_v2.experiments.context_manager_v2.survey_policy import initial
from pipeline_v2.checkpoint_tracking import Registry,activate
from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints

ROOT=Path(__file__).resolve().parents[4]
MANIFEST=ROOT/'cache/sab01-bundle/manifest.json'


def fixture(base):
    work=Path(base)/'source';work.mkdir()
    spec=fresh_case._build(ROOT,read_json(MANIFEST),digest(MANIFEST),work,True,survey_arm='B')
    write_once(work/'cloud-spec.json',spec)
    before=default_context();before.update(survey=initial(),source_gate={
        'fixture-settled':{'status':'screened','source_hash':fresh_case.QUERY_SHA,
            'paragraph_handle':'fixture','visible_span_bytes':[0,2]}},
        survey_packet_pending=[{'logical_scope':[0,1]},{'logical_scope':[1,2]}])
    before=core.normalized_context(before);after={**deepcopy(before),'survey_packet_pending':[]}
    ledger=Ledger(work/'native/session')
    empty={'observation':{},'excerpts':[],'candidates':[],'source_requests':[],'source_hashes':{}}
    config={'baseline':[],'identity':{'query_id':fresh_case.QUERY,'query_source_hash':fresh_case.QUERY_SHA},
        'cm23':{'run_binding':'source-fixture'}}
    wire={'action':'assess_source_needs','args':{'items':[]}}
    schema={'type':'object','properties':{'action':{'const':'assess_source_needs'},'args':{'type':'object'}},
            'required':['action','args']}
    with ledger.writer() as db:
        Ledger.append(db,'run_created',config=config,initial_result=empty,full_query=None)
        for index in range(13):
            request_id=core.REQUEST_ID if index==12 else 'fixture-'+str(index)
            payload=encode({'m6':{'source_survey':{'phase':'survey'}}}).decode()
            frozen={'context':after if index==12 else before,'schema':schema,
                'payload_sha256':sha256(payload.encode()).hexdigest(),'schema_sha256':fingerprint(schema),
                'excerpts_sha256':fingerprint([]),'dispatch_m6':{'a_paragraphs':{}}}
            name='manifests/'+request_id+'.json';write_once(ledger.path/name,frozen)
            admission=Ledger.append(db,'request_admitted',request_id=request_id,retry_of=None,payload=payload,
                admitted_input_tokens=7473 if index==12 else 6000,output_token_cap=1024,
                consumed_refs=[],remaining_excerpts=[],excerpts=[],current_payload_source_refs=[],
                cm_manifest_path=name,cm_manifest_sha256=fingerprint(frozen))
            receipt=Ledger.append(db,'request_result',request_id=request_id,status='success',received_response=True,
                error=None,action={'action':'assess_source_needs','args':{'assessments':[]}},
                input_tokens=admission['admitted_input_tokens'],output_tokens=182 if index==12 else 170,
                provider_latency_ms=10,transport_elapsed_ms=12,telemetry_error=None,schema_validation='passed',
                raw_model_reply=encode(wire).decode(),transport_metadata={'call_id':'fc-fixture-'+str(index)})
            folder=work/'effects'/f'{index+1:06}-fixture'
            write_once(folder/'attempt.json',{'component':'controller'})
            write_once(folder/'submission.json',{'call_id':'fc-fixture-'+str(index)})
            provider={'fixture':'not a provider response','text':encode(wire).decode(),
                'input_tokens':admission['admitted_input_tokens'],'output_tokens':182 if index==12 else 170,
                'finish_reason':'stop'}
            write_once(folder/'raw.json',provider)
            write_once(folder/'returned.json',{'raw_sha256':digest(folder/'raw.json')})
            if index==12:
                capture=work/'native/raw_requests'/request_id
                for name,value in (('attempt.json',{'request_id':request_id,
                        'payload_sha256':frozen['payload_sha256'],'schema_sha256':frozen['schema_sha256']}),
                        ('submission.json',{'call_id':'fc-fixture-'+str(index)}),('provider_result.json',provider)):
                    write_once(capture/name,value)
                    write_once(capture/(name+'.sha256.json'),{'sha256':digest(capture/name)})
            if index<12:
                action_id=fingerprint([request_id,'action'])
                Ledger.append(db,'action_started',action_id=action_id,request_id=request_id,
                    action=receipt['action'],action_fingerprint=fingerprint(receipt['action']),executes_tool=False)
                Ledger.append(db,'action_result',action_id=action_id,status='success',result=None,reason=None,
                    reload_refs=[],assessments=[],pending_assessments=[],invalidated_assessments=[],final=None,
                    local_elapsed_ms=0,cm_context=before)
    owner={'run_id':core.SOURCE_RUN,'bundle_id':core.SOURCE_BUNDLE_SHA[:24],'stage':'fresh-case','nonce':'a'*32}
    grant={'version':survey_ab.VERSION,'run_id':core.SOURCE_RUN,'manifest_sha256':core.SOURCE_BUNDLE_SHA,
        'survey_ab':survey_ab.contract('B'),'independent_case':True,'imported_events':0,'owner':owner,
        'controller_requests':1109,'embedding_requests':23,'reranker_requests':24}
    contract=core.build_contract(ROOT,work,MANIFEST,source_tip={'ordinal':44,'sha256':'b'*64},
        source_owner=owner,source_grant=grant)
    return work,contract


class MiniEngine:
    def __init__(self,path,source,contract):
        self.ledger=Ledger(path);header=Ledger(source/'native/session').read()[0]
        config=deepcopy(header['config']);config['cm23']['run_binding']=core.run_binding(contract)
        with self.ledger.writer() as db:
            if not self.ledger.read(db):
                Ledger.append(db,'run_created',config=config,initial_result=header['initial_result'],full_query=header['full_query'])
        self._runtime=RuntimeSnapshot(self.ledger).sync()
        self.harness=SimpleNamespace(ledger=self.ledger,config=config,_write=self._write)
    def _write(self,db,state,kind,**fields):
        event=Ledger.append(db,kind,**fields);state.apply(event);self._runtime.committed(event,state);return event
    def _state(self,db):return self._runtime.sync(db).state
    def state(self):return self._runtime.sync().state
    def context(self):return core.normalized_context(self._runtime.sync().context)
    def events(self):return deepcopy(list(self._runtime.sync().events))
    def finish_pending(self):
        with self.ledger.writer()as db:
            state=self._state(db);receipt=deepcopy(state.pending_action)
            action_id=fingerprint([receipt['request_id'],'action'])
            self._write(db,state,'action_started',action_id=action_id,request_id=receipt['request_id'],
                action=receipt['action'],action_fingerprint=fingerprint(receipt['action']),executes_tool=False)
            self._write(db,state,'action_result',action_id=action_id,status='success',result=None,reason=None,
                reload_refs=[],assessments=[],pending_assessments=[],invalidated_assessments=[],final=None,
                local_elapsed_ms=0,cm_context=self.context())


class ResumeCoreTests(TestCase):
    def test_writer_version_header_changes_are_portable_but_sql_rows_are_not(self):
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            source,contract=fixture(Path(directory))
            path=source/'native/session/events.sqlite3'
            original=path.read_bytes();changed=bytearray(original)
            changed[96:100]=(3044002).to_bytes(4,'big')
            self.assertNotEqual(original,bytes(changed));path.write_bytes(changed)
            self.assertNotEqual(digest(path),sha256(original).hexdigest())
            proof=core.inspect_source(ROOT,source,MANIFEST,contract)
            self.assertEqual(proof['source_files']['native/session/events.sqlite3']['sha256'],
                contract['source_db_sha256'])
            with closing(sqlite3.connect(path))as db,db:
                schema_before=db.execute("SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type,name").fetchall()
                trigger=db.execute("SELECT sql FROM sqlite_master WHERE name='events_no_update'").fetchone()[0]
                row=db.execute('SELECT record FROM events WHERE seq=1').fetchone()[0]
                event=__import__('json').loads(row);event['at_utc']='altered source timestamp'
                # Disabling the fixture's append-only trigger simulates corrupted
                # input. Production writers never run this mutation.
                db.execute('DROP TRIGGER events_no_update')
                db.execute('UPDATE events SET record=? WHERE seq=1',(encode(event),))
                db.execute(trigger)
                self.assertEqual(db.execute("SELECT type,name,sql FROM sqlite_master WHERE sql IS NOT NULL ORDER BY type,name").fetchall(),schema_before)
            with self.assertRaises(HarnessError):
                core.inspect_source(ROOT,source,MANIFEST,contract)

    def test_empty_embedding_db_identity_is_portable_and_unknown_stores_rejected(self):
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            path=Path(directory)/'empty.sqlite3'
            with closing(sqlite3.connect(path))as db,db:
                db.execute('CREATE TABLE events(id INTEGER PRIMARY KEY, body BLOB NOT NULL)')
            first=core.logical_sqlite_identity(path,'native/embedding_events.sqlite3')
            raw=bytearray(path.read_bytes());raw[96:100]=(3044002).to_bytes(4,'big');path.write_bytes(raw)
            self.assertEqual(core.logical_sqlite_identity(path,'native/embedding_events.sqlite3'),first)
            with self.assertRaises(HarnessError):core.logical_sqlite_identity(path,'unknown.sqlite3')
            with closing(sqlite3.connect(path))as db,db:
                db.execute('CREATE INDEX extra_index ON events(body)')
            self.assertNotEqual(core.logical_sqlite_identity(path,'native/embedding_events.sqlite3'),first)

    def test_delta_restore_keeps_manifests_prefix_and_completed_action_without_reexecution(self):
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            base=Path(directory);source,contract=fixture(base);work=base/'w';work.mkdir()
            engine=MiniEngine(work/'native/session',source,contract)
            cp=DeltaCheckpoints(base/'cp',{'work':work},lambda:None,{'run':'synthetic-B'})
            cp.write('initial')
            registry=Registry({'work':work})
            with activate(registry):
                seeded=core.seed_engine(engine,ROOT,{},source,contract,source_manifest_path=MANIFEST)
                engine.finish_pending();core.validate_post_action(engine,seeded)
                with registry.barrier()as changes:cp.write('post_action13',changes)
            target=base/'restored'
            DeltaCheckpoints(base/'cp',{'work':target},lambda:None,cp.binding).restore()
            restored=MiniEngine(target/'native/session',source,contract)
            before=restored.events()
            resumed=core.seed_engine(restored,ROOT,{},source,contract,source_manifest_path=MANIFEST)
            self.assertTrue(resumed['already_action_completed'])
            self.assertEqual(restored.events(),before)
            self.assertEqual((restored.state().usage()['requests'],restored.state().usage()['actions']),(13,13))
            for path in (source/'native/session/manifests').glob('*.json'):
                self.assertEqual(path.read_bytes(),(target/'native/session/manifests'/path.name).read_bytes())

    def test_runtime_repair_rejects_drift_outside_pending(self):
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            base=Path(directory);source,contract=fixture(base);engine=MiniEngine(base/'child',source,contract)
            # Keep exact receipt/counters but mutate the context observed by replay.
            rows=Ledger(source/'native/session').read()
            with engine.ledger.writer()as db:
                for row in rows[1:]:
                    db.execute('INSERT INTO events(seq,record) VALUES (?,?)',
                        (row['seq'],encode({k:v for k,v in row.items()if k!='seq'})))
                db.commit()
            engine._runtime.invalidate();engine._runtime.sync();engine._runtime.context['unexpected']=True
            event={'kind':core.REPAIR_KIND,'seq':len(rows)+1,'repair':contract['repair'],
                   'cm_auto_query_view':{'survey_packet_pending':[]}}
            with self.assertRaisesRegex(HarnessError,'before-context differs'):
                core.validate_repair_context(engine._runtime,event)

    def test_source_helper_orphan_or_already_executed_action_is_rejected(self):
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            source,contract=fixture(Path(directory))
            write_once(source/'helper-rpc/calls/orphan/raw.json',{'fixture':'unaccounted helper'})
            with self.assertRaises(HarnessError):core.inspect_source(ROOT,source,MANIFEST,contract)
        with TemporaryDirectory(dir=ROOT/'cache')as directory:
            source,contract=fixture(Path(directory));ledger=Ledger(source/'native/session')
            with ledger.writer()as db:
                Ledger.append(db,'action_started',action_id='already-executed',request_id=core.REQUEST_ID,
                    action={},action_fingerprint='fixture',executes_tool=False)
            with self.assertRaises(HarnessError):core.inspect_source(ROOT,source,MANIFEST,contract)

    def test_build_source_repair_and_restore_preserve_receipts_usage_prefix(self):
        with TemporaryDirectory(dir=ROOT/'cache') as directory:
            base=Path(directory);source,contract=fixture(base)
            proof=core.inspect_source(ROOT,source,MANIFEST,contract)
            engine=MiniEngine(base/'child',source,contract)
            core.seed_engine(engine,ROOT,{},source,contract,source_manifest_path=MANIFEST)
            self.assertEqual(engine.state().usage(),proof['usage'])
            self.assertEqual(engine.context(),proof['after_context'])
            self.assertEqual(len(engine.state().survey_packet_repairs),1)
            self.assertEqual(engine.events()[1:len(proof['events'])],proof['events'][1:])
            restored=MiniEngine(base/'child',source,contract)
            core.seed_engine(restored,ROOT,{},source,contract,source_manifest_path=MANIFEST)
            self.assertEqual(len(restored.events()),len(engine.events()))

    def test_replay_rejects_other_context_change_and_duplicate_repair(self):
        with TemporaryDirectory(dir=ROOT/'cache') as directory:
            base=Path(directory);source,contract=fixture(base);engine=MiniEngine(base/'child',source,contract)
            core.seed_engine(engine,ROOT,{},source,contract,source_manifest_path=MANIFEST)
            event=deepcopy(engine.events()[-1]);event['seq']+=1
            with self.assertRaises(HarnessError):core.validate_repair_state(engine.state(),event)
            state=RunState(engine.events()[:-1]);bad=deepcopy(event)
            bad['seq']-=1;bad['cm_context']={'source_gate':{}}
            with self.assertRaises(HarnessError):core.validate_repair_state(state,bad)

    def test_contract_rejects_namespace_budget_or_source_change(self):
        with TemporaryDirectory(dir=ROOT/'cache') as directory:
            _,contract=fixture(Path(directory))
            for key,value in [('target_run_id','another'),('source_run_id','other'),('source_result_sha256','c'*64)]:
                with self.subTest(key=key),self.assertRaises(HarnessError):core.validate_contract({**contract,key:value})
            bad=deepcopy(contract);bad['source_usage']['requests']=12
            with self.assertRaises(HarnessError):core.validate_contract(bad)

    def test_changed_frozen_manifest_fails_source(self):
        with TemporaryDirectory(dir=ROOT/'cache') as directory:
            source,contract=fixture(Path(directory))
            path=source/'native/session/manifests'/ (core.REQUEST_ID+'.json')
            value=read_json(path);value['context']['source_gate']={};path.write_bytes(encode(value))
            with self.assertRaises(HarnessError):core.inspect_source(ROOT,source,MANIFEST,contract)

    def test_spec_preserves_original_model_options_and_cumulative_caps(self):
        with TemporaryDirectory(dir=ROOT/'cache') as directory:
            base=Path(directory);source,contract=fixture(base)
            manifest=read_json(MANIFEST);manifest['code']={};new=base/'new-manifest.json';write_once(new,manifest)
            spec=core.make_spec(ROOT,new,base/'w',source,contract,source_manifest_path=MANIFEST)
            core.validate_spec(spec,manifest,ROOT,base/'w')
            self.assertNotIn('fresh_case',spec);self.assertNotIn('continuation',spec)
            self.assertEqual(spec['controller_budget'],core.CONTROLLER_CAPS)
            bad=deepcopy(spec);bad['controller_budget']['max_requests']=1122
            with self.assertRaises(HarnessError):core.validate_spec(bad,manifest,ROOT,base/'w')


if __name__=='__main__':main()
