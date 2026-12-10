"""Explicit fresh Linux job contract; historical uncertain runs are never resumed."""
from copy import deepcopy
from pathlib import Path

from .bundle import contained, digest, read_json, write_once

VERSION = 'cm4-cloud-native-v1'
CONTINUATION_VERSION = 'cm4-cloud-continuation-v1'


def prepare_continuation_spec(root, manifest_path, workdir, output, *, authorized=False):
    """Relocate a new child namespace while preserving the frozen parent history."""
    from .continuation import describe
    root, workdir = Path(root).resolve(), Path(workdir).resolve()
    manifest = read_json(manifest_path)
    parent = read_json(contained(root, manifest['parent_spec']))
    continuation = describe(root, manifest)
    value = {'version': CONTINUATION_VERSION, 'data_root': str(root), 'workdir': str(workdir),
             'job_dir': str(workdir/('native' if authorized else 'native-preview')),
             'manifest_sha256': digest(manifest_path), 'continuation': continuation,
             'query_id': parent['query_id'], 'settings': deepcopy(parent['settings']),
             'options': deepcopy(parent['options']), 'model_pin': parent['model_pin'],
             'expected_snapshot': parent['expected_snapshot'], 'expected_sources': parent['expected_sources'],
             'code': manifest['code'], 'campaign': manifest['campaign'],
             'blocked_queries': manifest['blocked_queries'],
             'controller_budget': continuation['cumulative_controller_budget'],
             'embedding_budget': manifest['remaining_budgets']['embedding'],
             'reranker_budget': manifest['remaining_budgets']['reranker'],
             'expected_structured_outputs_policy': parent['expected_structured_outputs_policy'],
             'allow_provider_execution': bool(authorized), 'fresh_case_restart': False,
             'inherited_parent_state': True, 'old_cache_live_consumer_enabled': True}
    value['settings']['embedding_budget'] = value['embedding_budget']
    validate_native_spec(value, manifest, root, workdir)
    write_once(output, value)
    return value


def prepare_native_spec(root, manifest_path, workdir, output, *, authorized=False):
    raise ValueError('Legacy fresh factory retired; use handoff prepare --fresh with the consolidated profile')


def validate_native_spec(spec, manifest, root, workdir, *, allow_execution=False):
    if spec.get('version') in ('cm4-configured-fresh-v1','cm4-configured-fresh-v2','cm4-configured-fresh-v3','cm4-configured-fresh-v4'):
        from .configured import validate_spec
        return validate_spec(spec, manifest, root, workdir, allow_execution=allow_execution)
    if spec.get('version')=='cm4-frozen-query-replay-v1':
        from .query_replay import validate_spec
        return validate_spec(spec,manifest,root,workdir,allow_execution=allow_execution)
    if spec.get('version')=='cm4-v5-catalog-recovery-v1':
        from .catalog_recovery import validate_spec
        return validate_spec(spec,manifest,root,workdir,allow_execution=allow_execution)
    if spec.get('version') == 'cm4-live-checkpoint-continuation-v1':
        from .live_checkpoint import validate_spec
        return validate_spec(spec,manifest,root,workdir,allow_execution=allow_execution)
    if spec.get('version') == 'cm4-survey-b-resume-v1':
        from .survey_b_resume import validate_spec
        return validate_spec(spec,manifest,root,workdir,allow_execution=allow_execution)
    root, workdir = Path(root).resolve(), Path(workdir).resolve()
    if spec.get('version') == 'cm4-independent-fresh-case-v6':
        from .fresh_case import validate_spec
        return validate_spec(spec,manifest,root,workdir,allow_execution=allow_execution)
    if spec.get('version') in ('cm4-independent-fresh-case-v1','cm4-independent-fresh-case-v2','cm4-independent-fresh-case-v3','cm4-independent-fresh-case-v4','cm4-independent-fresh-case-v5', VERSION):
        raise ValueError('Legacy fresh spec retired; historical execution requires its original sealed runtime')
    if spec.get('version') == 'cm4-clean-boundary-continuation-v1':
        from .clean_boundary import validate_spec
        return validate_spec(spec,manifest,root,workdir,allow_execution=allow_execution)
    if spec.get('version') == 'cm4-pre-effect-continuation-v1':
        from .pre_effect import validate_spec
        return validate_spec(spec,manifest,root,workdir,allow_execution=allow_execution)
    if spec.get('version') == 'cm4-account-migration-v1':
        from .account_migration import validate_migrated_spec
        return validate_migrated_spec(spec, manifest, root, workdir, allow_execution=allow_execution)
    if spec.get('version') == 'cm4-cloud-recovery-v1':
        from .recovery import validate_recovered_spec
        return validate_recovered_spec(spec, manifest, root, workdir, allow_execution=allow_execution)
    if spec.get('version') == 'cm4-cloud-resume-v1':
        from .resume import validate_migrated_spec
        return validate_migrated_spec(spec, manifest, root, workdir, allow_execution=allow_execution)
    if spec.get('version') == CONTINUATION_VERSION:
        return _validate_continuation(spec, manifest, root, workdir, allow_execution=allow_execution)
    raise ValueError('Unknown or retired native profile; use the consolidated fresh factory')


def _validate_continuation(spec, manifest, root, workdir, *, allow_execution):
    from .continuation import describe
    parent = read_json(contained(root, manifest['parent_spec']))
    authorized = spec.get('allow_provider_execution')
    if type(authorized) is not bool or (allow_execution and not authorized):
        raise ValueError('Continuation provider execution is disabled')
    if (spec.get('data_root') != str(root) or spec.get('workdir') != str(workdir)
            or spec.get('job_dir') != str(workdir/('native' if authorized else 'native-preview'))
            or spec.get('fresh_case_restart') is not False or spec.get('inherited_parent_state') is not True
            or spec.get('old_cache_live_consumer_enabled') is not True):
        raise ValueError('Invalid child continuation namespace')
    descriptor = describe(root, manifest)
    if spec.get('continuation') != descriptor or spec.get('controller_budget') != descriptor['cumulative_controller_budget']:
        raise ValueError('Continuation history or cumulative controller ceiling differs')
    for key in ('model_pin', 'expected_sources', 'options', 'expected_snapshot', 'query_id',
                'expected_structured_outputs_policy'):
        if spec.get(key) != parent[key]:
            raise ValueError('Continuation changed pinned behavior: '+key)
    for key in ('campaign', 'blocked_queries', 'code'):
        if spec.get(key) != manifest[key]:
            raise ValueError('Continuation changed campaign or source pins: '+key)
    for key in ('embedding', 'reranker'):
        if spec.get(key+'_budget') != manifest['remaining_budgets'][key]:
            raise ValueError('Continuation helper allowance differs')
    settings = deepcopy(parent['settings'])
    settings['embedding_budget'] = spec['embedding_budget']
    if spec['settings'] != settings:
        raise ValueError('Continuation settings differ')
    for name, expected in manifest['code'].items():
        if digest(contained(root, name)) != expected:
            raise ValueError('Cloud solver source changed: '+name)
    return spec
