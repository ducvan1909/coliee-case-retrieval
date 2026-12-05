from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase,main

from .audit import classify_last,LAST_REQUEST,LAST_CALL


class LastBoundaryTests(TestCase):
    def fixture(self):
        action={'action':'open_candidate_passages','args':{'candidate_ref':'case-example'}}
        admission={'seq':2050}
        receipt={'seq':2051,'status':'success','received_response':True,'action':action,
            'transport_metadata':{'call_id':LAST_CALL},'input_tokens':2225,'output_tokens':35}
        events=[{'seq':2052,'kind':'action_started','request_id':LAST_REQUEST,'action_id':'a','action':action},
            {'seq':2053,'kind':'action_result','action_id':'a','status':'success'}]
        state=SimpleNamespace(requests={LAST_REQUEST:admission},receipts={LAST_REQUEST:receipt},
            pending_action=None,active_action=None,in_flight=None,final=None)
        return events,state

    def test_completed_last_action_is_not_pending_and_is_not_resent(self):
        events,state=self.fixture();before=deepcopy((events,vars(state)))
        result=classify_last(events,state)
        self.assertEqual(result['classification'],'action_result_recorded')
        self.assertEqual(result['action_result_seq'],2053)
        self.assertFalse(result['resend_authorized']);self.assertFalse(result['dispatch_performed'])
        self.assertEqual((events,vars(state)),before)

    def test_any_pending_active_inflight_or_terminal_state_is_rejected(self):
        for key in ('pending_action','active_action','in_flight','final'):
            events,state=self.fixture();setattr(state,key,{'exists':True})
            with self.subTest(key=key),self.assertRaises(ValueError):classify_last(events,state)

    def test_missing_or_failed_last_action_result_cannot_be_called_clean(self):
        for mode in ('missing','failed','duplicate'):
            events,state=self.fixture()
            if mode=='missing':events.pop()
            elif mode=='failed':events[-1]['status']='failure'
            else:events.append(deepcopy(events[-1]))
            with self.subTest(mode=mode),self.assertRaises(ValueError):classify_last(events,state)

    def test_foreign_call_or_unreceived_receipt_is_rejected(self):
        for field,value in (('status','unknown'),('received_response',False),('transport_metadata',{'call_id':'fc-other'})):
            events,state=self.fixture();state.receipts[LAST_REQUEST][field]=value
            with self.subTest(field=field),self.assertRaises(ValueError):classify_last(events,state)

    def test_earlier_trace_counter_does_not_override_committed_database_action(self):
        events,state=self.fixture()
        # A trace snapshot at 508 actions is not an input to ledger classification.
        trace={'actions':508};result=classify_last(events,state)
        self.assertEqual(result['action_result_seq'],2053)
        self.assertEqual(trace,{'actions':508})


if __name__=='__main__':main()
