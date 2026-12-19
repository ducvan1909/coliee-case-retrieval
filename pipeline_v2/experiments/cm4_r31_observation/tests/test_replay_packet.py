"""Independent direct replay tests using a synthetic producer capture."""
import copy, hashlib, json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch
from pipeline_v2.experiments.cm4_r31_observation import core
from pipeline_v2.experiments.cm4_r31_observation.core import MissingProducer
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.context_manager_v2 import source_gate
from pipeline_v2.agent_harness.contracts import HarnessError

sha=lambda b:hashlib.sha256(b).hexdigest()

def capture(root):
    from pipeline_v2.agent_harness import ToolResult
    from pipeline_v2.experiments.cm4_modal_runtime.retrieval_policy import QUERY_SOURCE_POLICY
    root=Path(root);root.mkdir(parents=True,exist_ok=True)
    raw={'query-case.txt':b'Approved literal source.', 'candidate-case.txt':b'Candidate evidence.'}
    for case,b in raw.items():(root/case).write_bytes(b)
    qhash=sha(raw['query-case.txt']);anchor={'source_ref':'source-ref-original','span_bytes':[0,len(raw['query-case.txt'])],'text':raw['query-case.txt'].decode()}
    decision={'source_query_contract':source_gate.QUERY_CONTRACT,'source_hash':qhash,'source_ref':anchor['source_ref'],'paragraph_handle':'paragraph-original','proposition':copy.deepcopy(anchor),'retrieval_query':'Find relevant precedent.','requested_args':{'decision':'search_needed','retrieval_query':'Find relevant precedent.'},'status':'approved','a_supports':[]}
    canonical=source_gate.query_text(decision)
    need={'a_anchor':copy.deepcopy(anchor),'a_sources':[{'case_id':'query-case.txt','source_hash':qhash,'span_bytes':anchor['span_bytes']}],'a_refs':[anchor['source_ref']],'a_supports':[],'source_gate_ref':'gate-original','source_bound':True,'source_query_contract':source_gate.QUERY_CONTRACT,'retrieval_policy':QUERY_SOURCE_POLICY,'source_query_text':canonical,'source_query_sha256':sha(canonical.encode()),'retrieval_query':decision['retrieval_query']}
    need['source_need_id']=source_gate.search_need_id(decision,qhash,anchor,[])
    need['retrieval_query_provenance']={'origin':'survey_model_decision.retrieval_query','source_query_contract':source_gate.QUERY_CONTRACT,'decision_fingerprint':fingerprint(decision),'origin_args_fingerprint':fingerprint(decision['requested_args']),'retrieval_query_sha256':sha(decision['retrieval_query'].encode())}
    branches={'retrieval_query':decision['retrieval_query'],'source':canonical};need['retrieval_branches']=branches
    action={'action':'search_corpus','args':{'text':canonical,'channel':'hybrid','limit':50,'_m6_need':need}}
    scope={'run_id':'synthetic-run','query_case_id':'query-case.txt','search_query_id':'query-action','need_id':need['source_need_id']}
    events=[{'seq':1,'kind':'action_started','action_id':'decision-action','action':{'action':'assess_source_need','args':copy.deepcopy(decision)}},{'seq':2,'kind':'action_result','action_id':'decision-action','status':'success','cm_context':{'source_gate':{'gate-original':copy.deepcopy(decision)}}},{'seq':3,'kind':'action_started','action_id':'query-action','action':copy.deepcopy(action)}]
    (root/'prefix.jsonl').write_text(''.join(json.dumps(e)+'\n' for e in events),encoding='utf-8',newline='\n')
    session={'session_id':'synthetic-session','query_action_id':'query-action','history_prefix_sha256':sha((root/'prefix.jsonl').read_bytes())}
    records=[];table={}
    for name,text in branches.items():
        branch=copy.deepcopy(action);branch['args']['text']=text
        digest=sha(raw['candidate-case.txt'])
        lead={'case_id':'candidate-case.txt','source_hash':digest,'span_bytes':[0,len(raw['candidate-case.txt'])],'rank':1,'score':1.0,'open_ref':{'case_id':'candidate-case.txt','source_hash':digest,'hit_spans':[[0,len(raw['candidate-case.txt'])]]}}
        obs={'request_id':'synthetic-'+name,'cm4_branch_action_id':fingerprint(['query-action','cm4-hybrid-branch',text]),'hits':[{'case_id':'candidate-case.txt','channels':{'passage_bm25':lead}}]}
        records.append({'name':name,'text':text,'action_binding':fingerprint(branch),'observation':obs});table[fingerprint(branch)]=obs
    prepared=DualSearch(None)._prepare_branches(action,lambda a:ToolResult(copy.deepcopy(table[fingerprint(a)])),lambda case:raw[case],branches=tuple(branches.items()),rerank_query=canonical)
    packet={'schema':'cm4-r312-capture-v1','scope':scope,'variant':'BASELINE','session':session,'history_prefix':'prefix.jsonl','sources':{case:case for case in raw},'decision_ref':'gate-original','decision':decision,'action':action,'prepared':prepared,'branch_producers':{'schema':'cm4-r312-branches-v1','scope':scope,'session_binding':fingerprint(session),'action_binding':fingerprint(action),'branches':records},'m3_index':{'schema':'cm4-r312-m3-v1','sources':{case:{'source_hash':sha(b),'hit_spans':[[0,len(b)]]} for case,b in raw.items()}}}
    return packet,{'query':canonical,'documents':prepared['documents'],'passages':copy.deepcopy(prepared['passages'])},raw

