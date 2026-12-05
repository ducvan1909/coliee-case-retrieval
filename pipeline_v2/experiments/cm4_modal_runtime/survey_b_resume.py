"""Closed, append-only continuation of the failed survey B request 13.

This module verifies persisted data only; it never calls a provider or changes
the original source tree. Request 13 is already received and must not be sent.
"""
from copy import deepcopy
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import re
import sqlite3

from pipeline_v2.agent_harness.contracts import HarnessError, encode, fingerprint
from pipeline_v2.agent_harness.ledger import Ledger, RunState
from pipeline_v2.checkpoint_tracking import database_written, file_written
from .bundle import contained, digest, read_json, write_once
from . import fresh_case as fresh, survey_ab

VERSION='cm4-survey-b-resume-v1'
CONTRACT_VERSION='cm4-survey-b-source-v2'
REPAIR_VERSION='cm4-survey-packet-context-repair-v1'
REPAIR_KIND='survey_packet_context_repaired'
SOURCE_RUN='cpu-survey-053591-B-20261201-01'
SOURCE_CALL='fc-01M8RGJBZ7Q3Y9VA8BMD2VTJYP'
SOURCE_BUNDLE_SHA='adb4c2465cf4a340f922b0b21af3ecdd6e065617b90700c1cd5b3563fa0431b3'
SOURCE_RESULT_SHA='2ab79514634987ba402ccaf6fd592d7bccb6fab13878f65d5effe89e97d69fb9'
REQUEST_ID='91eb9324d81cdc8f9940ac9e4a0f578181746736b290dcae58da56fe8cc67bef'
TARGET='cpu-survey-053591-B-resume-20261201-01'
REMAINING_REQUESTS=1096
CONTROLLER_CAPS={'max_requests':1109,'max_actions':1109,'max_retries':0,
    'max_input_tokens':9804672,'max_total_tokens':11026256,
    'max_payload_tokens':8500,'max_output_tokens':1024}
EMBEDDING_CAPS={'max_requests':23,'max_input_tokens':261360}
RERANKER_CAPS={'max_requests':24,'max_reserved_tokens':74842112}
_CONTRACT_KEYS={'version','source_run_id','source_call_id','source_manifest_sha256','source_result_sha256',
    'query_id','query_source_sha256','target_run_id','source_tip','source_owner','source_grant',
    'source_db_sha256','source_prefix_sha256','source_suffix_sha256','source_event_count',
    'source_spec_sha256','source_files','source_usage','repair'}
_SQLITE_STORES={'native/session/events.sqlite3':('events','seq','record'),
    'native/embedding_events.sqlite3':('events','id','body')}
SQLITE_IDENTITY_VERSION='cm4-survey-source-logical-sqlite-v1'


def _require(condition,message):
    if not condition:raise HarnessError(message)


def _hash(value):
    return isinstance(value,str) and re.fullmatch('[0-9a-f]{64}',value) is not None


def run_binding(contract):
    validate_contract(contract)
    return {'version':VERSION,'source_contract':deepcopy(contract)}


