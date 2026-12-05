"""Bounded native lifecycle integration using real corpus and an explicit local controller."""
from contextlib import redirect_stdout
from copy import deepcopy
import io
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.cm4_citation_p2 import core,live
from pipeline_v2.experiments.cm4_review_replay.tests import test_review_replay as fixtures
from pipeline_v2.experiments.context_manager_v2 import survey_policy,query_review


class Controller(fixtures.LocalController):
    instances=[]

    def send_frozen(self,payload,request_id,schema,spec):
        reply=super().send_frozen(payload,request_id,schema,spec)
        self.calls[-1].update(schema=deepcopy(schema),prompt_spec=deepcopy(spec))
        return reply

    def _choose(self,body,schema):
        available={r['name'] for r in body.get('available_tools',[])}
        m6=body.get('m6',{})
        query_id=m6.get('query_review',{}).get('query_id')
        if query_id and query_id not in self.completed:
            self.completed[query_id]=set();self.query_order.append(query_id)
        if 'conclude_search_query' in available and self.completed.get(query_id):
            return {'action':'conclude_search_query','args':{'reason':'Local lifecycle scope; not semantic assessment.'}}
        identity=m6.get('identity_check')
        if identity and 'conclude_candidate' in available:
            roles=identity['roles']; index=self.query_order.index(query_id)
            label=('unresolved','cites_B','cites_other')[index%3]
            self.completed[query_id].add(m6['cm_context']['candidate_id'])
            return {'action':'conclude_candidate','args':{'citation_relation':label,
                'a_refs':roles['a_refs'],'identity_refs':roles['b_identity_refs'],
                'b_refs':roles['b_rule_refs'],'reason':'Scripted native protocol test; no semantic gold.'}}
        action=super()._choose(body,schema)
        if action['action']=='request_identity_check' and self.query_order.index(query_id)%3==0:
            action['args'].update(target_status='unbound',b_identity_refs=[],b_rule_refs=[])
        return action


@unittest.skipUnless(fixtures.HAS_INPUT,'Frozen local corpus/retrieval is unavailable')
class NativeTests(unittest.TestCase):
    def test_seven_pair_native_loop_scope_boundary_resume_and_no_case_completion(self):
        with TemporaryDirectory(dir=fixtures.ROOT) as temporary:
            directory=Path(temporary)/'p2'
            with patch.object(live,'ModalQwenTransport',Controller),redirect_stdout(io.StringIO()):
                prepared=live.prepare(fixtures.ROOT,directory)
                self.assertEqual(prepared['provider_calls'],0)
                plan,snapshot=live.load_prepared(directory)
                full=core.read(directory/'full_import.json')
                self.assertEqual(snapshot['survey'],full['survey'])
                self.assertEqual((len(snapshot['jobs']),snapshot['imported_pairs']), (7,7))
                self.assertEqual([j['selected'][0]['case_id'] for j in snapshot['jobs']],
                                 [case for _,case in core.PAIRS])
                for job in snapshot['jobs']:
                    self.assertEqual({h['case_id'] for h in job['hits']},{job['selected'][0]['case_id']})
                with patch.object(live.native_live,'run_loop',return_value=None):
                    checkpoint=live.run(directory)
                self.assertTrue(checkpoint['resumable_checkpoint'])
                self.assertFalse(checkpoint['scope']['experiment_scope_complete'])
                self.assertFalse((directory/'result.json').exists())
                result=live.run(directory)
                self.assertTrue(result['scope']['experiment_scope_complete'])
                self.assertTrue(result['scope']['experiment_review_complete'])
                self.assertEqual(result['scope']['final_candidate_pairs'],7)
                self.assertIsNone(result['native_final'])
                self.assertFalse(result['native_case_complete'])
                self.assertFalse(result['state']['assessments'])
                self.assertEqual({e['target_status'] for e in result['edges']},{'bound','unbound'})
                self.assertEqual(len(result['edges']),7)
                expected=sorted({e['candidate_id'] for e in result['edges'] if e['relation']=='cites_B'})
                self.assertEqual(result['scope']['citation_review']['prediction'],expected)
                before=result['usage']['requests']
                repeat=live.run(directory)
                self.assertEqual(repeat['usage']['requests'],before)
                self.assertEqual(repeat['ledger_binding'],result['ledger_binding'])
                with live.runtime(fixtures.ROOT,directory,snapshot,plan) as (engine,_):
                    self.assertFalse(survey_policy.can_finish(engine.context(),
                        query_review.queries(engine._events(),engine.context()).values()))
                    self.assertIsNone(engine.state().final)
                    self.assertEqual(engine.context()['survey']['completion'],full['survey']['closure']['closure_id'])
                    self.assertEqual(engine.citation_prompt_version,'citation_v2')
                # Completed results are bound to the actual ledger, not merely their own JSON seal.
                with (directory/'result.json').open('ab') as stream:stream.write(b' ')
                with self.assertRaises(HarnessError):live.run(directory)

    def test_prepare_subset_import_is_idempotent_and_snapshot_tamper_rejected(self):
        with TemporaryDirectory(dir=fixtures.ROOT) as temporary:
            directory=Path(temporary)/'p2'
            with patch.object(live,'ModalQwenTransport',Controller):
                live.prepare(fixtures.ROOT,directory)
                plan,snapshot=live.load_prepared(directory)
                with live.runtime(fixtures.ROOT,directory,snapshot,plan) as (engine,_):
                    before=engine.state().usage()['requests']
                    engine.seed_import();engine.prepare(admit=False)
                    self.assertEqual(engine.state().usage()['requests'],before)
                    self.assertFalse(core.scope_status(engine)['experiment_scope_complete'])
                    actions=[e for e in engine.events() if e['kind']=='action_result' and e.get('external_import')]
                    self.assertEqual(len(actions),2)
                changed=deepcopy(snapshot);changed['jobs'][0]['selected'][0]['case_id']='unimported.txt'
                (directory/'import.json').write_text(json.dumps(changed),encoding='utf-8')
                with self.assertRaises(HarnessError):live.load_prepared(directory)

    def test_unknown_transport_is_not_resubmitted_or_called_scope_complete(self):
        with TemporaryDirectory(dir=fixtures.ROOT) as temporary:
            directory=Path(temporary)/'p2'
            with patch.object(live,'ModalQwenTransport',fixtures.UnknownController),redirect_stdout(io.StringIO()):
                live.prepare(fixtures.ROOT,directory)
                try:
                    result=live.run(directory)
                except HarnessError:
                    result=None
                attempts=sum(len(x.calls) for x in fixtures.UnknownController.instances)
                self.assertEqual(attempts,1)
                try:
                    repeated=live.run(directory)
                except HarnessError:
                    repeated=None
                self.assertEqual(sum(len(x.calls) for x in fixtures.UnknownController.instances),1)
                if result is not None:self.assertFalse(result['scope']['experiment_scope_complete'])
                if repeated is not None:self.assertFalse(repeated['scope']['experiment_scope_complete'])


if __name__=='__main__':unittest.main()
