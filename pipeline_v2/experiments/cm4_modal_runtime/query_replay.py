"""Regenerate queries for one sealed survey without reselecting its sources.

The imported paid receipt prefix remains unchanged. A separate, validated event
records host-carried source choices and actual new query-generation receipts.
"""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import shutil

from pipeline_v2.agent_harness.contracts import HarnessError,encode,fingerprint
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.checkpoint_tracking import database_written
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot
from pipeline_v2.experiments.context_manager_v2 import source_gate,survey_policy
from .bundle import read_json,digest,contained,verified_source_digest
from .compute import storage
from . import fresh_case

VERSION='cm4-frozen-query-replay-v1'
EVENT='frozen_survey_queries_replayed'
TARGET='cpu-query-replay-053591-20261204-01'
SOURCE_RUN='cpu-fresh-053591-query-token448-20261204-01'
SOURCE_BUNDLE='ea28fe3a43c24dc8d0895d52b9fbc187394a528f488679cb28e417843b76ef48'
SOURCE_HEAD='f0eda8ce8d6591063c1474fa86238f9462cbce957a8e0d4b0b6805d67a9ae461'
SOURCE_ORDINAL=358
SOURCE_CONTRACT_SHA='26904fcbaadb610d978bf7d9bb39a8ca113a90f77306d68814d6d8bafe1b9a3d'
SOURCE_SUFFIX_SHA='60a0a34b2478d229b4f6c8e1a1a2f49cf8d401b2d44a7295ea8f9cb7973d461c'
SOURCE_CONTEXT_SHA='fa26c1addc30c562ae86b0aa4e22b7e66359fc09fa87c7ee727d8f6290470f91'
SOURCE_EVENTS_SHA='322d1e8d51a7c6014774bbdabb486c37c89a9c20b767314bb923e0bbcf5a7019'
OLD_GRANT='independent-experiment:source-attribution-retrieval-query-token-budget-v2:'+fresh_case.QUERY+':'+fresh_case.QUERY_SHA
GENERATION_CAP=21
REVIEW_CAP=1059
SOURCE_BASELINE=29
HISTORICAL_COST={'input_tokens':2155721,'output_tokens':32913}
ORIGIN='frozen_source_query_regeneration'


def require(ok,message):
    if not ok:raise HarnessError('Query replay: '+message)


def source_choice(row):
    """Original choices, including original query-bearing requested_args."""
    return {k:deepcopy(v) for k,v in row.items() if k not in (
        'source_query_contract','retrieval_query','retrieval_query_budget','group_revision','query_regeneration')}


def inspect_source(root,source_work,source_manifest_path,contract=None):
    root,work=Path(root),Path(source_work)
    require(contract is not None and fingerprint(contract)==SOURCE_CONTRACT_SHA,'exact source contract required')
    require(digest(source_manifest_path)==SOURCE_BUNDLE,'original sealed manifest differs')
    manifest=read_json(source_manifest_path);spec=read_json(work/'cloud-spec.json')
    require(spec['version']=='cm4-independent-fresh-case-v5' and spec['manifest_sha256']==SOURCE_BUNDLE
        and spec['code']==manifest['code'],'original source spec differs')
    require(digest(work/'cloud-spec.json')==contract['source_files']['cloud-spec.json']['sha256'],'source spec seal differs')
    events=Ledger(work/'native/session').read();state=RunState(events)
    require(len(events)==117 and fingerprint(events)==contract['source_events_sha256']
        and fingerprint(events[1:])==SOURCE_SUFFIX_SHA,'original successful prefix differs')
    require(not(state.final or state.in_flight or state.pending_action or state.active_action),'source prefix is not clean')
    require(state.usage()==contract['source_controller_usage'] and state.usage()['requests']==SOURCE_BASELINE,
        'original controller usage differs')
    snap=RuntimeSnapshot(Ledger(work/'native/session')).sync();context=deepcopy(snap.context)
    require(fingerprint(context)==SOURCE_CONTEXT_SHA,'frozen source choices differ')
    require(context['survey']['phase']=='retrieval' and len(context['survey']['closures'])==1
        and not context['survey']['consumed'],'source is not first closed unused survey')
    needs=context['source_gate'];approved=[r for r in needs.values()if r['status']=='approved']
    require(len(needs)==54 and len(approved)==GENERATION_CAP,'exact frozen needs required')
    require(all(not r.get('group_members') and not r.get('a_supports') for r in needs.values()),'unexpected source grouping/supports')
    raw=(root/'data/task1_train_files_2026/cases'/fresh_case.QUERY).read_bytes()
    require(sha256(raw).hexdigest()==fresh_case.QUERY_SHA,'source bytes differ')
    from .retrieval_policy import verify_accepted_queries
    verify_accepted_queries(context,events)
    for request in state.requests.values():
        path=contained(work/'native/session',request['cm_manifest_path']);frozen=read_json(path)
        require(fingerprint(frozen)==request['cm_manifest_sha256']
            and frozen['payload_sha256']==sha256(request['payload'].encode()).hexdigest(), 'source request manifest differs')
    return {'contract':deepcopy(contract),'spec':spec,'events':events,'context':context,
        'usage':state.usage(),'state':state,'manifest':manifest,'raw':raw}


