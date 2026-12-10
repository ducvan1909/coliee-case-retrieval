"""Resolve once at preparation; execution consumes the sealed snapshot, never env."""
from copy import deepcopy
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from urllib.parse import urlparse

ROOT = Path(__file__).resolve().parents[2]
VERSION = 'coliee-effective-configuration-v1'
API_VERSION = 'coliee-effective-configuration-v2'
ROLES = {'controller', 'embedding', 'reranker', 'cpu'}
KEYS = {'OPENROUTER_API_KEY', 'COLIEE_AUTH_MODE', 'COLIEE_CONFIG', 'MODAL_PROFILE', 'MODAL_ENVIRONMENT',
        'MODAL_TOKEN_ID', 'MODAL_TOKEN_SECRET', 'COLIEE_QDRANT_URL',
        'COLIEE_VECTOR_CACHE_MIB', 'COLIEE_VECTOR_WORKERS', 'COLIEE_QDRANT_HTTP_PORT', 'COLIEE_QDRANT_GRPC_PORT'}


class ConfigurationError(ValueError):
    """Messages never contain values supplied by the caller."""


def canonical(value):
    return json.dumps(value, sort_keys=True, separators=(',', ':'), allow_nan=False).encode()


def _fields(value, keys, label):
    if not isinstance(value, dict) or set(value) != set(keys):
        raise ConfigurationError('Invalid fields: '+label)


def _positive(value, label, maximum=2**63-1):
    if type(value) is not int or not 1 <= value <= maximum:
        raise ConfigurationError('Invalid positive integer: '+label)


def _text(value, label):
    if not isinstance(value, str) or not value.strip() or any(c in value for c in '\x00\n\r'):
        raise ConfigurationError('Invalid text: '+label)


def _safe(value):
    if isinstance(value, dict):
        for key, child in value.items():
            if any(word in key.lower() for word in ('secret', 'password', 'credential', 'api_key', 'token_id')):
                raise ConfigurationError('Credential field forbidden in configuration')
            _safe(child)
    elif isinstance(value, list):
        for child in value:
            _safe(child)


def _relative(root, name):
    _text(name, 'profile path')
    path = Path(name)
    if path.is_absolute() or '..' in path.parts or '\\' in name or ':' in name:
        raise ConfigurationError('Profile path must be repo relative')
    if any(part.startswith('.env') or part in ('.git', '.aws') or any(word in part.lower() for word in ('credential','secret','password')) for part in path.parts):
        raise ConfigurationError('Forbidden profile path')
    candidate = root/path
    if any(p.is_symlink() for p in (candidate, *candidate.parents)) or not candidate.resolve().is_relative_to(root):
        raise ConfigurationError('Unsafe profile path')
    return candidate


def _read(path):
    def pairs(items):
        result = {}
        for key, value in items:
            if key in result:
                raise ConfigurationError('Duplicate JSON key')
            result[key] = value
        return result
    try:
        value = json.loads(path.read_text(encoding='utf-8-sig'), object_pairs_hook=pairs,
                           parse_constant=lambda _: (_ for _ in ()).throw(ConfigurationError('Nonfinite JSON number')))
    except (OSError, UnicodeError, ValueError):
        raise ConfigurationError('Cannot read configuration JSON') from None
    _safe(value)
    return value


