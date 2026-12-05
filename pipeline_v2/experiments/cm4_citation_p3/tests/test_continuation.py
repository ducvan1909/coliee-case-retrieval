"""Fast boundary tests. Full constructor/native loop is continuation_integration.py."""
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import shutil
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest

from pipeline_v2.agent_harness.ledger import Ledger
from pipeline_v2.experiments.cm4_citation_p3 import continuation as c
from pipeline_v2.experiments.cm4_citation_p3.execution import _known_cost_floor


class ContinuationTests(unittest.TestCase):
    def test_compact_actual_canary_policy_and_no_dispatch_boundary(self):
        root=Path(__file__).resolve().parents[4]
        with TemporaryDirectory(prefix='canary-',dir=root/'cache')as temp:
            probe=Path(temp)/'cjson2';shutil.copytree(root/'cache/cjson2',probe)
            c.validate_compact_canary(probe)
            path=probe/'result.json';original=c.read_sealed(path)
            for change in ('missing','false','dispatch'):
                result=deepcopy(original)
                if change=='missing':result['receipt'].pop('structured_outputs_policy')
                elif change=='false':result['receipt']['structured_outputs_policy']['config']['disable_any_whitespace']=False
                else:result['action_dispatched']=True
                path.unlink();path.with_name(path.name+'.sha256.json').unlink();c.write_sealed(path,result)
                with self.assertRaises(RuntimeError):c.validate_compact_canary(probe)
    def test_only_two_profiles_cumulative_inheritance_and_unknown_external_reservation(self):
        old=c.profile_for(Path('p3c3'),Path('t68p1'));new=c.profile_for(Path('c3c1'),Path('cjson2'))
        self.assertEqual((old['requests'],new['requests']),(68,69))
        self.assertEqual(new['controller']['max_requests'],129)
        self.assertEqual(new['incremental']['controller_budget']['max_requests'],60)
        with self.assertRaises(RuntimeError):c.profile_for(Path('c3c2'),Path('cjson2'))
        observed={'components':{'controller':{'requests':1}},'cost':{'input_tokens':6717},
            'cumulative_native_components':{'controller':{'requests':69}},'cumulative_native_cost':{'input_tokens':389276}}
        components,cost=c.inherited_native_result(observed)
        self.assertEqual(components['controller']['requests'],69);self.assertEqual(cost['input_tokens'],389276)
        unknown=c.EXTERNAL_ACCOUNTING['unknown_cjson1']
        self.assertIsNone(unknown['provider_usage']);self.assertEqual(unknown['reservation_requests'],1)
        self.assertEqual((unknown['max_input_tokens'],unknown['max_output_tokens']),(6717,1024))

    def test_dynamic69_delta_zero_then_one_request(self):
        old={'controller':{'requests':69},'embedding':{'known_input_tokens':97},'reranker':{'known_input_tokens':24498}}
        cost={'input_tokens':389276,'output_tokens':14570,'latency_ms':1887057.01237}
        spec={'continuation':{'inherited_count':69,'inherited_components':old,'inherited_cost':cost}}
        result=c.delta_result(spec,{'components':deepcopy(old),'cost':deepcopy(cost)})
        self.assertEqual(result['components']['controller']['requests'],0)
        self.assertEqual(result['cost']['input_tokens'],0)
        self.assertEqual(_known_cost_floor(result),{'input_tokens':0,'output_tokens':0,'latency_ms':0})
        new=deepcopy(old);new['controller']['requests']=70
        result=c.delta_result(spec,{'components':new,'cost':{**cost,'input_tokens':cost['input_tokens']+6717}})
        self.assertEqual(result['components']['controller']['requests'],1);self.assertEqual(result['cost']['input_tokens'],6717)
    def test_artifact_pin_and_embedding_prefix_allow_only_new_suffix(self):
        with TemporaryDirectory()as temp:
            native=Path(temp);(native/'receipt.json').write_bytes(b'old')
            db=sqlite3.connect(native/'embedding_events.sqlite3')
            db.execute('CREATE TABLE events(id INTEGER PRIMARY KEY,body BLOB NOT NULL)')
            db.execute('INSERT INTO events VALUES(1,?)',(b'old',));db.commit()
            spec={'job_dir':str(native),'continuation':{'inherited_artifacts':{'receipt.json':c.digest(b'old')},
                'inherited_embedding_prefix':c.embedding_prefix(native/'embedding_events.sqlite3')}}
            c.validate_child_inherited_artifacts(spec)
            db.execute('INSERT INTO events VALUES(2,?)',(b'new',));db.commit()
            c.validate_child_inherited_artifacts(spec)
            db.execute('UPDATE events SET body=? WHERE id=1',(b'changed',));db.commit();db.close()
            with self.assertRaises(RuntimeError):c.validate_child_inherited_artifacts(spec)
            (native/'receipt.json').unlink()
            with self.assertRaises(FileNotFoundError):c.validate_child_inherited_artifacts(spec)

    def test_delta_lists_cost_floor_and_incomplete_unknown(self):
        old={'controller':{'requests':68,'reported_input_tokens':100},
            'embedding':{'known_input_tokens':97,'provider_attempts':[{'id':1}]},
            'reranker':{'known_input_tokens':24498,'budget':{'max_requests':8}}}
        spec={'continuation':{'inherited_components':old,'inherited_cost':{'input_tokens':24695,'output_tokens':20,'latency_ms':125.}}}
        value={'components':deepcopy(old),'cost':deepcopy(spec['continuation']['inherited_cost'])}
        result=c.delta_result(spec,value)
        self.assertEqual(result['components']['embedding']['provider_attempts'],[])
        self.assertEqual(_known_cost_floor(result),{'input_tokens':0,'output_tokens':0,'latency_ms':0})
        observed=deepcopy(old);observed['controller']['requests']=0
        result=c.delta_result(spec,{'components':observed,'cost':deepcopy(spec['continuation']['inherited_cost'])})
        self.assertEqual(result['status'],'unknown');self.assertIsNone(result['cost']['input_tokens'])
        self.assertEqual(_known_cost_floor(result),{'input_tokens':0,'output_tokens':0,'latency_ms':0})
        changed=deepcopy(old);changed['embedding']['provider_attempts']=[{'id':2}]
        with self.assertRaises(RuntimeError):c.delta_result(spec,{'components':changed,'cost':deepcopy(spec['continuation']['inherited_cost'])})

    def test_seed_atomic_idempotent_exact_prefix_and_sealed_markers(self):
        with TemporaryDirectory()as temp:
            native=Path(temp);ledger=Ledger(native/'session')
            parent=[{'seq':1,'kind':'run_created','initial_result':{},'full_query':{},'at_utc':'old'},
                    {'seq':2,'kind':'fixture_record','at_utc':'old','value':1}]
            c.write_once(native/'seed.json',parent)
            with ledger.writer()as db:ledger.append(db,'run_created',initial_result={},full_query={})
            engine=SimpleNamespace(harness=SimpleNamespace(ledger=ledger),_runtime=SimpleNamespace(invalidate=lambda:None))
            spec={'job_dir':str(native),'continuation':{'parent_pins':{},'seed_events_path':str(native/'seed.json'),
                'seed_events_sha256':c.digest((native/'seed.json').read_bytes()),'parent_ledger_sha256':'fixture'}}
            c.seed_after_constructor(engine,spec);first=ledger.read();c.seed_after_constructor(engine,spec)
            self.assertEqual(ledger.read(),first)
            # Crash after the atomic event commit, before completion-marker persistence.
            done=native/'seed_complete.json';done.unlink();done.with_name(done.name+'.sha256.json').unlink()
            c.seed_after_constructor(engine,spec);self.assertEqual(ledger.read(),first)
            with ledger.writer()as db:ledger.append(db,'fixture_new_suffix')
            c.seed_after_constructor(engine,spec)
            done=native/'seed_complete.json';body=c.read_sealed(done);body['policy']='tampered'
            done.write_bytes(c.canonical(body));done.with_name(done.name+'.sha256.json').write_bytes(c.canonical({'sha256':c.digest(done.read_bytes())}))
            with self.assertRaises(RuntimeError):c.seed_after_constructor(engine,spec)

    def test_authorization_rejects_final_pending_and_changed_same_id_before_pins(self):
        with TemporaryDirectory()as temp:
            native=Path(temp);(native/'seed_complete.json').write_text('{}')
            receipt={'request_id':'request68','status':'error','error':'modal_incomplete_generation'}
            spec={'job_dir':str(native),'continuation':{'failed_request_id':'request68',
                'failed_receipt_sha256':c.digest(c.canonical(receipt)),'parent_pins':{'must-not-be-read':'x'}}}
            engine=SimpleNamespace();c.authorize_known_length(engine,spec)
            state=SimpleNamespace(final=None,in_flight=None,pending_action=None,active_action=None,
                last_receipt={**receipt,'status':'unknown'},requests=dict.fromkeys(range(68)),receipts=dict.fromkeys(range(68)))
            self.assertFalse(engine._continuation_authorization(state))
            state.last_receipt=receipt;state.final={'stop_reason':'failure'}
            self.assertFalse(engine._continuation_authorization(state))
            state.final=None;state.pending_action={'action':'anything'}
            self.assertFalse(engine._continuation_authorization(state))


if __name__=='__main__':unittest.main()
