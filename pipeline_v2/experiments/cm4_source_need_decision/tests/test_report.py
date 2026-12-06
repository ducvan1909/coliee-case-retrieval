from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from pipeline_v2.experiments.cm4_need_diagnostic.core import effect
from pipeline_v2.experiments.cm4_need_diagnostic.tests.test_diagnostic import Owners
from pipeline_v2.experiments.cm4_source_need_decision import experiment as ex


class NativeReportTests(unittest.TestCase):
    def test_host_rejection_keeps_remaining_cells_cost_and_runtime(self):
        probes=[{'id':arm,'rendered_prompt':'prompt','schema':{},'max_output_tokens':10}for arm in('baseline','decision')]
        entries=[{'id':arm,'packet_id':'p','arm':arm,'policy':'legacy_v1','manifest':{'schema':{}},'payload':{}}for arm in('baseline','decision')]
        plan={'run_id':'source-need-report-test','execution':{'probes':probes,'configuration':{'target':{'function_ids':{'controller':'fu-test'}}}},
              'native_packets':entries,'packets':[{'id':'p','category':'test','reference':{'notes':'HELDOUT'}}],
              'stage2':{'status':'NOT_READY','authorized_calls':0}}
        action={'action':'assess_source_need','args':{'decision':'search_needed','context_complete':False}}
        with TemporaryDirectory()as tmp:
            journal=Path(tmp);owners=Owners();counter=[0]
            def methods(*args):
                def spawn(*args):
                    counter[0]+=1
                    return SimpleNamespace(object_id='fc-'+str(counter[0]))
                return SimpleNamespace(object_id='fu-test',spawn=spawn)
            for probe in probes:
                effect(plan,journal,probe['id'],'controller','generate',['prompt',{},10],lambda raw:None,owners,methods,lambda call:call,
                       lambda *args:{'input_tokens':12,'output_tokens':2,'latency_seconds':0.5})
            effect(plan,journal,'runtime','controller','inspect_runtime',[],lambda raw:None,owners,methods,lambda call:call,
                   lambda *args:{'startup_seconds':3,'vram':{'total_bytes':10}})
            host={'schema':{},'payload':{},'proposed_action':action,'context_after':{'source_gate':{'g':{'decision':'need_more_context'}}},
                  'state_after':{},'host_dispatch_performed':True,'host_feedback':[{'kind':'action_result','status':'success'}]}
            with patch.object(ex,'validate_plan',lambda *args:plan),patch.object(ex.smoke,'validate_generation',return_value=action),\
                 patch.object(ex.smoke,'validate_runtime',side_effect=lambda p,v:v),\
                 patch.object(ex.native,'evaluate_action',side_effect=[RuntimeError('invalid native batch'),host]):
                result=ex.report(plan,journal)
            self.assertEqual(result['status'],'STAGE1_TERMINAL_WITH_HOST_REJECTIONS')
            self.assertEqual([r['host_status']for r in result['rows']],['rejected','dispatched'])
            self.assertEqual(result['known_input_tokens'],24)
            self.assertEqual(result['known_output_tokens'],4)
            self.assertEqual(result['known_provider_seconds'],1)
            self.assertEqual(result['runtime_observation']['startup_seconds'],3)
            self.assertEqual(len(result['review_tasks']),1)
            self.assertEqual(result['review_tasks'][0]['reference']['notes'],'HELDOUT')
            self.assertEqual(result['rows'][1]['effective_source_gate']['g']['decision'],'need_more_context')
            self.assertFalse(result['rows'][1]['proposed_decisions'][0]['sufficient_for_search_explicit'])


if __name__=='__main__':unittest.main()
