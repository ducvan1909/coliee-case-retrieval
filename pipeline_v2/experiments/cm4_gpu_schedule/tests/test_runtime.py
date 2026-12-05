"""Protocol checks with real pinned tokenizer/metadata and mechanical vectors; no providers."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import numpy as np

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.agent_harness import ToolResult
from pipeline_v2.experiments.cm4_citation_p3.continuation import read_events
from pipeline_v2.experiments.cm4_gpu_schedule.core import freeze
from pipeline_v2.experiments.cm4_gpu_schedule.cache import HiddenCache
from pipeline_v2.experiments.cm4_gpu_schedule.integration import install,component_delta,reconcile
from pipeline_v2.experiments.cm4_gpu_schedule.runner import PhaseLease,WaveRunner

ROOT=Path(__file__).resolve().parents[4]


class RuntimeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        spec=json.loads(next((ROOT/'cache/c3full/jobs').glob('*/spec.json')).read_bytes())
        cls.events=read_events(Path(spec['job_dir'])/'session/events.sqlite3')
        cls.context=next(e['cm_context']for e in reversed(cls.events)if e.get('cm_context'))
        cls.blocked=cls.events[-1]['action']['args']['_m6_need']['source_gate_ref']

    def plan(self):
        p=freeze(self.context,'065831.txt',(ROOT/'data/task1_train_files_2026/cases/065831.txt').read_bytes(),
                 {'embedding':{},'reranker':{}},blocked_refs=[self.blocked],count=4)
        p['runtime']={'limits':{'embedding':{'max_requests':4,'max_input_tokens':10000},
                               'reranker':{'max_requests':4,'max_reserved_tokens':100000}},'reranker_function_id':'offline'}
        return p

    def test_native_install_does_not_bypass_active_unknown_or_permit_gate(self):
        plan=self.plan()
        with TemporaryDirectory()as temp:
            cache=HiddenCache(temp,plan);state=SimpleNamespace(final=None,in_flight=None,pending_action=None,active_action={'unknown':True})
            e=SimpleNamespace(state=lambda:state,dual_search=lambda *_:None,
                harness=SimpleNamespace(identity=SimpleNamespace(query_id='065831.txt')),context=lambda:self.context)
            with self.assertRaises(HarnessError):install(e,cache,lambda:plan['bindings'],lambda _:b'')
            state.active_action=None
            installed=install(e,cache,lambda:plan['bindings'],lambda _:(ROOT/'data/task1_train_files_2026/cases/065831.txt').read_bytes())
            self.assertIs(e.dual_search,installed)
            with self.assertRaises(HarnessError):install(e,cache,lambda:plan['bindings'],lambda _:b'')
            # Run actual native permit validator on the interrupted state. The active query still blocks new retrieval.
            from pipeline_v2.experiments.context_manager_v2.engine import Engine
            n=object.__new__(Engine);n.embedding_profile=None;n.dual_search=installed
            n._events=lambda:self.events
            still_reviewing=deepcopy(self.context);still_reviewing['query_conclusions']={}
            with self.assertRaisesRegex(HarnessError,'Conclude the active search query'):
                n._verify_search_permit(plan['items'][0]['action'],still_reviewing)
            self.assertEqual(installed.hits,0)
            self.assertEqual(component_delta(cache)['known_input_tokens'],0)
            self.assertEqual(reconcile(cache,[])['materialized'],0)

    def test_phase_floor_zero_cleanup_attempted_even_when_enter_fails(self):
        updates=[]
        def update(name,cfg):
            updates.append((name,cfg))
            if len(updates)==1:raise RuntimeError('Mechanical scaler failure')
        with TemporaryDirectory()as temp:
            runner=WaveRunner(temp,self.plan(),None,None,None,None,None,lease=PhaseLease(update))
            with self.assertRaises(RuntimeError):runner.run(count=4)
            self.assertEqual(len(updates),2)
            self.assertTrue(all(cfg['min_containers']==0 for _,cfg in updates))
            self.assertFalse(list(Path(temp).glob('rpc/calls/*/admission.json')))

    def test_spent_physical_budget_does_not_hide_valid_zero_rpc_cache_work(self):
        plan=self.plan();context=deepcopy(self.context);item=plan['items'][0]
        with TemporaryDirectory()as temp:
            cache=HiddenCache(temp,plan)
            cache.put(item['item_id'],ToolResult({'query_case':'065831.txt',
                'm6_source_need':item['action']['args']['_m6_need'],'hits':[],
                'dual_retrieval':{'scored_passages':[]}},candidates=()))
            state=SimpleNamespace(final=None,in_flight=None,pending_action=None,active_action=None)
            backend=SimpleNamespace(remaining=lambda:{'requests':0,'input_tokens':0},usage=lambda:{'model_requests':4},close=lambda:None)
            engine=SimpleNamespace(state=lambda:state,context=lambda:context,dual_search=lambda *_:None,
                harness=SimpleNamespace(identity=SimpleNamespace(query_id='065831.txt'),hybrid_search=backend))
            install(engine,cache,lambda:plan['bindings'],lambda case:(ROOT/'data/task1_train_files_2026/cases'/case).read_bytes())
            self.assertEqual(engine.harness.hybrid_search.remaining()['requests'],1)
            self.assertEqual(engine.harness.hybrid_search.provider_remaining()['requests'],0)
            self.assertEqual(engine.harness.hybrid_search.usage(),{'model_requests':4})
            with self.assertRaises(HarnessError):engine.harness.hybrid_search.search('must-not-call')
            context['source_gate'][item['source_need_ref']]['status']='search_deferred'
            self.assertEqual(engine.harness.hybrid_search.remaining()['requests'],0)

    def test_query_attestation_rejects_real_metadata_and_token_binding_tamper(self):
        from pipeline_v2.full_search.query_attestation import validate_embedding_response,attested_query_vector
        from pipeline_v2.passages import PinnedTokenizer
        from pipeline_v2.optimization_v2.common import implementation
        from pipeline_v2.retrieval.runtime import render_query
        from pipeline_v2.retrieval.common import fingerprint
        profile=json.loads((ROOT/'pipeline_v2/configs/m3_full.json').read_bytes());p=profile['embedding'];code=implementation()
        tokenizer=PinnedTokenizer(ROOT,'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json')
        text=self.plan()['items'][0]['query'];rendered=render_query(text,profile);ids=tokenizer.backend.encode(rendered,add_special_tokens=True).ids
        descriptor={'embedding_fingerprint':fingerprint(profile),'model':p['model'],'revision':p['revision'],
            'loaded_model_revision':p['revision'],'dimensions':p['dimensions'],'device_dtype':'torch.bfloat16','gpu':'NVIDIA L4',
            'engine_sha256':code['pipeline_v2/deployments/modal_opt_v2/engine.py'],
            'wrapper_sha256':code['pipeline_v2/deployments/modal_opt_v2/qwen3_embed.py'],
            'package_versions':{key:p[key]for key in ('torch','transformers','tokenizers')}}
        descriptor['package_versions']['modal']='1.5.3'
        vector=[1.]+[0.]*(p['dimensions']-1)
        raw={'descriptor':descriptor,'input_hashes':[sha256(rendered.encode()).hexdigest()],'token_ids':[ids],
             'input_tokens':len(ids),'padded_tokens':len(ids),'remote_elapsed_seconds':.1,'gpu_model_pool_seconds':.01,
             'peak_allocated_bytes':100,'peak_reserved_bytes':200,'device_total_bytes':1000,'vectors':[vector]}
        self.assertEqual(validate_embedding_response(raw,[text],'query',profile,tokenizer,code).shape,(1,p['dimensions']))
        # The vector is synthetic one-hot, not model output; this tests protocol validation without mocking its validator.
        for mutation in ('revision','input_hash','ids','tokens','vector','metrics'):
            broken=deepcopy(raw)
            if mutation=='revision':broken['descriptor']['revision']='wrong'
            elif mutation=='input_hash':broken['input_hashes'][0]='wrong'
            elif mutation=='ids':broken['token_ids'][0]=[1]
            elif mutation=='tokens':broken['input_tokens']+=1
            elif mutation=='vector':broken['vectors'][0][0]=float('nan')
            else:broken['peak_reserved_bytes']=1001
            with self.subTest(mutation=mutation),self.assertRaises(Exception):
                validate_embedding_response(broken,[text],'query',profile,tokenizer,code)
        with TemporaryDirectory()as temp:
            path=Path(temp)/'raw.json';path.write_text(json.dumps(raw),encoding='utf-8')
            att={'texts':[text],'response':raw,'index':0,'request_id':'offline-query','call_id':'fc-offline',
                 'raw_result_path':str(path),'raw_result_sha256':sha256(path.read_bytes()).hexdigest()}
            got,proof=attested_query_vector(att,text,profile,tokenizer,code)
            np.testing.assert_array_equal(got,np.array(vector,dtype=np.float32))
            self.assertEqual(proof['input_tokens'],len(ids))


if __name__=='__main__':unittest.main()
