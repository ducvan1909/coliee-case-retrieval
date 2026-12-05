"""Explicit native publish seam. Never repairs an interrupted action or calls a provider."""
from copy import deepcopy
from pipeline_v2.agent_harness.contracts import HarnessError
from .cache import CachedDualSearch


class CacheOnlyBackend:
    """Workflow capacity for cache hits, independent of the already-spent physical RPC budget."""
    def __init__(self,original,engine,cache):self.original,self.engine,self.cache=original,engine,cache
    def remaining(self):
        from pipeline_v2.experiments.context_manager_v2 import survey_policy
        context=self.engine.context();ready=[]
        for key,item in self.cache.items.items():
            permit=survey_policy.permit(context,item['source_need_ref'])
            if (permit is not None and permit['decision_fingerprint']==item['decision_fingerprint']
                    and self.cache.path(key).exists()):ready.append(item)
        return {'requests':len(ready),'input_tokens':sum(x['input_tokens']for x in ready)}
    def provider_remaining(self):return self.original.remaining()
    def usage(self):return self.original.usage()
    def close(self):return self.original.close()
    def search(self,*args,**kwargs):raise HarnessError('A hidden-cache miss requires a new bounded compute wave; no on-demand provider call')


def reconcile(cache,events):
    """Count consumed cache work from durable action receipts, never from RAM hit counts."""
    starts={e['action_id']:e for e in events if e['kind']=='action_started'}
    consumed=set();unknown=set()
    for event in events:
        if event['kind']!='action_result' or event.get('status')!='success':continue
        action=starts.get(event['action_id'],{}).get('action',{})
        if action.get('action')!='search_corpus':continue
        need=action.get('args',{}).get('_m6_need',{});key=need.get('source_gate_ref')
        for item_id,item in cache.items.items():
            if item['source_need_ref']!=key or not cache.path(item_id).exists():continue
            obs=(event.get('result')or{}).get('observation',{})
            from . import storage
            cached=storage.read(cache.path(item_id))['observation']
            if (need.get('source_need_id')==item['action']['args']['_m6_need']['source_need_id']
                    and obs.get('dual_retrieval')==cached.get('dual_retrieval')):consumed.add(item_id)
            else:unknown.add(item_id)
    materialized={key for key in cache.items if cache.path(key).exists()}
    return {'materialized':len(materialized),'consumed_from_matching_native_receipts':len(consumed),
            'materialized_not_yet_consumed':len(materialized-consumed),
            'ambiguous_receipt_matches':sorted(unknown-consumed),
            'limits':'Not-yet-consumed is not necessarily wasted; final unused cost requires terminal/revision accounting.'}


def install(engine,cache,bindings,raw_reader):
    """Only install in a NEW clean worker after its normal constructor/seed validation.

    The native Engine tool adapter retains _verify_search_permit before invoking
    dual_search, and consume remains in its existing successful action reducer.
    """
    state=engine.state()
    if state.in_flight or state.pending_action or state.active_action or state.final:
        raise HarnessError('Native state is not a clean publish boundary; no implicit recovery')
    if not callable(bindings)or bindings()!=cache.plan['bindings']:
        raise HarnessError('Native execution pins differ from hidden compute')
    if not engine.dual_search:raise HarnessError('Native citation DualSearch is required')
    if getattr(engine,'_gpu_wave_installed',False):raise HarnessError('Materialization already installed')
    if engine.harness.identity.query_id!=cache.plan['query_case']:
        raise HarnessError('Foreign native query')
    engine.dual_search=CachedDualSearch(engine.dual_search,cache,engine.context,raw_reader,bindings=bindings)
    backend=getattr(engine.harness,'hybrid_search',None)
    if backend is not None:engine.harness.hybrid_search=CacheOnlyBackend(backend,engine,cache)
    engine._gpu_wave_installed=True
    return engine.dual_search


def component_delta(cache):
    """Separate external helper accounting; callers must add exactly once, never per cache hit."""
    from .journal import RPCJournal
    journal=RPCJournal(cache.directory/'rpc',cache.plan['runtime']['limits']);usage=journal.usage()
    embedding=usage['embedding'];rank=usage['reranker']
    flags={field:bool(embedding['unknown_'+field+'_calls']or rank['unknown_'+field+'_calls'])
           for field in ('input','output','provider_time')}
    return {'components':deepcopy(usage),'known_input_tokens':embedding['known_input_tokens']+rank['known_input_tokens'],
            'known_output_tokens':embedding['known_output_tokens']+rank['known_output_tokens'],
            'remote_provider_seconds':embedding['provider_seconds']+rank['provider_seconds'],
            'unknown':flags,'ownership':'Charge once at materialization submission; publication is a zero-new-provider cache hit.'}