def validate_contract(contract):
    _require(isinstance(contract,dict) and set(contract)==_CONTRACT_KEYS,'Closed survey resume source contract required')
    pinned={'version':CONTRACT_VERSION,'source_run_id':SOURCE_RUN,'source_call_id':SOURCE_CALL,
        'source_manifest_sha256':SOURCE_BUNDLE_SHA,'source_result_sha256':SOURCE_RESULT_SHA,
        'query_id':fresh.QUERY,'query_source_sha256':fresh.QUERY_SHA,'target_run_id':TARGET}
    _require(all(contract.get(k)==v for k,v in pinned.items()),'Survey resume source identity differs')
    tip=contract['source_tip']
    _require(isinstance(tip,dict) and set(tip)=={'ordinal','sha256'} and type(tip['ordinal'])is int
        and tip['ordinal']>0 and _hash(tip['sha256']),'Stable sealed source tip required')
    for key in ('source_db_sha256','source_prefix_sha256','source_suffix_sha256','source_spec_sha256'):
        _require(_hash(contract[key]),'Invalid survey source hash: '+key)
    _require(type(contract['source_event_count'])is int and contract['source_event_count']>1,'Source event count required')
    owner=contract['source_owner']
    _require(isinstance(owner,dict) and set(owner)=={'run_id','bundle_id','stage','nonce'}
        and owner['run_id']==SOURCE_RUN and owner['bundle_id']==SOURCE_BUNDLE_SHA[:24]
        and owner['stage']=='fresh-case' and isinstance(owner['nonce'],str)
        and re.fullmatch('[0-9a-f]{32}',owner['nonce']) is not None,'Exact parent B owner required')
    grant=contract['source_grant']
    expected={'version':survey_ab.VERSION,'run_id':SOURCE_RUN,'manifest_sha256':SOURCE_BUNDLE_SHA,
        'survey_ab':survey_ab.contract('B'),'independent_case':True,'imported_events':0,'owner':owner,
        'controller_requests':1109,'embedding_requests':23,'reranker_requests':24}
    _require(encode(grant)==encode(expected),'Exact original B grant required')
    usage=contract['source_usage']
    for key,value in {'requests':13,'actions':12,'retries':0,'charged_input_tokens':79473,
            'charged_output_tokens':2222,'reported_input_tokens':79473,'reported_output_tokens':2222,
            'unknown_receipts':0,'unknown_input_token_requests':0,'unknown_output_token_requests':0}.items():
        _require(type(usage.get(key))is int and usage[key]==value,'Source usage differs: '+key)
    repair=contract['repair']
    keys={'version','request_id','admission_sha256','receipt_sha256','manifest_sha256',
          'manifest_fingerprint','payload_sha256','schema_sha256','raw_reply_sha256',
          'before_context_sha256','after_context_sha256','pending_before_sha256','repair_id'}
    _require(isinstance(repair,dict) and set(repair)==keys and repair['version']==REPAIR_VERSION
        and repair['request_id']==REQUEST_ID,'Closed pinned repair required')
    _require(all(_hash(repair[k]) for k in keys-{'version','request_id'}),'Repair hashes required')
    expected_id=fingerprint([REPAIR_VERSION,SOURCE_RUN,tip,contract['source_prefix_sha256'],
        {k:v for k,v in repair.items() if k!='repair_id'}])
    _require(repair['repair_id']==expected_id,'Repair identity differs')
    _require(isinstance(contract['source_files'],dict) and contract['source_files'],'Source files inventory required')
    for name,row in contract['source_files'].items():
        # contained performs lexical and resolved path checks again at use.
        _require(isinstance(name,str) and not Path(name).is_absolute()
            and '..'not in name.replace('\\','/').split('/') and '\\'not in name,'Unsafe source inventory name')
        _require(isinstance(row,dict) and set(row)=={'sha256','bytes'} and _hash(row['sha256'])
            and type(row['bytes'])is int and row['bytes']>=0,'Invalid source inventory row')
    return contract


def normalized_context(context):
    from pipeline_v2.experiments.context_manager_v2.engine import Engine
    value=deepcopy(context)
    Engine._sync_missing(value)
    return value


def validate_repair_state(state,event):
    """Replay's counter/receipt gate; context itself is checked by RuntimeSnapshot."""
    binding=(state.config or {}).get('cm23',{}).get('run_binding')
    _require(isinstance(binding,dict) and set(binding)=={'version','source_contract'}
        and binding['version']==VERSION,'Repair lacks child run-header binding')
    contract=validate_contract(binding['source_contract']);repair=contract['repair']
    _require(not set(event)-{'seq','kind','at_utc','repair','cm_auto_query_view'},'Unexpected repair event field')
    _require(event.get('kind')==REPAIR_KIND and event.get('repair')==repair
        and event.get('cm_auto_query_view')=={'survey_packet_pending':[]},'Repair must only clear packet pending')
    _require(not getattr(state,'survey_packet_repairs',{}),'Duplicate survey packet repair')
    _require(state.last_event_seq==contract['source_event_count']
        and event.get('seq')==contract['source_event_count']+1,'Repair source boundary differs')
    _require(not state.final and not state.in_flight and not state.active_action and state.pending_action
        and state.pending_action.get('request_id')==REQUEST_ID and REQUEST_ID not in state.action_request_ids,
        'Repair requires the received pending request13, never an active or completed action')
    _require(state.usage()==contract['source_usage'],'Repair source usage changed')
    admission=state.requests.get(REQUEST_ID);receipt=state.receipts.get(REQUEST_ID)
    _require(admission and receipt and receipt is state.last_receipt and receipt is state.pending_action
        and receipt.get('status')=='success' and receipt.get('received_response')is True
        and receipt.get('schema_validation')=='passed' and not receipt.get('error')
        and not receipt.get('telemetry_error') and receipt.get('action',{}).get('action')=='assess_source_needs',
        'Pinned successful assessment receipt required')
    _require(fingerprint(admission)==repair['admission_sha256']
        and fingerprint(receipt)==repair['receipt_sha256']
        and admission.get('cm_manifest_sha256')==repair['manifest_fingerprint']
        and sha256(admission['payload'].encode()).hexdigest()==repair['payload_sha256']
        and fingerprint(receipt.get('raw_model_reply'))==repair['raw_reply_sha256'],
        'Repair original admission or receipt changed')
    return contract


