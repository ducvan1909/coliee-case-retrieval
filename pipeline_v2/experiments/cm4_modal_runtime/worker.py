"""Isolated all-cloud solver process. Import only the verified bundle's source."""
import argparse
from contextlib import ExitStack
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import sleep


def main():
    parser = argparse.ArgumentParser()
    for key in ('spec', 'spec-sha256', 'manifest', 'ipc'):
        parser.add_argument('--'+key, required=True)
    parser.add_argument('--mode', choices=('prepare', 'run'), default='run')
    parser.add_argument('--max-new-controller-calls', type=int, default=4)
    parser.add_argument('--allow-materialization', action='store_true')
    parser.add_argument('--restart-worker', action='store_true')
    args = parser.parse_args()
    # The coordinator owns interruption and process quiescence. Do not turn a
    # container SIGINT into an unknown terminal receipt in the isolated child;
    # the coordinator terminates/reaps it and retains the last durable cut.
    path = Path(args.spec)
    if sha256(path.read_bytes()).hexdigest() != args.spec_sha256:
        raise RuntimeError('Cloud native spec changed')
    spec = json.loads(path.read_bytes())
    from pipeline_v2.experiments.cm4_modal_runtime.compact_profile_telemetry import reject_unsupported
    reject_unsupported(spec.get('options', {}))
    if spec.get('version')in ('cm4-survey-b-resume-v1','cm4-independent-fresh-case-v1','cm4-independent-fresh-case-v2','cm4-independent-fresh-case-v3','cm4-independent-fresh-case-v4','cm4-independent-fresh-case-v6','cm4-live-checkpoint-continuation-v1','cm4-v5-catalog-recovery-v1','cm4-frozen-query-replay-v1','cm4-configured-fresh-v1','cm4-configured-fresh-v2','cm4-configured-fresh-v3'):
        import signal
        signal.signal(signal.SIGINT,signal.SIG_IGN)
    root = Path(spec['data_root']).resolve()
    sys.dont_write_bytecode = True
    sys.path.insert(0, str(root))
    from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, write_once, digest
    from pipeline_v2.experiments.cm4_modal_runtime.checkpoint_diagnostics import require_checkpoint_ack
    from pipeline_v2.checkpoint_tracking import Registry,activate
    from pipeline_v2.experiments.cm4_modal_runtime.native import validate_native_spec
    manifest = read_json(args.manifest)
    workdir = Path(spec['workdir'])
    if spec['manifest_sha256'] != digest(args.manifest):
        raise RuntimeError('Cloud native manifest binding differs')
    validate_native_spec(spec, manifest, root, workdir, allow_execution=args.mode == 'run')
    ipc = Path(args.ipc)
    count = 0
    delta=spec.get('checkpoint_format')=='delta-v1'
    registry=Registry({'work':workdir,'m3_runtime':root/'pipeline_v2/artifacts/m3_full_search_runtime_v1'},
        excluded=('work/pre-effect-source/restored','work/clean-source/restored')) if delta else None

    def checkpoint(reason):
        nonlocal count
        count += 1
        request = ipc/f'{count:08d}.request.json'
        ack = ipc/f'{count:08d}.ack.json'
        # Publish complete IPC requests atomically on container-local disk.
        staged = request.with_suffix('.tmp')
        def persist(changes=None):
            write_once(staged, {'reason': reason,**({'changes':changes}if changes is not None else {})})
            staged.replace(request)
            while not ack.exists():sleep(.05)
            return require_checkpoint_ack(read_json(ack))
        if registry is not None:
            with registry.barrier()as changes:return persist(changes)
        return persist()

    from contextlib import nullcontext
    with activate(registry)if registry is not None else nullcontext():
        try:
            result = execute(spec, root, workdir, checkpoint, mode=args.mode, manifest=manifest,
                             max_new_controller_calls=args.max_new_controller_calls,
                             allow_materialization=args.allow_materialization,restart_worker=args.restart_worker)
        except BaseException as exc:
            result = {'status': 'unknown', 'safe_to_resume': False, 'prediction': None,
                      'error': {'type': type(exc).__name__, 'message': str(exc)},
                      'cost': {'input_tokens': None, 'output_tokens': None, 'latency_ms': None}}
        write_once(workdir/('continuation-preflight.json' if args.mode == 'prepare' else 'native-result.json'), result)
        if registry is not None:
            # Even when a failed checkpoint latched the registry, report the
            # pending changes; parent must fail closed, never restart provider.
            changes={'files':[{'path':n,'replace':r}for n,r in sorted(registry.files)],
                'databases':sorted(registry.databases),'stores':list(registry.stores.values()),'writer_quiescent':True}
            write_once(ipc/'terminal-changes.json',changes)


