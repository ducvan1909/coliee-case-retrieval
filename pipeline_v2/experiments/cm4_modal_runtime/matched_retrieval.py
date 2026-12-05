"""Frozen-survey source-only/dual comparison; no controller or gold access.

Both arms retain pool50/top10. The pointwise reranker scores the union once
per source query; each arm consumes only scores for its own prepared passages.
"""
from contextlib import closing
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from time import perf_counter

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
from pipeline_v2.experiments.context_manager_v2 import source_gate
from pipeline_v2.experiments.context_manager_v2.reranker_protocol import (
    APP_NAME, MODEL, REVISION, INSTRUCTION, MAX_TOKENS, BATCH_SIZE)
from .compute import storage
from .compute.core import freeze
from .cloud_wave import CheckpointJournal
from .retrieval_policy import verify_accepted_reasons, REASON_SOURCE_POLICY, HISTORICAL_SOURCE_POLICY
from . import runtime_profile

VERSION = 'cm4-matched-retrieval-v1'
SOURCE_RUN = 'cpu-fresh-053591-20261201-01'
SOURCE_BUNDLE = '48db6ff83182ea36c05b844b112ed612c09998ca6ba32812b3c9654a48f8bce9'
SOURCE_REVIEW_SHA = 'c0e07daa885f282fa73848042f42726c69ef7b0eba62281a0a07ad41a4853777'
QUERY = '053591.txt'
PIN_FAILURE_CALL = 'fc-01M8XPND3K5H2JD9SQ20AKEK5B'


def _effective_limits(prior_admission=None):
    limits={k:{**runtime_profile.ALLOWANCE[k],
               'max_logical_items':runtime_profile.ALLOWANCE[k]['max_requests']}
            for k in ('embedding','reranker')}
    if prior_admission is not None:
        expected={'reservation':{'input_tokens':51,'logical_items':1},
                  'provider_spawn_proven_not_reached':True,
                  'predecessor_call_id':PIN_FAILURE_CALL}
        reservation=prior_admission.get('reservation',{})
        if (prior_admission!=expected or set(prior_admission)!=set(expected)
                or type(reservation.get('logical_items'))is not int
                or type(reservation.get('input_tokens'))is not int
                or prior_admission.get('provider_spawn_proven_not_reached')is not True):
            raise HarnessError('Exact pinned pre-spawn admission reservation required')
        limits['embedding']['max_requests']-=1
        limits['embedding']['max_logical_items']-=1
        limits['embedding']['max_input_tokens']-=51
    return limits


def _validate_limits(plan):
    expected=_effective_limits(plan.get('prior_admission'))
    # Equality alone accepts bool/float values equal to integer counters.
    if (plan.get('limits')!=expected or fingerprint(plan.get('limits'))!=fingerprint(expected)
            or type(plan.get('controller_requests'))is not int or plan['controller_requests']!=0
            or type(plan.get('pool_limit'))is not int or plan['pool_limit']!=50
            or type(plan.get('review_limit'))is not int or plan['review_limit']!=10):
        raise HarnessError('Matched effective allowance or cutoffs changed')


def frozen_survey(events, raw, query_case=QUERY):
    """Select the first actual closed survey, not a later gold-aware context."""
    prefix=[]
    for event in events:
        prefix.append(event)
        context=event.get('cm_context') or {}
        if context.get('survey',{}).get('phase')!='retrieval':
            continue
        normalized=verify_accepted_reasons(context,prefix)
        plan=freeze(normalized,query_case,raw,{},retrieval_policy=REASON_SOURCE_POLICY)
        if not plan['items']:
            raise HarnessError('Frozen survey has no current approved retrieval permits')
        return {'query_case':query_case,'source_sha256':sha256(raw).hexdigest(),
                'closure_seq':event.get('seq'),'context':normalized,
                'accepted_prefix_sha256':fingerprint(prefix),
                'original_context_sha256':fingerprint(context)}
    raise HarnessError('Historical checkpoint has no completed survey prefix')


