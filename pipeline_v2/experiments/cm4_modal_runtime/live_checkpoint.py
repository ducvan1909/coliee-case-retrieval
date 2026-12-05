"""Pinned continuation of the paid B successor checkpoint, never a fresh run.

Source files and events are read-only. A new child header binds the checkpoint
contract while original source events, manifests and paid helper data stay exact.
"""
from copy import deepcopy
from contextlib import closing
from hashlib import sha256
import json
from pathlib import Path
import re
import shutil
import sqlite3

from pipeline_v2.agent_harness.contracts import encode,fingerprint,HarnessError
from pipeline_v2.agent_harness.ledger import Ledger,RunState
from pipeline_v2.checkpoint_tracking import file_written,database_written
from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot
from .bundle import contained,digest,read_json,write_once
from . import survey_b_resume as original,fresh_case
from pipeline_v2.experiments.cm4_modal_runtime.compute.journal import RPCJournal


class SourceAuditRPCJournal(RPCJournal):
    """Read paid receipts in stable relative-path order for exact float totals.

    Scoped to checkpoint verification: the pinned helper implementation and
    receipts are unchanged. Filesystem enumeration order is not provenance.
    """
    def admissions(self):
        from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
        paths=sorted(self.directory.glob('calls/*/admission.json'),
            key=lambda path:path.relative_to(self.directory).as_posix())
        return [storage.read(path)for path in paths]


def contract_differences(expected,actual,limit=8):
    """Bounded JSON paths and hashes only; never expose source/prompt values."""
    differences=[]
    def visit(left,right,path):
        if len(differences)>=limit or encode(left)==encode(right):return
        if isinstance(left,dict)and isinstance(right,dict):
            for key in sorted(set(left)|set(right)):
                child=path+'/'+str(key).replace('~','~0').replace('/','~1')
                if key not in left or key not in right:
                    differences.append({'path':child,'expected_present':key in left,'actual_present':key in right})
                else:visit(left[key],right[key],child)
                if len(differences)>=limit:break
        elif isinstance(left,list)and isinstance(right,list)and len(left)==len(right):
            for index,(a,b)in enumerate(zip(left,right)):
                visit(a,b,path+'/'+str(index))
                if len(differences)>=limit:break
        else:differences.append({'path':path or '/',
            'expected_sha256':fingerprint(left),'actual_sha256':fingerprint(right)})
    visit(expected,actual,'')
    return differences

VERSION='cm4-live-checkpoint-continuation-v1'
CONTRACT_VERSION='cm4-live-checkpoint-source-v1'
SOURCE_RUN=original.TARGET
SOURCE_CALL='fc-01M8RVNCG3F04MPMPTXSYF0KNJ'
SOURCE_BUNDLE='982e108606aa4f65c34ffdb7f173f0cedea4fdaddddb9d60a32a185667e3aeeb'
TARGET='cpu-survey-053591-B-continue-20261202-01'
_RUNTIME_PREFIXES=('pipeline_v2/experiments/cm4_modal_runtime/',
                   'pipeline_v2/deployments/modal_cm4_runtime/')
_LOCKS={'writer.sqlite3','worker_lock.sqlite3'}
SOURCE_PREFIX='2f05ab36b1f9c047da78c95a24ad6b597cc21fec9311134ee0967454a3af0510'
SOURCE_CONTEXT='2ad60cc802ccd27f7baf41df7350a4b6283b39e9df29ffcaa4803e456546f25c'
SOURCE_STATE='3d819beb28af4e28886d4101f85a19ab0b1316bbf152b52bc0282dd499508e2b'
SOURCE_USAGE={'actions':94,'admitted_input_tokens':465531,'charged_input_tokens':465531,
    'charged_output_tokens':10872,'observed_tool_elapsed_ms':185.07172599993282,
    'observed_transport_elapsed_ms':2756839.5328329983,'repeated_source_refs':61,
    'reported_input_tokens':463627,'reported_output_tokens':9848,
    'reported_provider_latency_ms':1090946.38236,'requests':95,'retries':0,'tool_calls':3,
    'unknown_input_token_requests':1,'unknown_output_token_requests':1,
    'unknown_provider_latency_requests':1,'unknown_receipts':0,'unknown_tool_elapsed_calls':0,
    'unknown_transport_elapsed_requests':1}