def execute(spec, root, workdir, checkpoint, *, mode='run', manifest=None,
            max_new_controller_calls=4, allow_materialization=False,restart_worker=False):
    import modal
    from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,write_once,digest
    from types import SimpleNamespace
    from pipeline_v2.agent_harness import RunIdentity
    from pipeline_v2.agent_harness.contracts import Budget, fingerprint
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport, APP_NAME
    from pipeline_v2.agent_harness.selection import select_supported_cases, selector_fingerprint
    from pipeline_v2.experiments.context_manager_v2 import live, engine as engine_module, citation_contract
    from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy, citation_instructions
    from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
    from pipeline_v2.experiments.context_manager_v2.reranker_modal import ModalReranker
    from pipeline_v2.experiments.context_manager_v2 import reranker_protocol
    from pipeline_v2.experiments.cm4_modal_runtime.raw_capture import wrap_transport
    from pipeline_v2.experiments.cm4_modal_runtime.provider_budget import BudgetedReranker
    from pipeline_v2.experiments.cm4_modal_runtime.controller_budget import install_controller_budget
    from pipeline_v2.experiments.cm4_modal_runtime.worker_primitives import worker_lock, _cost
    from pipeline_v2.experiments.uncapped_probe.runner import Trace
    from pipeline_v2.experiments.cm4_modal_runtime.effects import EffectJournal, FunctionProxy,bind_controller_transport
    from pipeline_v2.full_search.local_fast import FastScheduleVectors
    from pipeline_v2.full_search import hybrid as hybrid_module
    from pipeline_v2.m6_hybrid import AccountedSparseHybridSession

    if spec.get('version') in ('cm4-cloud-native-v1','cm4-independent-fresh-case-v1',
            'cm4-independent-fresh-case-v2','cm4-independent-fresh-case-v3',
            'cm4-independent-fresh-case-v4','cm4-independent-fresh-case-v5'):
        raise ValueError('Legacy fresh execution retired; use its original sealed runtime for historical replay')
    configured = spec.get('version') in ('cm4-configured-fresh-v1','cm4-configured-fresh-v2','cm4-configured-fresh-v3')
    snapshot = spec.get('configuration') if configured else None
    if configured:
        from pipeline_v2.experiments.cm4_modal_runtime.configured import validate_spec, lookup
        validate_spec(spec, manifest, root, workdir, allow_execution=mode=='run')
    if spec.get('fresh_case') and spec.get('version') not in ('cm4-independent-fresh-case-v6','cm4-configured-fresh-v1','cm4-configured-fresh-v2','cm4-configured-fresh-v3'):
        raise ValueError('Fresh worker requires the consolidated versioned profile')
    job = Path(spec['job_dir'])
    continuation = spec.get('continuation')
    migration = spec.get('migration')
    recovery = spec.get('recovery')
    account_migration = spec.get('account_migration')
    pre_effect = spec.get('pre_effect')
    clean_boundary = spec.get('clean_boundary')
    fresh_case = spec.get('fresh_case')
    query_replay = spec.get('query_replay')
    if query_replay is not None:
        from pipeline_v2.experiments.cm4_modal_runtime import query_replay as replay_core
        replay_core.validate_spec(spec,manifest,root,workdir,allow_execution=mode=='run')
    catalog_recovery = spec.get('catalog_recovery')
    if catalog_recovery is not None:
        from pipeline_v2.experiments.cm4_modal_runtime import catalog_recovery as catalog_core
        if spec.get('version') != catalog_core.VERSION:
            raise RuntimeError('Catalog recovery part requires its exact version')
        catalog_core.validate_spec(spec,manifest,root,workdir,allow_execution=mode=='run')
    profile = spec.get('runtime_profile')
    if not configured and (profile is not None or spec.get('version') == 'cm4-independent-fresh-case-v6'):
        from pipeline_v2.experiments.cm4_modal_runtime import runtime_profile
        validator=runtime_profile.validate_fresh if spec.get('version')=='cm4-independent-fresh-case-v6' or catalog_recovery is not None or query_replay is not None else runtime_profile.validate
        validator(profile,spec.get('options',{}))
    live_checkpoint = spec.get('live_checkpoint')
    survey_resume = None if live_checkpoint else spec.get('survey_b_resume')
    provider_gate_open = not bool(survey_resume or live_checkpoint or catalog_recovery or query_replay or restart_worker)
    execution_target = spec.get('execution_target')
    if mode not in ('prepare', 'run') or type(max_new_controller_calls) is not int or max_new_controller_calls <= 0:
        raise ValueError('Invalid native invocation scope')
    if mode == 'run' and spec.get('allow_provider_execution') is not True:
        raise RuntimeError('Native provider execution is disabled')
    if mode == 'prepare' and (spec.get('allow_provider_execution') or allow_materialization):
        raise RuntimeError('Preparation must authorize zero provider effects')
    if migration and mode == 'run':
        remaining = spec['controller_budget']['max_requests']-migration['contract']['source_usage']['requests']
        if max_new_controller_calls != remaining or not allow_materialization:
            raise RuntimeError('Full migration requires the exact remaining scope and bounded materialization')
    if recovery and (mode != 'run' or max_new_controller_calls != 1029 or not allow_materialization):
        raise RuntimeError('Recovery requires the exact remaining request scope and bounded materialization')
    if account_migration and (mode != 'run' or max_new_controller_calls != 931 or not allow_materialization):
        raise RuntimeError('Account migration requires the exact remaining scope and bounded materialization')
    if pre_effect and mode=='run'and (max_new_controller_calls!=903 or not allow_materialization):
        raise RuntimeError('Pre-effect continuation requires its exact remaining scope and bounded materialization')
    if clean_boundary and mode=='run'and (max_new_controller_calls!=814 or not allow_materialization):
        raise RuntimeError('Clean-boundary continuation requires its exact remaining scope and bounded materialization')
    if fresh_case and (continuation or migration or recovery or account_migration or pre_effect or clean_boundary):
        raise RuntimeError('Independent case cannot import a historical branch')
    if fresh_case and mode=='run'and (max_new_controller_calls != (spec['controller_budget']['max_requests'] if configured else 1109) or not allow_materialization):
        raise RuntimeError('Fresh case requires its exact finite scope and bounded materialization')
    if query_replay:
        if any((continuation,migration,recovery,account_migration,pre_effect,clean_boundary,fresh_case,survey_resume,live_checkpoint,catalog_recovery)):
            raise RuntimeError('Query replay cannot import another execution branch')
        if mode=='run'and(max_new_controller_calls!=1059 or not allow_materialization):
            raise RuntimeError('Query replay requires its exact review scope, generation is charged separately')
        if not restart_worker and (job/'session').exists():
            raise RuntimeError('Query replay requires a fresh child ledger')
    if catalog_recovery:
        if any((continuation,migration,recovery,account_migration,pre_effect,clean_boundary,fresh_case,survey_resume,live_checkpoint)):
            raise RuntimeError('Catalog recovery cannot import another execution branch')
        if mode=='run' and (max_new_controller_calls!=1080 or not allow_materialization):
            raise RuntimeError('Catalog recovery requires its exact remaining controller scope')
        from pipeline_v2.experiments.cm4_modal_runtime.worker_restart import baseline_path
        if not restart_worker and (job/'session').exists():
            raise RuntimeError('Catalog recovery requires a fresh child ledger')
        if not restart_worker or not baseline_path(workdir).is_file():
            catalog_core.carry_paid_state(catalog_recovery,workdir,
                root/'pipeline_v2/artifacts/m3_full_search_runtime_v1')
    if survey_resume:
        if any((continuation,migration,recovery,account_migration,pre_effect,clean_boundary,fresh_case)):
            raise RuntimeError('Survey resume cannot use another import/fresh branch')
        if mode=='run' and (max_new_controller_calls!=1096 or not allow_materialization):
            raise RuntimeError('Survey resume requires its remaining finite scope')
    if live_checkpoint:
        from pipeline_v2.experiments.cm4_modal_runtime import live_checkpoint as checkpoint_core
        from pipeline_v2.experiments.cm4_modal_runtime import abandoned_generation
        checkpoint_core.validate_contract(live_checkpoint['contract'])
        if any((continuation,migration,recovery,account_migration,pre_effect,clean_boundary,fresh_case,survey_resume)):
            raise RuntimeError('Live checkpoint cannot use another import branch')
        if mode=='run'and(max_new_controller_calls!=1014 or not allow_materialization):
            raise RuntimeError('Live checkpoint requires its exact remaining scope')
        from pipeline_v2.experiments.cm4_modal_runtime.worker_restart import baseline_path
        if not restart_worker and (job/'session').exists():
            raise RuntimeError('Live checkpoint requires a fresh child ledger')
        if not restart_worker or not baseline_path(workdir).is_file():
            checkpoint_core.carry_paid_state(live_checkpoint['source_work'],live_checkpoint['source_m3'],
                workdir,root/'pipeline_v2/artifacts/m3_full_search_runtime_v1')
    if restart_worker and (mode!='run' or not(fresh_case or survey_resume or live_checkpoint or catalog_recovery or query_replay)):
        raise RuntimeError('Worker restart supports only the reviewed fresh/survey-resume modes')
    from pipeline_v2.experiments.cm4_modal_runtime.worker_restart import baseline_path
    continuing_worker=restart_worker and baseline_path(workdir).is_file()
    if not restart_worker and not live_checkpoint and not catalog_recovery and not query_replay and job.exists() and any(job.iterdir()):
        raise RuntimeError('Fresh cloud native worker refuses existing state; inspect effects, never resend')
    if continuing_worker and not(job/'session/events.sqlite3').is_file():
        raise RuntimeError('Restart requires the restored native ledger')
    journal = EffectJournal(workdir/'effects', checkpoint,
        blocked_query_hashes=[x['query_sha256'] for x in spec['blocked_queries']],
        controller_capture_root=job/'raw_requests')
    if not continuing_worker and not live_checkpoint:journal.assert_clean()
    cfg, options = spec['settings'], spec['options']
    for name, expected in spec['expected_sources'].items():
        raw = (root/'data/task1_train_files_2026/cases'/name).read_bytes()
        if sha256(raw).hexdigest() != expected:
            raise RuntimeError('Cloud raw source differs')

    def remote_factory():
        if not provider_gate_open:
            raise RuntimeError('Survey resume provider gate is not durable')
        if configured:
            method = lookup(modal, execution_target, 'controller')
            return SimpleNamespace(generate=FunctionProxy(method, journal, 'controller'))
        instance = modal.Cls.from_name(APP_NAME, 'Qwen',
            **({'environment_name':execution_target['environment']} if execution_target else {}))()
        method = instance.generate.hydrate()
        if method.object_id != options['controller_function_id']:
            raise RuntimeError('Controller function ID differs')
        return SimpleNamespace(generate=FunctionProxy(method, journal, 'controller'))

    class CloudEmbedding:
        def __init__(self, profile):
            if not provider_gate_open:
                raise RuntimeError('Survey resume helper gate is not durable')
            p = profile['embedding']
            if configured:
                method = lookup(modal, execution_target, 'embedding')
                self.method = FunctionProxy(method, journal, 'embedding')
                return
            instance = modal.Cls.from_name(p['modal_app'], p['modal_class'],
                **({'environment_name':execution_target['environment']} if execution_target else {}))()
            method = instance.encode.hydrate()
            expected = (execution_target['function_ids']['embedding'] if execution_target else
                read_json(root/'cache/gw3/plan.json')['runtime']['embedding_function_id'])
            if method.object_id != expected:
                raise RuntimeError('Embedding function ID differs')
            self.method = FunctionProxy(method, journal, 'embedding')

        def encode(self, texts, kind='document'):
            return self.method.remote(texts, kind)

    class CloudSearchSession(AccountedSparseHybridSession):
        def __init__(self, root, journal):
            super().__init__(root, journal)
            resources = snapshot['resources'] if configured else {}
            if configured:
                from pipeline_v2.m6_hybrid import M6Qdrant
                from pipeline_v2.deployments.modal_cm4_runtime.qdrant_service import sidecar_endpoint
                previous = self.db
                self.db = M6Qdrant(sidecar_endpoint(resources)[0], self.manifest['collection'],
                    self.fingerprint, self.dimensions, timeout=previous.timeout)
                previous.session.close()
            self.vectors = FastScheduleVectors(self.lexical.reader, self.vectors.cache,
                **({'max_bytes':resources['vector_cache_mib']*1024**2,'workers':resources['vector_workers']} if configured else {}))

    contract = citation_contract.VERSION
    survey_keys=('survey_read_order','survey_pack_mode','survey_boundary_policy',
                 'survey_priority_group_size','survey_max_primary_windows')
    survey_options={}
    if any(key in options for key in survey_keys):
        validator=getattr(live,'survey_runtime_options',None)
        if validator is None:
            raise RuntimeError('Frozen solver does not support prepared survey reading options')
        survey_options=validator({**options,'survey_completion_policy':
                                 options.get('survey_completion_policy','model_controlled_v1')})
    instructions = citation_instructions('citation_v2')
    if configured:
        from pipeline_v2.agent_harness.modal_qwen import ProfiledQwenTransport
    transport_type = wrap_transport(ProfiledQwenTransport if configured else ModalQwenTransport, job,
        expected_policy=spec['expected_structured_outputs_policy'])
    transport_type=bind_controller_transport(transport_type,journal)
    transport = transport_type(root/cfg['tokenizer_dir'], instructions=instructions,
                               wait_seconds=None, remote_factory=remote_factory,
        **({'model_profile':snapshot['models']['controller'],'resources':snapshot['resources']} if configured else {}))
    policy = InputPolicy(transport, catalog_profile=options.get('catalog_profile', 'compact_catalog_v1'),
        instruction_profile=options.get('instruction_profile', 'phase_instructions_v1'),
        survey_completion_policy=options.get('survey_completion_policy', 'model_controlled_v1'),
        decision_contract=contract, citation_prompt_version='citation_v2',
        source_query_contract=options.get('source_query_contract','cm4-source-bound-v2'),
        evidence_continuity_policy=options.get('evidence_continuity_policy','legacy_v1'),
        source_need_decision_policy=options.get('source_need_decision_policy','legacy_v1'))
    trace = Trace(job)
    with worker_lock(job), ExitStack() as stack:
        lexical = live.SparseSession(root)
        stack.callback(lexical.close)
        sources = live.SourceToolsSession(root, snapshot=lexical)
        stack.callback(sources.close)
        actual = {'full_manifest_sha256': lexical.binding['manifest.json'],
                  'sparse_manifest_sha256': lexical.index_binding['manifest.json'],
                  'embedding_fingerprint': lexical.manifest['embedding_fingerprint'],
                  'collection': lexical.manifest['collection']}
        if actual != spec['expected_snapshot']:
            raise RuntimeError('Cloud retrieval snapshot differs')
        tools = live.MapFirstQueryTools(sources, lexical, spec['query_id'], byte_budget=cfg['byte_budget'],
            map_limit=cfg['map_limit'], navigation_config=live.QueryNavigationConfig(**cfg['query_navigation']),
            count_tokens=transport.count_tokens,
            **({'output_token_cap':spec['controller_budget']['max_output_tokens']} if configured else {}))
        initial, whole = tools.query_start()
        hybrid = live.HybridSearch(root, job, live.EmbeddingBudget(**spec['embedding_budget']),
            session_factory=CloudSearchSession, expected_snapshot=actual)
        stack.callback(hybrid.close)
        rank = ModalReranker(job/'reranker', options['reranker_function_id'])
        if configured:
            from pipeline_v2.experiments.cm4_modal_runtime.configured import verify_helper_models
            verify_helper_models(snapshot, lexical.manifest['profile'])
        class PinnedRank:
            def __call__(self, query, documents):
                if not provider_gate_open:
                    raise RuntimeError('Survey resume reranker gate is not durable')
                if rank.method is None:
                    method = (lookup(modal, execution_target, 'reranker') if configured else
                        modal.Cls.from_name(reranker_protocol.APP_NAME, 'Reranker',
                        **({'environment_name':execution_target['environment']} if execution_target else {}))().score.hydrate())
                    if method.object_id != rank.function_id:
                        raise RuntimeError('Reranker function ID differs')
                    rank.method = FunctionProxy(method, journal, 'reranker')
                return budget_rank(query, documents)
            def usage(self):
                return budget_rank.usage()
        budget_rank = BudgetedReranker(rank, spec['reranker_budget'], allow_provider=True)
        reranker = PinnedRank()
        dual = DualSearch(reranker, fallback=lambda case, text: sources.search_case(case, text, limit=2)['hits'],
                          pool_limit=cfg['adaptive_config']['search_limit'],
                          **({'review_limit':snapshot['policy']['review_limit']} if configured else {}))
        if configured:
            from pipeline_v2.experiments.cm4_modal_runtime.configured import portable_spec
        stable_spec = portable_spec(spec) if configured else spec
        identity = RunIdentity(job.name, spec['query_id'], whole.source_hash,
            fingerprint(lexical.binding), fingerprint(lexical.index_binding), fingerprint(stable_spec),
            fingerprint(spec['model_pin']), transport.prompt_fingerprint, tools.fingerprint, transport.tokenizer_fingerprint)
        def raw_reader(case):
            if case not in spec['expected_sources'] or Path(case).name != case:
                raise RuntimeError('Unknown cloud source')
            raw = (root/'data/task1_train_files_2026/cases'/case).read_bytes()
            if sha256(raw).hexdigest() != spec['expected_sources'][case]:
                raise RuntimeError('Cloud source changed')
            return raw
        old_budget = engine_module.Budget
        if survey_resume or live_checkpoint:
            from pipeline_v2.experiments.cm4_modal_runtime import survey_b_resume as survey_resume_module
            original_resume=live_checkpoint['contract']['original_survey_resume']if live_checkpoint else survey_resume
            run_binding=survey_resume_module.run_binding(original_resume['contract'])
        else:
            run_binding={'cloud_spec':stable_spec}
        engine_module.Budget = lambda *a, **k: Budget(**spec['controller_budget'])
        try:
            engine = engine_module.Engine(job/'session', identity=identity, tools=tools,
                count_tokens=transport.count_tokens, raw_reader=raw_reader,
                config=live.AdaptiveConfig(**cfg['adaptive_config']), initial_observation=initial,
                query_excerpt=whole, hybrid_search=hybrid,
                counter_binding=fingerprint([transport.tokenizer_fingerprint, transport.prompt_fingerprint]),
                execution_mode='live', run_binding=run_binding, gate_enabled=True,
                **({'controller_budget':Budget(**spec['controller_budget'])} if configured else {}),
                embedding_profile=lexical.manifest['profile'], input_policy=policy,
                survey_completion_policy=options.get('survey_completion_policy', 'model_controlled_v1'),
                decision_contract=contract, loop_guard_mode=options.get('loop_guard_mode', 'warn'),
                source_query_contract=options.get('source_query_contract','cm4-source-bound-v2'),
                **({'query_source_context_policy': options['query_source_context_policy']}
                   if 'query_source_context_policy' in options else {}),
                **({'evidence_continuity_policy': options['evidence_continuity_policy']}
                   if 'evidence_continuity_policy' in options else {}),
                selector=select_supported_cases, selector_fingerprint=selector_fingerprint(), dual_search=dual,
                **survey_options)
        finally:
            engine_module.Budget = old_budget
        engine.identity_check_enabled = True
        engine.survey_first = True
        cache = None
        baseline = engine.state().usage()
        if continuing_worker:
            from pipeline_v2.experiments.cm4_modal_runtime import worker_restart
            from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import CloudCacheManager
            original=worker_restart.load_baseline(workdir,spec)
            baseline=original['controller_baseline'];seeded=original['seed']
            helper_baseline=original['helper_baseline']
            limits={'embedding':{'max_requests':spec['embedding_budget']['max_requests'],
                'max_input_tokens':spec['embedding_budget']['max_input_tokens'],
                'max_logical_items':spec['embedding_budget']['max_requests']},
                'reranker':{'max_requests':spec['reranker_budget']['max_requests'],
                    'max_reserved_tokens':spec['reranker_budget']['max_reserved_tokens'],
                    'max_logical_items':spec['reranker_budget']['max_requests']}}
            cache=CloudCacheManager(engine,root,manifest,workdir,checkpoint,
                allow_materialization=allow_materialization,helper_limits=limits,
                execution_target=execution_target,fresh_query=spec['query_id'],checkpoint_source=live_checkpoint,
                catalog_recovery=catalog_recovery,
                **({'retrieval_policy':profile['retrieval_policy']} if profile else {}))
            cache.install(resuming=True);stack.callback(cache.close)
            if live_checkpoint:
                abandoned_generation.restore_authorized_abandon(engine,journal,spec)
                stack.callback(abandoned_generation.install_prepare_authorization(engine))
            worker_restart.recover_controller(engine,transport,journal,spec,checkpoint)
            checkpoint('worker_restart_state_restored_before_provider')
            provider_gate_open=not bool(engine.state().final)
        if catalog_recovery and not continuing_worker:
            from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import CloudCacheManager
            seeded=catalog_core.seed_engine(engine,root,manifest,catalog_recovery)
            baseline=seeded['controller_baseline']
            cache=CloudCacheManager(engine,root,manifest,workdir,checkpoint,
                allow_materialization=allow_materialization,
                helper_limits=catalog_core.helper_limits(spec),execution_target=execution_target,
                fresh_query=spec['query_id'],catalog_recovery=catalog_recovery,
                retrieval_policy=profile['retrieval_policy'])
            cache.install();stack.callback(cache.close);helper_baseline=cache.usage()
            prepared=engine.prepare(admit=False)
            if (prepared.get('status')!='ready' or engine.state().usage()!=baseline
                    or baseline!=catalog_recovery['contract']['source_controller_usage']
                    or helper_baseline['current_missing_items'] or helper_baseline['blocked_items']
                    or journal.blocking_unresolved() or engine.state().in_flight
                    or engine.state().pending_action or engine.state().active_action or engine.state().final):
                raise RuntimeError('Catalog recovery preview is not a clean unchanged paid boundary')
            from pipeline_v2.experiments.cm4_modal_runtime.worker_restart import save_baseline
            save_baseline(workdir,spec,baseline,seeded,helper_baseline)
            checkpoint('catalog_recovery_original_baseline_before_provider')
            if mode=='prepare':
                return {'status':'PASS_CATALOG_RECOVERY_ACTUAL_PREFIX','query_id':spec['query_id'],
                    'seed':seeded,'controller_baseline':baseline,'usage':engine.state().usage(),
                    'cache':helper_baseline,'input_tokens':prepared['input_tokens'],'provider_calls':0,
                    'inherited_parent_state':True,'fresh_case_restart':False,
                    'old_cache_live_consumer_enabled':True,'catalog_recovery':catalog_recovery['contract']}
            provider_gate_open=True
        if query_replay and not continuing_worker:
            from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import CloudCacheManager
            seeded=replay_core.seed_engine(engine,root,manifest,query_replay,workdir)
            baseline=engine.state().usage()
            limits={'embedding':{**spec['embedding_budget'],'max_logical_items':spec['embedding_budget']['max_requests']},
                    'reranker':{**spec['reranker_budget'],'max_logical_items':spec['reranker_budget']['max_requests']}}
            cache=CloudCacheManager(engine,root,manifest,workdir,checkpoint,
                allow_materialization=allow_materialization,helper_limits=limits,
                execution_target=execution_target,fresh_query=spec['query_id'],retrieval_policy=profile['retrieval_policy'])
            cache.install();stack.callback(cache.close);helper_baseline=cache.usage()
            prepared=engine.prepare(admit=False)
            if(prepared.get('status')!='ready'or baseline['requests']!=29 or baseline['actions']!=29
                    or helper_baseline['ready_items']or cache.journal.admissions()or cache.registry.caches
                    or journal.blocking_unresolved()or engine.state().in_flight or engine.state().final):
                raise RuntimeError('Query replay requires original source usage and zero imported retrieval/cache')
            from pipeline_v2.experiments.cm4_modal_runtime.worker_restart import save_baseline
            save_baseline(workdir,spec,baseline,seeded,helper_baseline)
            checkpoint('query_replay_seed_and_baseline_before_review')
            if mode=='prepare':
                return {'status':'PASS_QUERY_REPLAY_ACTUAL_PREFIX','provider_calls':0,'usage':baseline,
                    'seed':seeded,'cache':helper_baseline,'input_tokens':prepared['input_tokens'],
                    'query_generation':replay_core.generation_usage(workdir),'fresh_case_restart':False,
                    'inherited_parent_state':True,'old_cache_live_consumer_enabled':False}
            provider_gate_open=True
        if live_checkpoint and not continuing_worker:
            from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import CloudCacheManager
            seeded=checkpoint_core.seed_engine(engine,root,manifest,live_checkpoint)
            baseline=seeded['controller_baseline']
            abandonment=abandoned_generation.apply_authorized_abandon(engine,journal,spec,checkpoint)
            stack.callback(abandoned_generation.install_prepare_authorization(engine))
            cache=CloudCacheManager(engine,root,manifest,workdir,checkpoint,
                allow_materialization=allow_materialization,
                helper_limits=live_checkpoint['contract']['source_helper_limits'],
                execution_target=execution_target,fresh_query=spec['query_id'],checkpoint_source=live_checkpoint,
                **({'retrieval_policy':profile['retrieval_policy']} if profile else {}))
            cache.install(resuming=True);stack.callback(cache.close);helper_baseline=cache.usage()
            prepared=engine.prepare(admit=False)
            if prepared.get('status')!='ready'or engine.state().usage()['requests']!=95 or journal.blocking_unresolved():
                raise RuntimeError('Live checkpoint next preview is not operationally clean')
            from pipeline_v2.experiments.cm4_modal_runtime.worker_restart import save_baseline
            save_baseline(workdir,spec,baseline,seeded,helper_baseline)
            checkpoint('live_checkpoint_original_baseline_before_provider')
            if mode=='prepare':
                return {'status':'PASS_LIVE_CHECKPOINT_ACTUAL_PREFIX','seed':seeded,'abandonment':abandonment,
                    'usage':engine.state().usage(),'cache':helper_baseline,
                    'input_tokens':prepared['input_tokens'],'provider_calls':0}
            provider_gate_open=True
        if survey_resume and not continuing_worker:
            from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import CloudCacheManager
            seeded=survey_resume_module.seed_engine(engine,root,manifest,survey_resume['source_work'],
                survey_resume['contract'],source_manifest_path=survey_resume['source_manifest_path'])
            baseline=seeded['controller_baseline']
            checkpoint('survey_b_resume_repair_committed_before_provider')
            if engine.state().pending_action:
                engine.execute_pending()
            survey_resume_module.validate_post_action(engine,seeded)
            checkpoint('survey_b_resume_post_action13_durable_before_provider')
            limits={'embedding':{'max_requests':spec['embedding_budget']['max_requests'],
                'max_input_tokens':spec['embedding_budget']['max_input_tokens'],
                'max_logical_items':spec['embedding_budget']['max_requests']},
                'reranker':{'max_requests':spec['reranker_budget']['max_requests'],
                'max_reserved_tokens':spec['reranker_budget']['max_reserved_tokens'],
                'max_logical_items':spec['reranker_budget']['max_requests']}}
            cache=CloudCacheManager(engine,root,manifest,workdir,checkpoint,
                allow_materialization=allow_materialization,helper_limits=limits,
                execution_target=execution_target,fresh_query=spec['query_id'])
            cache.install();stack.callback(cache.close);helper_baseline=cache.usage()
            if (cache.journal.admissions() or cache.registry.caches or helper_baseline['known_input_tokens']
                    or any(helper_baseline['unknown'].values())):
                raise RuntimeError('Survey resume imported helper work')
            prepared=engine.prepare(admit=False)
            if prepared.get('status')!='ready' or engine.state().usage()['requests']!=13 or journal.unresolved():
                raise RuntimeError('Survey resume next preview is not clean')
            if mode=='prepare':
                return {'status':'PASS_SURVEY_B_RESUME_ACTUAL_PREFIX','seed':seeded,
                    'usage':engine.state().usage(),'cache':helper_baseline,
                    'input_tokens':prepared['input_tokens'],'provider_calls':0}
            from pipeline_v2.experiments.cm4_modal_runtime.worker_restart import save_baseline
            save_baseline(workdir,spec,baseline,seeded,helper_baseline)
            checkpoint('worker_invocation_baseline_before_provider')
            provider_gate_open=True
        if continuation:
            from pipeline_v2.experiments.cm4_modal_runtime import continuation as continuation_module
            from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import CloudCacheManager
            if clean_boundary:
                from pipeline_v2.experiments.cm4_modal_runtime import clean_boundary as clean_module
                seeded=clean_module.seed_engine(engine,root,manifest,clean_boundary['contract'],
                    clean_boundary['source_envelope'],clean_boundary['evidence'])
                checkpoint('clean_boundary_import_committed_before_provider')
            elif pre_effect:
                from pipeline_v2.experiments.cm4_modal_runtime import pre_effect as pre_effect_module
                seeded=pre_effect_module.seed_engine(engine,root,manifest,pre_effect['contract'],
                    pre_effect['source_envelope'],pre_effect['evidence'])
                stack.callback(pre_effect_module.install_prepare_authorization(engine))
                checkpoint('pre_effect_abort_committed_before_provider')
            elif account_migration:
                from pipeline_v2.experiments.cm4_modal_runtime import account_migration as account_module
                seeded = account_module.seed_engine(engine, root, manifest,
                    account_migration['contract'], account_migration['source_envelope'])
                pending = engine.state().pending_action
                if (not pending or pending['request_id'] != account_module.REQUEST
                        or pending['action']['action'] != 'conclude_candidate'):
                    raise RuntimeError('Account migration must dispatch its accepted local conclusion only')
                checkpoint('account_migration_pending_before_local_action')
                engine.execute_pending()
                if engine.state().pending_action or engine.state().active_action or engine.state().final:
                    raise RuntimeError('Migrated local conclusion did not reach a clean boundary')
                last = engine._events()[-1]
                if last['kind'] != 'action_result' or last['status'] != 'success':
                    raise RuntimeError('Migrated local conclusion rejected; preserve result before continuing')
                checkpoint('account_migration_local_action_committed')
            elif recovery:
                from pipeline_v2.experiments.cm4_modal_runtime import recovery as recovery_module
                seeded = recovery_module.seed_engine(engine, root, manifest,
                    recovery['contract'], recovery['source_work'], raw_path=recovery['raw_path'],
                    source_manifest_path=recovery['source_manifest_path'])
                # This recovered action is a local conclusion; never authorize a
                # general pending search before cache/journal installation.
                pending = engine.state().pending_action
                if not pending or pending['action']['action'] != 'conclude_candidate':
                    raise RuntimeError('Recovery must dispatch only its attested local conclusion')
                checkpoint('recovery_receipt_before_local_action')
                engine.execute_pending()
                if engine.state().pending_action or engine.state().active_action or engine.state().final:
                    raise RuntimeError('Recovered local conclusion did not reach a clean boundary')
                last = engine._events()[-1]
                if last['kind'] != 'action_result' or last['status'] != 'success':
                    raise RuntimeError('Recovered conclusion rejected; preserve result before continuing')
                checkpoint('recovery_local_action_committed')
            elif migration:
                from pipeline_v2.experiments.cm4_modal_runtime import resume as resume_module
                seeded = resume_module.seed_engine(engine, root, manifest,
                    migration['contract'], migration['source_work'])
            else:
                seeded = continuation_module.seed_engine(engine, root, manifest, continuation)
            cleanup_policy = continuation_module.install_unknown_policy(engine, continuation)
            stack.callback(cleanup_policy)
            baseline = engine.state().usage()
            limits = {'embedding': {'max_requests': spec['embedding_budget']['max_requests'],
                                   'max_input_tokens': spec['embedding_budget']['max_input_tokens'],
                                   'max_logical_items': spec['embedding_budget']['max_requests']},
                      'reranker': {'max_requests': spec['reranker_budget']['max_requests'],
                                   'max_reserved_tokens': spec['reranker_budget']['max_reserved_tokens'],
                                   'max_logical_items': spec['reranker_budget']['max_requests']}}
            cache = CloudCacheManager(engine, root, manifest, workdir, checkpoint,
                                      allow_materialization=allow_materialization, helper_limits=limits,
                                      historical_manifest_path=recovery['source_manifest_path'] if recovery else None,
                                      execution_target=execution_target,
                                      historical_manifest_paths=clean_module.historical_manifests(spec) if clean_boundary else [
                                          Path(pre_effect['evidence'])/'source-manifest.json',
                                          Path(pre_effect['evidence'])/'oldwave-manifest.json'] if pre_effect else [
                                          Path(account_migration['source_envelope'])/'source-manifest.json',
                                          Path(account_migration['source_envelope'])/'oldwave-manifest.json'] if account_migration else ())
            cache.install()
            stack.callback(cache.close)
            helper_baseline = cache.usage() if recovery or account_migration or pre_effect or clean_boundary else None
            if migration and mode == 'run':
                current_cache = cache.usage()
                for key in ('ready_items', 'current_missing_items', 'blocked_items'):
                    if current_cache[key] != migration['contract']['source_cache'][key]:
                        raise RuntimeError('Migration changed source consumed/cache state: '+key)
                # Compile the restored semantic state before any helper or model
                # effect, in this same invocation rather than another canary.
                dry = engine.prepare(admit=False)
                if dry.get('status') != 'ready' or engine.state().usage() != baseline:
                    raise RuntimeError('Migrated payload is not ready without new admissions')
                trace.emit('migration_payload_ready', input_tokens=dry['input_tokens'],
                           imported_event_count=seeded['imported_event_count'], provider_calls=0)
            if mode == 'prepare':
                prepared = engine.prepare(admit=False)
                if prepared.get('status') != 'ready':
                    raise RuntimeError('Continuation payload is not ready: '+str(prepared.get('status')))
                # Preparation exercises the real compile/token/schema path while
                # neither admitting a controller request nor exposing cached candidate case content.
                state = engine.state()
                if state.usage() != baseline or journal.unresolved():
                    raise RuntimeError('Read-only continuation preparation changed provider accounting')
                return {'status': 'PASS_CLOUD_CONTINUATION_PREFLIGHT',
                        'manifest_sha256': spec['manifest_sha256'], 'provider_calls': 0,
                        'controller_calls': 0, 'embedding_calls': 0, 'reranker_calls': 0,
                        'fresh_case_restart': False, 'inherited_parent_state': True,
                        'seed': seeded, 'controller_baseline': baseline,
                        'controller_ceiling': spec['controller_budget'],
                        'cache': cache.usage(), 'payload_status': prepared['status'],
                        'prepared_input_tokens': prepared.get('input_tokens', prepared.get('tokens')),
                        'prediction': citation_contract.reduce(engine.context())['prediction'],
                        'campaign_prior': spec['campaign'], 'semantic_quality_assessed': False}
        if fresh_case and not continuing_worker:
            from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import CloudCacheManager
            limits={'embedding':{'max_requests':spec['embedding_budget']['max_requests'],
                'max_input_tokens':spec['embedding_budget']['max_input_tokens'],'max_logical_items':spec['embedding_budget']['max_requests']},
                'reranker':{'max_requests':spec['reranker_budget']['max_requests'],
                    'max_reserved_tokens':spec['reranker_budget']['max_reserved_tokens'],'max_logical_items':spec['reranker_budget']['max_requests']}}
            cache=CloudCacheManager(engine,root,manifest,workdir,checkpoint,allow_materialization=allow_materialization,
                helper_limits=limits,execution_target=execution_target,fresh_query=spec['query_id'],
                **({'resources':snapshot['resources']} if configured else {}),
                **({'retrieval_policy':profile['retrieval_policy']} if profile else {}))
            cache.install();stack.callback(cache.close);helper_baseline=cache.usage()
            if (baseline['requests'] or baseline['actions'] or helper_baseline['ready_items']
                    or cache.journal.admissions() or cache.registry.caches):
                raise RuntimeError('Fresh case imported requests/helpers/cache')
            if mode=='prepare':
                prepared=engine.prepare(admit=False)
                if prepared.get('status')!='ready' or engine.state().usage()!=baseline or journal.unresolved():
                    raise RuntimeError('Fresh preview failed or admitted work')
                return {'status':'PASS_CLOUD_FRESH_CASE_PREFLIGHT','query_id':spec['query_id'],'provider_calls':0,
                    'controller_baseline':baseline,'cache':cache.usage(),'prepared_input_tokens':prepared.get('input_tokens'),
                    **({'runtime_profile':profile} if profile else {}),
                    'fresh_case_restart':True,'inherited_parent_state':False,'old_cache_live_consumer_enabled':False,
                    'prediction':citation_contract.reduce(engine.context())['prediction']}
            from pipeline_v2.experiments.cm4_modal_runtime.worker_restart import save_baseline
            save_baseline(workdir,spec,baseline,helper_baseline=helper_baseline)
            checkpoint('worker_invocation_baseline_before_provider')
            provider_gate_open=True
        enforcement = install_controller_budget(engine, trace)
        # This replacement is confined to this isolated child. It preserves the
        # original request validation and adds durable effect boundaries only.
        original_embedding = hybrid_module.OptModalEmbedder
        hybrid_module.OptModalEmbedder = CloudEmbedding
        error = None
        try:
            for name, module in tuple(sys.modules.items()):
                if name == 'pipeline_v2' or name.startswith('pipeline_v2.'):
                    file = getattr(module, '__file__', None)
                    if file and not Path(file).resolve().is_relative_to(root):
                        raise RuntimeError('Cloud solver import escaped the verified bundle')
            checkpoint('native_initialized')
            def boundary(current):
                if continuation and continuation_module.blocked_only(current):
                    current.stop('external_unknown_work_remaining', status='partial')
                    return True
                if current.state().usage()['requests'] - baseline['requests'] >= max_new_controller_calls:
                    checkpoint('native_clean_scope_boundary')
                    return True
                if cache is not None:
                    return cache.boundary(current)
                return False
            live.run_loop(engine, transport, trace, loop_guard_mode=options.get('loop_guard_mode', 'warn'),
                          boundary_complete=boundary if continuation or fresh_case or survey_resume or live_checkpoint or catalog_recovery or query_replay else None)
        except BaseException as exc:
            error = {'type': type(exc).__name__, 'message': str(exc)}
        finally:
            hybrid_module.OptModalEmbedder = original_embedding
        state = engine.state()
        usage, embed_usage, rank_usage = state.usage(), hybrid.usage(), reranker.usage()
        unknown = bool(journal.blocking_unresolved() or state.in_flight or state.active_action
                       or usage.get('unresolved_unknown_receipts',usage.get('unknown_receipts')) or embed_usage.get('unknown_receipt_attempts')
                       or embed_usage.get('unknown_token_attempts') or embed_usage.get('unknown_search_operations')
                       or rank_usage.get('unknown_reservations'))
        if live_checkpoint:
            unknown=unknown or any(usage.get(key,0)for key in (
                'unresolved_unknown_input_token_requests','unresolved_unknown_output_token_requests'))
        final = state.final
        complete = bool(final and final.get('stop_reason') == 'complete')
        cost, unknown_cost = _cost(usage, embed_usage, rank_usage, job, unknown)
        if not (pre_effect or clean_boundary or survey_resume or live_checkpoint or catalog_recovery or query_replay):unknown = unknown or any(unknown_cost.values())
        result = {'status': 'unknown' if unknown else 'complete' if complete else 'partial' if not error else 'failure',
                  'query_id': spec['query_id'], 'prediction': citation_contract.reduce(engine.context())['prediction'],
                  'cost': cost, 'unknown_cost': unknown_cost, 'components': {'controller': usage,
                      'embedding': embed_usage, 'reranker': rank_usage}, 'error': error,
                  'safe_to_resume': False, 'fresh_case_restart': not bool(continuation), 'campaign_prior': spec['campaign'],
                  'whole_case_complete': complete, 'controller_enforcement': enforcement,
                  'old_cache_live_consumer_enabled': bool(cache)and not bool(fresh_case), 'execution_kind': 'cloud_native_v1'}
        if fresh_case or survey_resume or live_checkpoint or catalog_recovery or query_replay:
            helper_usage=cache.usage()
            fresh_unknown=bool(unknown or any(helper_usage['unknown'].values()) or any(
                row.get('unknown_calls')or row.get('invalid_calls')for row in helper_usage['components'].values()))
            new_known={'input_tokens':usage['reported_input_tokens']+helper_usage['known_input_tokens'],
                'output_tokens':usage['reported_output_tokens']+helper_usage['known_output_tokens']}
            result.update(status='unknown'if fresh_unknown else result['status'],cache=helper_usage,
                inherited_parent_state=bool(survey_resume),
                cost={'input_tokens':None if fresh_unknown else new_known['input_tokens'],
                    'output_tokens':None if fresh_unknown else new_known['output_tokens'],'latency_ms':None},
                unknown_cost={'input_tokens':fresh_unknown,'output_tokens':fresh_unknown,'latency_ms':True},
                new_known_cost_floor=new_known,campaign_known_cost_floor=new_known,
                cost_scope='this independent case only; prior campaigns excluded',
                **({'fresh_case':{**fresh_case,'helper_baseline':helper_baseline}} if fresh_case else {}),
                historical_unknowns_preserved=False)
            if survey_resume:
                operational={'in_flight':bool(state.in_flight),'active_action':bool(state.active_action),
                    'pending_action':bool(state.pending_action),'unknown_effects':len(journal.unresolved())}
                if any(operational.values()):
                    result['status']='unknown' if operational['unknown_effects'] or operational['in_flight'] else 'failure'
                result.update(survey_b_resume={'contract':survey_resume['contract'],'seed':seeded,
                    'helper_baseline':helper_baseline,'source_usage':baseline,'allowance_reset':False},
                    campaign_prior_scope='original authorization template; actual paid prefix is survey_b_resume.source_usage',
                    remaining_allowance={'controller_requests':spec['controller_budget']['max_requests']-usage['requests'],
                        'controller_actions':spec['controller_budget']['max_actions']-usage['actions']},
                    operational_state=operational,fresh_case_restart=False,old_cache_live_consumer_enabled=False,
                    cost_scope='cumulative original B prefix plus successor delta, counted once',
                    new_delta={'requests':usage['requests']-baseline['requests'],
                        'actions':usage['actions']-baseline['actions'],
                        'input_tokens':new_known['input_tokens']-baseline['reported_input_tokens'],
                        'output_tokens':new_known['output_tokens']-baseline['reported_output_tokens']})
            if live_checkpoint:
                operational={'in_flight':bool(state.in_flight),'active_action':bool(state.active_action),
                    'pending_action':bool(state.pending_action),'unknown_effects':len(journal.blocking_unresolved())}
                historical=bool(journal.unresolved()or usage.get('unknown_receipts')
                    or usage.get('unknown_input_token_requests')or usage.get('unknown_output_token_requests'))
                source_helpers=live_checkpoint['contract']['source_helper_usage']
                helper_input=sum(row['known_input_tokens']for row in source_helpers.values())
                helper_output=sum(row['known_output_tokens']for row in source_helpers.values())
                if any(operational.values()):result['status']='unknown'
                result.update(live_checkpoint={'contract':live_checkpoint['contract'],'seed':seeded,
                    'source_usage':baseline,'helper_baseline':helper_baseline,'allowance_reset':False},
                    operational_state=operational,inherited_parent_state=True,fresh_case_restart=False,
                    historical_unknowns_preserved=True,old_cache_live_consumer_enabled=True,
                    new_known_cost_floor={
                        'input_tokens':new_known['input_tokens']-baseline['reported_input_tokens']-helper_input,
                        'output_tokens':new_known['output_tokens']-baseline['reported_output_tokens']-helper_output},
                    cost={'input_tokens':None if historical or fresh_unknown else new_known['input_tokens'],
                        'output_tokens':None if historical or fresh_unknown else new_known['output_tokens'],'latency_ms':None},
                    unknown_cost={'input_tokens':historical or fresh_unknown,'output_tokens':historical or fresh_unknown,'latency_ms':True},
                    cost_scope='cumulative original B paid prefix and successor; historical reservation retained',
                    new_delta={'requests':usage['requests']-baseline['requests'],'actions':usage['actions']-baseline['actions'],
                        'input_tokens':new_known['input_tokens']-baseline['reported_input_tokens']-helper_input,
                        'output_tokens':new_known['output_tokens']-baseline['reported_output_tokens']-helper_output})
            if catalog_recovery:
                source_helpers=catalog_recovery['contract']['source_helper_usage']
                helper_input=sum(row['known_input_tokens']for row in source_helpers.values())
                helper_output=sum(row['known_output_tokens']for row in source_helpers.values())
                delta={'requests':usage['requests']-baseline['requests'],
                    'actions':usage['actions']-baseline['actions'],
                    'input_tokens':new_known['input_tokens']-baseline['reported_input_tokens']-helper_input,
                    'output_tokens':new_known['output_tokens']-baseline['reported_output_tokens']-helper_output}
                operational={'in_flight':bool(state.in_flight),'active_action':bool(state.active_action),
                    'pending_action':bool(state.pending_action),'unknown_effects':len(journal.blocking_unresolved())}
                if any(operational.values()):result['status']='unknown'
                result.update(catalog_recovery={'contract':catalog_recovery['contract'],'seed':seeded,
                    'source_usage':baseline,'helper_baseline':helper_baseline,'allowance_reset':False},
                    inherited_parent_state=True,fresh_case_restart=False,old_cache_live_consumer_enabled=True,
                    operational_state=operational,new_delta=delta,
                    new_known_cost_floor={'input_tokens':delta['input_tokens'],'output_tokens':delta['output_tokens']},
                    cost_scope='cumulative continued case: original paid controller/helpers plus successor delta, counted once',
                    remaining_allowance={'controller_requests':spec['controller_budget']['max_requests']-usage['requests'],
                        'controller_actions':spec['controller_budget']['max_actions']-usage['actions']})
            if query_replay:
                generation=replay_core.generation_usage(workdir)
                delta={'requests':usage['requests']-baseline['requests'],
                    'actions':usage['actions']-baseline['actions'],
                    'input_tokens':usage['reported_input_tokens']-baseline['reported_input_tokens']+helper_usage['known_input_tokens']+generation['known_input_tokens'],
                    'output_tokens':usage['reported_output_tokens']-baseline['reported_output_tokens']+helper_usage['known_output_tokens']+generation['known_output_tokens']}
                replay_unknown=bool(fresh_unknown or generation.get('unknown_calls')or generation.get('invalid_calls')
                    or generation.get('unknown_input_calls')or generation.get('unknown_output_calls'))
                floor={k:replay_core.HISTORICAL_COST[k]+delta[k]for k in ('input_tokens','output_tokens')}
                operational={'in_flight':bool(state.in_flight),'active_action':bool(state.active_action),
                    'pending_action':bool(state.pending_action),'unknown_effects':len(journal.blocking_unresolved())}
                if replay_unknown or any(operational.values()):result['status']='unknown'
                result['components']['query_generation']=generation
                result.update(query_replay={'source_contract':query_replay['contract'],'seed':seeded,
                    'source_usage':baseline,'generation':generation,'historical_cost':replay_core.HISTORICAL_COST,
                    'old_cache_imported':False,'old_review_decisions_imported':False},
                    inherited_parent_state=True,fresh_case_restart=False,old_cache_live_consumer_enabled=False,
                    new_delta={**delta,'generation_requests':generation['physical_requests']},
                    new_known_cost_floor={k:delta[k]for k in ('input_tokens','output_tokens')},
                    campaign_known_cost_floor=floor,
                    cost={**{k:None if replay_unknown else floor[k]for k in floor},'latency_ms':None},
                    unknown_cost={'input_tokens':replay_unknown,'output_tokens':replay_unknown,'latency_ms':True},
                    cost_scope='prior completed trial plus new query generation/helpers/review delta; imported survey counted once',
                    operational_state=operational,
                    remaining_allowance={'controller_requests':spec['controller_budget']['max_requests']-usage['requests'],
                        'controller_actions':spec['controller_budget']['max_actions']-usage['actions']})
            from pipeline_v2.experiments.context_manager_v2 import query_review
            context=engine.context()
            review=query_review.trace_queries(engine._events(),context,{},checkpoint=True)
            focus={ref for row in review['queries'].values()for decision in row.get('candidate_conclusions',{}).values()
                for role in ('a_refs','b_refs','identity_refs')for ref in decision.get(role,[])}
            catalog=state.catalog
            survey_export={}
            if spec.get('survey_ab') or survey_resume or live_checkpoint or catalog_recovery or query_replay:
                from pipeline_v2.experiments.cm4_modal_runtime.survey_audit import collect as collect_survey
                survey_export={'survey_audit':collect_survey(engine),
                    **({'query_replay':{'source_contract':query_replay['contract'],'generation':replay_core.generation_usage(workdir)}}if query_replay else
                       {'catalog_recovery':catalog_recovery['contract']} if catalog_recovery else
                       {'live_checkpoint':live_checkpoint['contract']} if live_checkpoint else
                       {'survey_ab':spec['survey_ab']} if spec.get('survey_ab') else
                       {'survey_b_resume':survey_resume['contract']})}
            query_contract=(fresh_case if fresh_case else {'query_id':spec['query_id'],
                'query_source_sha256':engine.harness.identity.query_source_hash,
                'source_run_id':replay_core.SOURCE_RUN if query_replay else catalog_core.SOURCE_RUN if catalog_recovery else
                    checkpoint_core.SOURCE_RUN if live_checkpoint else survey_resume_module.SOURCE_RUN,'resumed':True})
            write_once(workdir/'terminal-review.json',{'query_id':spec['query_id'],'query_contract':query_contract,
                **survey_export,
                'query_review':review,'final':final,'prediction':result['prediction'],
                'citation_summary':citation_contract.reduce(context),'decisions':context.get('candidate_conclusions',{}),
                'source_records':{ref:catalog[ref]for ref in sorted(focus)if ref in catalog},
                'missing_record_refs':sorted(focus-set(catalog)),'new_model_calls_for_export':0,'gold_included':False})
            result.update(final=final,query_review_counters=review['counters'],
                semantic_review_status=(final or{}).get('semantic_review_status'),
                terminal_review={'path':'work/terminal-review.json','sha256':digest(workdir/'terminal-review.json'),
                    'bytes':(workdir/'terminal-review.json').stat().st_size})
        if continuation:
            delta_fields = ('requests', 'actions', 'reported_input_tokens', 'reported_output_tokens',
                            'reported_provider_latency_ms', 'budget_input_tokens', 'budget_total_tokens')
            delta = {key: usage[key]-baseline[key] for key in delta_fields if key in usage and key in baseline}
            helper_usage = cache.usage()
            helper_known_input = helper_usage['known_input_tokens']
            helper_known_output = helper_usage['known_output_tokens']
            if recovery or account_migration or pre_effect or clean_boundary:
                helper_known_input -= helper_baseline['known_input_tokens']
                helper_known_output -= helper_baseline['known_output_tokens']
            new_known = {'input_tokens': delta.get('reported_input_tokens', 0)+helper_usage['known_input_tokens'],
                         'output_tokens': delta.get('reported_output_tokens', 0)+helper_usage['known_output_tokens']}
            if recovery or account_migration or pre_effect or clean_boundary:
                new_known = {'input_tokens': delta.get('reported_input_tokens', 0)+helper_known_input,
                             'output_tokens': delta.get('reported_output_tokens', 0)+helper_known_output}
            new_unknown = bool(unknown or any(helper_usage['unknown'].values())
                               or any(x.get('unknown_calls') or x.get('invalid_calls')
                                      for x in helper_usage['components'].values()))
            if new_unknown:
                result['status'] = 'unknown'
            result.update(controller_baseline=baseline, new_controller=delta, cache=helper_usage,
                          inherited_parent_state=True, historical_unknowns_preserved=True,
                          campaign_cost={'input_tokens': None, 'output_tokens': None, 'latency_ms': None},
                          new_known_cost_floor=new_known,
                          campaign_known_cost_floor={key: spec['campaign']['known_'+key]+value
                                                     for key, value in new_known.items()},
                          # Provider inference time and client wait are reported
                          # separately; their sum is not end-to-end wall time.
                          cost={'input_tokens': None if new_unknown else new_known['input_tokens'],
                                'output_tokens': None if new_unknown else new_known['output_tokens'],
                                'latency_ms': None},
                          cost_scope='new invocation only; historical unknown retained in campaign_cost')
            if pre_effect or clean_boundary:
                result['cumulative_unknown_cost']=result['unknown_cost']
                result['unknown_cost']={'input_tokens':new_unknown,'output_tokens':new_unknown,'latency_ms':True}
            if migration:
                result['migration'] = {'source_run_id': migration['contract']['source_run_id'],
                    'source_checkpoint_sha256': migration['contract']['source_checkpoint_sha256'],
                    'imported_event_count': seeded['imported_event_count'],
                    'source_smoke_controller': migration['contract']['source_new_controller'],
                    'allowance_reset': False}
            if recovery:
                result['recovery'] = {'source_run_id': recovery['contract']['source_run_id'],
                    'source_checkpoint_sha256': recovery['contract']['source_checkpoint_sha256'],
                    'recovered_request_id': recovery['contract']['request_id'],
                    'recovery_id': seeded['recovery_id'], 'imported_event_count': 1190,
                    'recovered_local_action_executed': True, 'helper_baseline': helper_baseline,
                    'allowance_reset': False}
            if account_migration:
                result['account_migration'] = {'source_run_id':account_migration['contract']['source_run_id'],
                    'source_checkpoint_sha256':account_migration['contract']['source_checkpoint_sha256'],
                    'imported_event_count':seeded['imported_event_count'], 'pending_request_id':seeded['pending_request_id'],
                    'accepted_local_action_executed':True, 'execution_target':execution_target,
                    'helper_baseline':helper_baseline, 'allowance_reset':False, 'receipt_reconciliation_added':False}
            if clean_boundary:
                result['clean_boundary']={'source_run_id':clean_boundary['contract']['source_run_id'],
                    'source_checkpoint_sha256':clean_boundary['contract']['source_checkpoint_sha256'],
                    'imported_event_count':2053,'new_abort_event_added':False,'last_action_redispatched':False,
                    'old_unknown_receipt_preserved':True,'helper_baseline':helper_baseline,'allowance_reset':False}
            if pre_effect:
                result['pre_effect']={'source_run_id':pre_effect['contract']['source_run_id'],
                    'source_checkpoint_sha256':pre_effect['contract']['source_checkpoint_sha256'],
                    'imported_event_count':1696,'abort_event_seq':1697,'abort_id':seeded['abort_id'],
                    'old_unknown_receipt_preserved':True,'conservative_charge_preserved':True,
                    'helper_baseline':helper_baseline,'allowance_reset':False}
        if fresh_case or survey_resume or live_checkpoint:
            write_once(workdir/'worker-terminal-result.json',result)
        checkpoint('native_terminal_state')
        return result


if __name__ == '__main__':
    main()