def validate_snapshot(value):
    """Validate supplied frozen content without looking up an alias or SDK state."""
    _safe(value)
    _fields(value, {'schema_version', 'target', 'models', 'policy', 'resources'}, 'snapshot')
    if value['schema_version'] not in (VERSION, API_VERSION):
        raise ConfigurationError('Unknown configuration version')
    target = value['target']
    _fields(target, {'workspace', 'environment', 'apps', 'storage', 'function_ids'}, 'target')
    for key in ('workspace', 'environment'):
        _text(target[key], key)
    _fields(target['apps'], ROLES, 'apps')
    _fields(target['function_ids'], ROLES, 'function pins')
    for role in sorted(ROLES):
        app = target['apps'][role]
        _fields(app, {'app', 'class', 'method'}, 'app')
        for field in ('app', 'method'):
            _text(app[field], field)
        if not isinstance(app['class'], str) or (role != 'cpu' and not app['class']):
            raise ConfigurationError('Invalid class')
        if app['class']:
            _text(app['class'],'class')
        pin = target['function_ids'][role]
        if pin is not None and (not isinstance(pin, str) or not re.fullmatch(r'fu-[A-Za-z0-9]+', pin)):
            raise ConfigurationError('Invalid function pin')
    _fields(target['storage'], {'inputs', 'state', 'owners', 'controller_cache', 'reranker_cache', 'embedding_cache'}, 'storage')
    for item in target['storage'].values():
        _text(item, 'storage name')
    _fields(value['models'], ROLES-{'cpu'}, 'models')
    controller = value['models']['controller']
    api = controller.get('transport')
    if api is not None:
        from .controller_api import validate_api
        validate_api(api)
        if value['schema_version'] != API_VERSION:
            raise ConfigurationError('API controller requires configuration v2')
    _fields(controller, {'model','revision','app','tokenizer_dir','assets','vllm_version','image','gpu',
                         'context_tokens','output_tokens','structured_outputs','serving'} | ({'transport'} if api is not None else set()), 'controller')
    embedding_keys = {'model','revision','dimensions','max_tokens','max_batch_size','weights_dtype','output_dtype',
                      'pooling','normalization','document_template','add_special_tokens','truncation','query_instruction',
                      'torch','transformers','tokenizers','modal_app','modal_class','modal_volume','gpu','scaledown_window_seconds'}
    _fields(value['models']['embedding'], embedding_keys, 'embedding')
    _fields(value['models']['reranker'], {'model','revision','app','gpu','max_tokens','batch_size','instruction','serving'}, 'reranker')
    for role in ('controller','reranker'):
        serving=value['models'][role]['serving']
        keys={'min_containers','max_containers','scaledown_window','startup_timeout','timeout'}
        _fields(serving,keys|({'gpu_memory_utilization'} if role=='controller' else set()), 'serving')
        if type(serving['min_containers']) is not int or serving['min_containers']<0:
            raise ConfigurationError('Invalid minimum containers')
        for field in keys-{'min_containers'}:
            _positive(serving[field],field)
        if serving['min_containers']>serving['max_containers']:
            raise ConfigurationError('Invalid container limits')
        if role=='controller' and (type(serving['gpu_memory_utilization']) not in (float,int) or not 0<serving['gpu_memory_utilization']<=1):
            raise ConfigurationError('Invalid GPU memory utilization')
    string_exceptions={'controller':{'assets','context_tokens','output_tokens','structured_outputs','serving','transport'},
                       'embedding':{'dimensions','max_tokens','max_batch_size','add_special_tokens','truncation','scaledown_window_seconds'},
                       'reranker':{'max_tokens','batch_size','serving'}}
    for role, model in value['models'].items():
        for field in set(model)-string_exceptions[role]:
            _text(model[field],'model text')
        for field in ('model', 'revision', 'gpu'):
            _text(model[field], field)
        if not re.fullmatch(r'[a-f0-9]{40}', model['revision']):
            raise ConfigurationError('Model revision must be an exact commit')
    _fields(controller['assets'], {'tokenizer.json','chat_template.jinja'}, 'tokenizer assets')
    for pin in controller['assets'].values():
        if not isinstance(pin,str) or not re.fullmatch(r'[a-f0-9]{64}',pin):
            raise ConfigurationError('Invalid tokenizer asset hash')
    tokenizer_path=Path(controller['tokenizer_dir'])
    if tokenizer_path.is_absolute() or '..' in tokenizer_path.parts or ':' in controller['tokenizer_dir'] or '\\' in controller['tokenizer_dir']:
        raise ConfigurationError('Tokenizer path must be portable repo relative')
    if not re.fullmatch(r'.+@sha256:[a-f0-9]{64}',controller['image']):
        raise ConfigurationError('Controller image must be digest pinned')
    _fields(controller['structured_outputs'], {'backend','disable_any_whitespace'}, 'structured outputs')
    if not isinstance(controller['structured_outputs']['backend'],str) or type(controller['structured_outputs']['disable_any_whitespace']) is not bool:
        raise ConfigurationError('Invalid structured outputs policy')
    for field in ('context_tokens','output_tokens'):
        _positive(controller[field], field)
    for role, fields in [('embedding', ('dimensions','max_tokens','max_batch_size','scaledown_window_seconds')), ('reranker', ('max_tokens','batch_size'))]:
        for field in fields:
            _positive(value['models'][role][field], field)
    if any(type(value['models']['embedding'][field]) is not bool for field in ('truncation','add_special_tokens')):
        raise ConfigurationError('Invalid embedding boolean')
    # Model profile app labels are legacy artifact metadata; target owns all operational lookups.
    policy = value['policy']
    _fields(policy, {'max_input_tokens','max_output_tokens','pool_limit','review_limit','controller_requests',
                    'embedding_requests','embedding_input_tokens','reranker_requests','reranker_reserved_tokens','survey_options'}, 'policy')
    for key, number in policy.items():
        if key != 'survey_options':
            _positive(number, key)
    if policy['max_input_tokens']+policy['max_output_tokens'] > controller['context_tokens'] or policy['max_output_tokens'] > controller['output_tokens']:
        raise ConfigurationError('Token budgets exceed controller limits')
    if policy['review_limit'] > policy['pool_limit']:
        raise ConfigurationError('Review limit exceeds pool')
    _positive(policy['pool_limit'], 'supported retrieval pool', 50)
    _fields(policy['survey_options'], {'survey_read_order','survey_pack_mode','survey_boundary_policy','survey_priority_group_size','survey_max_primary_windows','survey_completion_policy'}, 'survey options')
    for key, item in policy['survey_options'].items():
        (_positive if key in ('survey_priority_group_size','survey_max_primary_windows') else _text)(item,key)
    survey=policy['survey_options']
    for name in ('survey_priority_group_size','survey_max_primary_windows'):
        _positive(survey[name], name, 3)
    supported={'survey_read_order':('source_order','mechanical_priority_v1','mechanical_need_observe_v1','mechanical_need_local_v1'),
               'survey_pack_mode':('single_v1','multi_span_v1'),
               'survey_boundary_policy':('legacy_v1','sentence_v1'),
               'survey_completion_policy':('model_controlled_v1',)}
    if any(survey[name] not in allowed for name,allowed in supported.items()):
        raise ConfigurationError('Unsupported configured survey policy')
    resources=value['resources']
    _fields(resources, {'qdrant_url','sidecar_host','sidecar_http_port','sidecar_grpc_port','qdrant_binary',
                       'vector_cache_mib','vector_workers','result_poll_seconds','result_reconnect_seconds','qdrant_grpc_port'}, 'resources')
    try:
        parsed = urlparse(resources['qdrant_url'])
        valid = parsed.scheme in ('http','https') and parsed.hostname in ('localhost','127.0.0.1','::1') and not parsed.username and not parsed.password and not parsed.query and not parsed.fragment
        parsed.port
    except (ValueError,TypeError,AttributeError):
        valid=False
    if not valid or resources['sidecar_host'] not in ('localhost','127.0.0.1','::1'):
        raise ConfigurationError('Qdrant must use a loopback endpoint')
    for key in ('sidecar_http_port','sidecar_grpc_port','qdrant_grpc_port'):
        _positive(resources[key],key,65535)
    if resources['sidecar_http_port']==resources['sidecar_grpc_port']:
        raise ConfigurationError('Sidecar ports must differ')
    for key in ('vector_cache_mib','vector_workers','result_poll_seconds','result_reconnect_seconds'):
        _positive(resources[key],key)
    _text(resources['qdrant_binary'],'qdrant binary')
    return deepcopy(value)