def require(ok,message):
    if not ok:raise HarnessError('Live checkpoint: '+message)


def _hex(value):return isinstance(value,str)and re.fullmatch('[0-9a-f]{64}',value)is not None


def logical_database(path):
    """Logical identity survives SQLite backup writer/header differences."""
    def packed(value):
        if isinstance(value,bytes):return {'bytes':value.hex()}
        return {'type':type(value).__name__,'value':value}
    def quoted(value):return '"'+value.replace('"','""')+'"'
    result=[]
    with closing(sqlite3.connect(Path(path).resolve().as_uri()+'?mode=ro&immutable=1',uri=True))as db:
        schema=db.execute('SELECT type,name,tbl_name,sql FROM sqlite_master ORDER BY type,name').fetchall()
        for kind,name,table,sql in schema:
            row={'type':kind,'name':name,'table':table,'sql':sql}
            if kind=='table':
                columns=[x[1]for x in db.execute('PRAGMA table_info('+quoted(name)+')')]
                row['columns']=columns
                order=','.join(quoted(x)for x in columns)
                rows=db.execute('SELECT * FROM '+quoted(name)+(' ORDER BY '+order if order else''))
                row['rows']=[[packed(x)for x in values]for values in rows]
            result.append(row)
    raw=encode({'version':'cm4-logical-sqlite-tables-v1','schema':result})
    return {'kind':'sqlite','sha256':sha256(raw).hexdigest(),'bytes':len(raw)}


def inventory(directory):
    directory=Path(directory).resolve();result={}
    require(directory.is_dir(),'source directory missing')
    for path in sorted(directory.rglob('*')):
        require(not path.is_symlink(),'source symlink')
        if not path.is_file()or path.name in _LOCKS:continue
        name=path.relative_to(directory).as_posix()
        if path.suffix in('.sqlite3','.db'):
            result[name]=logical_database(path)
        else:result[name]={'kind':'file','sha256':digest(path),'bytes':path.stat().st_size}
    return result


def _helper_limits(spec):
    return {'embedding':{'max_requests':spec['embedding_budget']['max_requests'],
        'max_input_tokens':spec['embedding_budget']['max_input_tokens'],
        'max_logical_items':spec['embedding_budget']['max_requests']},
        'reranker':{'max_requests':spec['reranker_budget']['max_requests'],
        'max_reserved_tokens':spec['reranker_budget']['max_reserved_tokens'],
        'max_logical_items':spec['reranker_budget']['max_requests']}}


