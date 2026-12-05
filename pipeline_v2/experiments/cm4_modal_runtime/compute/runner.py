"""Finite GPU waves: submit embeddings, overlap lexical CPU work, rank, seal hidden cache."""
from copy import deepcopy
from pathlib import Path
from time import perf_counter
from pipeline_v2.agent_harness import ToolResult
from pipeline_v2.agent_harness.contracts import HarnessError,fingerprint
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
from pipeline_v2.experiments.context_manager_v2.reranker_protocol import APP_NAME,MODEL,REVISION,INSTRUCTION,MAX_TOKENS,BATCH_SIZE
from .cache import HiddenCache
from .journal import RPCJournal
from . import storage


class PhaseLease:
    """Optional exclusive floor-zero policy hint; never a persistent warm lease or cancellation."""
    def __init__(self,update=None):self.update=update;self.events=[]
    def enter(self,name):
        self.events.append({'phase':name,'event':'enter','at':perf_counter()})
        if self.update:self.update(name,{'min_containers':0,'max_containers':1,'scaledown_window':2})
    def exit(self,name):
        try:
            if self.update:self.update(name,{'min_containers':0,'max_containers':1,'scaledown_window':2})
        finally:self.events.append({'phase':name,'event':'exit','at':perf_counter()})


def existing_result(cache,item):
    path=cache.path(item['item_id'])
    if not path.exists():return False
    value=storage.read(path)
    if value['item_id']!=item['item_id']or value['plan_sha256']!=cache.plan_hash or value['binding']!=item['binding']:
        raise HarnessError('Existing cache result binding differs')
    return True


def sample_items(items,count):
    if count is None:return items
    if type(count)is not int or count<1:raise HarnessError('Positive sample count required')
    ordered=sorted(items,key=lambda x:(x['input_tokens'],x['item_id']))
    return ([ordered[0],ordered[-1],*ordered[1:-1]][:count]if len(ordered)>1 else ordered)