class Configuration:
    """Canonical immutable content; all public dictionaries are independent copies."""
    __slots__ = ('_content','_provenance','_auth')

    def __init__(self, snapshot, provenance=None, auth=None):
        self._content=canonical(validate_snapshot(snapshot))
        self._provenance=canonical(provenance or {})
        self._auth=dict(auth or {})

    def snapshot(self):
        return json.loads(self._content)

    @property
    def fingerprint(self):
        return sha256(self._content).hexdigest()

    @property
    def model_fingerprint(self):
        models=self.snapshot()['models']
        models['controller'].pop('tokenizer_dir',None)
        for profile in models.values():
            for name in ('app','modal_app','modal_class','modal_volume'):
                profile.pop(name,None)
        return sha256(canonical(models)).hexdigest()

    @property
    def policy_fingerprint(self):
        return sha256(canonical(self.snapshot()['policy'])).hexdigest()

    @property
    def deployment_fingerprint(self):
        return sha256(canonical(self.snapshot()['target'])).hexdigest()

    @property
    def provenance(self):
        return json.loads(self._provenance)

    def environment(self,parent=None):
        result=dict(os.environ if parent is None else parent)
        for key in ('MODAL_TOKEN_ID','MODAL_TOKEN_SECRET','MODAL_PROFILE'):
            result.pop(key,None)
        result.update(self._auth)
        result['MODAL_ENVIRONMENT']=self.snapshot()['target']['environment']
        return result


