"""Read-only acceptance of actual gw3 helper receipts; never replays an RPC or model call."""
from collections import Counter
from hashlib import sha256
import json
from math import isclose
from pathlib import Path

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.ledger import Ledger
from pipeline_v2.experiments.cm4_gpu_schedule import storage
from pipeline_v2.experiments.cm4_gpu_schedule.cache import HiddenCache
from pipeline_v2.experiments.cm4_gpu_schedule.cli import load,inventory
from pipeline_v2.experiments.cm4_gpu_schedule.core import action_binding
from pipeline_v2.experiments.cm4_gpu_schedule.journal import RPCJournal
from pipeline_v2.experiments.cm4_gpu_schedule.providers import ModalEmbedding,ModalRanking
from pipeline_v2.experiments.cm4_gpu_schedule.runner import sample_items
from pipeline_v2.experiments.context_manager_v2.citation_contract import reduce
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
from pipeline_v2.experiments.context_manager_v2.reranker_protocol import APP_NAME,MODEL,REVISION,INSTRUCTION,MAX_TOKENS,BATCH_SIZE
from pipeline_v2.full_search.query_attestation import attested_query_vector
from pipeline_v2.optimization_v2.common import implementation
from pipeline_v2.passages import PinnedTokenizer

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
RUN=ROOT/'cache/gw3'