def _load_plan(root,directory,manifest,*,prior_admission=None):
    from .bundle import verified_source_digest
    plan=storage.read(Path(directory)/'plan.json')
    if (plan.get('version')!=VERSION or plan['runtime_profile']!=runtime_profile.descriptor()
            or plan['code']!=manifest['code']):
        raise HarnessError('Matched plan/profile/source pins changed')
    _validate_execution_target(root,plan)
    _validate_limits(plan)
    if fingerprint(plan.get('prior_admission'))!=fingerprint(prior_admission):
        raise HarnessError('Matched saved prior admission differs from successor grant')
    for name,pin in plan['code'].items():
        if verified_source_digest(root,name,pin,manifest)!=pin:
            raise HarnessError('Matched runtime source drift: '+name)
    survey=storage.read(Path(directory)/'survey.json')
    if fingerprint(survey)!=plan['survey_sha256']:
        raise HarnessError('Matched frozen survey changed')
    if sha256((Path(root)/'data/task1_train_files_2026/cases'/plan['query_case']).read_bytes()).hexdigest()!=plan['source_hash']:
        raise HarnessError('Matched query source changed')
    return plan


def _execution_target(root):
    from .fresh_case import execution_target
    from .account_migration import validate_target
    target=execution_target(root)
    validate_target(root,target)
    return target


def _validate_execution_target(root,plan):
    target=_execution_target(root)
    if plan.get('execution_target')!=target:
        raise HarnessError('Matched execution target changed or is missing')
    for kind in ('embedding','reranker'):
        if plan['bindings'][kind]['function_id']!=target['function_ids'][kind]:
            raise HarnessError('Matched helper function target differs: '+kind)
    return target


def prepare_from_checkpoint(root,source_checkpoint_dir,workdir,manifest,*,source_restore_root=None,prior_admission=None):
    """Read an existing sealed original run. No provider execution or mutation."""
    from pipeline_v2.deployments.modal_cm4_runtime.checkpoints import Checkpoints
    from pipeline_v2.deployments.modal_cm4_runtime.delta_checkpoints import DeltaCheckpoints
    from .cache_bridge import fresh_compute_bindings
    root,workdir,source_checkpoint_dir=map(Path,(root,workdir,source_checkpoint_dir))
    if (workdir/'plan.json').exists():
        return _load_plan(root,workdir,manifest,prior_admission=prior_admission)
    limits=_effective_limits(prior_admission)
    paths=sorted((source_checkpoint_dir/'generations').glob('*.json'))
    if not paths:
        raise HarnessError('Missing original source checkpoint')
    tip=json.loads(paths[-1].read_bytes())
    binding={'bundle_sha256':SOURCE_BUNDLE,'run_id':SOURCE_RUN}
    if tip.get('binding')!=binding:
        raise HarnessError('Matched source checkpoint is not the pinned original run')
    destination=Path(source_restore_root) if source_restore_root else workdir.parent/'matched-source-restore'
    if destination.exists() and any(destination.iterdir()):
        raise HarnessError('Source restoration requires a new local destination')
    cls=DeltaCheckpoints if tip['version']=='cm4-cloud-checkpoint-delta-v1' else Checkpoints
    cp=cls(source_checkpoint_dir,{'work':destination/'work','m3_runtime':destination/'m3_runtime'},lambda:None,binding)
    restored=cp.restore()
    if restored is None:
        raise HarnessError('Original checkpoint restoration failed')
    terminal=destination/'work/terminal-review.json'
    if sha256(terminal.read_bytes()).hexdigest()!=SOURCE_REVIEW_SHA:
        raise HarnessError('Original completed source review differs from the pinned audit')
    ledger=destination/'work/native/session/events.sqlite3'
    with closing(sqlite3.connect(ledger.resolve().as_uri()+'?mode=ro',uri=True)) as db:
        events=[{'seq':n,**json.loads(body)} for n,body in db.execute('SELECT seq,record FROM events ORDER BY seq')]
    identity=next((e.get('config',{}).get('identity',{})
                   for e in events if e.get('kind')=='run_created'),{})
    if identity.get('query_id')!=QUERY:
        raise HarnessError('Historical source query identity differs')
    raw=(root/'data/task1_train_files_2026/cases'/QUERY).read_bytes()
    if identity.get('query_source_hash')!=sha256(raw).hexdigest():
        raise HarnessError('Historical source ledger/raw source hash differs')
    survey=frozen_survey(events,raw)
    legacy=json.loads((root/'cache/gw3/plan.json').read_bytes())
    bindings=fresh_compute_bindings(root,manifest,legacy)
    target=_execution_target(root)
    # The verified old template pins model/index configuration, not this account.
    for kind in ('embedding','reranker'):
        bindings[kind]['function_id']=target['function_ids'][kind]
    base=freeze(survey['context'],QUERY,raw,bindings,retrieval_policy=REASON_SOURCE_POLICY)
    plan={**base,'version':VERSION,'runtime_profile':runtime_profile.descriptor(),
          'execution_target':target,
          'survey_sha256':fingerprint(survey),'code':manifest['code'],
          'source_checkpoint':{'run_id':SOURCE_RUN,'binding':binding,'tip_sha256':sha256(paths[-1].read_bytes()).hexdigest()},
          'controller_requests':0,'pool_limit':50,'review_limit':10,
          'limits':limits}
    if prior_admission is not None:
        plan['prior_admission']=deepcopy(prior_admission)
    workdir.mkdir(parents=True,exist_ok=True)
    storage.write(workdir/'survey.json',survey)
    storage.write(workdir/'plan.json',plan)
    return plan