def _spec(root,manifest,manifest_sha,workdir,part,authorized):
    value=fresh_case._build(Path(root),manifest,manifest_sha,Path(workdir),authorized)
    value.pop('fresh_case')
    caps=value['controller_budget']
    caps.update(max_requests=SOURCE_BASELINE+REVIEW_CAP,max_actions=SOURCE_BASELINE+REVIEW_CAP,
        max_input_tokens=caps['max_input_tokens']-GENERATION_CAP*8500,
        max_total_tokens=caps['max_total_tokens']-GENERATION_CAP*(8500+1024))
    value['settings']['budget']=deepcopy(caps)
    value.update(version=VERSION,query_replay=deepcopy(part),fresh_case_restart=False,
        inherited_parent_state=True,old_cache_live_consumer_enabled=False)
    value['campaign'].update(version=VERSION,remaining_child_allowance={
        'controller':REVIEW_CAP,'embedding':46,'reranker':24})
    return value


def make_spec(root,manifest_path,workdir,part,*,authorized=False):
    require(set(part)=={'contract','source_work','source_manifest_path'},'closed replay source part required')
    inspect_source(root,part['source_work'],part['source_manifest_path'],part['contract'])
    return _spec(root,read_json(manifest_path),digest(manifest_path),workdir,part,bool(authorized))


def validate_spec(spec,manifest,root,workdir,*,allow_execution=False):
    require(spec.get('version')==VERSION and type(spec.get('allow_provider_execution'))is bool
        and (not allow_execution or spec['allow_provider_execution']),'execution authorization differs')
    part=spec.get('query_replay',{})
    require(set(part)=={'contract','source_work','source_manifest_path'},'closed source part required')
    inspect_source(root,part['source_work'],part['source_manifest_path'],part['contract'])
    expected=_spec(root,manifest,spec['manifest_sha256'],workdir,part,spec['allow_provider_execution'])
    require(fingerprint(spec)==fingerprint(expected),'replay source/config/budget differs')
    for name,pin in manifest['code'].items():require(verified_source_digest(root,name,pin,manifest)==pin,'current code pin differs: '+name)
    return spec


def prepare(root,manifest,workdir,part,checkpoint=lambda _:None,*,authorized=False,
            configuration=None,structured_outputs_policy=None, query_source_context_policy="legacy"):
    from .query_replay_generation import packet,transport
    proof=inspect_source(root,part['source_work'],part['source_manifest_path'],part['contract'])
    snapshot=None
    if configuration is not None:
        from pipeline_v2.configuration import validate_snapshot
        from .configured import target_of
        snapshot=validate_snapshot(configuration)
        require(all(snapshot['target']['function_ids'].values()),'configured query generation needs bound targets')
        require(isinstance(structured_outputs_policy,dict)
            and set(structured_outputs_policy)=={'config','xgrammar_version','deployment_source_sha256'}
            and structured_outputs_policy['config']==snapshot['models']['controller']['structured_outputs']
            and structured_outputs_policy['deployment_source_sha256']==manifest['code'].get(
                'pipeline_v2/deployments/configured_controller/app.py'),
            'configured query generation needs its own witnessed decoder/source policy')
    elif structured_outputs_policy is not None:
        require(False,'decoder policy cannot retarget a historical generation plan')
    raw=proof['raw'];items=[];tx=transport(root,snapshot)
    for key,row in proof['context']['source_gate'].items():
        if row['status']!='approved':continue
        scope=row['paragraph']['paragraph_span_bytes'];left,right=scope
        item={'id':key,'source_decision_sha256':fingerprint(row),'source_choice_sha256':fingerprint(source_choice(row)),
            'proposition':deepcopy(row['proposition']),'a_supports':deepcopy(row.get('a_supports',[])),
            'raw_context':{'case_id':fresh_case.QUERY,'source_hash':fresh_case.QUERY_SHA,
                'span_bytes':list(scope),'text':raw[left:right].decode('utf-8')}}
        body,spec=packet(item,tx);item.update(generation_packet=body,generation_spec=spec);items.append(item)
    plan={'version':VERSION,'source_contract_sha256':SOURCE_CONTRACT_SHA,'source_events_sha256':part['contract']['source_events_sha256'],
        'source_raw_text':raw.decode('utf-8'),
        'source_context_sha256':SOURCE_CONTEXT_SHA,'items':items,'code':deepcopy(manifest['code']),
        'execution_target':target_of(snapshot)if snapshot is not None else fresh_case.execution_target(root),'generation_cap':GENERATION_CAP,
        'expected_structured_outputs_policy':deepcopy(structured_outputs_policy if snapshot is not None
            else proof['spec']['expected_structured_outputs_policy']),
        'review_cap':REVIEW_CAP,'source_baseline':SOURCE_BASELINE,'gold_loaded':False}
    if snapshot is not None:plan['configuration']=snapshot
    if query_source_context_policy != 'legacy':
        from pipeline_v2.experiments.context_manager_v2.shared_query_source_context import POLICY
        require(query_source_context_policy == POLICY, 'Unknown writer source context policy')
        plan['query_source_context_policy'] = POLICY
    path=Path(workdir)/'query-replay-plan.json'
    if path.exists():require(storage.read(path)==plan,'sealed regeneration plan changed')
    else:storage.write(path,plan);checkpoint('query_replay_plan_frozen')
    return plan