def audit_source(root,source_work,source_m3,source_manifest_path):
    root,work,m3=map(Path,(root,source_work,source_m3))
    require(digest(source_manifest_path)==SOURCE_BUNDLE,'source manifest identity')
    manifest=read_json(source_manifest_path);spec=read_json(work/'cloud-spec.json')
    require(spec['version']==original.VERSION and spec['manifest_sha256']==SOURCE_BUNDLE
        and spec['code']==manifest['code'],'original B successor spec')
    original.validate_contract(spec['survey_b_resume']['contract'])
    require(spec['query_id']==fresh_case.QUERY and spec['controller_budget']==original.CONTROLLER_CAPS
        and spec['embedding_budget']==original.EMBEDDING_CAPS and spec['reranker_budget']==original.RERANKER_CAPS,
        'unchanged cumulative model/helper budgets')
    for name,pin in manifest['code'].items():
        if not name.startswith(_RUNTIME_PREFIXES):
            # Only the mechanical, append-only abandonment bridge is changed
            # outside runtime. Exact historical prefix/context/usage below must
            # still replay identically before its new event can be authorized.
            if name=='pipeline_v2/agent_harness/ledger.py':continue
            require(digest(contained(root,name))==pin,'solver/model code changed: '+name)
    raw=contained(root,'data/task1_train_files_2026/cases/'+fresh_case.QUERY).read_bytes()
    require(sha256(raw).hexdigest()==fresh_case.QUERY_SHA,'query source bytes')
    ledger=Ledger(work/'native/session');events=ledger.read()
    require(events and [row['seq']for row in events]==list(range(1,len(events)+1)),'complete source event prefix')
    state=RunState(events);usage=state.usage()
    require(state.config.get('cm23',{}).get('run_binding')==original.run_binding(spec['survey_b_resume']['contract']),
        'original request13 repair binding')
    require(not state.active_action and state.final is None,'source has no unverified active action/terminal state')
    require(usage['requests']<=spec['controller_budget']['max_requests']
        and usage['actions']<=spec['controller_budget']['max_actions'],'cumulative controller counters')
    runtime=RuntimeSnapshot(ledger);runtime.sync();context=deepcopy(runtime.context)
    require(len(events)==379 and fingerprint(events)==SOURCE_PREFIX
        and fingerprint(context)==SOURCE_CONTEXT
        and fingerprint(state.snapshot())==SOURCE_STATE
        and all(usage.get(k)==v for k,v in SOURCE_USAGE.items()),
        'original source prefix/context/usage differs from verified gen412 baseline')
    helpers=SourceAuditRPCJournal(work/'helper-rpc',_helper_limits(spec));helper_usage=helpers.usage()
    require(read_json(work/'helper-allowance.json')==_helper_limits(spec),'helper allowance unchanged')
    for component,row in helper_usage.items():
        require(row['physical_requests']<=_helper_limits(spec)[component]['max_requests'],'helper request cap')
        require(not row['unknown_calls']and not row['invalid_calls'],'source helper RPC remains unresolved')
    effects=[]
    for path in sorted((work/'effects').glob('*/attempt.json')):
        value=read_json(path);folder=path.parent
        require(value.get('component')=='controller'and value.get('method')=='spawn','unexpected source effect component')
        require(sha256(encode(value['payload'])).hexdigest()==value['payload_sha256'],'effect payload hash')
        if (folder/'returned.json').exists():
            require(read_json(folder/'returned.json')['raw_sha256']==digest(folder/'raw.json'),'returned provider raw hash')
        effects.append({'folder':folder.name,'payload_sha256':value['payload_sha256'],
            'returned':(folder/'returned.json').exists(),
            'call_id':read_json(folder/'submission.json').get('call_id')if(folder/'submission.json').exists()else None})
    unresolved=[row for row in effects if not row['returned']]
    require(len(unresolved)<=1,'more than one unresolved controller effect')
    if state.in_flight:
        require(unresolved,'in-flight request lacks unique effect journal')
        admission=state.in_flight
        frozen_path=work/'native/session/manifests'/(admission['request_id']+'.json')
        require(digest(frozen_path)==admission['cm_manifest_sha256'],'admitted manifest seal')
        frozen=read_json(frozen_path)
        require(frozen['request_id']==admission['request_id']
            and frozen['payload_sha256']==sha256(admission['payload'].encode()).hexdigest()
            and frozen['schema_sha256']==fingerprint(frozen['schema'])
            and frozen['cm_prompt_spec']==admission['cm_prompt_spec'],'admitted manifest binding')
        from pipeline_v2.agent_harness.modal_qwen import PAYLOAD_HEADER
        prompt=frozen['cm_prompt_spec']['instructions']+PAYLOAD_HEADER+admission['payload']
        payload={'args':[prompt,frozen['schema'],admission['output_token_cap']],'kwargs':{}}
        effect=read_json(work/'effects'/unresolved[0]['folder']/'attempt.json')
        require(effect['payload']==payload and effect['payload_sha256']==fingerprint(payload),
            'unresolved effect differs from frozen admitted request')
        capture=work/'native/raw_requests'/admission['request_id']/'attempt.json'
        raw=read_json(capture)
        require(read_json(capture.with_name('attempt.json.sha256.json'))['sha256']==digest(capture)
            and raw['request_id']==admission['request_id']
            and raw['payload_sha256']==frozen['payload_sha256']
            and raw['schema_sha256']==frozen['schema_sha256']
            and raw['output_cap']==admission['output_token_cap']
            and raw['expected_structured_outputs_policy']==spec['expected_structured_outputs_policy'],
            'unresolved raw request capture binding')
    else:require(not unresolved,'unresolved effect without admitted request')
    return {'spec':spec,'manifest':manifest,'events':events,'state':state,'usage':usage,'context':context,
        'helper_usage':helper_usage,'helper_limits':_helper_limits(spec),'effects':effects,'unresolved':unresolved,
        'source_files':inventory(work),'source_m3_files':inventory(m3)}


