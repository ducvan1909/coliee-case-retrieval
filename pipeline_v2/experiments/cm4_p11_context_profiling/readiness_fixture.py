"""Small synthetic source-readiness tree producer. It never builds replay inputs."""
from hashlib import sha1,sha256
from pathlib import Path
import json
import zlib
from .readiness_io import canonical,fingerprint,physical
from .source_readiness import RUNTIME_FILES, VERSION


def _write(path,value):
    path=physical(path);path.parent.mkdir(parents=True,exist_ok=True)
    path.write_bytes(canonical(value)+b'\n')


def _git_object(gitdir,kind,body):
    raw=kind.encode()+b' '+str(len(body)).encode()+b'\0'+body
    digest=sha1(raw).hexdigest();path=gitdir/'objects'/digest[:2]/digest[2:]
    path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(zlib.compress(raw));return digest


def _git_commit(runtime,files):
    gitdir=runtime/'.git';(gitdir/'refs').mkdir(parents=True)
    nodes={}
    for name,body in files.items():
        branch=nodes;parts=name.split('/')
        for part in parts[:-1]:branch=branch.setdefault(part,{})
        branch[parts[-1]]=body
    def tree(branch):
        rows=[]
        for name,value in sorted(branch.items()):
            kind='tree' if isinstance(value,dict) else 'blob'
            digest=tree(value) if kind=='tree' else _git_object(gitdir,'blob',value)
            rows.append(('40000' if kind=='tree' else '100644').encode()+b' '+name.encode()+b'\0'+bytes.fromhex(digest))
        return _git_object(gitdir,'tree',b''.join(rows))
    root=tree(nodes)
    body=('tree '+root+'\nauthor Fixture <fixture@example.invalid> 0 +0000\ncommitter Fixture <fixture@example.invalid> 0 +0000\n\nSynthetic readiness fixture\n').encode()
    revision=_git_object(gitdir,'commit',body)
    (gitdir/'HEAD').write_text(revision+'\n',encoding='ascii')
    (gitdir/'config').write_text('[core]\nrepositoryformatversion = 0\nbare = false\n',encoding='ascii')
    return revision