def validate_repair_context(runtime,event):
    binding=(runtime.state.config or {}).get('cm23',{}).get('run_binding')
    _require(isinstance(binding,dict) and binding.get('version')==VERSION,'Repair context lacks child binding')
    contract=validate_contract(binding['source_contract'])
    _require(event.get('repair')==contract['repair'] and event.get('cm_auto_query_view')=={'survey_packet_pending':[]}
        and not set(event)-{'seq','kind','at_utc','repair','cm_auto_query_view'},'Repair context event differs')
    _require(len(runtime.events)==contract['source_event_count']
        and fingerprint(list(runtime.events)[1:])==contract['source_suffix_sha256'],
        'Child imported prefix differs')
    before=normalized_context(runtime.context)
    _require(fingerprint(before)==contract['repair']['before_context_sha256']
        and fingerprint(before.get('survey_packet_pending'))==contract['repair']['pending_before_sha256'],
        'Repair before-context differs')
    after={**before,'survey_packet_pending':[]}
    _require(fingerprint(after)==contract['repair']['after_context_sha256'],'Repair after-context differs')


def logical_sqlite_identity(path,relative):
    """Portable identity of exactly the two checkpoint append stores.

    SHA and bytes describe canonical UTF-8 JSON, not the reconstructed SQLite
    file. The document binds version, store path/table/columns, ordered explicit
    SQL schema and every ordered (integer key, typed raw payload) pair. BLOBs are
    hexadecimal bytes; TEXT stays literal text. Header writer version, page
    layout and change counters are physical provenance, never logical identity.
    Checkpoint chain/blob seals and full parsed event-prefix hashes remain
    separate required source checks; no payload or schema normalization occurs.
    """
    _require(relative in _SQLITE_STORES,'Only the two pinned SQLite stores have portable identity')
    table,key,column=_SQLITE_STORES[relative]
    path=Path(path).resolve()
    with closing(sqlite3.connect(path.as_uri()+'?mode=ro',uri=True))as db:
        try:
            db.execute('BEGIN')
            _require(db.execute('PRAGMA quick_check').fetchall()==[('ok',)],'Source SQLite integrity check failed')
            schema=db.execute("SELECT type,name,tbl_name,sql FROM sqlite_master WHERE sql IS NOT NULL "
                "AND name NOT LIKE 'sqlite_%' ORDER BY type,name").fetchall()
            rows=db.execute(f'SELECT {key},{column} FROM {table} ORDER BY {key}').fetchall()
        finally:
            db.rollback()
    _require([n for n,_ in rows]==list(range(1,len(rows)+1)),'Source SQL sequence is missing or duplicated')
    packed=[]
    for n,value in rows:
        _require(type(n)is int and isinstance(value,(bytes,str)),'Source SQL payload type changed')
        packed.append([n,{'blob_hex':value.hex()}if isinstance(value,bytes)else{'text':value}])
    raw=encode({'version':SQLITE_IDENTITY_VERSION,'store':relative,'table':table,'id_column':key,
        'payload_column':column,'schema':schema,'rows':packed})
    return {'sha256':sha256(raw).hexdigest(),'bytes':len(raw)}