def terminal_proof(value):
    require(isinstance(value,dict)and value.get('workspace')=='vanmmm400'
        and value.get('call_id')==SOURCE_CALL,'source CPU call proof')
    graph=value.get('call_graph',[])
    require(len(graph)==1 and graph[0].get('function_call_id')==SOURCE_CALL
        and graph[0].get('status')in('2','3','4','5'),'source CPU input is terminal')
    tasks=value.get('tasks',[])
    require(tasks and all(type(x.get('finished_at'))in(int,float)and x['finished_at']>0
        and x.get('status')in('GENERIC_STATUS_TERMINATED','GENERIC_STATUS_SUCCESS','GENERIC_STATUS_FAILURE',
            'GENERIC_STATUS_TIMEOUT')for x in tasks),'all source writers terminal')
    require(len({x.get('app_id')for x in tasks})==1,'source app identity')


def _resolution(proof,resolution):
    if not proof['unresolved']:
        require(resolution is None,'clean checkpoint needs no provider resolution')
        return None
    effect=proof['unresolved'][0];admission=proof['state'].in_flight
    if effect['call_id']:
        require(resolution is None,'journal already records same-call identity')
        return {'kind':'persisted_same_call','effect':effect['folder'],'call_id':effect['call_id'],
                'request_id':admission['request_id'],'payload_sha256':effect['payload_sha256']}
    from .abandoned_generation import expected_resolution,REQUEST,EFFECT,PAYLOAD
    require(resolution==expected_resolution() and admission['request_id']==REQUEST
        and effect['folder']==EFFECT and effect['payload_sha256']==PAYLOAD
        and admission['admitted_input_tokens']==1904 and admission['output_token_cap']==1024,
        'missing provider call ID requires the exact explicit generation95 abandonment approval')
    return deepcopy(resolution)


