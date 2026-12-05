"""Actual sealed1190 history, same-call receipt and offline successor acceptance."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint, encode
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.experiments.cm4_modal_runtime import recovery
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, digest
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot
from pipeline_v2.experiments.context_manager_v2 import query_review, citation_contract, passage_review

ROOT=Path(__file__).resolve().parents[4]
CP=ROOT/'cache/cm4-preemption-evidence-20261130/checkpoint'
GPU=CP.parent/'gpu'
OLD=ROOT/'cache/cm4-modal-overlay-20261130-manifestfix/manifest.json'


class RecoveryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.work=CP/'restored/work'
        cls.events=Ledger(cls.work/'native/session').read()
        cls.contract=recovery.source_contract(CP,GPU,OLD)
        cls.proof=recovery.inspect_source(ROOT,cls.work,OLD,cls.contract,raw_path=GPU/'provider-result.json')
        cls.event={'kind':'request_reconciled','seq':1191,**cls.proof['reconciliation_fields']}

    def test_actual_usage_exposure_pending_and_unchanged_history(self):
        state=RunState(self.events)
        before=state.usage()
        history=fingerprint(self.events)
        state.apply(deepcopy(self.event))
        self.assertEqual(state.usage()['requests'],300)
        self.assertEqual(state.usage()['actions'],294)
        self.assertEqual(state.usage()['charged_input_tokens'],before['charged_input_tokens'])
        self.assertEqual(state.usage()['charged_output_tokens'],33748)
        self.assertEqual(state.usage()['unknown_receipts'],0)
        self.assertIsNone(state.final)
        self.assertEqual(state.pending_action['action']['args']['citation_relation'],'unresolved')
        self.assertEqual(fingerprint(self.events),history)
        self.assertEqual(self.proof['campaign']['known_input_tokens'],2301944)
        self.assertEqual(self.proof['campaign']['remaining_child_allowance'],{'controller':1029,'embedding':7,'reranker':8})
        self.assertEqual(self.proof['helpers']['remaining']['embedding_requests'],7)
        self.assertEqual(self.proof['helpers']['remaining']['reranker_requests'],8)

    def test_duplicate_wrong_call_and_wrong_terminal_rejected(self):
        state=RunState(self.events)
        state.apply(deepcopy(self.event))
        with self.assertRaises(HarnessError): state.apply(deepcopy(self.event))
        for field,value in [('call_id','fc-foreign'),('supersedes_receipt_seq',1187),('reopens_stop_seq',1189)]:
            event=deepcopy(self.event)
            event['recovery'][field]=value
            with self.subTest(field=field),self.assertRaises(HarnessError): RunState(self.events).apply(event)
        state=RunState(self.events)
        state.final={'stop_reason':'complete','stop_detail':'semantic_complete'}
        with self.assertRaises(HarnessError): state.apply(deepcopy(self.event))

    def test_usage_or_action_already_started_reject_without_mutation(self):
        for mutate in ('usage','started'):
            state=RunState(self.events)
            event=deepcopy(self.event)
            if mutate=='usage': event['input_tokens']+=1
            else: state.action_request_ids.add(recovery.known.REQUEST_ID)
            before=fingerprint(state.snapshot())
            with self.assertRaises(HarnessError): state.apply(event)
            self.assertEqual(fingerprint(state.snapshot()),before)

    def test_full_incremental_runtime_query_coverage_prediction_parity(self):
        class MemoryLedger:
            rows=self.events
            path=CP/'absent-test-ledger'
            def read(self,db=None): return self.rows
            def latest_seq(self,db=None): return len(self.rows)
            def read_after(self,seq,db=None,through_seq=None): return self.rows[seq:through_seq]
        memory=MemoryLedger()
        tail=RuntimeSnapshot(memory).sync()
        memory.rows=[*self.events,self.event]
        tail.sync()
        full=RuntimeSnapshot(memory).sync()
        self.assertEqual(tail.state.usage(),full.state.usage())
        self.assertEqual(tail.state.usage(),self.proof['controller_baseline'])
        self.assertEqual(tail.context,full.context)
        self.assertEqual(tail.received_coverage,full.received_coverage)
        self.assertEqual(tail.queries,full.queries)
        self.assertEqual(query_review.active(full.events,full.context),query_review.active(memory.rows,full.context))
        self.assertEqual(citation_contract.reduce(full.context)['prediction'],['004268.txt'])
        for row in self.events[-3]['excerpts']:
            case,digest_=row['case_id'],row['source_hash']
            e=SimpleNamespace(_events=lambda:memory.rows)
            self.assertTrue(passage_review.delivered(e,case,digest_))

    def test_seed_import_idempotent_after_reconcile_and_failed_commit(self):
        with TemporaryDirectory(dir=ROOT/'cache') as temporary:
            ledger=Ledger(Path(temporary)/'native/session')
            header=deepcopy(self.events[0]);header.pop('seq')
            header['config']['identity']['run_id']='test-recovered-child'
            with ledger.writer() as db: Ledger.append(db,**header)
            engine=SimpleNamespace(harness=SimpleNamespace(ledger=ledger),_runtime=SimpleNamespace(invalidate=lambda:None))
            kwargs={'raw_path':GPU/'provider-result.json','source_manifest_path':OLD}
            with patch.object(recovery,'inspect_source',return_value=self.proof):
                # Crash after exact prefix import but before receipt commit.
                # The same child can finish the import idempotently offline;
                # production still requires explicit owner/grant inspection.
                with patch.object(Ledger,'append',side_effect=RuntimeError('synthetic_before_reconcile_commit')):
                    with self.assertRaisesRegex(RuntimeError,'synthetic_before_reconcile_commit'):
                        recovery.seed_engine(engine,ROOT,{},self.contract,self.work,**kwargs)
                interrupted=ledger.read()
                self.assertEqual(len(interrupted),1190)
                self.assertEqual(interrupted[1:],self.events[1:])
                self.assertEqual(RunState(interrupted).final['stop_detail'],'transport_unknown')
                proof=recovery.seed_engine(engine,ROOT,{},self.contract,self.work,**kwargs)
                before=digest(ledger.path/'events.sqlite3')
                self.assertEqual(recovery.seed_engine(engine,ROOT,{},self.contract,self.work,**kwargs),proof)
                self.assertEqual(digest(ledger.path/'events.sqlite3'),before)
            rows=ledger.read()
            self.assertEqual(rows[1:1190],self.events[1:])
            self.assertEqual(len(rows),1191)
            self.assertTrue(RunState(rows).pending_action)

    def test_source_mismatch_rejected_before_token_or_provider(self):
        contract={**self.contract,'call_id':'fc-foreign'}
        with self.assertRaisesRegex(ValueError,'exact recovery contract'):
            recovery.inspect_source(ROOT,self.work,OLD,contract,raw_path=GPU/'provider-result.json')


if __name__=='__main__': unittest.main()