def _inventory(work):
    names={'cloud-spec.json','native/session/events.sqlite3'}
    for base in ('native/session/manifests','native/raw_requests','effects','helper-rpc','waves'):
        folder=work/base
        if folder.exists():
            for path in folder.rglob('*'):
                _require(not path.is_symlink(),'Source symlink forbidden')
                if path.is_file():names.add(path.relative_to(work).as_posix())
    if (work/'helper-allowance.json').exists():names.add('helper-allowance.json')
    if (work/'native/embedding_events.sqlite3').exists():names.add('native/embedding_events.sqlite3')
    return {name:(logical_sqlite_identity(contained(work,name),name)if name in _SQLITE_STORES else
        {'sha256':digest(contained(work,name)),'bytes':contained(work,name).stat().st_size})for name in sorted(names)}


def _inspect(root,source_work,source_manifest_path):
    from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot
    from pipeline_v2.experiments.context_manager_v2 import survey_policy
    from pipeline_v2.experiments.cm4_modal_runtime.compute.journal import RPCJournal
    from jsonschema import Draft202012Validator
    root,work=Path(root).resolve(),Path(source_work).resolve()
    _require(digest(source_manifest_path)==SOURCE_BUNDLE_SHA,'Original B manifest differs')
    source_manifest=read_json(source_manifest_path)
    spec=read_json(contained(work,'cloud-spec.json'))
    _require(spec.get('query_id')==fresh.QUERY and spec.get('manifest_sha256')==SOURCE_BUNDLE_SHA
        and spec.get('survey_ab')==survey_ab.contract('B') and spec.get('fresh_case')==fresh.contract(),
        'Original B spec differs')
    from . import historical_fresh_case
    template=historical_fresh_case._build(root,source_manifest,SOURCE_BUNDLE_SHA,work,True,survey_arm='B')
    for key in ('settings','options','model_pin','expected_snapshot','expected_sources',
            'expected_structured_outputs_policy','execution_target','code','blocked_queries',
            'fresh_case_restart','inherited_parent_state','old_cache_live_consumer_enabled'):
        _require(spec.get(key)==template.get(key),'Original B behavior differs: '+key)
    _require(spec.get('controller_budget')==CONTROLLER_CAPS and spec.get('embedding_budget')==EMBEDDING_CAPS
        and spec.get('reranker_budget')==RERANKER_CAPS,'Original finite caps differ')
    raw=contained(root,'data/task1_train_files_2026/cases/'+fresh.QUERY).read_bytes()
    _require(len(raw)==fresh.QUERY_BYTES and sha256(raw).hexdigest()==fresh.QUERY_SHA,'Query source differs')
    ledger=Ledger(work/'native/session');events=ledger.read();state=RunState(events)
    _require(events and events[0]['kind']=='run_created','Source ledger lacks header')
    _require(not state.final and not state.in_flight and not state.active_action and state.pending_action
        and state.pending_action['request_id']==REQUEST_ID and REQUEST_ID not in state.action_request_ids,
        'Source is not the pending request13 boundary')
    usage=state.usage()
    for key,value in {'requests':13,'actions':12,'retries':0,'charged_input_tokens':79473,
            'charged_output_tokens':2222,'reported_input_tokens':79473,'reported_output_tokens':2222,
            'unknown_receipts':0,'unknown_input_token_requests':0,'unknown_output_token_requests':0}.items():
        _require(usage.get(key)==value,'Source usage differs: '+key)
    receipt=state.pending_action;admission=state.requests[REQUEST_ID]
    _require(receipt is state.last_receipt and receipt['status']=='success' and receipt['received_response']is True
        and receipt.get('schema_validation')=='passed' and not receipt.get('error')
        and receipt['action']['action']=='assess_source_needs','Source receipt is not successful assessment')
    for prior in state.requests.values():
        original=read_json(contained(work/'native/session',prior['cm_manifest_path']))
        _require(fingerprint(original)==prior['cm_manifest_sha256']
            and original['payload_sha256']==sha256(prior['payload'].encode()).hexdigest()
            and original['schema_sha256']==fingerprint(original['schema'])
            and original['excerpts_sha256']==fingerprint(prior['excerpts']),
            'An original request manifest is missing or changed')
    relative=admission['cm_manifest_path']
    manifest_path=contained(work/'native/session',relative);frozen=read_json(manifest_path)
    _require(fingerprint(frozen)==admission['cm_manifest_sha256']
        and frozen['payload_sha256']==sha256(admission['payload'].encode()).hexdigest()
        and frozen['schema_sha256']==fingerprint(frozen['schema'])
        and frozen['excerpts_sha256']==fingerprint(admission['excerpts']),'Original frozen request binding differs')
    raw_reply=receipt.get('raw_model_reply')
    wire=json.loads(raw_reply) if isinstance(raw_reply,str) else raw_reply
    _require(isinstance(wire,dict) and Draft202012Validator(frozen['schema']).is_valid(wire),
        'Original raw reply does not match original wire schema')
    runtime=RuntimeSnapshot(ledger).sync();before=normalized_context(runtime.context);after=frozen['context']
    differences=sorted(k for k in set(before)|set(after) if before.get(k)!=after.get(k))
    _require(differences==['survey_packet_pending'] and after.get('survey_packet_pending')==[]
        and isinstance(before.get('survey_packet_pending'),list) and len(before['survey_packet_pending'])==2,
        'Source context differs beyond the exact pending-packet clear')
    _require(before['survey']['phase']=='survey' and not before['survey'].get('completion'),
        'Source phase unexpectedly closed')
    paragraphs=[{'handle':p['paragraph_handle'],'span_bytes':p['paragraph_span_bytes']}
        for p in frozen['dispatch_m6']['a_paragraphs'].values()]
    # Each old peer must be fully assessed; original B has no skipped/parked work.
    assessed=survey_policy.assessed(before,fresh.QUERY_SHA)
    _require(not before['survey'].get('skipped') and not before['survey'].get('deferred_regions'),
        'Source packet cannot be cleared through skip/park in this closed recovery')
    _require(all(not survey_policy.subtract([w['logical_scope']],assessed)
        for w in before['survey_packet_pending']),'Old pending peer is not settled')
    effects=[];receipts_by_call={}
    for row in state.receipts.values():
        call=(row.get('transport_metadata')or{}).get('call_id')
        _require(isinstance(call,str) and call and call not in receipts_by_call,'Missing/duplicate source provider call ID')
        receipts_by_call[call]=row
    final_provider=None
    for attempt_path in sorted((work/'effects').glob('*/attempt.json')):
        folder=attempt_path.parent;attempt=read_json(attempt_path)
        _require(attempt.get('component')=='controller','Source has unexpected helper effect')
        submitted=read_json(folder/'submission.json');returned=read_json(folder/'returned.json')
        _require(isinstance(submitted.get('call_id'),str) and returned.get('raw_sha256')==digest(folder/'raw.json'),
            'Unresolved or altered source provider effect')
        provider=read_json(folder/'raw.json');matched=receipts_by_call.pop(submitted['call_id'],None)
        _require(matched and provider.get('input_tokens')==matched['input_tokens']
            and provider.get('output_tokens')==matched['output_tokens']
            and provider.get('finish_reason')=='stop' and provider.get('text')==matched.get('raw_model_reply'),
            'Provider effect does not bind to the original receipt text/usage')
        if matched['request_id']==REQUEST_ID:final_provider=provider
        effects.append(folder.name)
    _require(len(effects)==13 and not receipts_by_call,'Expected exactly 13 completed source controller effects')
    capture=work/'native/raw_requests'/REQUEST_ID
    captured={}
    for name in ('attempt.json','submission.json','provider_result.json'):
        path=capture/name
        _require(read_json(path.with_name(path.name+'.sha256.json')).get('sha256')==digest(path),
            'Raw request13 capture seal differs')
        captured[name]=read_json(path)
    _require(captured['provider_result.json']==final_provider
        and captured['attempt.json'].get('request_id')==REQUEST_ID
        and captured['attempt.json'].get('payload_sha256')==frozen['payload_sha256']
        and captured['attempt.json'].get('schema_sha256')==frozen['schema_sha256']
        and captured['submission.json'].get('call_id')==(receipt.get('transport_metadata')or{}).get('call_id'),
        'Raw capture is not bound to the received frozen request13')
    _require(not any(p.is_file()for p in (work/'helper-rpc/calls').rglob('*')),
        'Source helper admission, reservation or orphan receipt exists')
    _require(not list((work/'waves').glob('*/plan.json')),'Source helper wave exists')
    embedding_path=work/'native/embedding_events.sqlite3'
    if embedding_path.exists():
        with sqlite3.connect(embedding_path.resolve().as_uri()+'?mode=ro',uri=True)as db:
            _require(db.execute('SELECT COUNT(*) FROM events').fetchone()[0]==0,
                'Source native embedding/search journal is not empty')
    _require(all(r['case_id']==fresh.QUERY and r['source_hash']==fresh.QUERY_SHA
        and raw[r['span_bytes'][0]:r['span_bytes'][1]].decode()==r['text'] for r in state.catalog.values()),
        'Source evidence differs or candidate work was imported')
    return {'events':events,'usage':usage,'before_context':before,'after_context':after,
        'source_received_refs':sorted(state.delivered),'source_catalog_sha256':fingerprint(state.catalog),
        'manifest':frozen,'manifest_path':str(manifest_path),'admission':admission,'receipt':receipt,
        'source_spec':spec,'effects':effects,'source_files':_inventory(work)}


