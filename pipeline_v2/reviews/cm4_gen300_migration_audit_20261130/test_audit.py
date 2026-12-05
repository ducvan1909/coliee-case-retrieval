"""DB branch classification must not infer execution from provider completion."""
from copy import deepcopy
from types import SimpleNamespace
from unittest import TestCase,main
from .audit import classify_last_request
from . import audit as module


class ClassificationTests(TestCase):
    def state(self,**fields):
        return SimpleNamespace(receipts={},pending_action=None,in_flight=None,**fields)

    def test_success_pending_requires_no_reconciliation(self):
        s=self.state();s.pending_action={'request_id':'r'};s.receipts={'r':{'status':'success'}}
        self.assertEqual(classify_last_request([],s,'r'),'accepted_pending_local_action')

    def test_started_and_committed_override_pending_and_never_blind_redo(self):
        s=self.state();s.pending_action={'request_id':'r'}
        start={'kind':'action_started','action_id':'a','request_id':'r'}
        self.assertEqual(classify_last_request([start],s,'r'),'action_started_without_result_do_not_redo')
        result={'kind':'action_result','action_id':'a','status':'unknown'}
        self.assertEqual(classify_last_request([start,result],s,'r'),'action_result_recorded')

    def test_unknown_and_admitted_are_distinct_branches(self):
        s=self.state();s.in_flight={'request_id':'r'}
        self.assertEqual(classify_last_request([],s,'r'),'admitted_in_flight_no_receipt')
        s.in_flight=None;s.receipts={'r':{'status':'unknown'}}
        self.assertEqual(classify_last_request([],s,'r'),'unknown_receipt_requires_explicit_reconciliation')

    def test_actual_five_bound_search_translations_match_receipts_and_reject_foreign_gate(self):
        events=module.Ledger(module.WORK/'native/session').read()
        state=module.RunState(events);spec=module.read_json(module.WORK/'cloud-spec.json')
        checked=0
        for request,receipt in state.receipts.items():
            if receipt['seq']<=1191:continue
            admission=state.requests[request]
            manifest=module.read_json(module.contained(module.WORK/'native/session',admission['cm_manifest_path']))
            raw=module.read_json(module.WORK/'native/raw_requests'/request/'provider_result.json')
            action=module.restore_action(module.json.loads(raw['text']),manifest['wire_aliases'])
            if action['action']!='search_cases_by_issue':continue
            self.assertEqual(module.translated_search(action,admission,manifest,spec),receipt['action'])
            foreign=deepcopy(action);foreign['args']['source_need_ref']='foreign-gate'
            with self.assertRaises(KeyError):module.translated_search(foreign,admission,manifest,spec)
            checked+=1
        self.assertEqual(checked,5)


if __name__=='__main__':main()
