"""Local adapter parity against frozen production code and real recorded search actions."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import numpy as np

from pipeline_v2.agent_harness import ToolResult
from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
from pipeline_v2.experiments.cm4_citation_p3.continuation import read_events
from pipeline_v2.full_search.query_attestation import attested_query_vector
from pipeline_v2.retrieval.common import M3Error
from pipeline_v2.full_search.query_attestation import AttestedHybridSession as HybridSession

ROOT=Path(__file__).resolve().parents[4]

class ComputeAdapterTests(unittest.TestCase):
    def test_hybrid_prepared_attested_path_matches_live_channels_without_embedding(self):
        # Algorithm unit, using local stub channels rather than claiming corpus integration.
        session=object.__new__(HybridSession)
        session.manifest={'source_hashes':{'000001.txt':'source'},'cases':3,'embedding_fingerprint':'emb',
            'collection':'collection'}
        session.lexical=SimpleNamespace(binding={'manifest.json':'manifest'})
        session.root=ROOT;session.profile={};session.fingerprint='emb';session.code_sha256='implementation';session.initialization_seconds=0.
        session._guard=lambda:None;session._check_db=lambda:None;session._compatibility=lambda:None
        calls=[]
        def lexical(query,case):
            calls.append((query,case));return {'bm25':[{'case_id':'000002.txt','rank':1}]},{'bm25':1},{}
        session._lexical=lexical;session._dense=lambda vector,case:([{'case_id':'000003.txt','rank':1}],1,{})
        session._query_embedding=lambda *args:(np.array([1.,0.]),{'kind':'attested_v2_query_embedding'})
        baseline=session.search('query','000001.txt')
        prepared=session.prepare_lexical('query','000001.txt')
        with patch('pipeline_v2.full_search.query_attestation.PinnedTokenizer',return_value=object()),patch(
                'pipeline_v2.full_search.query_attestation.attested_query_vector',return_value=(np.array([1.,0.]),{'kind':'attested_v2_query_embedding'})):
            session._query_embedding=lambda *args:(_ for _ in ()).throw(AssertionError('Embedding forbidden'))
            result=session.search_with_attested_query_vector('query','000001.txt',{},prepared=prepared)
            self.assertEqual(result['hits'],baseline['hits']);self.assertEqual(result['channels'],baseline['channels'])
            self.assertEqual(result['coverage'],baseline['coverage']);self.assertEqual(result['model_requests'],0)
            self.assertEqual(len(calls),2,'Attested path reused lexical work')
            changed=deepcopy(prepared);changed['query']='other'
            with self.assertRaises(M3Error):session.search_with_attested_query_vector('query','000001.txt',{},prepared=changed)
    def test_four_actual_recorded_branches_match_frozen_dual_search_exactly(self):
        spec=json.loads(next((ROOT/'cache/c3full/jobs').glob('*/spec.json')).read_bytes())
        source=Path(spec['snapshot_root'])/'pipeline_v2/experiments/context_manager_v2/dual_search.py'
        namespace={'__name__':'frozen_dual_oracle'};exec(compile(source.read_bytes(),str(source),'exec'),namespace)
        old=namespace['DualSearch'];events=read_events(Path(spec['job_dir'])/'session/events.sqlite3')
        starts={e['action_id']:e['action']for e in events if e['kind']=='action_started'}
        searches=[e for e in events if e['kind']=='action_result'and e.get('status')=='success'
            and starts[e['action_id']]['action']=='search_corpus'][-4:]
        self.assertEqual(len(searches),4)
        for event in searches:
            action=starts[event['action_id']];obs=event['result']['observation']
            case_rows={}
            for row in obs['dual_retrieval']['scored_passages']:
                case_rows.setdefault(row['case_id'],{})[row['hit_ref']]=row
            def execute(branch):
                self.assertEqual(branch['args']['text'],action['args']['text'])
                record=obs['dual_retrieval']['branches']['source']
                hits=[{'case_id':case,'channels':{key:row for key,row in case_rows.get(case,{}).items()}}for case in record['cases']]
                return ToolResult({'hits':hits,'request_id':record['request_id'],'timings':record.get('timings',{})})
            def reader(case):return (ROOT/'data/task1_train_files_2026/cases'/case).read_bytes()
            def score(query,documents):return [float(index%3)for index in range(len(documents))]
            baseline=old(score)(deepcopy(action),execute,reader)
            adapter=DualSearch(score);prepared=adapter.prepare(deepcopy(action),execute,reader)
            before=deepcopy(prepared)
            result=adapter.finish(prepared,score(prepared['query'],prepared['documents']))
            self.assertEqual(result,baseline);self.assertEqual(prepared,before)
            self.assertEqual(adapter(deepcopy(action),execute,reader),baseline)
            broken=deepcopy(prepared);broken['documents'].append('changed')
            with self.assertRaises(HarnessError):adapter.finish(broken,[])

    def test_attested_vector_binds_raw_query_call_and_selected_index(self):
        with TemporaryDirectory()as temp:
            path=Path(temp)/'raw.json';response={'fixture':'raw'};path.write_text(json.dumps(response))
            att={'texts':['original'],'response':response,'index':0,'request_id':'req','call_id':'fc',
                'raw_result_path':str(path),'raw_result_sha256':sha256(path.read_bytes()).hexdigest()}
            tokenizer=SimpleNamespace(backend=SimpleNamespace(encode=lambda *a,**kw:SimpleNamespace(ids=[1,151643])))
            profile={'embedding':{'query_instruction':'instruction'}}
            response['input_hashes']=['hash'];path.write_text(json.dumps(response));att['raw_result_sha256']=sha256(path.read_bytes()).hexdigest()
            with patch('pipeline_v2.full_search.query_attestation.validate_embedding_response',return_value=np.array([[1.,0.]]))as validate:
                vector,provenance=attested_query_vector(att,'original',profile,tokenizer,{})
                self.assertEqual(vector.tolist(),[1.,0.]);self.assertEqual(provenance['input_tokens'],2);validate.assert_called_once()
                for key,value in [('index',1),('call_id',''),('raw_result_sha256','wrong')]:
                    changed={**att,key:value}
                    with self.assertRaises(M3Error):attested_query_vector(changed,'original',profile,tokenizer,{})
                with self.assertRaises(M3Error):attested_query_vector(att,'different',profile,tokenizer,{})
            with patch('pipeline_v2.full_search.query_attestation.validate_embedding_response',side_effect=M3Error('invalid vector')):
                with self.assertRaises(M3Error):attested_query_vector(att,'original',profile,tokenizer,{})

if __name__=='__main__':unittest.main()
