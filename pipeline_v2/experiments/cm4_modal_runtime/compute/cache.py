"""Hidden compute cache. Lookup never consumes a permit or creates delivered evidence."""
from copy import deepcopy
from pathlib import Path
from pipeline_v2.agent_harness.contracts import HarnessError,ToolResult,fingerprint
from pipeline_v2.experiments.context_manager_v2 import survey_policy
from .core import canonical_action,action_binding
from . import storage


class HiddenCache:
    def __init__(self,directory,plan):
        self.directory=Path(directory);self.plan=deepcopy(plan)
        self.items={x['item_id']:x for x in plan['items']}
        self.plan_hash=fingerprint(plan)

    def path(self,item_id):
        if item_id not in self.items:raise HarnessError('Foreign materialization item')
        return self.directory/'items'/item_id[:16]/'result.json'

    def put(self,item_id,result):
        if not isinstance(result,ToolResult)or result.excerpts or result.source_requests:
            raise HarnessError('Hidden retrieval result must not inject delivered source records')
        item=self.items[item_id]
        if result.observation.get('query_case')!=self.plan['query_case']:
            raise HarnessError('Cached result query mismatch')
        need=result.observation.get('m6_source_need',{})
        candidate_action={'action':'search_corpus','args':{**item['action']['args'],'_m6_need':need}}
        if action_binding(candidate_action)!=item['binding']['action']:
            raise HarnessError('Cached result source need/query binding mismatch')
        hits=result.observation.get('hits',[])
        if list(result.candidates)!=list(dict.fromkeys(row['case_id']for row in hits)):
            raise HarnessError('Cached candidate order differs from ranked hits')
        value={'item_id':item_id,'plan_sha256':self.plan_hash,'binding':item['binding'],
               'observation':result.observation,'candidates':list(result.candidates)}
        storage.write(self.path(item_id),value)

    def lookup(self,action,current_context,raw_reader,bindings=None):
        if action.get('action')!='search_corpus':return None
        if bindings is not None and bindings!=self.plan['bindings']:
            raise HarnessError('Current corpus/index/model/protocol pins differ from materialization')
        key=action.get('args',{}).get('_m6_need',{}).get('source_gate_ref')
        item=next((x for x in self.items.values()if x['source_need_ref']==key),None)
        if item is None or not self.path(item['item_id']).exists():return None
        permit=survey_policy.permit(current_context,key)
        if permit is None or permit['decision_fingerprint']!=item['decision_fingerprint']:return None
        current=canonical_action(current_context,key,self.plan['query_case'],raw_reader(self.plan['query_case']),
            retrieval_policy=self.plan.get('retrieval_policy','locked_source_v1'))
        if self.plan.get('retrieval_policy'):
            from ..retrieval_policy import proof_field
            proof=proof_field(self.plan['retrieval_policy'])
            expected=item['binding']
            n=current['args']['_m6_need']
            if (n.get(proof)!=expected.get(proof)
                    or n.get('retrieval_branches')!=expected.get('retrieval_branches')):
                raise HarnessError('Current reason or branch binding differs')
        if action_binding(current)!=item['binding']['action']or action_binding(action)!=action_binding(current):return None
        value=storage.read(self.path(item['item_id']))
        if value['plan_sha256']!=self.plan_hash or value['binding']!=item['binding']or value['item_id']!=item['item_id']:
            raise HarnessError('Cache item binding drift')
        observation=deepcopy(value['observation'])
        from hashlib import sha256
        for row in observation.get('dual_retrieval',{}).get('scored_passages',[]):
            raw=raw_reader(row['case_id']);span=row['span_bytes']
            if sha256(raw).hexdigest()!=row['source_hash']or not 0<=span[0]<span[1]<=len(raw):
                raise HarnessError('Materialized candidate source drift')
        # Native action owns its current need metadata and action IDs; cache owns compute provenance.
        observation['m6_source_need']=deepcopy(action['args']['_m6_need'])
        return ToolResult(observation,candidates=tuple(value['candidates']))


class CachedDualSearch:
    """Install AFTER native permit gate, never as a replacement for that gate."""
    def __init__(self,original,cache,context,raw_reader,*,bindings=None,miss='error'):
        if miss not in ('error','on_demand'):raise HarnessError('Explicit cache miss policy required')
        if not callable(bindings):raise HarnessError('Current execution binding callback required')
        self.original,self.cache,self.context,self.raw_reader,self.miss=original,cache,context,raw_reader,miss
        self.bindings=bindings
        self.hits=0

    def __call__(self,action,execute_branch,raw_reader):
        result=self.cache.lookup(action,self.context(),self.raw_reader,self.bindings())
        if result is not None:self.hits+=1;return result
        if self.miss=='on_demand':return self.original(action,execute_branch,raw_reader)
        raise HarnessError('No current materialized result; schedule a new bounded wave before publication')