def run_generations(root,manifest,workdir,part,checkpoint,*,configuration=None,
                    structured_outputs_policy=None,query_source_context_policy="legacy",**hooks):
    from .query_replay_generation import run
    plan=prepare(root,manifest,workdir,part,checkpoint,authorized=True,
        configuration=configuration,structured_outputs_policy=structured_outputs_policy,
        query_source_context_policy=query_source_context_policy)
    return run(root,workdir,plan,checkpoint,**hooks)


def generation_usage(workdir):
    from .query_replay_generation import usage
    return usage(Path(workdir)/'query-generation')


def _generation_proof(generated):
    return {key:{k:deepcopy(v) for k,v in row.items() if k not in ('raw','receipt','admission','submission')}
            for key,row in generated.items()}


def derived_context(before,generations,embedding_binding):
    context=deepcopy(before);oldclosure=context['survey']['closures'][0]
    for key,row in context['source_gate'].items():
        row['source_query_contract']=source_gate.QUERY_CONTRACT
        if row['status']=='approved':
            generation=generations[key]
            row['retrieval_query']=generation['retrieval_query']
            if 'query_source_context' in generation:
                row['query_source_context'] = deepcopy(generation['query_source_context'])
            row['retrieval_query_budget']=source_gate.validate_query_budget(row['retrieval_query'])
            row['query_regeneration']={**_generation_proof({key:generation})[key],
                'origin':ORIGIN,'source_contract_sha256':SOURCE_CONTRACT_SHA,
                'original_decision_sha256':fingerprint(before['source_gate'][key]),
                'source_choice_sha256':fingerprint(source_choice(before['source_gate'][key])),
                'original_source_closure_id':oldclosure['closure_id']}
    survey_policy.refresh_revisions(context)
    survey=context['survey'];survey.update(phase='survey',completion=None,closures=[],consumed={},
        source_query_contract=source_gate.QUERY_CONTRACT)
    entries={key:{'decision':deepcopy(row),'decision_fingerprint':survey_policy.decision_identity(row),
        'query_text':source_gate.query_text(row),'query_sha256':sha256(source_gate.query_text(row).encode()).hexdigest()}
        for key,row in context['source_gate'].items()if row['status']=='approved'}
    closure={'action_id':'host-query-replay-'+fingerprint(_generation_proof(generations))[:24],
        'survey_revision':survey['revision'],'reason':'Host replay of frozen source choices with separately generated queries; not a new source assessment.',
        'permits':entries,'coverage':deepcopy(oldclosure['coverage']),
        'source_gate':deepcopy(context['source_gate']),'anchor_drafts':deepcopy(context.get('anchor_drafts',{})),
        'embedding_binding':embedding_binding}
    closure['closure_id']='survey-closure-'+fingerprint(closure)[:24]
    survey.update(phase='retrieval',completion=closure['closure_id'],closures=[closure])
    return context