class WaveRunner:
    def __init__(self,directory,plan,session,raw_reader,fallback,embedding,reranker,*,lease=None,wait=None):
        """Provider adapters expose submit(payload), resolve(callID), validate(raw, payload)."""
        self.directory=Path(directory);self.plan=plan;self.session=session;self.raw_reader=raw_reader
        self.fallback=fallback;self.embedding=embedding;self.reranker=reranker;self.wait=wait
        self.lease=lease or PhaseLease();self.cache=HiddenCache(directory,plan)
        self.journal=RPCJournal(self.directory/'rpc',plan['runtime']['limits'])
        self.dual=DualSearch(lambda *_:(_ for _ in ()).throw(HarnessError('No implicit reranker call')),
                             fallback=fallback,pool_limit=50)

    def run(self,*,count=None,batch_size=1):
        if type(batch_size)is not int or not 1<=batch_size<=4:raise HarnessError('Measured initial embedding batch bound is 1..4')
        requested=sample_items(self.plan['items'],count);selected={x['item_id']for x in requested}
        all_items=self.plan['items'];partitions=[all_items[n:n+batch_size]for n in range(0,len(all_items),batch_size)]
        # Partition is durable before any admission; changing batch size must not resend unknown inputs.
        storage.write(self.directory/'execution.json',{'plan_sha256':fingerprint(self.plan),'batch_size':batch_size,
            'partitions':[[x['item_id']for x in group]for group in partitions]})
        groups=[g for g in partitions if any(x['item_id']in selected and not existing_result(self.cache,x)for x in g)]
        items=[x for g in groups for x in g];errors={};lexical={};prepared={};embedding_groups=[]
        start=perf_counter();times={};run_index=len(list((self.directory/'runs').glob('*.json')))+1
        def fail(item,stage,exc):errors[item['item_id']]={'stage':stage,'error_type':type(exc).__name__,'message':str(exc)}
        phase=perf_counter()
        try:
            self.lease.enter('embedding')
            for group in groups:
                texts=[x['query']for x in group]
                payload={'texts':texts,'kind':'query','binding':self.plan['bindings']['embedding']}
                key=fingerprint(['embedding',payload]);reservation={'input_tokens':sum(x['input_tokens']for x in group),'logical_items':len(group)}
                try:
                    self.journal.submit(key,'embedding',payload,reservation,self.embedding.submit)
                    embedding_groups.append((group,key,payload))
                except Exception as exc:
                    for item in group:fail(item,'embedding_submit',exc)
            # CPU work is independent of query vectors and runs while all GPU calls are queued.
            for item in items:
                if item['item_id']in errors:continue
                try:
                    path=self.directory/'items'/item['item_id'][:16]/'lexical.json'
                    value=storage.read(path)if path.exists()else self.session.prepare_lexical(item['query'],self.plan['query_case'],20)
                    storage.write(path,value);lexical[item['item_id']]=value
                except Exception as exc:fail(item,'lexical',exc)
            for group,key,payload in embedding_groups:
                try:
                    raw=self.journal.collect(key,self.embedding.resolve,lambda raw:self.embedding.validate(raw,payload),self.wait)
                    rawpath=self.journal.folder(key)/'raw.json';sub=storage.read(self.journal.folder(key)/'submission.json')
                    for index,item in enumerate(group):
                        attestation={'texts':payload['texts'],'response':raw,'index':index,'request_id':key,
                                     'call_id':sub['call_id'],'raw_result_path':str(rawpath.resolve()),
                                     'raw_result_sha256':storage.digest(rawpath)}
                        storage.write(self.directory/'items'/item['item_id'][:16]/'vector.json',attestation)
                except Exception as exc:
                    for item in group:fail(item,'embedding_collect',exc)
        finally:self.lease.exit('embedding');times['embedding_wave_with_lexical_seconds']=perf_counter()-phase
        phase=perf_counter()
        for item in items:
            if item['item_id']in errors:continue
            try:
                base=self.directory/'items'/item['item_id'][:16];path=base/'prepared.json'
                if path.exists():value=storage.read(path)
                else:
                    attestation=storage.read(base/'vector.json')
                    result=self.session.search_with_attested_query_vector(item['query'],self.plan['query_case'],attestation,
                        limit=20,prepared=lexical[item['item_id']])
                    from pipeline_v2.m6_hybrid import fuse_m6_channels
                    result['hits']=fuse_m6_channels(result['channels'],50)
                    storage.write(base/'hybrid.json',result)
                    def branch(action):
                        if action['args']['text']!=item['query']:raise HarnessError('Unexpected query branch')
                        from pipeline_v2.m6_hybrid import observation
                        return observation(deepcopy(result),action['args']['_m6_need'])
                    value=self.dual.prepare(item['action'],branch,self.raw_reader)
                    storage.write(path,value)
                prepared[item['item_id']]=value
            except Exception as exc:fail(item,'dense_and_passages',exc)
        times['dense_cpu_seconds']=perf_counter()-phase
        requests=[];phase=perf_counter()
        try:
            self.lease.enter('reranker')
            for item in items:
                if item['item_id']in errors:continue
                try:
                    value=prepared[item['item_id']];query=value['query'];documents=value['documents']
                    if not documents:
                        self.cache.put(item['item_id'],self.dual.finish(value,[]));continue
                    key=fingerprint([APP_NAME,MODEL,REVISION,INSTRUCTION,MAX_TOKENS,BATCH_SIZE,
                        self.plan['runtime']['reranker_function_id'],query,documents])
                    payload={'request_id':key,'query':query,'documents':documents,
                             'binding':self.plan['bindings']['reranker']}
                    self.journal.submit(key,'reranker',payload,{'reserved_tokens':MAX_TOKENS*len(documents),'logical_items':1},self.reranker.submit)
                    requests.append((item,key,payload))
                except Exception as exc:fail(item,'reranker_submit',exc)
            for item,key,payload in requests:
                try:
                    raw=self.journal.collect(key,self.reranker.resolve,lambda raw,p=payload:self.reranker.validate(raw,p),self.wait)
                    self.cache.put(item['item_id'],self.dual.finish(prepared[item['item_id']],raw['scores']))
                except Exception as exc:fail(item,'reranker_collect',exc)
        finally:self.lease.exit('reranker');times['reranker_wave_seconds']=perf_counter()-phase
        result={'version':'cm4-wave-result-v1','requested_items':len(requested),'selected_items':len(items),'materialized':sum(self.cache.path(x['item_id']).exists()for x in requested),
            'errors':errors,'usage':self.journal.usage(),'timing':times,'elapsed_seconds':perf_counter()-start,
            'phase_events':self.lease.events,'semantic_mutations':0,'model_calls':0,'native_resume_authorized':False,
            'paid_unused_status':'Not yet reconciled with native action receipts; materialized is not delivered or consumed.',
            'limits':'Allocated/billable GPU seconds require provider resource-lifetime evidence. Overlapping per-call latency is not summed as wall time.'}
        storage.write(self.directory/'runs'/f'{run_index:04d}.json',result)
        return result