def _env(path, required):
    if not path.exists() and not required:
        return {}
    try:
        lines=path.read_text(encoding='utf-8-sig').splitlines()
    except (OSError,UnicodeError):
        raise ConfigurationError('Cannot read env file') from None
    result={}
    for line in lines:
        line=line.strip()
        if not line or line.startswith('#'):
            continue
        if '=' not in line:
            raise ConfigurationError('Invalid env syntax')
        key,raw=line.split('=',1);key=key.strip();raw=raw.strip()
        if key not in KEYS or key in result:
            raise ConfigurationError('Unknown or duplicate env setting')
        if raw[:1] in ('"',"'"):
            quote=raw[0];end=raw.find(quote,1)
            if end<0 or (raw[end+1:].strip() and not raw[end+1:].strip().startswith('#')):
                raise ConfigurationError('Invalid env quoting')
            raw=raw[1:end]
        else:
            raw=re.split(r'\s+#',raw,maxsplit=1)[0].rstrip()
        if '\x00' in raw:
            raise ConfigurationError('Invalid env value')
        result[key]=raw
    return result


def load_configuration(root=None, *, config=None, env_file=None, environ=None):
    root=Path(root or ROOT).resolve();process=dict(os.environ if environ is None else environ)
    env_path=Path(env_file or 'pipeline_v2/.env')
    if not env_path.is_absolute():env_path=root/env_path
    file=_env(env_path,env_file is not None)
    merged={**file,**{k:v for k,v in process.items() if k in KEYS}}
    mode=merged.get('COLIEE_AUTH_MODE')
    if mode not in ('sdk_profile','token_pair'):
        raise ConfigurationError('Set COLIEE_AUTH_MODE to sdk_profile or token_pair')
    auth={}
    if mode=='sdk_profile':
        profile=merged.get('MODAL_PROFILE')
        _text(profile,'SDK profile');auth['MODAL_PROFILE']=profile
    else:
        token_keys=('MODAL_TOKEN_ID','MODAL_TOKEN_SECRET')
        source=process if any(k in process for k in token_keys) else file
        if not all(isinstance(source.get(k),str) and source[k].strip() for k in token_keys):
            raise ConfigurationError('Both token credentials must come from one source')
        for key in token_keys:_text(source[key],'credential')
        auth={key:source[key] for key in token_keys}
    if merged.get('OPENROUTER_API_KEY'):
        auth['OPENROUTER_API_KEY']=merged['OPENROUTER_API_KEY']
    entry_name=config or merged.get('COLIEE_CONFIG') or 'pipeline_v2/configs/runtime/current.json'
    entry=_read(_relative(root,entry_name))
    _fields(entry,{'schema_version','models','policy','target','resources'},'entry')
    if entry['schema_version'] not in ('coliee-runtime-entry-v1','coliee-runtime-entry-v2'):raise ConfigurationError('Unknown entry version')
    _fields(entry['models'],ROLES-{'cpu'},'model references')
    deps=[entry_name,*entry['models'].values(),entry['policy']]
    snapshot={'schema_version':API_VERSION if entry['schema_version']=='coliee-runtime-entry-v2' else VERSION,'target':entry['target'],'resources':entry['resources'],
              'models':{key:_read(_relative(root,path)) for key,path in entry['models'].items()},
              'policy':_read(_relative(root,entry['policy']))}
    if merged.get('MODAL_ENVIRONMENT') and merged['MODAL_ENVIRONMENT']!=snapshot['target']['environment']:
        raise ConfigurationError('Environment conflicts with target profile')
    provenance={'entry':entry_name,'profile_files':{name:sha256(_relative(root,name).read_bytes()).hexdigest() for name in deps},'auth_mode':mode}
    for envkey,field in [('COLIEE_QDRANT_URL','qdrant_url'),('COLIEE_VECTOR_CACHE_MIB','vector_cache_mib'),('COLIEE_VECTOR_WORKERS','vector_workers')]:
        if envkey in merged:
            raw=merged[envkey]
            try:value=raw if field=='qdrant_url' else int(raw)
            except (ValueError,TypeError):raise ConfigurationError('Invalid resource override') from None
            snapshot['resources'][field]=value
            provenance[field]='process' if envkey in process else 'env_file'
    for key in ('COLIEE_QDRANT_HTTP_PORT','COLIEE_QDRANT_GRPC_PORT'):
        if key not in merged:
            continue
        try:
            port = int(merged[key])
        except (TypeError, ValueError):
            raise ConfigurationError('Invalid local Qdrant port') from None
        _positive(port, 'local Qdrant port', 65535)
        if key.endswith('HTTP_PORT'):
            parsed = urlparse(snapshot['resources']['qdrant_url'])
            if 'COLIEE_QDRANT_URL' in merged and parsed.port != port:
                raise ConfigurationError('Qdrant URL conflicts with local host port')
            host = '['+parsed.hostname+']' if ':' in parsed.hostname else parsed.hostname
            snapshot['resources']['qdrant_url'] = f'{parsed.scheme}://{host}:{port}'
        else:
            snapshot['resources']['qdrant_grpc_port'] = port
        provenance[key] = 'process' if key in process else 'env_file'
    local_http = urlparse(snapshot['resources']['qdrant_url']).port or 80
    if local_http == snapshot['resources']['qdrant_grpc_port']:
        raise ConfigurationError('Local Qdrant HTTP and gRPC ports must differ')
    return Configuration(snapshot,provenance,auth)