def prepare_pair(item,hybrids,raw_reader,fallback):
    from pipeline_v2.m6_hybrid import observation
    dual=DualSearch(lambda *_:None,fallback=fallback,pool_limit=50,review_limit=10)
    actions={'dual':deepcopy(item['action']),'source_only':deepcopy(item['action'])}
    need=actions['source_only']['args']['_m6_need']
    need['retrieval_policy']=HISTORICAL_SOURCE_POLICY
    for field in ('reason_query','reason_provenance','retrieval_branches'):
        need.pop(field,None)
    def branch(action):
        return observation(deepcopy(hybrids[action['args']['text']]),action['args']['_m6_need'])
    arms={name:dual.prepare(action,branch,raw_reader) for name,action in actions.items()}
    if arms['dual']['query']!=arms['source_only']['query'] or arms['dual']['query']!=item['query']:
        raise HarnessError('Matched arms must use the same locked-source rerank query')
    documents={}
    for name in ('source_only','dual'):
        prepared=arms[name]
        for passage,text in zip(prepared['passages'],prepared['documents']):
            ref=passage['hit_ref']
            if ref in documents and documents[ref]!=text:
                raise HarnessError('Shared rerank passage text differs')
            documents[ref]=text
    return {'arms':arms,'hit_refs':list(documents),'query':item['query'],'documents':list(documents.values())}


def finish_pair(prepared,scores):
    if len(scores)!=len(prepared['hit_refs']):
        raise HarnessError('Paired rerank score count differs')
    mapping=dict(zip(prepared['hit_refs'],scores))
    dual=DualSearch(lambda *_:None,pool_limit=50,review_limit=10)
    return {name:dual.finish(arm,[mapping[p['hit_ref']] for p in arm['passages']]).observation
            for name,arm in prepared['arms'].items()}