def build_contract(root,source_work,source_manifest_path,*,source_tip,source_owner,source_grant):
    work=Path(source_work).resolve();proof=_inspect(root,work,source_manifest_path)
    repair={'version':REPAIR_VERSION,'request_id':REQUEST_ID,
        'admission_sha256':fingerprint(proof['admission']),'receipt_sha256':fingerprint(proof['receipt']),
        'manifest_sha256':digest(proof['manifest_path']),'manifest_fingerprint':fingerprint(proof['manifest']),
        'payload_sha256':proof['manifest']['payload_sha256'],'schema_sha256':proof['manifest']['schema_sha256'],
        'raw_reply_sha256':fingerprint(proof['receipt'].get('raw_model_reply')),
        'before_context_sha256':fingerprint(proof['before_context']),
        'after_context_sha256':fingerprint(proof['after_context']),
        'pending_before_sha256':fingerprint(proof['before_context']['survey_packet_pending'])}
    value={'version':CONTRACT_VERSION,'source_run_id':SOURCE_RUN,'source_call_id':SOURCE_CALL,
        'source_manifest_sha256':SOURCE_BUNDLE_SHA,'source_result_sha256':SOURCE_RESULT_SHA,
        'query_id':fresh.QUERY,'query_source_sha256':fresh.QUERY_SHA,'target_run_id':TARGET,
        'source_tip':deepcopy(source_tip),'source_owner':deepcopy(source_owner),'source_grant':deepcopy(source_grant),
        'source_db_sha256':logical_sqlite_identity(work/'native/session/events.sqlite3',
            'native/session/events.sqlite3')['sha256'],
        'source_prefix_sha256':fingerprint(proof['events']),'source_suffix_sha256':fingerprint(proof['events'][1:]),
        'source_event_count':len(proof['events']),'source_spec_sha256':digest(work/'cloud-spec.json'),
        'source_files':proof['source_files'],'source_usage':proof['usage'],'repair':repair}
    repair['repair_id']=fingerprint([REPAIR_VERSION,SOURCE_RUN,source_tip,value['source_prefix_sha256'],repair])
    validate_contract(value)
    return value