def validate_binding(snapshot, receipts, *, expected_sources=None):
    """Validate explicit preflight receipts, without doing authentication RPCs."""
    value=validate_snapshot(snapshot);_fields(receipts,ROLES,'deployment receipts')
    for role in sorted(ROLES):
        if role == 'controller' and value['models']['controller'].get('transport'):
            expected = {'backend':'openrouter','transport_sha256':sha256(canonical(value['models']['controller']['transport'])).hexdigest(),'function_id':None}
            if receipts[role] != expected:
                raise ConfigurationError('OpenRouter endpoint binding differs')
            continue
        receipt=receipts[role];expected=value['target']['apps'][role]
        _fields(receipt,{'workspace','environment','app','class','method','function_id','source_sha256'},'deployment receipt')
        if any(receipt[k]!=value['target'][k] for k in ('workspace','environment')) or any(receipt[k]!=expected[k] for k in ('app','class','method')):
            raise ConfigurationError('Deployment receipt target mismatch')
        if not isinstance(receipt['source_sha256'],str) or not re.fullmatch(r'[a-f0-9]{64}',receipt['source_sha256']):
            raise ConfigurationError('Invalid deployment source digest')
        if expected_sources is not None:
            _fields(expected_sources, ROLES, 'expected deployment sources')
            if receipt['source_sha256'] != expected_sources[role]:
                raise ConfigurationError('Deployment source pin mismatch')
        pin=receipt['function_id']; configured=value['target']['function_ids'][role]
        if not isinstance(pin,str) or not re.fullmatch(r'fu-[A-Za-z0-9]+',pin) or (configured is not None and configured!=pin):
            raise ConfigurationError('Deployment function pin mismatch')
    return deepcopy(receipts)


def finalize(snapshot, receipts, *, expected_sources=None):
    """Return a new bound record. Never mutate input plans or grant execution."""
    checked=validate_binding(snapshot,receipts,expected_sources=expected_sources);value=validate_snapshot(snapshot)
    value['target']['function_ids']={role:checked[role]['function_id'] for role in sorted(ROLES)}
    return {'version':'coliee-configuration-binding-v1','configuration':value,
            'configuration_sha256':sha256(canonical(value)).hexdigest(),'deployment_receipts':checked,
            'allow_provider_execution':False}


def profile_closure(root=None, config='pipeline_v2/configs/runtime/current.json'):
    """Exact allowlisted transitive JSON dependencies; never include env/auth files."""
    root=Path(root or ROOT).resolve()
    entry=_read(_relative(root,config))
    _fields(entry, {'schema_version','models','policy','target','resources'}, 'entry')
    if entry['schema_version'] not in ('coliee-runtime-entry-v1','coliee-runtime-entry-v2'):
        raise ConfigurationError('Unknown entry version')
    _fields(entry['models'],ROLES-{'cpu'},'model references')
    paths=[config,*entry['models'].values(),entry['policy']]
    result={}
    for name in paths:
        path=_relative(root,name)
        if path.suffix!='.json':
            raise ConfigurationError('Profile dependencies must be JSON')
        _read(path)
        result[Path(name).as_posix()]=sha256(path.read_bytes()).hexdigest()
    return result
