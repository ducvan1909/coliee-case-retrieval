"""State fork and host-session checks over one sealed synthetic prefix."""
import copy,hashlib,json,tempfile,unittest
from pathlib import Path
from pipeline_v2.agent_harness import SourceExcerpt,ToolResult
from pipeline_v2.agent_harness.evidence import normalize_result,source_record
from pipeline_v2.agent_harness.ledger import RunState
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import default_context
from pipeline_v2.experiments.cm4_r32_pool import core,state
from pipeline_v2.experiments.context_manager_v2 import action_contract
from pipeline_v2.agent_harness.contracts import HarnessError
from .fixture import create,dump

def with_state_prefix(adapter_path):
    adapter=json.loads(adapter_path.read_text(encoding='utf-8'));capture=Path(adapter['capture_inventory']['root'])
    packet=json.loads((capture/'packet.json').read_text(encoding='utf-8'));scope=packet['scope'];need=packet['baseline_observation']['m6_source_need']
    parent=json.loads((adapter_path.parent/'parent/source/BASELINE.json').read_text(encoding='utf-8'));decision=parent['decision']
    raw={case:(capture/name).read_bytes() for case,name in packet['sources'].items()};query=raw[scope['query_case_id']]
    digest=hashlib.sha256(query).hexdigest();excerpt=SourceExcerpt(scope['query_case_id'],digest,(0,len(query)),query.decode('utf-8'),digest,provenance={'extraction_method':'synthetic-survey','semantic_status':'unverified'})
    record=source_record(excerpt);initial=normalize_result(ToolResult({},excerpts=(excerpt,)),RunState())
    context=default_context();context.update(source_gate={need['source_gate_ref']:copy.deepcopy(decision)},survey={'phase':'completed','approved_count':1,'fixture_preserve':'original-survey'})
    action={'action':'assess_source_need','args':copy.deepcopy(decision)};result={'observation':{},'candidates':[],'source_requests':[],'source_hashes':{},'excerpts':[]}
    events=[{'seq':1,'kind':'run_created','config':{'identity':{'run_id':scope['run_id'],'query_id':scope['query_case_id'],'query_source_hash':digest},'baseline':[]},'full_query':record,'initial_result':initial},
        {'seq':2,'kind':'request_admitted','request_id':'synthetic-survey-received','retry_of':None,'consumed_refs':[record['ref']],'remaining_excerpts':[],'excerpts':[record],'current_payload_source_refs':[record['ref']],'payload':'synthetic Survey'},
        {'seq':3,'kind':'request_result','request_id':'synthetic-survey-received','received_response':True,'status':'success','schema_validation':'passed','telemetry_error':None},
        {'seq':4,'kind':'action_started','request_id':'synthetic-survey-received','action_id':'synthetic-source-decision','action':action,'executes_tool':False,'action_fingerprint':fingerprint(action)},
        {'seq':5,'kind':'action_result','action_id':'synthetic-source-decision','status':'success','result':result,'reason':None,'reload_refs':[],'invalidated_assessments':[],'assessments':[],'pending_assessments':[],'final':None,'local_elapsed_ms':0,'cm_context':context}]
    prefix=''.join(json.dumps(e,ensure_ascii=False)+'\n' for e in events).encode('utf-8');(capture/'state-prefix.jsonl').write_bytes(prefix)
    adapter['capture_inventory']['files']=core.verified_inventory(capture,{p.relative_to(capture).as_posix():core.r31.digest(p) for p in capture.rglob('*') if p.is_file()});dump(adapter_path,adapter)
    selector={'schema':'cm4-b2-pool-state-probe-v1','adapter_manifest_sha256':core.r31.digest(adapter_path),'prefixes':[{'scope':scope,'path':'state-prefix.jsonl','sha256':hashlib.sha256(prefix).hexdigest()}]}
    selector_path=adapter_path.parent/'state-selector.json';dump(selector_path,selector)
    return selector_path,prefix,scope,raw

