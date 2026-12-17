"""Write-once local plans. No archive upload, CPU service or provider lookup.

Supports standalone fresh-clone preparation directly from local configs and M3
manifests (no dependency on deleted historical cache/cm4-modal-bundle or
cache/gw3/plan.json templates).
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import re
from urllib.parse import urlsplit

from pipeline_v2.configuration import load_configuration
from pipeline_v2.configuration.core import canonical
from pipeline_v2.experiments.cm4_modal_runtime import configured, runtime_profile
from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest, read_json, contained
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.experiments.cm4_modal_runtime.source_closure import source_closure
from .provider_wait import POLICY as LOCAL_PROVIDER_WAIT, validate_policy

VERSION = 'cm4-local-openrouter-v2'
INTEGRITY_VERSION = 'cm4-local-openrouter-v3'
FULL_CASE_VERSION = 'cm4-local-openrouter-v4'
RECOVERY_VERSION = 'cm4-local-openrouter-v5'
COMPACT_VERSION = 'cm4-local-openrouter-compact-v1'

ENTRY = 'pipeline_v2/configs/runtime/openrouter-local.json'
INTEGRITY_ENTRY = 'pipeline_v2/configs/runtime/openrouter-local-full-survey.json'
FULL_CASE_ENTRY = 'pipeline_v2/configs/runtime/openrouter-local-full-case.json'
RECOVERY_ENTRY = 'pipeline_v2/configs/runtime/openrouter-local-full-case-recovery.json'

BASE = 'cache/cm4-modal-bundle-20261129-131326/manifest.json'
BASE_SHA = '7d14796aeb10e19f80c695306320a98da3693059d8fdd4aebdf77797a5590bea'
DEFAULT_FULL_RUN = 'pipeline_v2/artifacts/m3_full_train_20261108_v1'
DEFAULT_SPARSE_RUN = 'pipeline_v2/artifacts/m3_sparse_20261110_v1'
LOCAL_UPSTREAM_RETRY = {'max_retries': 2, 'backoff_seconds': [5, 15], 'retryable_codes': [429, 502, 503, 504], 'retry_on_unknown': False}

DEFAULT_SETTINGS_TEMPLATE = {
    'byte_budget': 2400,
    'map_limit': 10,
    'query_navigation': {'mode': 'hierarchical', 'max_children': 6, 'leaf_bytes': 1024, 'map_max_tokens': 2400, 'snippet_chars': 96},
    'adaptive_config': {
        'channel': 'hybrid',
        'search_limit': 50,
        'read_limit': 3,
        'no_progress_actions': None,
        'max_reviews': 1,
        'audit_untriggered': 1,
    },
}
DEFAULT_OPTIONS_TEMPLATE = {
    'survey_first': True,
    'decision_contract': 'citation_v1',
    'candidate_navigation': 'manual',
    'loop_guard_mode': 'stop',
    'wait_seconds': None,
}


def profile_option(entry):
    """Only an explicit versioned entry object can activate compact profile."""
    if 'compact_case_profile' not in entry:return None
    if not isinstance(entry['compact_case_profile'],dict):
        raise ValueError('Compact Case Profile entry must be a versioned object')
    from pipeline_v2.experiments.context_manager_v2.case_profile_projection import validate_option
    return validate_option(entry['compact_case_profile'])


def profile_status(entry):
    from pipeline_v2.experiments.context_manager_v2.case_profile_projection import VERSION
    return profile_option(entry) or {'version':VERSION, 'mode':'OFF'}


def _entry(root, name):
    value = read_json(contained(root, name))
    schema = value.get('schema_version')
    base_fields = {'schema_version', 'configuration', 'configured_version', 'operational_limits', 'qdrant_url'}
    compact = schema == 'cm4-local-runtime-entry-compact-v1'
    strict = compact or schema in ('cm4-local-runtime-entry-v2', 'cm4-local-runtime-entry-v3', 'cm4-local-runtime-entry-v4')
    recovery = compact or schema == 'cm4-local-runtime-entry-v4'
    expected_fields = set(base_fields)
    if strict:
        expected_fields |= {'survey_integrity_policy', 'acceptance_scope'}
    if recovery:
        expected_fields |= {'generation_recovery_policy'}
    if compact:
        expected_fields.add('compact_survey')
    if 'compact_case_profile' in value:
        expected_fields.add('compact_case_profile')
        option = profile_option(value)
        if option is not None and value.get('acceptance_scope') != 'full_case_v1':
            raise ValueError('Compact Case Profile requires full-case Review scope')
        if option is None:
            value = dict(value)
            value.pop('compact_case_profile')
            expected_fields.remove('compact_case_profile')
    if set(value) != expected_fields:
        raise ValueError('Unknown local entry field')
    if (schema not in ('cm4-local-runtime-entry-v1', 'cm4-local-runtime-entry-v2',
                       'cm4-local-runtime-entry-v3', 'cm4-local-runtime-entry-v4', 'cm4-local-runtime-entry-compact-v1')
            or value['operational_limits'] != 'unlimited'):
        raise ValueError('Local runner requires explicit unlimited operational limits')
    if strict:
        from pipeline_v2.experiments.context_manager_v2.survey_completion import validate_policy as validate_survey
        validate_survey(value['survey_integrity_policy'])
        expected_scope = ('full_case_v1' if schema in ('cm4-local-runtime-entry-v3', 'cm4-local-runtime-entry-v4')
                          else 'survey_only_v1')
        if compact:
            from pipeline_v2.experiments.context_manager_v2.compact_survey.runtime import validate_option
            validate_option(value['compact_survey'])
            if value['acceptance_scope'] not in ('survey_only_v1', 'full_case_v1'):
                raise ValueError('Unknown compact survey acceptance scope')
            expected_scope = value['acceptance_scope']
        if (value['survey_integrity_policy'] is None or value['acceptance_scope'] != expected_scope
                or value['configured_version'] != configured.PARAGRAPH_CONTEXT_VERSION):
            raise ValueError('Strict local entry requires paragraph context and matching versioned scope')
    if recovery:
        from pipeline_v2.experiments.context_manager_v2.generation_recovery import validate_policy as validate_gen
        if validate_gen(value['generation_recovery_policy']) is None:
            raise ValueError('Recovery entry requires explicit generation_recovery_policy')
    if value['configured_version'] not in (configured.VERSION, configured.PARAGRAPH_CONTEXT_VERSION):
        raise ValueError('Local runner supports configured v3 or explicit v4')
    parsed = urlsplit(value['qdrant_url'])
    if (parsed.scheme != 'http' or parsed.hostname not in ('127.0.0.1', 'localhost', '::1')
            or parsed.path not in ('', '/') or parsed.username or parsed.password or parsed.query or parsed.fragment):
        raise ValueError('Local Qdrant must be an explicit loopback HTTP endpoint')
    return value


def helper_bindings(snapshot, records, root):
    """Only helper identities are accepted; CPU/controller Modal IDs are never used."""
    target = configured.target_of(snapshot)
    if records is None:
        return target, False
    if set(records) != {'embedding', 'reranker'}:
        raise ValueError('Provide exactly embedding and reranker binding records')
    for role, record in records.items():
        expected = {'workspace': target['workspace'], 'environment': target['environment'], **target['apps'][role],
                    'source_sha256': digest(Path(root) / configured.DEPLOYMENT_SOURCES[role])}
        if set(record) != set(expected) | {'function_id'} or any(record.get(k) != v for k, v in expected.items()):
            raise ValueError('Helper binding differs: ' + role)
        if not isinstance(record['function_id'], str) or not re.fullmatch('fu-[A-Za-z0-9]+', record['function_id']):
            raise ValueError('Invalid helper function pin')
        target['function_ids'][role] = record['function_id']
    return target, True


def _load_templates(root):
    """Use legacy cache templates if present, else build cleanly from local M3 manifests."""
    legacy_base = root / BASE
    legacy_gw3 = root / 'cache/gw3/plan.json'
    if legacy_base.is_file() and legacy_gw3.is_file():
        base = read_json(legacy_base)
        if digest(legacy_base) != BASE_SHA:
            raise ValueError('Historical configuration template manifest changed')
        parent = root / base['parent_spec']
        if digest(parent) != base['files'][base['parent_spec']]['sha256'] or parent.stat().st_size != base['files'][base['parent_spec']]['bytes']:
            raise ValueError('Historical configuration template changed')
        template = read_json(parent)
        return True, base, template
    full_manifest_rel = DEFAULT_FULL_RUN + '/manifest.json'
    sparse_manifest_rel = DEFAULT_SPARSE_RUN + '/manifest.json'
    full_manifest = read_json(contained(root, full_manifest_rel))
    sparse_manifest = read_json(contained(root, sparse_manifest_rel))
    base = {
        'parent_spec': None,
        'retrieval': {
            'full_run': DEFAULT_FULL_RUN,
            'sparse_run': DEFAULT_SPARSE_RUN,
            'collection': full_manifest['collection'],
            'embedding_fingerprint': full_manifest['embedding_fingerprint'],
            'points': full_manifest['passages'],
            'expected_snapshot': {
                'full_manifest_sha256': digest(contained(root, full_manifest_rel)),
                'sparse_manifest_sha256': digest(contained(root, sparse_manifest_rel)),
                'embedding_fingerprint': full_manifest['embedding_fingerprint'],
                'collection': full_manifest['collection'],
            },
        },
    }
    template = {
        'settings': deepcopy(DEFAULT_SETTINGS_TEMPLATE),
        'options': deepcopy(DEFAULT_OPTIONS_TEMPLATE),
    }
    return False, base, template


def prepare(root, directory, query_id, *, config=RECOVERY_ENTRY, bindings=None, history_source=None):
    root, directory = Path(root).resolve(), Path(directory).resolve()
    if directory.exists() and any(directory.iterdir()):
        raise ValueError('Fresh local plan requires an empty directory')
    if Path(query_id).name != query_id or not re.fullmatch('[0-9]+[.]txt', query_id):
        raise ValueError('Expected a query case corpus filename')
    entry = _entry(root, config)
    compact = 'compact_survey' in entry
    if compact:
        from pipeline_v2.experiments.context_manager_v2.compact_survey.runtime import enforce_isolation
        enforce_isolation(root, directory)
        if history_source is not None:
            raise ValueError('Compact survey cannot inherit a legacy campaign')
    strict = 'survey_integrity_policy' in entry
    recovery = 'generation_recovery_policy' in entry
    full_case = strict and entry['acceptance_scope'] == 'full_case_v1'
    if strict and not full_case and not compact and query_id != '024310.txt':
        raise ValueError('Survey-only acceptance is restricted to query case 024310.txt')
    snapshot = load_configuration(root, config=entry['configuration']).snapshot()
    if compact:
        from pipeline_v2.experiments.context_manager_v2.compact_survey.runtime import validate_effective
        validate_effective(snapshot)
    if snapshot['models']['controller'].get('transport', {}).get('backend') != 'openrouter':
        raise ValueError('Local runner requires the OpenRouter controller profile')
    has_legacy, base, template = _load_templates(root)
    target, bound = helper_bindings(snapshot, bindings, root)
    settings = deepcopy(template['settings'])
    settings.update(query_id=query_id, tokenizer_dir=snapshot['models']['controller']['tokenizer_dir'])
    settings['adaptive_config'].update(search_limit=snapshot['policy']['pool_limit'], no_progress_actions=None)
    settings['budget'] = {
        'max_requests': None, 'max_actions': None, 'max_input_tokens': None,
        'max_total_tokens': None, 'max_payload_tokens': snapshot['policy']['max_input_tokens'],
        'max_output_tokens': snapshot['policy']['max_output_tokens'], 'max_retries': 0,
    }
    settings['embedding_budget'] = {'max_requests': None, 'max_input_tokens': None}
    options = (runtime_profile.apply_paragraph_context if entry['configured_version'] == configured.PARAGRAPH_CONTEXT_VERSION
               else runtime_profile.apply_evidence_continuity)(template['options'])
    options.update(snapshot['policy']['survey_options'])
    if strict:
        options['survey_integrity_policy'] = deepcopy(entry['survey_integrity_policy'])
    if entry.get('compact_case_profile') is not None:
        options['compact_case_profile'] = deepcopy(entry['compact_case_profile'])
    if compact:
        options['compact_survey'] = deepcopy(entry['compact_survey'])
    if recovery:
        options['generation_recovery_policy'] = deepcopy(entry['generation_recovery_policy'])
    options.update(
        reranker_function_id=target['function_ids']['reranker'],
        controller_function_id=None,
        loop_guard_mode='stop' if full_case or compact else 'warn',
        wait_seconds=None,
        action_contract_enabled=bool(full_case),
        grammar_compat_enabled=True,
    )
    controller = deepcopy(snapshot['models']['controller'])
    controller['transport']['max_cost_usd'] = None
    active = source_closure(root)
    code_names = active | source_closure(
        root,
        entries=(
            'pipeline_v2.experiments.cm4_local_runtime.__main__',
            'pipeline_v2.experiments.cm4_local_runtime.runner',
            'pipeline_v2.experiments.cm4_local_runtime.plan',
            'pipeline_v2.experiments.cm4_local_runtime.windows_io',
        ),
    )
    code = {name: digest(root / name) for name in sorted(code_names)}
    names = set(code) | {config, entry['configuration']}
    if has_legacy:
        names |= {BASE, base['parent_spec'], 'cache/gw3/plan.json'}
    runtime_entry = read_json(contained(root, entry['configuration']))
    names.update(runtime_entry['models'].values())
    names.add(runtime_entry['policy'])
    names.update('data/task1_train_files_2026/cases/' + p.name for p in (root / 'data/task1_train_files_2026/cases').glob('*.txt'))
    full = read_json(root / (base['retrieval']['full_run'] + '/manifest.json'))
    names.update(full['profile']['embedding'].get('implementation', {}))
    # Query helpers use the optimized deployment attestation from the sealed
    # top-level M3 implementation, rather than an optional model profile field.
    names.update(('pipeline_v2/deployments/modal_opt_v2/engine.py',
                  'pipeline_v2/deployments/modal_opt_v2/qwen3_embed.py'))
    if has_legacy:
        names.update(read_json(root / 'cache/gw3/plan.json')['bindings']['embedding']['implementation'])
    for path in (base['retrieval']['full_run'] + '/manifest.json',
                 DEFAULT_SPARSE_RUN + '/manifest.json',
                 'pipeline_v2/configs/m3_lexical.json'):
        names.add(path)
    names.update(controller['tokenizer_dir'] + '/' + name for name in controller['assets'])
    files = {name: {'sha256': digest(contained(root, name)), 'bytes': contained(root, name).stat().st_size}
             for name in sorted(names)}
    manifest = {
        'version': 'cm4-local-input-inventory-v1',
        'parent_spec': base['parent_spec'],
        'retrieval': deepcopy(base['retrieval']),
        'files': files,
        'code': code,
    }
    from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import fresh_compute_bindings, standalone_fresh_bindings
    if has_legacy:
        fresh_compute_bindings(root, manifest, read_json(root / 'cache/gw3/plan.json'))
    else:
        standalone_fresh_bindings(root, manifest, target)
    plan_version = (
        COMPACT_VERSION if compact else
        RECOVERY_VERSION if recovery else
        FULL_CASE_VERSION if full_case else
        INTEGRITY_VERSION if strict else
        VERSION
    )
    value = {
        'version': plan_version,
        'root': str(root),
        'query_id': query_id,
        'entry': entry,
        'configuration': snapshot,
        'effective_controller': controller,
        'settings': settings,
        'options': options,
        'execution_target': target,
        'helper_bindings': deepcopy(bindings),
        'helpers_bound': bound,
        'operational_limits': 'unlimited',
        'local_upstream_retry': deepcopy(LOCAL_UPSTREAM_RETRY),
        'local_provider_wait': deepcopy(LOCAL_PROVIDER_WAIT),
        'qdrant_connection_close': True,
        'manifest': manifest,
        'source_sha256': files['data/task1_train_files_2026/cases/' + query_id]['sha256'],
        'fresh': True,
        'inherited_state': False,
        'cpu_backend': 'local',
        'qdrant_backend': 'existing_local_read_only',
    }
    if strict:
        value['acceptance_scope'] = entry['acceptance_scope']
        value['entry_path'] = config
    if history_source is not None:
        value.update(fresh=False, inherited_state=True, history_source=deepcopy(history_source))
    storage.write(directory / 'PLAN.json', value)
    return value


def inspect(root, directory):
    root = Path(root).resolve()
    value = storage.read(Path(directory) / 'PLAN.json')
    if value.get('version') not in (VERSION, INTEGRITY_VERSION, FULL_CASE_VERSION, RECOVERY_VERSION, COMPACT_VERSION) or value.get('root') != str(root):
        raise ValueError('Local plan version/root changed')
    compact = value['version'] == COMPACT_VERSION
    strict = compact or value['version'] in (INTEGRITY_VERSION, FULL_CASE_VERSION, RECOVERY_VERSION)
    recovery = compact or value['version'] == RECOVERY_VERSION
    if strict:
        entry = _entry(root, value['entry_path'])
        full_case = value['version'] in (FULL_CASE_VERSION, RECOVERY_VERSION)
        expected_scope = value['acceptance_scope'] if compact else 'full_case_v1' if full_case else 'survey_only_v1'
        expected_schema = (
            'cm4-local-runtime-entry-compact-v1' if compact else
            'cm4-local-runtime-entry-v4' if recovery else
            'cm4-local-runtime-entry-v3' if full_case else
            'cm4-local-runtime-entry-v2'
        )
        if (value['entry'] != entry or value.get('acceptance_scope') != expected_scope
                or entry['schema_version'] != expected_schema or entry['acceptance_scope'] != expected_scope
                or (not compact and not full_case and value['query_id'] != '024310.txt')
                or value['options'].get('survey_integrity_policy') != entry['survey_integrity_policy']):
            raise ValueError('Local survey integrity policy/scope mismatch')
        if recovery and value['options'].get('generation_recovery_policy') != entry['generation_recovery_policy']:
            raise ValueError('Local generation recovery policy mismatch')
    elif 'acceptance_scope' in value or 'survey_integrity_policy' in value.get('options', {}) or 'survey_integrity_policy' in value.get('entry', {}):
        raise ValueError('Legacy local plan cannot activate survey integrity')
    if compact:
        from pipeline_v2.experiments.context_manager_v2.compact_survey.runtime import enforce_isolation, validate_option
        enforce_isolation(root, directory)
        validate_option(value['options'].get('compact_survey'))
        from pipeline_v2.experiments.context_manager_v2.compact_survey.runtime import validate_effective
        validate_effective(value['configuration'])
        if value['options']['compact_survey'] != entry['compact_survey'] or value.get('history_source') is not None:
            raise ValueError('Compact survey pins/history mismatch')
    elif 'compact_survey' in value.get('options', {}) or 'compact_survey' in value.get('entry', {}):
        raise ValueError('Legacy plan cannot activate compact survey')
    effective_profile = profile_option(value.get('options', {}))
    entry_profile = profile_option(value.get('entry', {}))
    if effective_profile != entry_profile:
        raise ValueError('Compact Case Profile entry/options mismatch')
    validate_policy(value.get('local_provider_wait'))
    for name, record in value['manifest']['files'].items():
        path = contained(root, name)
        if path.stat().st_size != record['bytes'] or digest(path) != record['sha256']:
            raise ValueError('Local input/source drift: ' + name)
    helper_bindings(value['configuration'], value['helper_bindings'], root)
    return value