def execute_plan(plan,directory,session,raw_reader,fallback,embedding,reranker,journal,checkpoint,*,wait=None):
    """Bounded same-call engine, injectable transports only for offline tests."""
    from pipeline_v2.m6_hybrid import fuse_m6_channels
    directory=Path(directory);plan_sha=fingerprint(plan);start=perf_counter()
    if (directory/'result.json').exists():
        saved=storage.read(directory/'result.json')
        if saved.get('plan_sha256')!=plan_sha:raise HarnessError('Matched terminal binding differs')
        return saved
    for admission in journal.admissions():
        folder=journal.folder(admission['request_id'])
        if not (folder/'submission.json').exists():
            raise HarnessError('Existing matched admission lacks a call ID; no new dispatch')
        if (folder/'receipt.json').exists() and storage.read(folder/'receipt.json')['status']!='success':
            raise HarnessError('Invalid matched helper receipt; no new dispatch')
    def path(kind,key):return directory/kind/(key+'.json')
    def load(kind,key):
        value=storage.read(path(kind,key))
        if value['plan_sha256']!=plan_sha or value['key']!=key or value['kind']!=kind:
            raise HarnessError('Matched persisted stage identity differs')
        return value['value']
    def save(kind,key,value):
        storage.write(path(kind,key),{'plan_sha256':plan_sha,'kind':kind,'key':key,'value':value})
        checkpoint('matched_'+kind)
    queries={b['query_sha256']:b for item in plan['items'] for b in item['branches'].values()}
    rank_burst=[]
    for item in plan['items']:
        key=item['item_id']
        if path('results',key).exists():load('results',key);continue
        if path('prepared',key).exists():
            prepared=load('prepared',key)
            if not prepared['documents']:continue
            rankkey,payload,reservation=_rank_request(plan,prepared)
        else:
            rankkey=fingerprint(['prospective-matched-rank',key]);payload={'prospective':key}
            reservation={'reserved_tokens':MAX_TOKENS*50*3*(1+len(item['branches'])),'logical_items':1}
        rank_burst.append((rankkey,payload,reservation))
    journal.preflight('reranker',rank_burst)
    requests=[]
    for key,branch in queries.items():
        if path('hybrids',key).exists():load('hybrids',key);continue
        payload={'texts':[branch['query']],'kind':'query','binding':plan['bindings']['embedding']}
        rid=fingerprint(['matched-embedding',payload])
        requests.append((key,rid,payload,{'input_tokens':branch['input_tokens'],'logical_items':1}))
    journal.preflight('embedding',[(rid,payload,res) for _,rid,payload,res in requests])
    for _,rid,payload,res in requests:
        journal.submit(rid,'embedding',payload,res,embedding.submit)
    for key,rid,payload,_ in requests:
        raw=journal.collect(rid,embedding.resolve,lambda value,p=payload:embedding.validate(value,p),wait)
        submission=storage.read(journal.folder(rid)/'submission.json')
        rawpath=journal.folder(rid)/'raw.json'
        attestation={'texts':payload['texts'],'response':raw,'index':0,'request_id':rid,
                     'call_id':submission['call_id'],'raw_result_path':str(rawpath.resolve()),
                     'raw_result_sha256':storage.digest(rawpath)}
        lexical=session.prepare_lexical(payload['texts'][0],plan['query_case'],20)
        result=session.search_with_attested_query_vector(payload['texts'][0],plan['query_case'],attestation,limit=20,prepared=lexical)
        result['hits']=fuse_m6_channels(result['channels'],50)
        save('hybrids',key,result)
    results=[]
    for item in plan['items']:
        key=item['item_id']
        if path('results',key).exists():results.append(load('results',key));continue
        hybrids={b['query']:load('hybrids',b['query_sha256']) for b in item['branches'].values()}
        if path('prepared',key).exists():prepared=load('prepared',key)
        else:
            prepared=prepare_pair(item,hybrids,raw_reader,fallback)
            save('prepared',key,prepared)
        scores=[]
        if prepared['documents']:
            rid,payload,res=_rank_request(plan,prepared)
            journal.preflight('reranker',[(rid,payload,res)])
            journal.submit(rid,'reranker',payload,res,reranker.submit)
            response=journal.collect(rid,reranker.resolve,lambda value,p=payload:reranker.validate(value,p),wait)
            scores=response['scores']
        value={'item_id':key,'source_need_ref':item['source_need_ref'],
               'arms':finish_pair(prepared,scores),
               'channels':{name:hybrids[b['query']]['channels'] for name,b in item['branches'].items()},
               'shared_rerank_pairs':len(scores),'controller_requests':0}
        save('results',key,value);results.append(value)
    result={'version':VERSION,'status':'complete','plan_sha256':plan_sha,'query_case':plan['query_case'],
            'source_sha256':plan['source_hash'],'paired_queries':len(results),'queries':results,
            'usage':journal.usage(),'controller_requests':0,'new_controller_tokens':0,
            'scoring':'pointwise_union_once_then_each_arm_pool50_top10',
            'gold_loaded':False,'new_elapsed_seconds':perf_counter()-start}
    if plan.get('prior_admission'):
        result['prior_admission_preserved']=deepcopy(plan['prior_admission'])
        result['usage_scope']='current successor provider usage; prior pre-spawn admission reservation retained separately'
    storage.write(directory/'result.json',result)
    checkpoint('matched_complete')
    return result