class ReplayPacketTests(unittest.TestCase):
    def test_synthetic_capture_replays_finish_and_preserves_two_origins(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);packet,arm,raw=capture(root);files=core.shortlist.inventory(root)
            before=copy.deepcopy(files)
            observation,_=core.replay_packet(packet,root,files,tuple(packet['scope'][k] for k in core.SCOPE),'BASELINE',arm,[1.0])
            self.assertEqual(observation,DualSearch(None).finish(packet['prepared'],[1.0]).observation)
            self.assertEqual(len(observation['hits']),1);self.assertEqual(len(observation['hits'][0]['origins']),2)
            self.assertFalse({'passage_session','receipt'} & set(packet))
            self.assertEqual(core.shortlist.inventory(root),before)

    def test_wrong_scope_and_stale_prefix_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);packet,arm,_=capture(root);files=core.shortlist.inventory(root)
            wrong=copy.deepcopy(packet);wrong['scope']['search_query_id']='other-query'
            with self.assertRaises(ValueError):core.replay_packet(wrong,root,files,tuple(packet['scope'][k] for k in core.SCOPE),'BASELINE',arm,[1.0])
            stale=copy.deepcopy(packet);stale['session']['history_prefix_sha256']='0'*64
            with self.assertRaises(ValueError):core.replay_packet(stale,root,files,tuple(packet['scope'][k] for k in core.SCOPE),'BASELINE',arm,[1.0])

    def test_source_hash_and_offset_mutations_rejected(self):
        for mutation in ('hash','offset'):
            with self.subTest(mutation=mutation), tempfile.TemporaryDirectory() as tmp:
                root=Path(tmp);packet,arm,_=capture(root);files=core.shortlist.inventory(root)
                bad=copy.deepcopy(packet);lead=bad['branch_producers']['branches'][0]['observation']['hits'][0]['channels']['passage_bm25']
                if mutation=='hash':lead['open_ref']['source_hash']='0'*64
                else:
                    lead['span_bytes']=[0,999]
                with self.assertRaises((ValueError,HarnessError)):core.replay_packet(bad,root,files,tuple(packet['scope'][k] for k in core.SCOPE),'BASELINE',arm,[1.0])

    def test_missing_m3_and_unknown_open_ref_selector_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);packet,arm,_=capture(root);files=core.shortlist.inventory(root);key=tuple(packet['scope'][k] for k in core.SCOPE)
            absent=copy.deepcopy(packet);del absent['m3_index']['sources']['candidate-case.txt']
            with self.assertRaises(ValueError):core.replay_packet(absent,root,files,key,'BASELINE',arm,[1.0])
            unsupported=copy.deepcopy(packet);lead=unsupported['branch_producers']['branches'][0]['observation']['hits'][0]['channels']['passage_bm25']
            lead['open_ref'].pop('hit_spans');lead['open_ref']['mystery_ref']=['x']
            with self.assertRaises(MissingProducer):core.replay_packet(unsupported,root,files,key,'BASELINE',arm,[1.0])

    def test_missing_branch_origin_is_rejected_by_full_preparation_binding(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);packet,arm,_=capture(root);files=core.shortlist.inventory(root);key=tuple(packet['scope'][k] for k in core.SCOPE)
            bad=copy.deepcopy(packet);del bad['branch_producers']['branches'][1]
            with self.assertRaises(MissingProducer):core.replay_packet(bad,root,files,key,'BASELINE',arm,[1.0])

    def test_reordered_documents_in_r31_arm_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);packet,arm,_=capture(root);files=core.shortlist.inventory(root);key=tuple(packet['scope'][k] for k in core.SCOPE)
            changed=copy.deepcopy(arm);changed['documents'][0]='different captured document'
            with self.assertRaisesRegex(ValueError,'document order'):
                core.replay_packet(packet,root,files,key,'BASELINE',changed,[1.0])

    def test_missing_prepared_origin_is_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);packet,arm,_=capture(root);files=core.shortlist.inventory(root);key=tuple(packet['scope'][k] for k in core.SCOPE)
            bad=copy.deepcopy(packet);bad['prepared']['passages'][0]['origins']=[]
            bad['prepared']['binding']=fingerprint({k:v for k,v in bad['prepared'].items() if k!='binding'})
            with self.assertRaisesRegex(ValueError,'preparation'):
                core.replay_packet(bad,root,files,key,'BASELINE',arm,[1.0,0.5])

    def test_stale_and_out_of_scope_supplied_passage_session_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);packet,arm,_=capture(root);files=core.shortlist.inventory(root);key=tuple(packet['scope'][k] for k in core.SCOPE)
            session={'scope':packet['scope'],'session_binding':fingerprint(packet['session']),'query_id':'query-action','candidate_id':'candidate-case.txt','hit_refs':[packet['prepared']['passages'][0]['hit_ref']],'history_prefix_sha256':packet['session']['history_prefix_sha256']}
            stale=copy.deepcopy(packet);stale['passage_session']=dict(session,history_prefix_sha256='0'*64)
            with self.assertRaises((ValueError,HarnessError)):core.replay_packet(stale,root,files,key,'BASELINE',arm,[1.0])
            foreign=copy.deepcopy(packet);bad_session=copy.deepcopy(session);bad_session['candidate_id']='other-case.txt';foreign['passage_session']=bad_session
            with self.assertRaises((ValueError,HarnessError)):core.replay_packet(foreign,root,files,key,'BASELINE',arm,[1.0])
            dangling=copy.deepcopy(packet);bad_session=copy.deepcopy(session);bad_session['hit_refs']=['unrelated-hit-ref'];dangling['passage_session']=bad_session
            with self.assertRaises((ValueError,HarnessError)):core.replay_packet(dangling,root,files,key,'BASELINE',arm,[1.0])

    def test_duplicate_text_under_distinct_case_ids_remains_two_documents(self):
        from pipeline_v2.agent_harness import ToolResult
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);packet,arm,raw=capture(root);raw['candidate-copy.txt']=raw['candidate-case.txt'];(root/'candidate-copy.txt').write_bytes(raw['candidate-copy.txt'])
            for branch in packet['branch_producers']['branches']:
                row=copy.deepcopy(branch['observation']['hits'][0]);row['case_id']='candidate-copy.txt'
                lead=row['channels']['passage_bm25'];lead['case_id']='candidate-copy.txt';lead['open_ref']['case_id']='candidate-copy.txt'
                branch['observation']['hits'].append(row)
            packet['sources']['candidate-copy.txt']='candidate-copy.txt'
            packet['m3_index']['sources']['candidate-copy.txt']=copy.deepcopy(packet['m3_index']['sources']['candidate-case.txt'])
            action=packet['action'];branches=packet['decision']['retrieval_query']
            branchmap={}
            for record in packet['branch_producers']['branches']:
                a=copy.deepcopy(action);a['args']['text']=record['text'];branchmap[fingerprint(a)]=record['observation']
            prepared=DualSearch(None)._prepare_branches(action,lambda a:ToolResult(copy.deepcopy(branchmap[fingerprint(a)])),lambda case:raw[case],branches=tuple(packet['action']['args']['_m6_need']['retrieval_branches'].items()),rerank_query=packet['prepared']['query'])
            packet['prepared']=prepared
            arm={'query':packet['prepared']['query'],'documents':prepared['documents'],'passages':copy.deepcopy(prepared['passages'])}
            files=core.shortlist.inventory(root);key=tuple(packet['scope'][k] for k in core.SCOPE)
            result,_=core.replay_packet(packet,root,files,key,'BASELINE',arm,[1.0,1.0])
            self.assertEqual(prepared['documents'][0],prepared['documents'][1])
            self.assertEqual([p['case_id'] for p in prepared['passages']],['candidate-case.txt','candidate-copy.txt'])
            self.assertEqual([h['case_id'] for h in result['hits']],['candidate-case.txt','candidate-copy.txt'])

    def test_escaped_nested_r31_root_is_rejected_before_loader(self):
        from .fixture import create_fixture
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);manifest_path=create_fixture(root/'outer');manifest=json.loads(manifest_path.read_text(encoding='utf-8'))
            outer=Path(manifest['source_root']);nested=outer/manifest['shortlist_manifest']
            nested_value=json.loads(nested.read_text(encoding='utf-8'));nested_value['source_root']=str(root/'outside')
            nested.write_text(json.dumps(nested_value),encoding='utf-8')
            manifest['files'][nested.relative_to(outer).as_posix()]=sha(nested.read_bytes())
            manifest_path.write_text(json.dumps(manifest),encoding='utf-8')
            with patch.object(core.shortlist,'load',side_effect=AssertionError('escaped R31 loader called')) as loader:
                with self.assertRaisesRegex(ValueError,'outside observation source'):
                    core.inspect(manifest_path,root/'diagnostics')
                loader.assert_not_called()

if __name__=='__main__':unittest.main()