def validate_import_event(event,before=None):
    from .query_replay_generation import validate_complete
    require(event.get('kind')==EVENT and event.get('seq')==118,'replay event boundary differs')
    proof=event.get('query_replay_import',{})
    require(set(proof)=={'version','source_contract_sha256','source_suffix_sha256','before_context_sha256',
        'plan','generations','embedding_binding'} and proof['version']==VERSION
        and proof['source_contract_sha256']==SOURCE_CONTRACT_SHA
        and proof['source_suffix_sha256']==SOURCE_SUFFIX_SHA
        and proof['before_context_sha256']==SOURCE_CONTEXT_SHA,'import proof differs')
    source=before if before is not None else event.get('source_context')
    require(source is not None and fingerprint(source)==SOURCE_CONTEXT_SHA,'source choices changed')
    validate_complete(proof['plan'],proof['generations'])
    require({i['id']for i in proof['plan']['items']}=={k for k,r in source['source_gate'].items()if r['status']=='approved'},'regenerated needs differ')
    for item in proof['plan']['items']:
        original=source['source_gate'][item['id']]
        require(item['source_decision_sha256']==fingerprint(original)
            and item['source_choice_sha256']==fingerprint(source_choice(original))
            and item['proposition']==original['proposition'] and item['a_supports']==original.get('a_supports',[]),
            'regeneration source choice changed')
        require(item['raw_context']['span_bytes']==original['paragraph']['paragraph_span_bytes'],
            'regeneration context scope changed')
    expected=derived_context(source,proof['generations'],proof['embedding_binding'])
    require(event.get('cm_context')==expected,'derived query/source/closure changed')
    return proof


def validate_import_state(state,event):
    validate_import_event(event)
    require(state.last_event_seq==117 and state.usage()['requests']==SOURCE_BASELINE
        and state.usage()['actions']==SOURCE_BASELINE and not(state.final or state.in_flight or state.pending_action or state.active_action),
        'import is not at the original clean prefix')
    spec=state.config.get('cm23',{}).get('run_binding',{}).get('cloud_spec',{})
    require(spec.get('version')==VERSION and fingerprint(spec.get('query_replay',{}).get('contract'))==SOURCE_CONTRACT_SHA,
        'import not authorized by replay run config')
    plan=event['query_replay_import']['plan']
    require(plan['code']==spec.get('code') and plan['execution_target']==spec.get('execution_target')
        and plan['expected_structured_outputs_policy']==spec.get('expected_structured_outputs_policy'),
        'import generation plan differs from current code/provider/decoder pins')


def validate_import_context(runtime,event):
    require(len(runtime.events)==117 and fingerprint(runtime.events[1:])==SOURCE_SUFFIX_SHA,'imported receipt suffix changed')
    validate_import_event(event,runtime.context)


def seed_engine(engine,root,manifest,part,workdir):
    from .query_replay_generation import load_complete
    proof=inspect_source(root,part['source_work'],part['source_manifest_path'],part['contract'])
    plan=prepare(root,manifest,workdir,part)
    generations=load_complete(workdir,plan)
    ledger=engine.harness.ledger;rows=ledger.read()
    require(len(rows)in(1,117,118) and rows[0]['initial_result']==proof['events'][0]['initial_result']
        and rows[0]['full_query']==proof['events'][0]['full_query'],'fresh matching replay child required')
    if len(rows)>1:require(rows[1:117]==proof['events'][1:],'partial imported paid prefix differs')
    from .live_checkpoint import _copy_tree
    _copy_tree(Path(part['source_work'])/'native/session/manifests',ledger.path/'manifests')
    context=derived_context(proof['context'],generations,survey_policy.embedding_binding(engine))
    imported={'kind':EVENT,'seq':118,'source_context':proof['context'],'cm_context':context,
        'query_replay_import':{'version':VERSION,'source_contract_sha256':SOURCE_CONTRACT_SHA,
            'source_suffix_sha256':SOURCE_SUFFIX_SHA,'before_context_sha256':SOURCE_CONTEXT_SHA,
            'plan':plan,'generations':generations,'embedding_binding':survey_policy.embedding_binding(engine)}}
    validate_import_event(imported,proof['context'])
    if len(rows)==118:
        validate_import_event(rows[-1],proof['context'])
        require(rows[-1]['cm_context']==context,'existing replay import differs')
    else:
        from datetime import datetime,timezone
        imported['at_utc']=datetime.now(timezone.utc).isoformat()
        addition=([*proof['events'][1:],imported]if len(rows)==1 else[imported])
        with ledger.writer()as db:
            with db:
                db.execute('BEGIN IMMEDIATE')
                db.executemany('INSERT INTO events(seq,record) VALUES (?,?)',[
                    (e['seq'],encode({k:v for k,v in e.items()if k!='seq'}))for e in addition])
            database_written(db)
    engine._runtime.invalidate();require(engine.state().usage()==proof['usage'],'import changed paid usage')
    return {'imported_event_count':117,'replay_import_event_seq':118,'source_run_id':SOURCE_RUN,
        'controller_baseline':deepcopy(proof['usage']),'generated_queries':GENERATION_CAP,
        'source_choice_sha256':fingerprint({k:source_choice(v)for k,v in proof['context']['source_gate'].items()}),
        'old_cache_imported':False,'old_review_imported':False}