def build_contract(root,source_work,source_m3,source_manifest_path,*,source_tip,source_owner,
                   source_grants,source_terminal_proof,resolution=None):
    proof=audit_source(root,source_work,source_m3,source_manifest_path);terminal_proof(source_terminal_proof)
    require(isinstance(source_tip,dict)and set(source_tip)=={'ordinal','sha256'}
        and type(source_tip['ordinal'])is int and source_tip['ordinal']>0 and _hex(source_tip['sha256']),'sealed source tip')
    require(source_owner.get('run_id')==original.SOURCE_RUN and source_owner.get('bundle_id')==original.SOURCE_BUNDLE_SHA[:24],
        'retained original B campaign owner')
    require(isinstance(source_grants,dict)and source_grants,'source grant snapshot')
    usage=proof['usage'];spec=proof['spec']
    return {'version':CONTRACT_VERSION,'source_run_id':SOURCE_RUN,'source_call_id':SOURCE_CALL,
        'source_manifest_sha256':SOURCE_BUNDLE,'target_run_id':TARGET,'source_tip':deepcopy(source_tip),
        'source_owner':deepcopy(source_owner),'source_grants':deepcopy(source_grants),
        'source_terminal_proof':deepcopy(source_terminal_proof),'source_spec_sha256':digest(Path(source_work)/'cloud-spec.json'),
        'source_header_sha256':fingerprint(proof['events'][0]),'source_event_count':len(proof['events']),
        'source_admission_sha256':fingerprint(proof['state'].in_flight)if proof['state'].in_flight else None,
        'source_prefix_sha256':fingerprint(proof['events']),'source_suffix_sha256':fingerprint(proof['events'][1:]),
        'source_usage':deepcopy(usage),'source_context_sha256':fingerprint(proof['context']),
        'source_files':proof['source_files'],'source_m3_files':proof['source_m3_files'],
        'source_helper_usage':proof['helper_usage'],'source_helper_limits':proof['helper_limits'],
        'original_survey_resume':deepcopy(spec['survey_b_resume']),
        'remaining_controller_requests':spec['controller_budget']['max_requests']-usage['requests'],
        'remaining_controller_actions':spec['controller_budget']['max_actions']-usage['actions'],
        'remaining_helper_requests':{k:proof['helper_limits'][k]['max_requests']-row['physical_requests']
            for k,row in proof['helper_usage'].items()},'resolution':_resolution(proof,resolution)}


def inspect_source(root,source_work,source_m3,source_manifest_path,contract):
    require(contract.get('version')==CONTRACT_VERSION,'source contract version')
    supplied=contract.get('resolution')
    if supplied and supplied.get('kind')=='persisted_same_call':supplied=None
    expected=build_contract(root,source_work,source_m3,source_manifest_path,
        source_tip=contract['source_tip'],source_owner=contract['source_owner'],source_grants=contract['source_grants'],
        source_terminal_proof=contract['source_terminal_proof'],resolution=supplied)
    require(encode(expected)==encode(contract),'source changed after contract was pinned; differences='
        +json.dumps(contract_differences(contract,expected),sort_keys=True,separators=(',',':')))
    return audit_source(root,source_work,source_m3,source_manifest_path)


def validate_contract(contract):
    """Static launch checks; cloud inspection still rebuilds the entire contract."""
    from .abandoned_generation import expected_resolution
    require(isinstance(contract,dict) and contract.get('version')==CONTRACT_VERSION,
        'source contract version')
    require(contract.get('source_run_id')==SOURCE_RUN and contract.get('source_call_id')==SOURCE_CALL
        and contract.get('source_manifest_sha256')==SOURCE_BUNDLE and contract.get('target_run_id')==TARGET,
        'source/target identity')
    require(contract.get('source_tip')=={'ordinal':412,'sha256':
        '5582bbdfb85905e751feb5e3ca9d812a5f2ad40603035196ee542e9ce78c44a7'}
        and contract.get('source_event_count')==379 and contract.get('source_prefix_sha256')==SOURCE_PREFIX
        and contract.get('source_context_sha256')==SOURCE_CONTEXT,'exact source checkpoint')
    require(all(contract.get('source_usage',{}).get(k)==v for k,v in SOURCE_USAGE.items()),'source usage')
    require(contract.get('resolution')==expected_resolution(),'explicit approved abandonment required')
    require(contract.get('remaining_controller_requests')==1014
        and contract.get('remaining_controller_actions')==1015
        and contract.get('remaining_helper_requests')=={'embedding':5,'reranker':6},'remaining scope')
    owner=contract.get('source_owner',{})
    grants=contract.get('source_grants',{})
    require(owner.get('run_id')==original.SOURCE_RUN and owner.get('bundle_id')==original.SOURCE_BUNDLE_SHA[:24]
        and grants.get('global-cpu-owner')==owner and len(grants)>=4,'retained source grants')
    require(all(_hex(contract.get(k))for k in ('source_spec_sha256','source_header_sha256',
        'source_admission_sha256','source_suffix_sha256')),'source hash pins')
    require(isinstance(contract.get('source_files'),dict)and contract['source_files']
        and isinstance(contract.get('source_m3_files'),dict),'closed paid artifact inventory')
    old=contract['original_survey_resume']['contract']
    original.validate_contract(old)
    from . import survey_ab
    old_fence='survey-b-resume-once:'+original.SOURCE_RUN
    old_tip='survey-b-resume:'+original.SOURCE_RUN+':'+old['source_tip']['sha256']
    old_terminal='survey-b-resume-terminal:'+original.SOURCE_RUN
    require(set(grants)=={'global-cpu-owner',survey_ab.grant_key('B'),old_fence,old_tip,old_terminal},
        'exact retained source grant keys')
    prior=grants[old_fence]
    require(isinstance(prior,dict)and prior==grants[old_tip]
        and prior.get('manifest_sha256')==SOURCE_BUNDLE and prior.get('target_run_id')==SOURCE_RUN
        and prior.get('source_contract')==old and prior.get('retained_owner')==owner
        and grants[old_terminal]is None and grants[survey_ab.grant_key('B')]==old['source_grant'],
        'retained original grants/fences differ')
    terminal_proof(contract['source_terminal_proof'])
    return contract


