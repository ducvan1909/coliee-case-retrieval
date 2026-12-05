"""Actual gen88 replay + tamper cases for one verified pre-provider abort.

The proof producer independently verifies artifact bytes and runtime source.
These tests exercise only the ledger transition and conservative budget view.
No source DB writes, provider calls or synthetic legal passages.
"""
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
from types import SimpleNamespace
from unittest import TestCase,main

from pipeline_v2.agent_harness.contracts import Budget,HarnessError,fingerprint
from pipeline_v2.agent_harness.ledger import (
    RunState,PRE_EFFECT_ABORT_SOURCE,PRE_EFFECT_ABORT_VERSION,pre_effect_abort_id)
from pipeline_v2.experiments.cm4_modal_runtime.controller_budget import _usage_reason
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot


ROOT=Path(__file__).resolve().parents[4]
DB=ROOT/'cache/cm4-account-unknown-gen88-20261130/restored/work/native/session/events.sqlite3'
REQUEST=PRE_EFFECT_ABORT_SOURCE['request_id']


def abort_event():
    abort={k:v for k,v in PRE_EFFECT_ABORT_SOURCE.items()if k!='request_id'}
    abort.update(version=PRE_EFFECT_ABORT_VERSION,attestation_proof_sha256='a'*64,evidence_proof_sha256='b'*64)
    abort['abort_id']=pre_effect_abort_id(abort,REQUEST)
    return {'kind':'request_aborted_before_provider','seq':1697,'request_id':REQUEST,'abort':abort}