def inspect_source(root,source_work,source_manifest_path,contract):
    validate_contract(contract)
    expected=build_contract(root,source_work,source_manifest_path,source_tip=contract['source_tip'],
        source_owner=contract['source_owner'],source_grant=contract['source_grant'])
    _require(encode(expected)==encode(contract),'Survey source changed after contract was pinned')
    proof=_inspect(root,source_work,source_manifest_path)
    proof.update(contract=deepcopy(contract),source_prefix_sha256=contract['source_prefix_sha256'],
        repair=deepcopy(contract['repair']),provider_calls=0)
    return proof


def make_spec(root,manifest_path,workdir,source_work,contract,*,authorized=False,source_manifest_path=None):
    root,work=Path(root).resolve(),Path(workdir).resolve()
    source_manifest_path=Path(source_manifest_path or Path(source_work).parent/'source-manifest.json').resolve()
    proof=inspect_source(root,source_work,source_manifest_path,contract)
    value=deepcopy(proof['source_spec'])
    for key in ('fresh_case','survey_ab','continuation','migration','recovery','account_migration','pre_effect','clean_boundary'):
        value.pop(key,None)
    value.update(version=VERSION,data_root=str(root),workdir=str(work),job_dir=str(work/'native'),
        manifest_sha256=digest(manifest_path),code=read_json(manifest_path)['code'],
        allow_provider_execution=bool(authorized),fresh_case_restart=False,inherited_parent_state=True,
        old_cache_live_consumer_enabled=False,
        survey_b_resume={'source_work':str(Path(source_work).resolve()),
            'source_manifest_path':str(source_manifest_path),'contract':deepcopy(contract)})
    return value