def make_spec(root,manifest_path,workdir,source_work,source_m3,source_manifest_path,contract,*,authorized=False):
    proof=inspect_source(root,source_work,source_m3,source_manifest_path,contract)
    spec=deepcopy(proof['spec'])
    spec.update(version=VERSION,data_root=str(Path(root).resolve()),workdir=str(Path(workdir).resolve()),
        job_dir=str(Path(workdir).resolve()/'native'),manifest_sha256=digest(manifest_path),
        code=read_json(manifest_path)['code'],allow_provider_execution=bool(authorized),
        live_checkpoint={'contract':deepcopy(contract),'source_work':str(Path(source_work).resolve()),
            'source_m3':str(Path(source_m3).resolve()),'source_manifest_path':str(Path(source_manifest_path).resolve())})
    return spec


def validate_spec(spec,manifest,root,workdir,*,allow_execution=False):
    require(spec.get('version')==VERSION and type(spec.get('allow_provider_execution'))is bool
        and(not allow_execution or spec['allow_provider_execution']),'provider execution authorization')
    part=spec.get('live_checkpoint',{})
    require(set(part)=={'contract','source_work','source_m3','source_manifest_path'},'closed checkpoint spec')
    proof=inspect_source(root,part['source_work'],part['source_m3'],part['source_manifest_path'],part['contract'])
    expected=deepcopy(proof['spec'])
    expected.update(version=VERSION,data_root=str(Path(root).resolve()),workdir=str(Path(workdir).resolve()),
        job_dir=str(Path(workdir).resolve()/'native'),manifest_sha256=spec['manifest_sha256'],code=manifest['code'],
        allow_provider_execution=spec['allow_provider_execution'],live_checkpoint=deepcopy(part))
    require(encode(expected)==encode(spec),'source behavior/config/model/caps changed')
    for name,pin in manifest['code'].items():require(digest(contained(root,name))==pin,'current code pin: '+name)
    fresh_case.execution_target(root)
    return spec


def _copy_tree(source,target):
    source,target=Path(source),Path(target)
    for path in sorted(source.rglob('*')):
        require(not path.is_symlink(),'paid state symlink')
        if not path.is_file()or path.name in _LOCKS:continue
        out=contained(target,path.relative_to(source).as_posix());out.parent.mkdir(parents=True,exist_ok=True)
        if out.exists():require(digest(out)==digest(path),'paid state already differs')
        else:
            with path.open('rb')as src,out.open('xb')as dst:shutil.copyfileobj(src,dst)
            file_written(out)