class PreEffectAbortTests(TestCase):
    @classmethod
    def setUpClass(cls):
        if not DB.exists():raise RuntimeError('Actual sealed gen88 test source required')
        with sqlite3.connect(DB.resolve().as_uri()+'?mode=ro&immutable=1',uri=True)as db:
            cls.events=[{'seq':seq,**json.loads(record)}for seq,record in db.execute('SELECT seq,record FROM events ORDER BY seq')]

    def state(self):return RunState(self.events)

    def budget(self):
        return Budget(max_requests=1329,max_actions=1324,max_input_tokens=10827749,max_payload_tokens=8500,
            max_output_tokens=1024,max_total_tokens=12076464,max_retries=0)

    def test_actual_abort_reopens_without_receipt_action_exposure_or_charge_mutation(self):
        state=self.state();before=state.usage();original_receipt=deepcopy(state.receipts[REQUEST])
        exposure=(set(state.delivered),list(state.pending),set(state.catalog),state.full_query_considered)
        state.apply(abort_event());after=state.usage()
        self.assertIsNone(state.final);self.assertIsNone(state.final_event)
        self.assertEqual(state.receipts[REQUEST],original_receipt);self.assertIs(state.last_receipt,state.receipts[REQUEST])
        self.assertEqual((set(state.delivered),list(state.pending),set(state.catalog),state.full_query_considered),exposure)
        for field in ('requests','actions','charged_input_tokens','charged_output_tokens','reported_input_tokens',
                'reported_output_tokens','unknown_receipts','unknown_input_token_requests',
                'unknown_output_token_requests','unknown_provider_latency_requests'):
            self.assertEqual(before[field],after[field],field)
        self.assertEqual((after['charged_input_tokens'],after['charged_output_tokens']),(1919825,45411))
        self.assertEqual(after['unknown_receipts'],1)
        self.assertEqual(after['verified_pre_provider_abort_requests'],1)
        for field in ('unresolved_unknown_receipts','unresolved_unknown_input_token_requests',
                'unresolved_unknown_output_token_requests','unresolved_unknown_provider_latency_requests'):
            self.assertEqual(after[field],0,field)
        self.assertFalse(state.pending_action or state.active_action or state.in_flight)
        self.assertIsNone(_usage_reason(state,self.budget(),next_input=200,next_output=1024))

    def test_incremental_and_fresh_replay_have_same_usage_final_and_prefix(self):
        event=abort_event();incremental=RuntimeSnapshot(None)
        for original in self.events:incremental._apply(original,already_applied=False)
        incremental._apply(event,already_applied=False)
        fresh=RunState([*self.events,deepcopy(event)])
        self.assertEqual(incremental.state.usage(),fresh.usage());self.assertEqual(incremental.state.final,fresh.final)
        self.assertEqual(incremental.state.verified_pre_provider_aborts,fresh.verified_pre_provider_aborts)
        self.assertEqual(incremental.prefix_sha256,fingerprint([*self.events,event]))

    def test_duplicate_abort_and_new_receipt_reconciliation_are_rejected(self):
        state=self.state();event=abort_event();state.apply(event)
        with self.assertRaises(HarnessError):state.apply(event)
        with self.assertRaises(HarnessError):state.apply({'kind':'request_reconciled','request_id':REQUEST})

    def test_every_pinned_field_tamper_and_invalid_proof_hash_rejected(self):
        for key,value in abort_event()['abort'].items():
            event=abort_event()
            event['abort'][key]=value+1 if type(value)is int else'wrong'
            with self.subTest(key=key),self.assertRaises(HarnessError):self.state().apply(event)

    def test_foreign_request_bad_sequence_extra_model_fields_rejected(self):
        for change in ({'request_id':'foreign'},{'seq':1698},{'status':'success'},{'action':{}},{'input_tokens':0}):
            event={**abort_event(),**change}
            with self.subTest(change=change),self.assertRaises(HarnessError):self.state().apply(event)

    def test_known_call_received_usage_or_action_cannot_be_aborted(self):
        changes=[{'transport_metadata':{'call_id':'fc-actual'}},{'received_response':True},
            {'status':'success'},{'action':{'action':'show_context_page'}},{'input_tokens':0},
            {'output_tokens':0},{'provider_latency_ms':0},{'error':'another_error'}]
        for change in changes:
            state=self.state();receipt={**state.receipts[REQUEST],**change}
            state.receipts[REQUEST]=state.last_receipt=receipt
            with self.subTest(change=change),self.assertRaises(HarnessError):state.apply(abort_event())

    def test_admission_hash_counts_and_terminal_must_remain_pinned(self):
        for field in ('admission','count','actions','head','stop'):
            state=self.state()
            if field=='admission':state.requests[REQUEST]={**state.requests[REQUEST],'admitted_input_tokens':2324}
            elif field=='count':state.requests={k:v for k,v in state.requests.items()if k!=next(iter(state.requests))}
            elif field=='actions':state.actions-=1
            elif field=='head':state.last_event_seq=1697
            else:state.final={'stop_reason':'complete','stop_detail':'transport_unknown'}
            with self.subTest(field=field),self.assertRaises(HarnessError):state.apply(abort_event())

    def test_started_active_pending_or_inflight_is_never_cleared(self):
        for field in ('started','active_action','pending_action','in_flight'):
            state=self.state()
            if field=='started':state.action_request_ids.add(REQUEST)
            else:setattr(state,field,{'existing':True})
            with self.subTest(field=field),self.assertRaises(HarnessError):state.apply(abort_event())
            self.assertIsNotNone(state.final)

    def test_unknown_other_request_still_blocks_after_verified_abort(self):
        state=self.state();state.apply(abort_event())
        state.requests['other']={'admitted_input_tokens':10,'output_token_cap':20,'current_payload_source_refs':[]}
        state.receipts['other']={'status':'unknown','input_tokens':None,'output_tokens':None,
            'provider_latency_ms':None,'transport_elapsed_ms':None,'received_response':False}
        self.assertEqual(state.usage()['unresolved_unknown_receipts'],1)
        self.assertEqual(_usage_reason(state,self.budget(),next_input=1,next_output=1),'controller_usage_unknown')

    def test_without_abort_existing_unknown_guard_and_conservative_cap_still_apply(self):
        state=self.state()
        self.assertFalse(any(key.startswith('unresolved_')or key=='verified_pre_provider_abort_requests'
                             for key in state.usage()))
        self.assertEqual(_usage_reason(state,self.budget(),next_input=1,next_output=1),'controller_usage_unknown')
        state.apply(abort_event());budget=self.budget()
        budget=SimpleNamespace(**{**vars(budget),'max_total_tokens':state.usage()['charged_input_tokens']+
            state.usage()['charged_output_tokens']})
        self.assertEqual(_usage_reason(state,budget,next_input=1,next_output=1),'controller_total_cap')


if __name__=='__main__':main()