def save(name,value):(OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def main():
    before=inventory(RUN);plan=load(RUN);result=storage.read(RUN/'runs/0001.json')
    partition=storage.read(RUN/'execution.json')
    assert partition['plan_sha256']==fingerprint(plan)and partition['batch_size']==1
    assert result['requested_items']==result['selected_items']==result['materialized']==4 and not result['errors']
    assert result['model_calls']==result['semantic_mutations']==0 and not result['native_resume_authorized']
    journal=RPCJournal(RUN/'rpc',plan['runtime']['limits']);usage=journal.usage();assert usage==result['usage']
    assert sum(x['physical_requests']for x in usage.values())==8
    for comp in usage.values():
        assert comp['completed']==comp['physical_requests']==comp['logical_items']==4
        assert not comp['invalid_calls']and not any(v for k,v in comp.items()if k.startswith('unknown_'))
    assert usage['embedding']['known_input_tokens']==usage['embedding']['reserved_input_tokens']==411
    assert usage['reranker']['known_input_tokens']==70930 and usage['reranker']['reserved_pair_tokens']==1884160
    tokenizer=PinnedTokenizer(ROOT,'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json')
    profile=plan['bindings']['embedding']['profile'];code=implementation()
    embedding=ModalEmbedding(profile,tokenizer,code,plan['runtime']['embedding_function_id'])
    ranking=ModalRanking(plan['runtime']['reranker_function_id'])
    call_rows=[];calls={};instances=set();padded=0;embedding_gpu=0.;rank_load=set()
    for admission in journal.admissions():
        key=admission['request_id'];folder=journal.folder(key)
        for name in ('admission.json','submission.json','raw.json','receipt.json'):storage.read(folder/name)
        submission=storage.read(folder/'submission.json');raw=storage.read(folder/'raw.json');receipt=storage.read(folder/'receipt.json')
        assert submission['request_id']==receipt['request_id']==key
        assert receipt['call_id']==submission['call_id']and receipt['status']=='success'
        assert receipt['raw_sha256']==storage.digest(folder/'raw.json')
        assert admission['payload_sha256']==fingerprint(admission['payload'])
        if admission['component']=='embedding':
            embedding.validate(raw,admission['payload']);instances.add(raw['descriptor']['instance_id'])
            embedding_gpu+=raw['gpu_model_pool_seconds']
        else:
            ranking.validate(raw,admission['payload']);padded+=raw['padded_input_tokens'];rank_load.add(raw['load_seconds'])
            assert raw['input_tokens']==sum(raw['pair_tokens'])
        row={'component':admission['component'],'request_id':key,'call_id':submission['call_id'],
             'submitted_at':submission['submitted_at'],'receipt_observed_at':submission['submitted_at']+receipt['observed_submission_to_receipt_seconds'],
             'observed_submission_to_receipt_seconds':receipt['observed_submission_to_receipt_seconds'],
             'input_tokens':raw['input_tokens'],'raw_sha256':receipt['raw_sha256'],
             'raw_artifact_path':str(folder/'raw.json')}
        call_rows.append(row);calls[key]=(admission,submission,raw,receipt)
    assert len(instances)==1 and padded==99625
    parent=Path(plan['runtime']['parent_run']);parent_spec=json.loads(next((parent/'jobs').glob('*/spec.json')).read_bytes())
    native=Path(parent_spec['job_dir']);events=Ledger(native/'session').read()
    assert len(events)==870 and events[-1]['kind']=='action_started'
    context=next(e['cm_context']for e in reversed(events)if e.get('cm_context'))
    assert reduce(context)=={'prediction':['004268.txt'],'unresolved_citation_decisions':61,'citation_decisions':69,'citation_contract':'citation_v1'}
    cache=HiddenCache(RUN,plan);dual=DualSearch(lambda *_:(_ for _ in ()).throw(AssertionError('Provider forbidden in audit')))
    def raw_reader(case):return (ROOT/'data/task1_train_files_2026/cases'/case).read_bytes()
    items=[];catalog_records={}
    for item in sample_items(plan['items'],4):
        base=RUN/'items'/item['item_id'][:16]
        lexical=storage.read(base/'lexical.json');attestation=storage.read(base/'vector.json')
        hybrid=storage.read(base/'hybrid.json');prepared=storage.read(base/'prepared.json');cached=storage.read(base/'result.json')
        assert lexical['query']==item['query']
        assert cached['item_id']==item['item_id']and cached['binding']==item['binding']
        assert hybrid['execution_mode']=='real_query'and hybrid['model_requests']==0
        assert hybrid['query_sha256']==sha256(item['query'].encode()).hexdigest()
        assert all(hybrid[k]==v for k,v in plan['bindings']['snapshot'].items())
        vector,proof=attested_query_vector(attestation,item['query'],profile,tokenizer,code)
        ekey=attestation['request_id'];assert ekey in calls and calls[ekey][0]['component']=='embedding'
        assert calls[ekey][1]['call_id']==attestation['call_id']
        assert calls[ekey][2]==attestation['response']and calls[ekey][0]['payload']['texts']==attestation['texts']
        assert proof['input_tokens']==item['input_tokens']
        rkey=fingerprint([APP_NAME,MODEL,REVISION,INSTRUCTION,MAX_TOKENS,BATCH_SIZE,
            plan['runtime']['reranker_function_id'],prepared['query'],prepared['documents']])
        assert rkey in calls and calls[rkey][0]['component']=='reranker'
        assert calls[rkey][0]['payload']['documents']==prepared['documents']
        reconstructed=dual.finish(prepared,calls[rkey][2]['scores'])
        assert reconstructed.observation==cached['observation']and list(reconstructed.candidates)==cached['candidates']
        published=cache.lookup(item['action'],context,raw_reader,plan['bindings'])
        assert published==reconstructed
        assert action_binding(item['action'])==item['binding']['action']
        scores=[row['score']for row in cached['observation']['hits']]
        assert scores==sorted(scores,reverse=True)
        for row,text in zip(prepared['passages'],prepared['documents'],strict=True):
            raw=raw_reader(row['case_id']);begin,end=row['span_bytes']
            assert sha256(raw).hexdigest()==row['source_hash']and raw[begin:end].decode('utf-8')==text
            for origin in row['origins']:
                ref=origin['open_ref'];assert ref['case_id']==row['case_id']and ref['source_hash']==row['source_hash']
            record=catalog_records.setdefault(row['hit_ref'],{**{k:row[k]for k in ('case_id','source_hash','span_bytes')},'uses':[]})
            record['uses'].append({'item_id':item['item_id'],'source_need_ref':item['source_need_ref'],'origins':row['origins']})
        items.append({'item_id':item['item_id'],'source_need_ref':item['source_need_ref'],
            'query_sha256':item['action']['args']['_m6_need']['source_query_sha256'],
            'query_input_tokens':item['input_tokens'],'embedding_request_id':ekey,'embedding_call_id':calls[ekey][1]['call_id'],
            'reranker_request_id':rkey,'reranker_call_id':calls[rkey][1]['call_id'],
            'passages':len(prepared['passages']),'candidate_hits':len(cached['candidates']),
            'result_sha256':storage.digest(base/'result.json'),'candidate_ids':cached['candidates']})
    assert len(items)==4
    assert isclose(sum(result['timing'].values()),result['elapsed_seconds'],abs_tol=.1)
    timing={'wall_seconds':result['elapsed_seconds'],'phase_wall_seconds':result['timing'],
            'embedding_instance_ids':sorted(instances),'embedding_gpu_model_pool_seconds':embedding_gpu,
            'embedding_remote_seconds':usage['embedding']['provider_seconds'],
            'reranker_inference_seconds':usage['reranker']['provider_seconds'],'rerank_load_metadata_values':sorted(rank_load),
            'container_lifetime_seconds':None,'billable_gpu_seconds':None,
            'reranker_single_container':'AG log report; raw receipts have no instance_id, equal load metadata alone is not an independent count.',
            'initial_queue_latency_exact_seconds':None,
            'limits':'Stage and observed receipt waits include queue/startup/RPC/polling/CPU. They are not billable GPU or pure queue time.'}
    for comp in ('embedding','reranker'):
        rows=[x for x in call_rows if x['component']==comp]
        timing[comp+'_first_submit_to_first_receipt_seconds']=min(x['receipt_observed_at']for x in rows)-min(x['submitted_at']for x in rows)
        timing[comp+'_submission_spread_seconds']=max(x['submitted_at']for x in rows)-min(x['submitted_at']for x in rows)
    floor=json.loads((ROOT/'pipeline_v2/reviews/cm4_citation_completion_interrupted_20261129/audit.json').read_bytes())['campaign']
    campaign={'known_input_tokens':floor['known_cost_floor']['input_tokens']+71341,
        'known_output_tokens':floor['known_cost_floor']['output_tokens'],
        'charged_controller_slots':floor['charged_controller_slots'],'charged_embedding_slots':floor['charged_embedding_slots']+4,
        'charged_reranker_slots':floor['charged_rerank_slots']+4,
        'old_unknown_controller_submissions':1,'old_unknown_embedding_attempts':1,'fresh_unknown_calls':0,
        'fresh_input_tokens':71341,'fresh_output_tokens':0,'remaining_child_allowance':{'controller':1109,'embedding':23,'reranker':24},
        'historical_sequential_component_latency_ms':floor['known_cost_floor']['component_latency_ms'],
        'new_wave_latency_reported_separately':True,'complete_cost_known':False}
    assert campaign['known_input_tokens']==1622433 and campaign['known_output_tokens']==41336
    old=json.loads((ROOT/'pipeline_v2/reviews/cm4_gpu_wave_scalerfix_20261129/failed_run_hashes.json').read_bytes())
    for name,h in old.items():assert storage.digest(ROOT/'cache/gw2'/name)==h
    assert not list((ROOT/'cache/gw2').glob('rpc/calls/*/admission.json'))
    assert inventory(RUN)==before
    audit={'status':'PASS_ACTUAL_GPU_WAVE_PROTOCOL_CACHE','new_codex_provider_calls':0,
        'fresh_physical_rpc':8,'controller_calls':0,'raw_json_seals_checked':32,'item_json_seals_checked':20,
        'materialized_items':4,'embedding_container_reuse_confirmed':True,'items':items,'calls':call_rows,
        'usage':usage,'timing':timing,'campaign':campaign,'parent_events':870,'parent_decisions':69,
        'parent_active_unknown_retained':True,'native_model_exposure_added':False,'native_resume_authorized':False,
        'namespace_unchanged_during_audit':True,'gw2_original_files_unchanged':True,
        'speed_acceptance':'Lifecycle reuse observed. End-to-end wall remains dominated by helper service allocation/wait; no paired speedup or billing improvement established.',
        'gold_opened':False}
    save('audit.json',audit);save('run_hashes.json',before);save('source_provenance.json',catalog_records)
    print(json.dumps({k:audit[k]for k in ('status','fresh_physical_rpc','materialized_items','campaign','timing')},ensure_ascii=False))


if __name__=='__main__':main()
