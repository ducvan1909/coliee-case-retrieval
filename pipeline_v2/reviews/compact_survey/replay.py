"""Offline comparison against verified historical fixtures; never dispatches a model."""
import importlib.util
import importlib
import json
import sys
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter
from types import SimpleNamespace
from hashlib import sha256

ROOT = Path(__file__).resolve().parents[3]
CONTROL = Path('E:/Git/coliee-case-retrieval')
OUT = Path(__file__).resolve().parent


def main():
    path = CONTROL/'pipeline_v2/experiments/cm4_phase1_batch_prototype'
    spec = importlib.util.spec_from_file_location('e1_reference', path/'__init__.py', submodule_search_locations=[str(path)])
    package = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = package
    spec.loader.exec_module(package)
    ref_source = importlib.import_module('e1_reference.source_repr')
    ref_fixtures = importlib.import_module('e1_reference.replay_fixtures')
    ref_planner = importlib.import_module('e1_reference.planner')
    ref_study = importlib.import_module('e1_reference.studies_stage2')
    tok = importlib.import_module('e1_reference.tokenizer_runtime').OfflineTokenizerRuntime(CONTROL)
    from pipeline_v2.agent_harness import RunIdentity
    from pipeline_v2.agent_harness.contracts import ModelReply, WorkflowPaused, fingerprint
    from pipeline_v2.agent_harness.selection import select_supported_cases, selector_fingerprint
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    from pipeline_v2.experiments.context_manager_v2 import source_gate, survey_policy, survey_completion
    from pipeline_v2.experiments.context_manager_v2.compact_survey import runtime as compact
    from pipeline_v2.experiments.context_manager_v2.compact_survey.source_repr import prepare_source, union_intervals
    from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
    from pipeline_v2.experiments.context_manager_v2.engine import Engine
    from pipeline_v2.experiments.context_manager_v2.tests.test_passage_review import PassageTools, HybridBinding
    from pipeline_v2.tests.test_m6_adaptive import source
    from pipeline_v2.m6 import AdaptiveConfig
    plan = json.loads((CONTROL/'cache/cm4-runs/selected10-evidencefix-20261213/cases/0001-024310/PLAN.json').read_bytes())
    profile = dict(plan['effective_controller'])
    profile.pop('transport', None)
    def no_remote():
        raise AssertionError('Offline replay forbids remote calls')
    frozen = ModalQwenTransport(CONTROL/profile['tokenizer_dir'], model_profile=profile, remote_factory=no_remote)
    def normalized(needs):
        return [{'spans':[a['span_bytes'] for a in n['resolved_anchors']],
                 'attribution':n['attribution'],'reason_code':n['reason_code'],
                 'retrieval_query':n['retrieval_query'],'revision':n.get('decision_revision'),
                 'refs':n['source_refs']} for n in needs]
    (ROOT/'cache').mkdir(exist_ok=True)
    results=[]
    for qid in ['024310.txt','053591.txt','016438.txt','038947.txt','028250.txt','006926.txt']:
        started=perf_counter()
        raw,nav=ref_source.load_verified_case_and_nav(CONTROL,qid)
        prepared=ref_source.prepare_source(raw,nav,qid,domain='existing_domain',granularity='flat_sentence')
        history_path=CONTROL/(ref_fixtures.HISTORICAL_SURVEY_SQLITE_DIRS[qid] if qid=='006926.txt' else ref_fixtures.HISTORICAL_CASE_DIRS[qid]+'/RESULT.json')
        history_before=sha256(history_path.read_bytes()).hexdigest()
        hist=ref_fixtures.load_historical_decisions_for_case(CONTROL,qid,prepared,include_sqlite_survey_only=qid=='006926.txt')
        history_after=sha256(history_path.read_bytes()).hexdigest()
        if history_before != history_after:
            raise RuntimeError('Historical evidence changed while reading: '+qid)
        responder=ref_fixtures.make_historical_responder(hist,tok,replay_mode='historical_decision',overflow_policy='hybrid',strict_no_fake_negatives=True)
        cfg=ref_planner.PlannerConfig(architecture='E',e_variant='E1_Compact',strategy='hybrid_planner',overlap_mode='on_demand',allow_same_unit_continuation=True)
        baseline,old=ref_study._run_sim(qid=qid,prep=prepared,tok=tok,cfg=cfg,responder=responder,checkpoint_dir=None)
        record={'query_case_id':qid,'data_tag':'HISTORICAL_SURVEY_SQLITE_ONLY' if qid=='006926.txt' else 'HISTORICAL_REPLAY',
                'source_sha256':sha256(raw).hexdigest(),'baseline':{k:baseline.get(k) for k in ['total_requests','input_tokens','output_tokens','accepted_needs_count','final_state','blocked_reason','actual_split_events','split_children_created','repair_requests','continuation_requests','unknown_requests']},
                'baseline_needs':normalized(old['accepted_needs'])}
        record['historical_input']={'path':str(history_path),'sha256':history_before}
        record['historical_needs']=[{'source_need_ref':n.source_need_ref,'stable_source_id':n.stable_source_id,'span_bytes':n.span_bytes,'decision_revision':n.decision_revision,'attribution':n.attribution,'reason_code':n.reason_code,'retrieval_query':n.retrieval_query} for n in hist['needs']]
        true_negative=union_intervals([s for d in hist.get('negative_decisions',[]) if getattr(d,'decision',None)=='no_search_needed' for s in d.settled_spans])
        record['historical_negative_union']=true_negative
        class ReplayTools(PassageTools):
            def verify_source(self,case,digest):
                if case==qid: return digest==self.a.source_hash
                return super().verify_source(case,digest)
        tools=ReplayTools()
        tools.a=source(qid,raw.decode('utf-8'))
        tools.query_paragraphs=tuple({'handle':r.get('paragraph_handle',r.get('handle',r.get('unit_id',''))),'span_bytes':r['span_bytes']} for r in nav['navigation'] if r.get('unit_kind')=='paragraph')
        tools.hybrid=HybridBinding(tools)
        raw_rows={qid:raw,'B_A':tools.b.text.encode(),'B_B':tools.c.text.encode()}
        with TemporaryDirectory(prefix='compact-survey-replay-',dir=ROOT/'cache') as directory:
            identity=RunIdentity('compact-survey-offline-'+qid[:-4],qid,sha256(raw).hexdigest(),'fixture-candidates','fixture-index','fixture-profile',profile['model'],'fixture-prompt','fixture-tools',frozen.tokenizer_fingerprint)
            engine=Engine(directory,identity=identity,tools=tools,count_tokens=lambda b:tok.count_raw_tokens(b.decode()),raw_reader=lambda c:raw_rows[c],config=AdaptiveConfig(channel='hybrid'),hybrid_search=tools.hybrid,gate_enabled=True,dual_search=DualSearch(lambda q,d:[0.0]*len(d)),selector=select_supported_cases,selector_fingerprint=selector_fingerprint(),survey_completion_policy=survey_policy.POLICY,source_query_contract=source_gate.QUERY_CONTRACT,compact_survey=compact.OPTION,query_source_context_policy='writer_source_v1',evidence_continuity_policy='paragraph_context_v1',survey_batch_locality='paragraph_v1',retrieval_policy='retrieval_query_plus_attributed_source_v3')
            engine.input_policy=SimpleNamespace(transport=frozen)
            engine._embedding_query_budget=tok.embedding_query_budget
            stop=None
            requests=[]
            for index in range(100):
                if engine.context().get('survey',{}).get('phase')!='survey': break
                try:
                    request=engine.prepare()
                    if request['status']!='ready':
                        stop=request;break
                    context=request['manifest']['context']
                    new_prep=compact._source(engine)
                    batch=compact._batch(new_prep,compact._tokenizer(engine),request['manifest']['compact_batch'],context['compact_survey'])
                    response=responder(batch,context['compact_survey'])
                    requests.append({'request_id':request['request_id'],'batch_id':batch.batch_id,'input_tokens':request['input_tokens'],'output_tokens':response['output_tokens'],'finish_reason':response['finish_reason']})
                    telemetry=ModelReply(response['raw_reply'],request['input_tokens'],response['output_tokens'],0.0)
                    engine.reply(request['request_id'],response['raw_reply'],telemetry=telemetry,transport_metadata={'backend':'offline_historical_fixture','submission_attempted':False,'finish_reason':response['finish_reason']})
                    engine.execute_pending()
                except (WorkflowPaused,Exception) as exc:
                    stop={'exception':type(exc).__name__,'detail':str(exc)};break
            context=engine.context()
            state=context.get('compact_survey',{})
            record['runtime']={'requests':requests,'usage':engine.state().usage(),'phase':context.get('survey',{}).get('phase'),'status':state.get('status'),'blocked_reason':state.get('blocked_reason'),'stop':stop,'readiness':survey_completion.snapshot(engine,context),'needs':normalized(state.get('accepted_needs',[])),'negative_union':state.get('negative_spans',[]),'attempts':state.get('attempts',[]),'split_events':state.get('split_events'),'split_children':state.get('split_children')}
        record['local_seconds']=round(perf_counter()-started,3)
        norm=lambda needs:sorted(json.dumps({k:v for k,v in n.items() if k!='revision'},sort_keys=True) for n in needs)
        record['comparison']={'per_need_source_refs_spans_attribution_reason_rq_equal':norm(record['baseline_needs'])==norm(record['runtime']['needs']),'negative_union_equal':true_negative==record['runtime']['negative_union'],'revision_note':'Historical decision revisions and new extraction revisions are retained separately; they belong to separate runs.'}
        results.append(record)
        (OUT/'REPLAY.json').write_text(json.dumps({'provider_calls':0,'helper_calls':0,'provider_cost_usd':0,'provider_latency_measured':False,'cases':results},indent=2),encoding='utf-8')
        print(json.dumps({'query_case_id':qid,'baseline_requests':baseline['total_requests'],'baseline_needs':baseline['accepted_needs_count'],'runtime_requests':len(requests),'runtime_needs':len(state.get('accepted_needs',[])),'runtime_phase':context.get('survey',{}).get('phase'),'stop':stop}),flush=True)

if __name__=='__main__':
    main()