def carry_paid_state(source_work,source_m3,workdir,m3_runtime):
    source_work,workdir=Path(source_work),Path(workdir)
    for name in ('helper-rpc','waves','effects','native/raw_requests'):
        path=source_work/name
        if path.is_dir():_copy_tree(path,workdir/name)
    for name in ('native/embedding_events.sqlite3',):
        path=source_work/name
        if path.is_file():
            out=workdir/name;out.parent.mkdir(parents=True,exist_ok=True)
            if out.exists():require(logical_database(out)==logical_database(path),'paid embedding journal differs')
            else:shutil.copyfile(path,out);file_written(out)
    from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
    path=source_work/'helper-allowance.json'
    require(path.is_file(),'paid helper allowance missing')
    require(storage.read(path)==_helper_limits(read_json(source_work/'cloud-spec.json')),
        'paid helper allowance/seal differs')
    # Preserve both original bytes and the original seal. bundle.write_once has
    # a different JSON encoding and does not create a storage artifact seal.
    for source in (path,path.with_name(path.name+'.sha256')):
        target=workdir/source.name;target.parent.mkdir(parents=True,exist_ok=True)
        if target.exists():require(digest(target)==digest(source),'helper allowance bytes changed')
        else:shutil.copyfile(source,target);file_written(target)
    storage.read(workdir/path.name)
    _copy_tree(source_m3,m3_runtime)


def seed_engine(engine,root,manifest,part):
    contract=part['contract'];proof=inspect_source(root,part['source_work'],part['source_m3'],part['source_manifest_path'],contract)
    ledger=engine.harness.ledger;source=proof['events'];rows=ledger.read()
    require(engine.harness.config.get('cm23',{}).get('run_binding')==original.run_binding(
        proof['spec']['survey_b_resume']['contract']),'original repair binding must remain for imported replay')
    require(rows and rows[0]['kind']=='run_created'and all(rows[0][k]==source[0][k]for k in('initial_result','full_query')),
        'child initial evidence differs')
    marker=ledger.path/'live-checkpoint-seed.json'
    binding={'version':VERSION,'source_contract_sha256':fingerprint(contract),
        'source_prefix_sha256':fingerprint(source),'child_header_sha256':fingerprint(rows[0])}
    if marker.exists():require(read_json(marker)==binding,'child import identity changed')
    else:
        require(len(rows)==1,'child already has unmarked work')
        write_once(marker,binding)
    _copy_tree(Path(part['source_work'])/'native/session/manifests',ledger.path/'manifests')
    if len(rows)==1:
        with ledger.writer()as db:
            with db:
                db.execute('BEGIN IMMEDIATE')
                db.executemany('INSERT INTO events(seq,record) VALUES (?,?)',
                    [(row['seq'],encode({k:v for k,v in row.items()if k!='seq'}))for row in source[1:]])
            database_written(db)
        engine._runtime.invalidate();rows=ledger.read()
    require(rows[1:len(source)]==source[1:],'imported source prefix changed')
    suffix=rows[len(source):]
    if suffix:
        # Only the append-only bootstrap may precede the first durable baseline.
        # Its full approval/receipt/stop identity is replay-validated by ledger
        # and apply_authorized_abandon before any provider gate is opened.
        kinds=['request_result','run_stopped','controller_generation_abandoned']
        require(len(suffix)<=3 and [r['kind']for r in suffix]==kinds[:len(suffix)]
            and all(r['seq']==len(source)+i+1 for i,r in enumerate(suffix)),
            'unexpected child work before original baseline')
    else:
        require(engine.state().usage()==proof['usage']and fingerprint(engine.context())==contract['source_context_sha256'],
            'source counters/context changed during import')
    return {'version':VERSION,'source_contract_sha256':fingerprint(contract),
        'imported_event_count':len(source),'controller_baseline':deepcopy(proof['usage']),
        'source_helper_usage':deepcopy(proof['helper_usage']),'source_catalog_sha256':fingerprint(proof['state'].catalog),
        'source_received_refs':sorted(proof['state'].delivered),'provider_calls':0}
