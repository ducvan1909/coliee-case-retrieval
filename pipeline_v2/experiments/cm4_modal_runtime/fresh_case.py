"""Independent consolidated case contract; no historical work or gold is imported."""
from copy import deepcopy
from pathlib import Path

from .bundle import contained,digest,read_json,verified_source_digest
from .account_migration import validate_target

VERSION='cm4-independent-fresh-case-v6'
EXPERIMENT='one-way-survey-decoder-v1'
QUERY='053591.txt'
QUERY_SHA='3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989'
QUERY_BYTES=13312
FUNCTION_IDS={'controller':'fu-1QPlhn7RNgezFIPcsmp2Mh','embedding':'fu-5YJMAIEtHPiXsplVULkwWM',
    'reranker':'fu-BX3QmPnUofV0hu90kKKeNh','cpu':'fu-jFvyrwfnzo3v2gMypEmJzj'}
DEPLOYMENTS=('pipeline_v2/configs/m3_opt_v2.json','pipeline_v2/deployments/modal_cm4_reranker/app.py',
    'pipeline_v2/deployments/modal_opt_v2/engine.py','pipeline_v2/deployments/modal_opt_v2/qwen3_embed.py',
    'pipeline_v2/deployments/modal_qwen36_27b/app.py')
FROZEN_DEPLOYMENTS=dict(zip(DEPLOYMENTS,(
    '1751e20a35d289fa7aa8842a546875d676ace751c8a5dc65f5a544889f293f20',
    '8111b19cda055b7a441f18922bf0fac7eb2e23a2c02eeb9d444c079161b086c3',
    'c2c580bf1f32a9437aaae4dfdf1d7d3f08674ed1f26a3c24ee55a34bbfc14501',
    '4a08b2e0d8c14cfd6671bb04045c4cbd4be2d4a184fc01c1f0a73edec3acc101',
    'f75ce64a5c39a58660b0bcb8c64fc59f405a6a40207120a78efe09d9c22b887e')))


def execution_target(root):
    if any(digest(contained(root,name))!=pin for name,pin in FROZEN_DEPLOYMENTS.items()):
        raise ValueError('Frozen model/embedding/reranker deployment or configuration changed')
    return {'version':'cm4-account-execution-target-v1','profile':'vanmmm400','workspace':'vanmmm400',
        'environment':'main','function_ids':dict(FUNCTION_IDS),'model_configuration_changed':False,
        'deployment_source_hashes':dict(FROZEN_DEPLOYMENTS)}


def contract():
    return {'query_id':QUERY,'query_source_sha256':QUERY_SHA,'query_bytes':QUERY_BYTES,
        'independent_case':True,'imported_event_count':0,'imported_cache_count':0,
        'inherited_unknowns':False,'gold_in_payload':False,'completion_policy':'final_citation_is_workflow_decision_v1',
        'experiment_id':EXPERIMENT,'source_query_contract':'cm4-source-bound-v5'}


def _build(root,manifest,manifest_sha,workdir,authorized,survey_arm=None):
    if survey_arm is not None:
        raise ValueError('Survey A/B configurations are retired; use the consolidated fresh profile')
    from . import runtime_profile
    root,workdir=Path(root).resolve(),Path(workdir).resolve()
    parent=read_json(contained(root,manifest['parent_spec']))
    name='data/task1_train_files_2026/cases/'+QUERY
    if (manifest['files'].get(name)!={'sha256':QUERY_SHA,'bytes':QUERY_BYTES}
            or parent['expected_sources'].get(QUERY)!=QUERY_SHA
            or digest(contained(root,name))!=QUERY_SHA):raise ValueError('Fresh query source differs')
    value={key:deepcopy(parent[key])for key in ('settings','options','model_pin','expected_snapshot',
        'expected_sources','expected_structured_outputs_policy')}
    caps=deepcopy(manifest['remaining_budgets'])
    if (caps['controller']['max_requests']!=1109 or caps['controller']['max_actions']!=1109
            or caps['controller']['max_output_tokens']!=1024 or caps['controller']['max_payload_tokens']!=8500
            or caps['embedding']!={'max_requests':23,'max_input_tokens':261360}
            or caps['reranker']!={'max_requests':24,'max_reserved_tokens':74842112}):
        raise ValueError('Fresh finite budget template differs')
    caps=runtime_profile.effective_budgets(caps)
    value['settings'].update(query_id=QUERY,budget=deepcopy(caps['controller']),embedding_budget=deepcopy(caps['embedding']))
    value['options'].update(controller_function_id=FUNCTION_IDS['controller'],reranker_function_id=FUNCTION_IDS['reranker'])
    value['options']=runtime_profile.apply_fresh(value['options'])
    value['runtime_profile']=runtime_profile.fresh_descriptor()
    target=execution_target(root);validate_target(root,target)
    value.update(version=VERSION,query_id=QUERY,data_root=str(root),workdir=str(workdir),job_dir=str(workdir/'native'),
        manifest_sha256=manifest_sha,code=manifest['code'],checkpoint_format='delta-v1',execution_target=target,
        controller_budget=caps['controller'],embedding_budget=caps['embedding'],reranker_budget=caps['reranker'],
        blocked_queries=[],fresh_case=contract(),fresh_case_restart=True,inherited_parent_state=False,
        old_cache_live_consumer_enabled=False,allow_provider_execution=authorized,
        campaign={'version':'cm4-independent-case-accounting-v1','query_id':QUERY,'known_input_tokens':0,
            'known_output_tokens':0,'charged_controller_slots':0,'charged_embedding_slots':0,'charged_reranker_slots':0,
            'old_unknown_controller_submissions':0,'old_unknown_embedding_attempts':0,
            'remaining_child_allowance':{'controller':1109,'embedding':46,'reranker':24},'complete_cost_known':False})
    return value


def make_spec(root,manifest_path,workdir,*,authorized=False,survey_arm=None):
    return _build(root,read_json(manifest_path),digest(manifest_path),workdir,bool(authorized),survey_arm)


def validate_spec(spec,manifest,root,workdir,*,allow_execution=False):
    authorized=spec.get('allow_provider_execution')
    if type(authorized)is not bool or (allow_execution and not authorized):raise ValueError('Fresh provider execution disabled')
    from . import runtime_profile
    if spec.get('version') != VERSION or 'survey_ab' in spec:
        raise ValueError('Only the consolidated v6 one-way retrieval-query fresh profile is accepted')
    runtime_profile.validate_fresh(spec.get('runtime_profile'),spec.get('options',{}))
    for key in ('controller_budget','embedding_budget','reranker_budget'):
        value=spec.get(key)
        if not isinstance(value,dict) or any(type(v)is not int for v in value.values()):
            raise ValueError('Fresh budgets require exact integer fields: '+key)
    for key in ('budget','embedding_budget'):
        value=spec.get('settings',{}).get(key)
        if not isinstance(value,dict) or any(type(v)is not int for v in value.values()):
            raise ValueError('Fresh settings budgets require exact integer fields: '+key)
    child=spec.get('campaign',{}).get('remaining_child_allowance',{})
    if any(type(v)is not int for v in child.values()):
        raise ValueError('Fresh campaign allowance requires exact integers')
    expected=_build(root,manifest,spec['manifest_sha256'],workdir,authorized)
    if spec!=expected:raise ValueError('Fresh case changed source/model/config/caps or imported history')
    for name,pin in manifest['code'].items():
        if verified_source_digest(root,name,pin,manifest)!=pin:raise ValueError('Fresh code pin differs: '+name)
    return spec