class StateProbeTests(unittest.TestCase):
    def test_independent_states_and_actual_host_sessions_preserve_initial_evidence(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);adapter=create(root/'input');selector,prefix,scope,sources=with_state_prefix(adapter)
            static=root/'static';self.assertEqual(core.inspect(adapter,static)['observations'],2)
            obs={row['variant']:row['observation'] for row in core.read(static/'OBSERVATIONS.json')}
            result=state.probe_pair(prefix,hashlib.sha256(prefix).hexdigest(),scope,obs,sources)
            self.assertFalse(result['review_ready']);self.assertEqual(result['permission_grants'],[])
            self.assertEqual(set(result['branches']),{'BASELINE','CONTEXT'})
            self.assertTrue(all(row['initial_evidence_preserved'] and row['survey_preserved'] and row['receipts_created']==0 for row in result['branches'].values()))
            branches=state.fork_states(prefix,hashlib.sha256(prefix).hexdigest(),scope,obs,sources)
            before=copy.deepcopy(branches['CONTEXT'].context)
            branches['BASELINE'].context['probe_mutation']='private'
            self.assertEqual(branches['CONTEXT'].context,before)
            for variant,branch in branches.items():
                compiled=state.passage_review.compile_view(branch.host,branch.state,branch.context,branch.query,2048)
                ref=next(ref for ref,target in compiled[2].items() if target.get('kind')=='candidate')
                session=state.open_session(branch,ref)
                self.assertEqual(session['candidate_id'],'candidate-case.txt')
                self.assertEqual(session['candidate_id'],'candidate-case.txt')

    def test_stale_prefix_and_prefix_after_search_are_rejected_without_reset(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);adapter=create(root/'input');selector,prefix,scope,sources=with_state_prefix(adapter)
            static=root/'static';core.inspect(adapter,static);obs={row['variant']:row['observation'] for row in core.read(static/'OBSERVATIONS.json')}
            with self.assertRaisesRegex(ValueError,'prefix digest'):
                state.fork_states(prefix,b'0'.hex(),scope,obs,sources)
            later=json.loads(prefix.decode().splitlines()[-1]);later['seq']=6;later['kind']='action_started';later['action']={'action':'search_corpus'}
            changed=prefix+b''.join((json.dumps(later)+'\n').encode() for _ in [0])
            with self.assertRaisesRegex(ValueError,'after first search'):
                state.fork_states(changed,hashlib.sha256(changed).hexdigest(),scope,obs,sources)

    def test_missing_or_wrong_candidate_source_blocks_state_fork(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);adapter=create(root/'input');_,prefix,scope,sources=with_state_prefix(adapter)
            static=root/'static';core.inspect(adapter,static);obs={row['variant']:row['observation'] for row in core.read(static/'OBSERVATIONS.json')}
            missing=dict(sources);missing.pop('candidate-case.txt')
            with self.assertRaises((ValueError,KeyError)):
                state.fork_states(prefix,hashlib.sha256(prefix).hexdigest(),scope,obs,missing)
            corrupted=dict(sources);corrupted['candidate-case.txt']=b'changed source'
            with self.assertRaisesRegex(ValueError,'hash differs'):
                state.fork_states(prefix,hashlib.sha256(prefix).hexdigest(),scope,obs,corrupted)

    def test_context_need_divergence_and_foreign_candidate_ref_are_rejected(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);adapter=create(root/'input');_,prefix,scope,sources=with_state_prefix(adapter)
            static=root/'static';core.inspect(adapter,static);obs={row['variant']:row['observation'] for row in core.read(static/'OBSERVATIONS.json')}
            divergent=copy.deepcopy(obs);divergent['CONTEXT']['m6_source_need']['source_need_id']='different-need'
            with self.assertRaises(ValueError):
                state.fork_states(prefix,hashlib.sha256(prefix).hexdigest(),scope,divergent,sources)
            branches=state.fork_states(prefix,hashlib.sha256(prefix).hexdigest(),scope,obs,sources)
            with self.assertRaisesRegex(ValueError,'outside this session menu'):
                state.open_session(branches['BASELINE'],'foreign-query-candidate-ref')

    def test_state_readiness_never_claims_modern_visibility_or_grants(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);adapter=create(root/'input');_,prefix,scope,sources=with_state_prefix(adapter)
            static=root/'static';core.inspect(adapter,static);obs={row['variant']:row['observation'] for row in core.read(static/'OBSERVATIONS.json')}
            report=state.probe_pair(prefix,hashlib.sha256(prefix).hexdigest(),scope,obs,sources)
            self.assertEqual(report['modern_visibility_receipt'],'UNKNOWN')
            self.assertEqual(report['actual_read_permissions'],'UNKNOWN')
            self.assertFalse(report['review_ready']);self.assertEqual(report['permission_grants'],[])

    def test_modern_visibility_proof_is_rejected_without_real_valid_receipt(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);adapter=create(root/'input');_,prefix,scope,sources=with_state_prefix(adapter)
            static=root/'static';core.inspect(adapter,static);obs={row['variant']:row['observation'] for row in core.read(static/'OBSERVATIONS.json')}
            branch=state.fork_states(prefix,hashlib.sha256(prefix).hexdigest(),scope,obs,sources)['BASELINE']
            manifest={'request_id':'not-sent','review_evidence_visibility':{'request_id':'not-sent'}}
            with self.assertRaisesRegex(HarnessError,'matching valid receipt'):
                action_contract.validate_visibility(branch.host,branch.state,branch.context,branch.query,manifest)

if __name__=='__main__':unittest.main()