def validate_spec(spec,manifest,root,workdir,*,allow_execution=False):
    _require(spec.get('version')==VERSION and type(spec.get('allow_provider_execution'))is bool
        and (not allow_execution or spec['allow_provider_execution']),'Survey resume provider authorization differs')
    info=spec.get('survey_b_resume',{})
    _require(set(info)=={'source_work','source_manifest_path','contract'},'Closed resume spec info required')
    proof=inspect_source(root,info['source_work'],info['source_manifest_path'],info['contract'])
    expected=deepcopy(proof['source_spec'])
    for key in ('fresh_case','survey_ab','continuation','migration','recovery','account_migration','pre_effect','clean_boundary'):
        expected.pop(key,None)
    expected.update(version=VERSION,data_root=str(Path(root).resolve()),workdir=str(Path(workdir).resolve()),
        job_dir=str(Path(workdir).resolve()/'native'),manifest_sha256=spec['manifest_sha256'],code=manifest['code'],
        allow_provider_execution=spec['allow_provider_execution'],fresh_case_restart=False,inherited_parent_state=True,
        old_cache_live_consumer_enabled=False,survey_b_resume=deepcopy(info))
    _require(encode(expected)==encode(spec),'Survey resume changed source behavior or budget')
    for name,pin in manifest['code'].items():
        _require(digest(contained(root,name))==pin,'Current resume code pin differs: '+name)
    fresh.execution_target(root)
    return spec


