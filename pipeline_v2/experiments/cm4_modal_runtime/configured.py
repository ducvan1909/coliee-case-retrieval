"""Versioned configured execution; never reinterpret a historical sealed spec."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path

from pipeline_v2.configuration import validate_snapshot, validate_binding
from pipeline_v2.configuration.core import canonical
from .bundle import contained, digest, read_json, write_once, verified_source_digest

LEGACY_VERSION = 'cm4-configured-fresh-v1'
SHARED_CONTEXT_VERSION = 'cm4-configured-fresh-v2'
VERSION = 'cm4-configured-fresh-v3'
PARAGRAPH_CONTEXT_VERSION = 'cm4-configured-fresh-v4'
SUPPORTED_VERSIONS = (LEGACY_VERSION, SHARED_CONTEXT_VERSION, VERSION, PARAGRAPH_CONTEXT_VERSION)
TARGET_VERSION = 'cm4-configured-target-v1'
DEPLOYMENT_SOURCES = {
    'controller': 'pipeline_v2/deployments/configured_controller/app.py',
    'embedding': 'pipeline_v2/deployments/modal_opt_v2/qwen3_embed.py',
    'reranker': 'pipeline_v2/deployments/configured_reranker/app.py',
    'cpu': 'pipeline_v2/deployments/modal_cm4_runtime/app.py',
}


def snapshot_of(value):
    snapshot = value.snapshot() if hasattr(value, 'snapshot') else deepcopy(value)
    validate_snapshot(snapshot)
    return snapshot


def portable_spec(spec):
    """Paths used to locate the worker are not the admitted run identity."""
    value = deepcopy(spec)
    for name in ('data_root', 'workdir', 'job_dir'):
        value.pop(name, None)
    if value.get('version') == 'cm4-configured-transition-successor-v1':
        part = value.get('transition_successor')
        if isinstance(part, dict):
            part.pop('source_work', None)
    return value


def relocate_spec(previous, current):
    """Allow only worker-root mapping; keep the previous bytes as separate proof."""
    if portable_spec(previous) != portable_spec(current):
        raise ValueError('Restored configured spec changed semantics')
    return deepcopy(current)


def target_of(snapshot):
    snapshot = snapshot_of(snapshot)
    return {'version': TARGET_VERSION, **deepcopy(snapshot['target'])}


def validate_target(target):
    if not isinstance(target, dict) or target.get('version') != TARGET_VERSION:
        raise ValueError('Expected configured execution target')
    # Full schema is checked through the sealed snapshot, not legacy migration pins.
    for key in ('workspace', 'environment', 'apps', 'storage', 'function_ids'):
        if key not in target:
            raise ValueError('Incomplete configured target')
    return target


def lookup(modal, target, role, *, return_instance=False):
    """Lazy lookup with the admitted environment and exact generation pin."""
    validate_target(target)
    if modal.Workspace.from_context().hydrate().name != target['workspace']:
        raise RuntimeError('Configured workspace differs')
    entry = target['apps'][role]
    instance = None
    if role == 'cpu':
        method = modal.Function.from_name(entry['app'], entry['method'],
                                           environment_name=target['environment']).hydrate()
    else:
        instance = modal.Cls.from_name(entry['app'], entry['class'],
                                      environment_name=target['environment'])()
        method = getattr(instance, entry['method']).hydrate()
    if not target['function_ids'].get(role) or method.object_id != target['function_ids'][role]:
        raise RuntimeError('Configured function identity differs')
    return (method, instance) if return_instance else method


def budgets(snapshot):
    p = snapshot['policy']
    return {
        'controller': {'max_requests': p['controller_requests'], 'max_actions': p['controller_requests'],
            'max_input_tokens': p['controller_requests'] * p['max_input_tokens'],
            'max_payload_tokens': p['max_input_tokens'], 'max_output_tokens': p['max_output_tokens'],
            'max_total_tokens': None, 'max_retries': 0},
        'embedding': {'max_requests': p['embedding_requests'], 'max_input_tokens': p['embedding_input_tokens']},
        'reranker': {'max_requests': p['reranker_requests'], 'max_reserved_tokens': p['reranker_reserved_tokens']},
    }


def descriptor(snapshot, *, version=VERSION):
    from .runtime_profile import fresh_descriptor, shared_context_descriptor, evidence_continuity_descriptor, paragraph_context_descriptor
    if version not in SUPPORTED_VERSIONS:
        raise ValueError('Unknown configured spec version')
    result = (paragraph_context_descriptor() if version == PARAGRAPH_CONTEXT_VERSION else
              evidence_continuity_descriptor() if version == VERSION else
              shared_context_descriptor() if version == SHARED_CONTEXT_VERSION else fresh_descriptor())
    p = snapshot['policy']
    result.update(version=version, max_input_tokens=p['max_input_tokens'],
                  max_output_tokens=p['max_output_tokens'], survey_options=deepcopy(p['survey_options']))
    result['shortlist'].update(review_hit_limit=p['review_limit'], rerank_pool_limit=p['pool_limit'])
    result['helper_allowance'].update({k: v for k, v in budgets(snapshot).items() if k != 'controller'})
    return result


def verify_helper_models(snapshot, corpus_profile):
    """Changing the account is safe; changing the corpus encoding is not."""
    from pipeline_v2.experiments.context_manager_v2 import reranker_protocol as r
    # Deployment placement is independent of the cached embedding semantics.
    placement = {'modal_app', 'modal_class', 'modal_volume', 'gpu', 'scaledown_window_seconds'}
    configured = snapshot['models']['embedding']
    actual = corpus_profile['embedding']
    if {k:v for k,v in configured.items() if k not in placement} != {k:v for k,v in actual.items() if k not in placement}:
        raise ValueError('Embedding profile requires a compatible new corpus; existing vectors cannot be reinterpreted')
    rank = snapshot['models']['reranker']
    for key, value in {'model':r.MODEL, 'revision':r.REVISION, 'max_tokens':r.MAX_TOKENS,
                       'batch_size':r.BATCH_SIZE, 'instruction':r.INSTRUCTION, 'gpu':'L4'}.items():
        if rank[key] != value:
            raise ValueError('Reranker profile requires a new verified helper cache contract')


def expected_deployment_sources(manifest):
    try:
        return {role:manifest['code'][name] for role,name in DEPLOYMENT_SOURCES.items()}
    except KeyError:
        raise ValueError('Configured deployment source closure is incomplete') from None


def build_spec(root, manifest, manifest_sha, workdir, configuration, query_id, *,
               authorized=False, deployment_receipts=None, version=VERSION):
    """Prepare from verified corpus inputs; no legacy single-account factory."""
    from .runtime_profile import apply_fresh, apply_shared_context, apply_evidence_continuity, apply_paragraph_context
    if version not in SUPPORTED_VERSIONS:
        raise ValueError('Unknown configured spec version')
    root, workdir = Path(root).resolve(), Path(workdir).resolve()
    snapshot = snapshot_of(configuration)
    if type(authorized) is not bool:
        raise ValueError('Execution authorization must be explicit boolean')
    if deployment_receipts is not None:
        validate_binding(snapshot, deployment_receipts, expected_sources=expected_deployment_sources(manifest))
        for role, receipt in deployment_receipts.items():
            snapshot['target']['function_ids'][role] = receipt['function_id']
    if authorized and deployment_receipts is None:
        raise ValueError('Execution requires verified deployment bindings')
    if not isinstance(query_id, str) or Path(query_id).name != query_id or not query_id.endswith('.txt'):
        raise ValueError('Query must be a corpus case file')
    parent_path = contained(root, manifest['parent_spec'])
    record = manifest['files'].get(manifest['parent_spec'])
    if record != {'sha256':digest(parent_path), 'bytes':parent_path.stat().st_size}:
        raise ValueError('Configured parent spec differs from its manifest')
    parent = read_json(parent_path)
    source = 'data/task1_train_files_2026/cases/' + query_id
    actual = digest(contained(root, source))
    if manifest['files'].get(source, {}).get('sha256') != actual or parent['expected_sources'].get(query_id) != actual:
        raise ValueError('Configured query source differs')
    caps = budgets(snapshot)
    cfg = deepcopy(parent['settings'])
    cfg.update(query_id=query_id, tokenizer_dir=snapshot['models']['controller']['tokenizer_dir'],
               budget=caps['controller'], embedding_budget=caps['embedding'])
    cfg['adaptive_config']['search_limit'] = snapshot['policy']['pool_limit']
    apply_options = (apply_paragraph_context if version == PARAGRAPH_CONTEXT_VERSION else
                     apply_evidence_continuity if version == VERSION else
                     apply_shared_context if version == SHARED_CONTEXT_VERSION else apply_fresh)
    options = apply_options(deepcopy(parent['options']))
    options.update(snapshot['policy']['survey_options'])
    if version != PARAGRAPH_CONTEXT_VERSION and (
            options.get('evidence_continuity_policy') == 'paragraph_context_v1'
            or options.get('survey_batch_locality', 'legacy_v1') != 'legacy_v1'):
        raise ValueError('Paragraph context/locality options require configured fresh v4')
    if (version == PARAGRAPH_CONTEXT_VERSION
            and options.get('source_need_decision_policy', 'legacy_v1') != 'legacy_v1'):
        raise ValueError('Paragraph context trial cannot opt into a different source-need decision policy')
    options.update(controller_function_id=snapshot['target']['function_ids']['controller'],
                   reranker_function_id=snapshot['target']['function_ids']['reranker'])
    result = {k: deepcopy(parent[k]) for k in ('expected_snapshot', 'expected_sources', 'expected_structured_outputs_policy')}
    result.update(version=version, configuration=snapshot, configuration_sha256=sha256(canonical(snapshot)).hexdigest(),
        deployment_receipts=deepcopy(deployment_receipts), query_id=query_id, data_root=str(root),
        workdir=str(workdir), job_dir=str(workdir/'native'), manifest_sha256=manifest_sha,
        code=deepcopy(manifest['code']), settings=cfg, options=options,
        model_pin=deepcopy(snapshot['models']['controller']), execution_target=target_of(snapshot),
        runtime_profile=descriptor(snapshot, version=version), checkpoint_format='delta-v1',
        controller_budget=caps['controller'], embedding_budget=caps['embedding'], reranker_budget=caps['reranker'],
        blocked_queries=[], fresh_case={'independent_case':True, 'configuration_version':version},
        fresh_case_restart=True, inherited_parent_state=False, old_cache_live_consumer_enabled=False,
        allow_provider_execution=authorized, campaign={'version':version,'known_input_tokens':0,
            'known_output_tokens':0,'allowance_reset':False,'complete_cost_known':False})
    if snapshot['models']['controller'].get('transport'):
        result['expected_structured_outputs_policy'] = {
            'backend':'openrouter_json_schema_v1','strict':True,'host_validation_required':True}
    if deployment_receipts:
        # The controller source is witnessed by binding; never use an old source pin.
        policy = result['expected_structured_outputs_policy']
        if 'deployment_source_sha256' in policy and not snapshot['models']['controller'].get('transport'):
            policy['deployment_source_sha256'] = deployment_receipts['controller']['source_sha256']
    return result


def prepare_spec(root, manifest_path, workdir, output, configuration, query_id, **kwargs):
    manifest = read_json(manifest_path)
    spec = build_spec(root, manifest, digest(manifest_path), workdir, configuration, query_id, **kwargs)
    validate_spec(spec, manifest, root, workdir)
    write_once(output, spec)
    return spec


def main(argv=None):
    """Local-only spec preparation/inspection; no provider operation is exposed."""
    import argparse
    import json
    from pipeline_v2.configuration import load_configuration
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('command', choices=('prepare', 'inspect'))
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--manifest', type=Path, required=True)
    parser.add_argument('--workdir', type=Path, required=True)
    parser.add_argument('--spec', type=Path, required=True)
    parser.add_argument('--configuration-snapshot', type=Path)
    parser.add_argument('--config')
    parser.add_argument('--env-file')
    parser.add_argument('--query-id')
    parser.add_argument('--spec-version', choices=SUPPORTED_VERSIONS, default=VERSION,
                        help='Explicit opt-in version; defaults remain configured fresh v3')
    args = parser.parse_args(argv)
    if args.command == 'prepare':
        if not args.query_id:
            parser.error('prepare requires --query-id')
        if args.configuration_snapshot:
            if args.config or args.env_file:
                parser.error('A resolved snapshot cannot be combined with config/env selection')
            from pipeline_v2.configuration.core import _read
            cfg = snapshot_of(_read(args.configuration_snapshot))
        else:
            cfg = load_configuration(args.root, config=args.config, env_file=args.env_file)
        spec = prepare_spec(args.root, args.manifest, args.workdir, args.spec, cfg, args.query_id,
                            version=args.spec_version)
    else:
        spec = read_json(args.spec)
        validate_spec(spec, read_json(args.manifest), args.root, args.workdir)
    print(json.dumps({'status':'local_configured_spec_valid', 'configuration_sha256':spec['configuration_sha256'],
                      'provider_calls':0, 'allow_provider_execution':spec['allow_provider_execution']}))
    return 0




def validate_spec(spec, manifest, root, workdir, *, allow_execution=False):
    if spec.get('version') == 'cm4-configured-budget-successor-v1':
        from .budget_successor import validate_spec as validate_successor
        return validate_successor(spec, manifest, root, workdir, allow_execution=allow_execution)
    if spec.get('version') == 'cm4-configured-transition-successor-v1':
        from .query_transition_successor import validate_spec as validate_transition_successor
        return validate_transition_successor(spec, manifest, root, workdir, allow_execution=allow_execution)
    if spec.get('version') not in SUPPORTED_VERSIONS:
        raise ValueError('Unknown configured spec version')
    if allow_execution and spec.get('allow_provider_execution') is not True:
        raise ValueError('Configured execution is not authorized')
    expected = build_spec(root, manifest, spec['manifest_sha256'], workdir, spec['configuration'], spec['query_id'],
        authorized=spec['allow_provider_execution'], deployment_receipts=spec.get('deployment_receipts'),
        version=spec['version'])
    if spec != expected:
        raise ValueError('Configured spec changed after preparation')
    for name, pin in manifest['code'].items():
        if verified_source_digest(root, name, pin, manifest) != pin:
            raise ValueError('Configured source differs: ' + name)
    return spec


if __name__ == '__main__':
    raise SystemExit(main())