def make_source_fixture(output,scenario='positive'):
    """Metadata shapes only, no Engine, provider, credentials or corpus copy."""
    output=Path(output).resolve()
    if output.exists():raise ValueError('Synthetic source fixture output must be fresh')
    supported=('positive','mode_transition','prefix_collision','ambiguous_collision','wrong_mode','missing_manifest','wrong_pin','off_by_one',
               'future_cache','warning','continuation','clean_continuation','corrupt')
    if scenario not in supported:raise ValueError('Unknown readiness fixture scenario')
    output.mkdir(parents=True)
    source=output/'source';runtime=output/'runtime';source.mkdir();runtime.mkdir()
    context={'need_id':None,'candidate_id':None,'stage':'ready','mode':'query','offset':0,'back':[],
             'revision':0,'pair_pins':{},'pair_targets':{},'pair_progress':{},'source_gate':{}}
    code={role:(('class '+symbol+':\n    pass\n') if symbol[0].isupper() else ('def '+symbol+'(*args, **kwargs):\n    return None\n')).encode()
          for role,symbol in (('engine','Engine'),('tools','MapFirstQueryTools'),('selector','select_supported_cases'),('budget','install_controller_budget'),('transport','OpenRouterQwenTransport'))}
    code['runner']=b'def runtime():\n    MapFirstQueryTools()\n    install_controller_budget()\n    CloudCacheManager()\n'
    code['cache']=b'class CloudCacheManager:\n    def install(self):\n        pass\n'
    code['live']=b'def run_loop():\n    return ("warning", "cycles", "no_progress", "survey_recovery_span")\n'
    files={RUNTIME_FILES[role]:body for role,body in code.items()}
    files['pipeline_v2/experiments/context_manager_v2/runtime_snapshot.py']=('def default_context():\n    return '+repr(context)+'\n').encode()
    for name,body in files.items():path=runtime/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(body)
    revision=_git_commit(runtime,files)
    pins={name:sha256(body).hexdigest() for name,body in files.items()}
    query_id='100001.txt';raw='Synthetic query case source.\n'.encode()
    query_name='data/task1_train_files_2026/cases/'+query_id
    rawhash=sha256(raw).hexdigest()
    record={'case_id':query_id,'source_hash':rawhash,'span_bytes':[0,len(raw)],'text':raw.decode(),
            'text_sha256':rawhash,'provenance':{}}
    record['ref']=fingerprint([query_id,rawhash,record['span_bytes'],rawhash])
    tokenizer='cache/synthetic-tokenizer'
    assets={'tokenizer.json':b'{"synthetic":true}','chat_template.jinja':b'{{ messages[0].content }}'}
    inventory={query_name:{'sha256':rawhash,'bytes':len(raw)}}
    path=source/query_name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(raw)
    for name,body in assets.items():
        relative=tokenizer+'/'+name;path=source/relative;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes(body)
        inventory[relative]={'sha256':sha256(body).hexdigest(),'bytes':len(body)}
    nav='pipeline_v2/artifacts/synthetic-navigation/manifest.json'
    _write(source/nav,{'version':'synthetic-navigation-v1','query_id':query_id})
    inventory[nav]={'sha256':sha256((source/nav).read_bytes()).hexdigest(),'bytes':(source/nav).stat().st_size}
    navigation_base='pipeline_v2/artifacts/synthetic-navigation'
    navigation_record={'case_id':query_id,'source_hash':rawhash,'navigation':[{'handle':'p000001','unit_kind':'paragraph','span_bytes':[0,len(raw)]}]}
    _write(source/navigation_base/'sources/100001.json',navigation_record)
    nav_record_hash=sha256((source/navigation_base/'sources/100001.json').read_bytes()).hexdigest()
    _write(source/navigation_base/'source_registry.json',{'sources':[{'case_id':query_id,'navigation_ref':'sources/100001.json','navigation_sha256':nav_record_hash}]})
    navigation_files={name:{'sha256':sha256((source/navigation_base/name).read_bytes()).hexdigest(),'byte_length':(source/navigation_base/name).stat().st_size}
        for name in ('manifest.json','source_registry.json','sources/100001.json')}
    _write(source/navigation_base/'seal.json',{'files':navigation_files})
    passages_base='pipeline_v2/artifacts/synthetic-passages'
    _write(source/passages_base/'manifest.json',{'navigation':{'bundle':navigation_base,'seal_sha256':sha256((source/navigation_base/'seal.json').read_bytes()).hexdigest(),
        'manifest_sha256':navigation_files['manifest.json']['sha256'],'registry_sha256':navigation_files['source_registry.json']['sha256']}})
    passages_files={'manifest.json':{'sha256':sha256((source/passages_base/'manifest.json').read_bytes()).hexdigest(),'byte_length':(source/passages_base/'manifest.json').stat().st_size}}
    _write(source/passages_base/'seal.json',{'files':passages_files})
    full_run='pipeline_v2/artifacts/synthetic-full'
    _write(source/full_run/'manifest.json',{'source_hashes':{query_id:rawhash},'profile':{'passages_bundle':passages_base,'accepted_m2_seal_sha256':sha256((source/passages_base/'seal.json').read_bytes()).hexdigest()}})
    for name in (navigation_base+'/manifest.json',full_run+'/manifest.json'):
        inventory[name]={'sha256':sha256((source/name).read_bytes()).hexdigest(),'bytes':(source/name).stat().st_size}
    budget={'max_requests':None,'max_actions':None,'max_input_tokens':None,'max_total_tokens':None,
            'max_payload_tokens':8500,'max_output_tokens':1024,'max_retries':0}
    config={'channel':'hybrid','search_limit':50,'read_limit':3,'no_progress_actions':None,'max_reviews':1,'audit_untriggered':1}
    tokenfp='1'*64;promptfp='2'*64
    identity={'run_id':'synthetic-source','query_id':query_id,'query_source_hash':rawhash,'candidate_fingerprint':'3'*64,
              'index_fingerprint':'4'*64,'profile_fingerprint':'5'*64,'model_fingerprint':'6'*64,
              'prompt_fingerprint':promptfp,'tools_fingerprint':'7'*64,'tokenizer_fingerprint':tokenfp}
    counter=fingerprint([tokenfp,promptfp])
    cm23={'code':{RUNTIME_FILES['engine']:pins[RUNTIME_FILES['engine']]},'counter_binding':counter,
          'input_policy':'9'*64,'survey_completion_policy':'model_controlled_v1','decision_contract':'citation_v1','source_query_contract':'literal_query_v1'}
    header={'seq':1,'kind':'run_created','at_utc':'2026-01-01T00:00:00Z',
        'config':{'identity':identity,'budget':budget,'m6':{'config':config,'tools_binding':'7'*64,'selector':'8'*64},'cm23':cm23},
        'full_query':record,'initial_result':{'observation':{},'excerpts':[record],'candidates':[],'source_requests':[],'source_hashes':{query_id:rawhash}}}
    api={'backend':'openrouter','model':'qwen/qwen3.8-27b','provider':'chutes','quantization':'fp8','base_url':'https://openrouter.ai/api/v1',
        'prompt_price_usd_per_million':1,'completion_price_usd_per_million':1,'max_cost_usd':None,'timeout_seconds':120}
    plan={'version':'cm4-local-openrouter-v5','query_id':query_id,'source_sha256':rawhash,
        'manifest':{'version':'cm4-local-input-inventory-v1','code':pins,'files':inventory,'retrieval':{'full_run':full_run}},
        'settings':{'budget':budget,'adaptive_config':config,'tokenizer_dir':tokenizer,'query_navigation':{'mode':'hierarchical'}},
        'options':{key:value for key,value in cm23.items() if key not in ('code','counter_binding')},
        'effective_controller':{'assets':{name:sha256(body).hexdigest() for name,body in assets.items()},'transport':api},'fresh':True}
    plan['options'].update(catalog_profile='compact_catalog_v2',instruction_profile='phase_instructions_v1')
    request='ab12'+'0'*60
    prefix=[header]
    payload={'query_id':query_id,'max_output_tokens':1024,'excerpts':[record],'last_action_feedback':{},'m6':{'cm_context':{'mode':'query'}}}
    warning=scenario=='warning'
    if warning:payload['last_action_feedback']['progress_warning']={'cycles':2,'no_progress':3}
    if scenario=='mode_transition':payload['m6']['cm_context']['mode']='query_span'
    schema={'type':'object','properties':{'action':{'const':'synthetic_noop'}}}
    spec={'version':'openrouter-frozen-prompt-v1','tokenizer_fingerprint':tokenfp,'transport_fingerprint':fingerprint(api),'input_tokens':99,
          'payload_sha256':fingerprint(payload),'schema_sha256':fingerprint(schema),'instructions':'synthetic fixture rules',
          'instructions_sha256':sha256(b'synthetic fixture rules').hexdigest(),
          'rendered_prompt_sha256':sha256(('synthetic fixture rules\n\nM4 payload (JSON):\n'+canonical(payload).decode()).encode()).hexdigest(),
          'output_token_cap':1024,'policy_fingerprint':'9'*64}
    manifest={'request_id':request,'source_revision':fingerprint(prefix),'payload_sha256':fingerprint(payload),'schema':schema,
        'schema_sha256':fingerprint(schema),'excerpts':[record],'excerpts_sha256':fingerprint([record]),'context':{**context,'mode':payload['m6']['cm_context']['mode']},
        'handles':{},'coverage':[],'dispatch_m6':{},'wire_aliases':{},'counter_binding':counter,'code_binding':pins,'cm_prompt_spec':spec}
    admission={'seq':2,'kind':'request_admitted','at_utc':'2026-01-01T00:00:01Z','request_id':request,'retry_of':None,
        'payload':canonical(payload).decode(),'excerpts':[record],'cm_manifest_path':'manifests/'+request+'.json',
        'cm_manifest_sha256':fingerprint(manifest),'admitted_input_tokens':99,'output_token_cap':1024,'cm_context':manifest['context']}
    if scenario=='mode_transition':admission['cm_auto_query_view']={'mode':'query_span'}
    events=[header,admission]
    guard={'event':'progress_guard','ledger_seq':1,'ledger_prefix_sha256':fingerprint(prefix),'context':{'mode':'query'},
           'warning':warning,'cycles':2 if warning else 0,'no_progress':3 if warning else 0,'stop':False}
    trace=[guard,{'event':'stage_started','stage':'compile_context'},
           {'event':'timing_breakdown','scope':'compile_context','request_id':request,'mode':payload['m6']['cm_context']['mode']},
           {'event':'compile_cache','request_id':request}, {'event':'stage_finished','stage':'compile_context'}]
    case='0001-100001';run='cache/cm4-runs/synthetic-source';base=source/run/'cases'/case
    _write(source/run/'RUN.json',{'version':'synthetic-run-v1','source_pins':pins,'cases':[{'query_id':query_id,'run_relative':'cases/'+case}]})
    if scenario=='wrong_pin':plan['manifest']['code']={**pins,RUNTIME_FILES['engine']:'0'*64}
    if scenario=='off_by_one':manifest['source_revision']=fingerprint(events);admission['cm_manifest_sha256']=fingerprint(manifest)
    if scenario in ('continuation','clean_continuation'):plan['history_source']={'version':'synthetic-continuation-v1','original_case_code':cm23['code']};plan['fresh']=False
    if scenario in ('continuation','clean_continuation'):
        previous='cd34'+'0'*60
        older={**admission,'request_id':previous,'seq':2}
        receipt={'seq':3,'kind':'request_result','request_id':previous,'status':'error' if scenario=='continuation' else 'success','received_response':scenario!='continuation'}
        prefix=[header,older,receipt]
        if scenario=='continuation':
            authorization={'next_request_id':request,'source_event_count':3,'source_prefix_sha256':fingerprint(prefix)}
            prefix.append({'seq':4,'kind':'response_schema_retry_authorized','request_id':previous,'authorization':authorization})
        else:
            prefix.extend([{'seq':4,'kind':'action_started','request_id':previous,'action_id':'synthetic-action','action':{'action':'open_query','args':{}},'executes_tool':False},
                           {'seq':5,'kind':'action_result','action_id':'synthetic-action','status':'success','result':None,'final':None}])
        manifest['source_revision']=fingerprint(prefix)
        admission['seq']=len(prefix)+1;admission['cm_manifest_sha256']=fingerprint(manifest)
        guard['ledger_seq']=len(prefix);guard['ledger_prefix_sha256']=fingerprint(prefix)
        events=[*prefix,admission]
    if scenario=='future_cache':

        trace.insert(1,{'event':'cache_visibility_snapshot','ledger_seq':1,'ledger_prefix_sha256':fingerprint(prefix),'scope':'prepare_permissions','complete':True,
            'entries':[{'visible_from_seq':2,'query_case':query_id,'permission':{},'path':run+'/future.json','sha256':'0'*64}]})
    if scenario in ('prefix_collision','ambiguous_collision'):
        other={**admission,'seq':3,'request_id':'ab12'+'1'*60}
        events.append(other)
        if scenario=='ambiguous_collision':trace.insert(4,{'event':'compile_cache','request_id':other['request_id']})
    _write(base/'PLAN.json',plan)
    from contextlib import closing
    import sqlite3
    session=base/'work/native/session';session.mkdir(parents=True)
    with closing(sqlite3.connect(session/'events.sqlite3')) as db:
        db.execute('CREATE TABLE events(seq INTEGER PRIMARY KEY, record BLOB NOT NULL)')
        db.executemany('INSERT INTO events(seq,record) VALUES (?,?)',[(row['seq'],canonical({k:v for k,v in row.items() if k!='seq'})) for row in events]);db.commit()
    if scenario!='missing_manifest':_write(session/'manifests'/str(request+'.json'),manifest)
    tracepath=base/'work/native/trace.jsonl';tracepath.parent.mkdir(parents=True,exist_ok=True)
    tracepath.write_bytes(b'\n'.join(canonical(row) for row in trace)+b'\n')
    sample={'turn':1,'el_s':0.25,'req_prefix':'ab12','fixture_extra':{'preserve':['unchanged']}}
    document={'source_run':run,'source_pins_revision':revision,'selection_rule':'synthetic locked row','samples':{case:{'results' if scenario=='wrong_mode' else 'query':[sample]}}}
    _write(output/'SAMPLE_LIST.json',document)
    if scenario=='corrupt':tracepath.write_bytes(b'{broken json\n')
    return {'version':VERSION,'scenario':scenario,'samples':str(output/'SAMPLE_LIST.json'),'source_root':str(source),
            'runtime_checkout':str(runtime),'source_run':run,'case':case,'request_id':request,'runtime_revision':revision,'provider_calls':0}
