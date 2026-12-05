from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase,main

from .audit import classify_last,REPORTED_LAST_REQUEST


class LastRequestTests(TestCase):
    def fixture(self):
        admission={'seq':1694,'admitted_input_tokens':2325,'output_token_cap':1024}
        receipt={'seq':1695,'status':'unknown','action':None,'received_response':False,
            'transport_metadata':{'call_id':None},'input_tokens':None,'output_tokens':None}
        state=SimpleNamespace(requests={REPORTED_LAST_REQUEST:admission},receipts={REPORTED_LAST_REQUEST:receipt},
            pending_action=None,active_action=None,in_flight=None)
        events=[{'seq':1696,'kind':'run_stopped'}]
        return events,state

    def test_unknown_stays_unknown_with_conservative_reserve(self):
        events,state=self.fixture();before=deepcopy(vars(state));value=classify_last(events,state)
        self.assertFalse(value['resend_authorized']);self.assertIsNone(value['provider_usage'])
        self.assertEqual((value['reserve_input_tokens'],value['reserve_output_tokens']),(2325,1024))
        self.assertEqual(vars(state),before)

    def test_rejects_pending_or_active_local_work(self):
        for key in ('pending_action','active_action','in_flight'):
            events,state=self.fixture();setattr(state,key,{'exists':True})
            with self.subTest(key=key),self.assertRaises(ValueError):classify_last(events,state)

    def test_rejects_received_or_zero_cost_unknown(self):
        for key,value in [('received_response',True),('input_tokens',0),('output_tokens',0)]:
            events,state=self.fixture();state.receipts[REPORTED_LAST_REQUEST][key]=value
            with self.subTest(key=key),self.assertRaises(ValueError):classify_last(events,state)

    def test_rejects_already_started_unknown_action(self):
        events,state=self.fixture();events.insert(0,{'seq':1693,'kind':'action_started','request_id':REPORTED_LAST_REQUEST})
        with self.assertRaises(ValueError):classify_last(events,state)


if __name__=='__main__':main()