def seed_engine(engine,root,manifest,source_work,contract,*,source_manifest_path=None):
    source_work=Path(source_work).resolve()
    source_manifest_path=Path(source_manifest_path or source_work.parent/'source-manifest.json')
    proof=inspect_source(root,source_work,source_manifest_path,contract)
    _require(engine.harness.config.get('cm23',{}).get('run_binding')==run_binding(contract),
        'Child engine lacks source-contract run binding')
    ledger=engine.harness.ledger;source=proof['events'];count=len(source);rows=ledger.read()
    _require(rows and rows[0]['kind']=='run_created','Child constructor header missing')
    marker=ledger.path/'survey-b-resume-started.json'
    binding={'version':VERSION,'source_contract_sha256':fingerprint(contract),
        'source_prefix_sha256':fingerprint(source),'child_header_sha256':fingerprint(rows[0])}
    if marker.exists():_require(read_json(marker)==binding,'Child import identity differs')
    else:
        _require(len(rows)==1 and all(rows[0][k]==source[0][k] for k in ('initial_result','full_query')),
            'Child initial evidence differs or already has unmarked work')
        write_once(marker,binding)
    for name in contract['source_files']:
        if not name.startswith('native/session/manifests/'):continue
        relative=name[len('native/session/'):]
        origin=contained(source_work,name);target=contained(ledger.path,relative)
        if target.exists():_require(digest(target)==digest(origin),'Imported original manifest differs')
        else:
            target.parent.mkdir(parents=True,exist_ok=True)
            with target.open('xb') as stream:stream.write(origin.read_bytes())
            file_written(target)
    if len(rows)==1:
        with ledger.writer() as db:
            with db:
                db.execute('BEGIN IMMEDIATE')
                db.executemany('INSERT INTO events(seq,record) VALUES (?,?)',
                    [(e['seq'],encode({k:v for k,v in e.items() if k!='seq'})) for e in source[1:]])
            database_written(db)
        engine._runtime.invalidate();rows=ledger.read()
    _require(rows[1:count]==source[1:],'Child imported source prefix differs')
    if len(rows)==count:
        _require(engine.context()==proof['before_context'],'Child replay context differs before repair')
        with ledger.writer() as db:
            state=engine._state(db)
            event={'seq':count+1,'kind':REPAIR_KIND,'repair':deepcopy(contract['repair']),
                'cm_auto_query_view':{'survey_packet_pending':[]}}
            validate_repair_state(state,event);validate_repair_context(engine._runtime,event)
            engine.harness._write(db,state,REPAIR_KIND,repair=deepcopy(contract['repair']),
                cm_auto_query_view={'survey_packet_pending':[]})
        rows=ledger.read()
    _require(len(rows)>=count+1 and rows[count].get('repair')==contract['repair']
        and rows[count].get('cm_auto_query_view')=={'survey_packet_pending':[]},'Committed repair differs')
    already_completed=REQUEST_ID in engine.state().action_request_ids
    if already_completed:
        validate_post_action(engine,proof)
    else:
        _require(engine.context()==proof['after_context'] and engine.state().usage()==proof['usage'],
            'Repair changed semantic context or inherited counters')
    result={**binding,'status':'SEEDED_REPAIRED_PENDING_ACTION','imported_event_count':count,
        'repair_event_seq':count+1,'controller_baseline':proof['usage'],'provider_calls':0}
    complete=ledger.path/'survey-b-resume-complete.json'
    if complete.exists():_require(read_json(complete)==result,'Seed completion identity differs')
    else:write_once(complete,result)
    local_proof={key:proof[key] for key in ('usage','after_context','manifest','receipt',
        'source_received_refs','source_catalog_sha256')}
    return {**result,'source_proof':local_proof,'already_action_completed':already_completed}


def validate_post_action(engine,proof):
    baseline=proof.get('usage',proof.get('controller_baseline'))
    source=proof.get('source_proof',proof)
    state=engine.state();usage=state.usage()
    _require(usage['requests']==13 and usage['actions']==13 and all(usage[k]==baseline[k]
        for k in ('reported_input_tokens','reported_output_tokens','charged_input_tokens','charged_output_tokens')),
        'Pending action changed request/token accounting')
    _require(not state.in_flight and not state.active_action and not state.pending_action and not state.final,
        'Post-action boundary retains operational work')
    events=engine.events();starts=[e for e in events if e['kind']=='action_started'and e['request_id']==REQUEST_ID]
    _require(len(starts)==1,'Request13 must execute exactly once')
    ends=[e for e in events if e['kind']=='action_result'and e['action_id']==starts[0]['action_id']]
    _require(len(ends)==1 and ends[0]['status']=='success','Request13 action did not complete successfully')
    receipt=next(e for e in events if e['kind']=='request_result'and e['request_id']==REQUEST_ID)
    _require(fingerprint(receipt)==engine.harness.config['cm23']['run_binding']['source_contract']['repair']['receipt_sha256'],
        'Original receipt changed after action')
    _require(state.delivered==set(source['source_received_refs'])
        and fingerprint(state.catalog)==source['source_catalog_sha256'],
        'Local action fabricated received evidence')
    from pipeline_v2.experiments.context_manager_v2 import source_gate,survey_policy
    expected=deepcopy(source['after_context'])
    for assessment in deepcopy(source['receipt']['action']['args']['assessments']):
        source_gate.commit_decision(expected,assessment)
    expected_spans=survey_policy.assessed(expected,fresh.QUERY_SHA)
    actual_spans=survey_policy.assessed(engine.context(),fresh.QUERY_SHA)
    _require(expected_spans==actual_spans,'Post-action coverage differs from frozen decisions')
    return {'status':'PASS_PENDING_ACTION13_EXECUTED_WITHOUT_PROVIDER','usage':usage,
        'action_id':starts[0]['action_id'],'action_result_seq':ends[0]['seq'],
        'assessed_spans':actual_spans,'provider_calls':0}
