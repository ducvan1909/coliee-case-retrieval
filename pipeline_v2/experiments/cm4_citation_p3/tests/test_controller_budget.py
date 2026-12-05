"""Cap arithmetic and canonical partial reporting; real worker runs tested separately."""
from types import SimpleNamespace
from collections import Counter
from copy import deepcopy
import unittest

from pipeline_v2.agent_harness.contracts import Budget
from pipeline_v2.experiments.cm4_citation_p3.controller_budget import _usage_reason
from pipeline_v2.experiments.cm4_citation_p3.worker import _canonical_prediction


class ControllerBudgetTests(unittest.TestCase):
    def state(self,**values):
        usage={'requests':1,'actions':0,'charged_input_tokens':1000,'charged_output_tokens':20}
        usage.update(values)
        return SimpleNamespace(in_flight=None,active_action=None,requests={},receipts={},usage=lambda:usage)

    def budget(self,**values):
        config={'max_requests':10,'max_actions':10,'max_input_tokens':10000,'max_payload_tokens':8500,
                'max_output_tokens':1024,'max_total_tokens':20000,'max_retries':0}
        config.update(values);return Budget(**config)

    def test_four_cap_axes_stop_at_authoritative_admission(self):
        for cap,value,reason in [('max_requests',1,'controller_request_cap'),('max_actions',0,'controller_action_cap'),
            ('max_input_tokens',1199,'controller_input_cap'),('max_total_tokens',2243,'controller_total_cap')]:
            with self.subTest(cap=cap):
                self.assertEqual(_usage_reason(self.state(),self.budget(**{cap:value}),next_input=200,next_output=1024),reason)

    def test_total_reserves_full_next_output_and_exact_boundary_is_allowed(self):
        self.assertIsNone(_usage_reason(self.state(),self.budget(max_total_tokens=2244),next_input=200,next_output=1024))
        self.assertEqual(_usage_reason(self.state(),self.budget(max_total_tokens=2243),next_input=200,next_output=1024),
                         'controller_total_cap')

    def test_received_action_can_execute_when_request_cap_is_reached(self):
        state=self.state();budget=self.budget(max_requests=1,max_actions=1)
        self.assertIsNone(_usage_reason(state,budget,action=True))
        self.assertEqual(_usage_reason(state,budget,next_input=1,next_output=1024),'controller_request_cap')
        self.assertEqual(_usage_reason(self.state(actions=1),budget,action=True),'controller_action_cap')

    def test_unknown_prior_usage_cannot_be_reset_by_restart(self):
        for key in ('unknown_receipts','unknown_input_token_requests','unknown_output_token_requests',
                    'unknown_provider_latency_requests'):
            with self.subTest(key=key):
                self.assertEqual(_usage_reason(self.state(**{key:1}),self.budget(),next_input=200,next_output=1024),
                                 'controller_usage_unknown')

    def test_provider_receipt_over_admission_blocks_further_actions(self):
        state=self.state();state.requests={'r':{'admitted_input_tokens':1000,'output_token_cap':1024}}
        state.receipts={'r':{'input_tokens':1001,'output_tokens':20}}
        self.assertEqual(_usage_reason(state,self.budget(),action=True),'controller_admission_overage')

    def test_detached_collections_are_read_once_and_remain_unchanged(self):
        usage=self.state().usage();calls=Counter()
        requests={str(i):{'admitted_input_tokens':1000,'output_token_cap':1024}for i in range(200)}
        receipts={key:{'input_tokens':900,'output_tokens':30}for key in requests}
        original=deepcopy((requests,receipts))
        class Detached:
            in_flight=active_action=None
            def usage(self):return deepcopy(usage)
            @property
            def requests(self):calls['requests']+=1;return deepcopy(requests)
            @property
            def receipts(self):calls['receipts']+=1;return deepcopy(receipts)
        self.assertIsNone(_usage_reason(Detached(),self.budget()))
        self.assertEqual(calls,{'requests':1,'receipts':1})
        receipts['199']['input_tokens']=1001;calls.clear()
        self.assertEqual(_usage_reason(Detached(),self.budget()),'controller_admission_overage')
        self.assertEqual(calls,{'requests':1,'receipts':1})
        receipts['199']['input_tokens']=30+870
        self.assertEqual((requests,receipts),original)

    def test_verified_abort_does_not_hide_an_unrelated_unknown(self):
        state=self.state(unknown_receipts=1,unresolved_unknown_receipts=0,
            unknown_input_token_requests=1,unresolved_unknown_input_token_requests=0,
            unknown_output_token_requests=1,unresolved_unknown_output_token_requests=0,
            unknown_provider_latency_requests=1,unresolved_unknown_provider_latency_requests=0)
        self.assertIsNone(_usage_reason(state,self.budget()))
        state.usage=lambda:{'unknown_receipts':2,'unresolved_unknown_receipts':1}
        self.assertEqual(_usage_reason(state,self.budget()),'controller_usage_unknown')

    def test_legacy_partial_keeps_supported_and_host_matched_cases_despite_fallback(self):
        state=SimpleNamespace(final={'stop_reason':'budget','prediction':[]},snapshot=lambda:{'candidate_states':{
            'supported.txt':{'case_relation':'supported','selection_assessment_id':'witness'},
            'pending.txt':{'case_relation':'unknown','selection_assessment_id':None}}})
        context={'host_citation_matches':{'source':{'b':{'case_id':'host_match.txt'}}}}
        self.assertEqual(_canonical_prediction(state,context,'legacy_current_snapshot'),['host_match.txt','supported.txt'])
        state.final={'stop_reason':'complete','prediction':['final.txt']}
        self.assertEqual(_canonical_prediction(state,context,'legacy_current_snapshot'),['final.txt'])


if __name__=='__main__': unittest.main()
