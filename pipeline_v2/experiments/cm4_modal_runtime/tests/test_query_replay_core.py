"""An explicit host import, not synthetic survey/controller output."""
from copy import deepcopy
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import json,socket
from unittest import TestCase
from unittest.mock import patch

from pipeline_v2.agent_harness.ledger import Ledger
from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot
from pipeline_v2.experiments.cm4_modal_runtime import query_replay as core,query_replay_generation as generation,retrieval_policy
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once
from .test_query_replay_generation import ROOT,part,FakeProvider


class QueryReplayCoreTests(TestCase):
    def test_import_preserves_original_receipts_and_source_choices_and_reentry_is_exact(self):
        with TemporaryDirectory(dir=ROOT/'cache')as d,patch.object(socket.socket,'connect',side_effect=AssertionError('No network')):
            work=Path(d);info=part();manifest={'code':{'fixture':'0'*64}}
            proof=core.inspect_source(ROOT,info['source_work'],info['source_manifest_path'],info['contract'])
            plan=core.prepare(ROOT,manifest,work,info);provider=FakeProvider(plan)
            generation.run(ROOT,work,plan,lambda _:None,method=provider,resolve=provider.resolve,wait=provider.wait)
            ledger=Ledger(work/'native/session');header=deepcopy(proof['events'][0]);header.pop('seq');header.pop('at_utc');header.pop('kind')
            header['config'].setdefault('cm23',{})['run_binding']={'cloud_spec':{'version':core.VERSION,'query_replay':info,
                'code':manifest['code'],'execution_target':plan['execution_target'],
                'expected_structured_outputs_policy':plan['expected_structured_outputs_policy']}}
            with ledger.writer()as db:Ledger.append(db,'run_created',**header)
            runtime=RuntimeSnapshot(ledger)
            engine=SimpleNamespace(harness=SimpleNamespace(ledger=ledger,identity=SimpleNamespace(query_id='053591.txt',query_source_hash=core.fresh_case.QUERY_SHA)),
                _runtime=runtime,embedding_profile=None,state=lambda:runtime.sync().state)
            seeded=core.seed_engine(engine,ROOT,manifest,info,work)
            self.assertEqual(seeded['controller_baseline']['requests'],29)
            rows=ledger.read();self.assertEqual(rows[1:117],proof['events'][1:]);self.assertEqual(len(rows),118)
            self.assertEqual(rows[-1]['kind'],core.EVENT)
            context=runtime.sync().context
            self.assertEqual(len(context['survey']['closures']),1);self.assertEqual(context['survey']['phase'],'retrieval')
            for key,old in proof['context']['source_gate'].items():
                new=context['source_gate'][key]
                self.assertEqual(core.source_choice(new),core.source_choice(old))
                self.assertEqual(new['requested_args'],old['requested_args'])
            verified=retrieval_policy.verify_accepted_queries(context,rows)
            self.assertEqual(verified,context)
            self.assertEqual(core.seed_engine(engine,ROOT,manifest,info,work),seeded)
            self.assertEqual(ledger.read(),rows)
            tampered=deepcopy(rows[-1]);key=next(k for k,r in context['source_gate'].items()if r['status']=='approved')
            tampered['cm_context']['source_gate'][key]['requested_args']['retrieval_query']='fake rewritten selection'
            with self.assertRaises(HarnessError):core.validate_import_event(tampered)
            for field in ('raw_context','source_raw_text','review_cap','source_baseline','duplicate_call'):
                damaged=deepcopy(rows[-1]);proofrow=damaged['query_replay_import']
                if field=='raw_context':proofrow['plan']['items'][0]['raw_context']['text']+=' invented source'
                elif field=='source_raw_text':proofrow['plan']['source_raw_text']+=' invented source'
                elif field=='duplicate_call':
                    ids=list(proofrow['generations'])
                    proofrow['generations'][ids[1]]['call_id']=proofrow['generations'][ids[0]]['call_id']
                else:proofrow['plan'][field]+=1
                with self.subTest(field=field),self.assertRaises(HarnessError):core.validate_import_event(damaged)
            from pipeline_v2.agent_harness.ledger import RunState
            for field in ('code','execution_target','expected_structured_outputs_policy'):
                wrongheader=deepcopy(rows[:117])
                wrongheader[0]['config']['cm23']['run_binding']['cloud_spec'][field]={'foreign':True}
                with self.subTest(header=field),self.assertRaises(HarnessError):
                    RunState([*wrongheader,rows[-1]])

    def test_invalid_usage_is_unknown_not_negative_or_nan_cost(self):
        with TemporaryDirectory(dir=ROOT/'cache')as d:
            folder=Path(d)/'attempt';write_once(folder/'admission.json',{'fixture':True})
            write_once(folder/'receipt.json',{'status':'invalid'})
            # Read-only validation probe; bypass write_once's deliberate NaN ban
            # to model a corrupted/raw external file that must remain unknown.
            (folder/'raw.json').write_text(json.dumps({'input_tokens':-7,'output_tokens':-2,'latency_seconds':float('nan')}),encoding='utf-8')
            value=generation.usage(d)
            self.assertEqual(value['known_input_tokens'],0);self.assertEqual(value['known_output_tokens'],0)
            self.assertEqual(value['known_provider_seconds'],0);self.assertEqual(value['unknown_input_calls'],1)
            self.assertEqual(value['unknown_output_calls'],1);self.assertEqual(value['unknown_latency_calls'],1)