def _rank_request(plan,prepared):
    key=fingerprint([APP_NAME,MODEL,REVISION,INSTRUCTION,MAX_TOKENS,BATCH_SIZE,
                     plan['bindings']['reranker']['function_id'],prepared['query'],prepared['documents']])
    payload={'request_id':key,'query':prepared['query'],'documents':prepared['documents'],
             'binding':plan['bindings']['reranker']}
    return key,payload,{'reserved_tokens':MAX_TOKENS*len(prepared['documents']),'logical_items':1}


def _target_providers(root,plan,profile,tokenizer):
    """Local pin validation and both handle checks precede paid admission."""
    from .compute.providers import ModalEmbedding,ModalRanking
    target=_validate_execution_target(root,plan)
    embedding=ModalEmbedding(profile,tokenizer,plan['bindings']['embedding']['implementation'],
        plan['bindings']['embedding']['function_id'],environment_name=target['environment'])
    ranking=ModalRanking(plan['bindings']['reranker']['function_id'],environment_name=target['environment'])
    embedding.handle()
    ranking.handle()
    return embedding,ranking


def run_comparison(root,workdir,checkpoint,manifest,*,prior_admission=None):
    from pipeline_v2.full_search.local_fast import FastAttestedSparseHybridSession
    from pipeline_v2.full_search.source_tools import SourceToolsSession
    from pipeline_v2.passages import PinnedTokenizer
    root,workdir=Path(root),Path(workdir)
    plan=_load_plan(root,workdir,manifest,prior_admission=prior_admission)
    if (workdir/'result.json').exists():
        result=storage.read(workdir/'result.json')
        if result['plan_sha256']!=fingerprint(plan):raise HarnessError('Matched terminal binding changed')
        return result
    journal=CheckpointJournal(workdir/'rpc',plan['limits'],checkpoint)
    # An unknown admission is checked by submit before any new provider dispatch.
    for admission in journal.admissions():
        if not (journal.folder(admission['request_id'])/'submission.json').exists():
            raise HarnessError('Matched helper admission has no same-call ID; never resend')
    with closing(FastAttestedSparseHybridSession(root)) as session, \
            closing(SourceToolsSession(root,snapshot=session.lexical)) as sources:
        snapshot={'full_manifest_sha256':session.lexical.binding['manifest.json'],
                  'sparse_manifest_sha256':session.lexical.index_binding['manifest.json'],
                  'embedding_fingerprint':session.fingerprint,'collection':session.manifest['collection']}
        if snapshot!=plan['bindings']['snapshot']:raise HarnessError('Matched retrieval snapshot changed')
        tokenizer=PinnedTokenizer(root,'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json')
        # Verify both account-bound handles before any journal admission. A local
        # hydration/pin failure must not become an uncertain provider attempt.
        embedding,ranking=_target_providers(root,plan,session.profile,tokenizer)
        def raw(case):return (root/'data/task1_train_files_2026/cases'/case).read_bytes()
        return execute_plan(plan,workdir,session,raw,
                            lambda case,text:sources.search_case(case,text,limit=2)['hits'],
                            embedding,ranking,journal,checkpoint)
