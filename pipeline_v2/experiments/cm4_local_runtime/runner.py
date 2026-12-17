"""Separate local runner: persistent local Qdrant; OpenRouter + Modal helpers only.

Cleanly integrates:
- Windows >260-char extended-path leaf I/O (windows_io.extended_path_io)
- Qdrant keep-alive disablement (Connection: close)
- Durable provider wait/cooldown & operator PAUSE
- Survey integrity, generation/review recovery, action contract, grammar compat,
  and nonterminal WorkflowPaused handling.
"""
from contextlib import contextmanager, ExitStack
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import re
import sqlite3
from time import perf_counter, sleep, time
from urllib.parse import urlsplit

from pipeline_v2.agent_harness.contracts import fingerprint, TransportError, ModelReply, WorkflowPaused
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from . import plan as plans, windows_io
from .provider_wait import LocalRunControl, local_run_controls, waiting_transport, write_status


@contextmanager
def writer_lock(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    db = sqlite3.connect(directory / 'local-writer.sqlite3', timeout=0)
    try:
        try:
            db.execute('CREATE TABLE IF NOT EXISTS owner(id INTEGER)')
            db.commit()
            db.execute('BEGIN EXCLUSIVE')
        except sqlite3.OperationalError:
            raise RuntimeError('Another local writer owns this run') from None
        from .verification import WriterLease
        lease = WriterLease(directory, db)
        try:
            yield lease
        finally:
            lease.release()
    finally:
        db.close()


def checkpoint_writer(directory):
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    def checkpoint(reason):
        with (directory / 'checkpoints.jsonl').open('a', encoding='utf-8') as stream:
            stream.write(json.dumps({'reason': reason, 'time': time()}) + '\n')
            stream.flush()
            os.fsync(stream.fileno())
    return checkpoint


def resources(plan):
    value = deepcopy(plan['configuration']['resources'])
    url = urlsplit(plan['entry']['qdrant_url'])
    value.update(qdrant_url=plan['entry']['qdrant_url'], sidecar_host=url.hostname,
                 sidecar_http_port=url.port or 80)
    return value


def qdrant_preflight(plan):
    """Read-only GET/count/schema checks. Never create, restore or upsert a collection."""
    from pipeline_v2.deployments.modal_cm4_runtime.qdrant_service import verify_snapshot_database
    verify_snapshot_database(plan['manifest'], resources=resources(plan))
    from .retrieval_preflight import verify_assets
    verify_assets(Path(plan['root']), plan['manifest']['retrieval'])


class NoDirectRerank:
    def __call__(self, *args, **kwargs):
        raise RuntimeError('Reranker must use the durable helper wave journal')


TRANSIENT_UPSTREAM_CODES = frozenset({429, 502, 503, 504})


def helper_limits():
    return {'embedding': {'max_requests': None, 'max_input_tokens': None, 'max_logical_items': None},
            'reranker': {'max_requests': None, 'max_reserved_tokens': None, 'max_logical_items': None}}


def disable_qdrant_keepalive(cache):
    """Force Connection: close on local Qdrant sessions to prevent actix-web 5s idle keep-alive races."""
    original = cache._resources
    def local_resources():
        session, sources = original()
        session.db.session.headers['Connection'] = 'close'
        return session, sources
    cache._resources = local_resources
    return cache


def _extract_upstream_error(data):
    """Extract upstream error from either OpenRouter choice-level or top-level error payloads."""
    if not isinstance(data, dict):
        return None
    choices = data.get('choices')
    if isinstance(choices, list) and len(choices) == 1 and isinstance(choices[0], dict):
        if isinstance(choices[0].get('error'), dict):
            return choices[0]['error']
    return data.get('error') if isinstance(data.get('error'), dict) else None


def is_known_transient_upstream(raw, exc, retryable_codes=TRANSIENT_UPSTREAM_CODES):
    """Retry only confirmed transient upstream errors; never retry unknown outcomes."""
    if getattr(exc, 'unknown', True):
        return False
    status = raw.get('status_code')
    if status in retryable_codes:
        return True
    if status != 200:
        return False
    try:
        data = json.loads(raw.get('body', ''))
    except ValueError:
        return False
    if not isinstance(data, dict):
        return False
    err = _extract_upstream_error(data)
    err_code = err.get('code') if isinstance(err, dict) else None
    if err_code not in retryable_codes:
        return False
    choices = data.get('choices')
    if not choices:
        return True
    choice = choices[0] if isinstance(choices, list) and len(choices) == 1 and isinstance(choices[0], dict) else {}
    return choice.get('finish_reason') == 'error'


def durable_api_transport(root, directory, plan, checkpoint, *, max_upstream_retries=None, backoff_seconds=None, sleep_fn=None, clock_fn=None, random_fn=None):
    from pipeline_v2.agent_harness.openrouter_qwen import OpenRouterQwenTransport, OpenRouterTransportError
    from pipeline_v2.experiments.context_manager_v2.prompt_profiles import citation_instructions
    retry_cfg = plan.get('local_upstream_retry') or plans.LOCAL_UPSTREAM_RETRY
    retries = int(retry_cfg['max_retries']) if max_upstream_retries is None else int(max_upstream_retries)
    backoffs = tuple(retry_cfg['backoff_seconds']) if backoff_seconds is None else tuple(backoff_seconds)
    retry_codes = frozenset(retry_cfg.get('retryable_codes', TRANSIENT_UPSTREAM_CODES))
    sleeper = sleep if sleep_fn is None else sleep_fn
    if retries < 0:
        raise ValueError('Invalid local upstream retry limit')

    class DurableLocalAPI(OpenRouterQwenTransport):
        def _write(self, path, value):
            super()._write(path, value)
            with Path(path).open('r+b') as stream:
                os.fsync(stream.fileno())

        def _attempt_folder(self, request_id, retry_index):
            return self.directory / (request_id if retry_index == 0 else f'{request_id}-retry{retry_index}')

        def _failed_summary(self, folder, raw, attempt_receipt, error_code, retry_index):
            upstream_error = None
            try:
                upstream_error = _extract_upstream_error(json.loads(raw.get('body', '')))
            except ValueError:
                pass
            usage = attempt_receipt.get('api_usage') or {}
            cost_details = usage.get('cost_details') if isinstance(usage, dict) else None
            return {
                'retry_index': retry_index, 'folder': folder.name, 'error_code': error_code,
                'http_status': raw.get('status_code'), 'http_elapsed_ms': raw.get('http_elapsed_ms'),
                'call_id': attempt_receipt.get('call_id'), 'finish_reason': attempt_receipt.get('finish_reason'),
                'input_tokens': attempt_receipt.get('input_tokens'), 'output_tokens': attempt_receipt.get('output_tokens'),
                'reported_cost_usd': usage.get('cost') if isinstance(usage, dict) else None,
                'upstream_inference_cost': cost_details.get('upstream_inference_cost') if isinstance(cost_details, dict) else None,
                'upstream_error': upstream_error,
            }

        def _send(self, payload, request_id, schema, receipt, *, frozen_spec=None):
            if not re.fullmatch('[a-f0-9]{64}', request_id):
                raise OpenRouterTransportError('openrouter_invalid_request_id')
            if frozen_spec is None:
                prompt, cap = self._request(payload)
                tokens = self._count_prompt(prompt)
            else:
                prompt, tokens = self.verify_frozen_request(payload, schema, frozen_spec)
                cap = frozen_spec['output_token_cap']
            if tokens + cap > self._context_tokens:
                raise OpenRouterTransportError('openrouter_local_context_limit')
            body = self._request_body(prompt, schema, cap)
            receipt.update(backend=self.backend, local_estimated_input_tokens=tokens,
                           transport_fingerprint=fingerprint(self.api), output_token_cap=cap)
            if self._attempt_folder(request_id, 0).exists():
                raise OpenRouterTransportError('openrouter_existing_attempt', unknown=True)
            key = os.environ.get('OPENROUTER_API_KEY')
            if not key:
                raise OpenRouterTransportError('openrouter_missing_auth')
            reserve = (Decimal(262144) * Decimal(str(self.api['prompt_price_usd_per_million'])) +
                       Decimal(cap) * Decimal(str(self.api['completion_price_usd_per_million']))) / Decimal(1000000)
            failed_attempts = []
            for retry_index in range(retries + 1):
                folder = self._attempt_folder(request_id, retry_index)
                if folder.exists():
                    raise OpenRouterTransportError('openrouter_existing_attempt', unknown=True)
                attempt_record = {'version': 'openrouter-attempt-v1', 'request_id': request_id,
                                  'body': body, 'body_sha256': fingerprint(body), 'payload_sha256': sha256(payload).hexdigest(),
                                  'schema_sha256': fingerprint(schema), 'local_estimated_input_tokens': tokens,
                                  'reserved_cost_usd': str(reserve), 'transport_fingerprint': fingerprint(self.api)}
                if retry_index > 0:
                    attempt_record['retry_index'] = retry_index
                self._write(folder / 'attempt.json', attempt_record)
                self.checkpoint('openrouter_attempt_before_post' if retry_index == 0 else f'openrouter_retry_{retry_index}_before_post')
                receipt['submission_attempted'] = True
                attempt_receipt = {'request_id': request_id, 'backend': self.backend, 'submission_attempted': True,
                                   'local_estimated_input_tokens': tokens, 'transport_fingerprint': fingerprint(self.api),
                                   'output_token_cap': cap, 'retry_index': retry_index}
                started = perf_counter()
                try:
                    response = self.session.post(
                        self.api['base_url'] + '/chat/completions', json=body,
                        headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'},
                        timeout=(10, self.api['timeout_seconds']), allow_redirects=False)
                except (Exception, KeyboardInterrupt) as exc:
                    receipt['exception_type'] = type(exc).__name__
                    receipt['retry_count'] = retry_index
                    if failed_attempts:
                        receipt['prior_failed_attempts'] = failed_attempts
                    raise OpenRouterTransportError('openrouter_response_unknown', unknown=True) from None
                elapsed = (perf_counter() - started) * 1000
                raw = {'status_code': response.status_code, 'body': response.text, 'http_elapsed_ms': elapsed}
                self._write(folder / 'response.json', raw)
                self.checkpoint('openrouter_raw_response_received' if retry_index == 0 else f'openrouter_retry_{retry_index}_raw_response_received')
                try:
                    reply = self._reply(raw, attempt_receipt, cap)
                except OpenRouterTransportError as exc:
                    if retry_index < retries and is_known_transient_upstream(raw, exc, retry_codes):
                        failed_attempts.append(self._failed_summary(folder, raw, attempt_receipt, str(exc), retry_index))
                        delay = backoffs[retry_index] if retry_index < len(backoffs) else (backoffs[-1] if backoffs else 0)
                        self.checkpoint(f'openrouter_transient_retry_{retry_index + 1}_scheduled')
                        if delay > 0:
                            sleeper(delay)
                        continue
                    receipt.update(attempt_receipt)
                    receipt['retry_count'] = retry_index
                    if failed_attempts:
                        receipt['prior_failed_attempts'] = failed_attempts
                    raise
                receipt.update(attempt_receipt)
                receipt['retry_count'] = retry_index
                if failed_attempts:
                    receipt['prior_failed_attempts'] = failed_attempts
                return reply

        def recover_reply(self, payload, request_id, schema, spec):
            prompt, _ = self.verify_frozen_request(payload, schema, spec)
            body = self._request_body(prompt, schema, spec['output_token_cap'])
            base = self._attempt_folder(request_id, 0)
            if not base.is_dir():
                raise OpenRouterTransportError('openrouter_recovery_binding_mismatch', unknown=True)
            retry_folders = []
            for candidate in self.directory.glob(f'{request_id}-retry*'):
                match = re.fullmatch(re.escape(request_id) + r'-retry([1-9][0-9]*)', candidate.name)
                if not match or not candidate.is_dir():
                    raise OpenRouterTransportError('openrouter_recovery_binding_mismatch', unknown=True)
                retry_folders.append((int(match.group(1)), candidate))
            retry_folders.sort(key=lambda item: item[0])
            if [idx for idx, _ in retry_folders] != list(range(1, len(retry_folders) + 1)):
                raise OpenRouterTransportError('openrouter_recovery_binding_mismatch', unknown=True)
            folders = [(0, base), *retry_folders]
            for idx, folder in folders:
                attempt_path = folder / 'attempt.json'
                if not attempt_path.is_file():
                    raise OpenRouterTransportError('openrouter_recovery_binding_mismatch', unknown=True)
                attempt = json.loads(attempt_path.read_text(encoding='utf-8'))
                if (attempt.get('version') != 'openrouter-attempt-v1' or attempt.get('request_id') != request_id
                        or attempt.get('body') != body or attempt.get('body_sha256') != fingerprint(body)
                        or attempt.get('payload_sha256') != sha256(payload).hexdigest()
                        or attempt.get('schema_sha256') != fingerprint(schema)
                        or attempt.get('transport_fingerprint') != fingerprint(self.api)
                        or (idx > 0 and attempt.get('retry_index') != idx)):
                    raise OpenRouterTransportError('openrouter_recovery_binding_mismatch', unknown=True)
            latest_idx, latest = folders[-1]
            if not (latest / 'response.json').is_file():
                raise OpenRouterTransportError('openrouter_response_unknown', unknown=True)
            receipt = {'request_id': request_id, 'backend': self.backend, 'submission_attempted': True,
                       'local_estimated_input_tokens': spec['input_tokens'], 'recovered_without_post': True,
                       'retry_count': latest_idx}
            self.receipts.append(receipt)
            return self._reply(json.loads((latest / 'response.json').read_text(encoding='utf-8')), receipt, spec['output_token_cap'])

    cls = DurableLocalAPI
    if plan.get('local_provider_wait') is not None and max_upstream_retries is None:
        cls = waiting_transport(cls, policy=plan['local_provider_wait'], directory=Path(directory).parent.parent,
                                checkpoint=checkpoint, sleeper=sleeper, clock=clock_fn, jitter=random_fn)
    cfg = plan['settings']
    return cls(Path(root) / cfg['tokenizer_dir'], model_profile=plan['effective_controller'],
               directory=directory, checkpoint=checkpoint, instructions=citation_instructions('citation_v2'),
               allow_unlimited=True, wait_seconds=None)


@contextmanager
def runtime(root, directory, plan, *, recovery_rehearsal=False, verification=None):
    from pipeline_v2.agent_harness.contracts import RunIdentity, UnlimitedBudget
    from pipeline_v2.agent_harness.selection import select_supported_cases, selector_fingerprint
    from pipeline_v2.m6 import UnlimitedAdaptiveConfig
    from pipeline_v2.m6_hybrid import UnlimitedEmbeddingBudget
    from pipeline_v2.experiments.context_manager_v2 import live, engine as engine_module, citation_contract
    from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
    from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
    from pipeline_v2.experiments.cm4_modal_runtime.configured import verify_helper_models
    from pipeline_v2.experiments.cm4_modal_runtime.cache_bridge import CloudCacheManager
    root, directory = Path(root), Path(directory)
    if plans.profile_option(plan.get('options', {})) != plans.profile_option(plan.get('entry') or {}):
        raise ValueError('Compact Case Profile entry/options mismatch')
    if 'compact_survey' in plan.get('options', {}):
        from pipeline_v2.experiments.context_manager_v2.compact_survey.runtime import enforce_isolation
        enforce_isolation(root, directory)
    named_directory = directory.parent.parent
    named_path = named_directory / 'RUN.json'
    generic_history = (plan.get('history_source') or {}).get('version') == 'cm4-generic-continuation-v1'
    if not recovery_rehearsal and named_path.is_file():
        named_manifest = storage.read(named_path)
        if named_manifest.get('migration') is not None:
            from .migration import validate_import, require_ready
            if ((named_directory / 'SCHEMA_CONTINUATION_TARGET.json').exists()
                    or (named_directory / 'SCHEMA_CONTINUATION_TARGET.json.sha256').exists()):
                raise ValueError('Generic continuation is fenced to its successor')
            require_ready(named_directory, named_manifest)
            if verification is not None:
                verification.guard(root, named_directory, case=directory, plan=plan)
            elif not generic_history:
                validate_import(root, named_directory, named_manifest)
                from .train_run import _check_plan_identity
                row = next((row for row in named_manifest['cases'] if named_directory / row['run_relative'] == directory), None)
                if row is None:
                    raise ValueError('Runtime query case is outside its generic named run')
                _check_plan_identity(plan, named_manifest, row)
    work = directory / 'work'
    job = work / 'native'
    base_checkpoint = checkpoint_writer(work)
    telemetry_engine = {}
    def checkpoint(reason):
        base_checkpoint(reason)
        if 'engine' in telemetry_engine:
            from pipeline_v2.experiments.cm4_modal_runtime.compact_profile_telemetry import collect, write_snapshot
            try:
                write_snapshot(directory / 'COMPACT_PROFILE_TELEMETRY.json', collect(telemetry_engine['engine'], telemetry_engine['transport']))
            except (OSError, ValueError, KeyError, RuntimeError, TypeError, AttributeError):
                telemetry_engine['engine'].last_profile_telemetry_error = 'HOST_TELEMETRY_UNAVAILABLE'
    cfg, options = plan['settings'], plan['options']
    transport = durable_api_transport(root, job, plan, checkpoint)
    policy = InputPolicy(
        transport,
        catalog_profile=options['catalog_profile'],
        instruction_profile=options['instruction_profile'],
        survey_completion_policy=options['survey_completion_policy'],
        decision_contract=citation_contract.VERSION,
        citation_prompt_version='citation_v2',
        source_query_contract=options['source_query_contract'],
        evidence_continuity_policy=options.get('evidence_continuity_policy', 'legacy_v1'),
        source_need_decision_policy=options.get('source_need_decision_policy', 'legacy_v1'),
        **({'survey_integrity_policy': options['survey_integrity_policy']} if 'survey_integrity_policy' in options else {}),
    )
    with ExitStack() as stack:
        stack.enter_context(windows_io.extended_path_io())
        lexical = live.SparseSession(root)
        stack.callback(lexical.close)
        sources = live.SourceToolsSession(root, snapshot=lexical)
        stack.callback(sources.close)
        expected = plan['manifest']['retrieval']['expected_snapshot']
        actual = {'full_manifest_sha256': lexical.binding['manifest.json'],
                  'sparse_manifest_sha256': lexical.index_binding['manifest.json'],
                  'embedding_fingerprint': lexical.manifest['embedding_fingerprint'], 'collection': lexical.manifest['collection']}
        if actual != expected:
            raise RuntimeError('Local corpus/index differs from sealed plan')
        verify_helper_models(plan['configuration'], lexical.manifest['profile'])
        tools = live.MapFirstQueryTools(
            sources, lexical, plan['query_id'], byte_budget=cfg['byte_budget'],
            map_limit=cfg['map_limit'], navigation_config=live.QueryNavigationConfig(**cfg['query_navigation']),
            count_tokens=transport.count_tokens, output_token_cap=cfg['budget']['max_output_tokens'],
        )
        initial, whole = tools.query_start()
        if whole.source_hash != plan['source_sha256']:
            raise RuntimeError('Query source hash differs')

        class JournalOnlyHybrid(live.HybridSearch):
            def search(self, *args, **kwargs):
                raise RuntimeError('Local retrieval must use the durable helper wave/cache boundary')

        hybrid = JournalOnlyHybrid(root, job, UnlimitedEmbeddingBudget(**cfg['embedding_budget']), expected_snapshot=actual)
        stack.callback(hybrid.close)
        dual = DualSearch(
            NoDirectRerank(),
            fallback=lambda case, text: sources.search_case(case, text, limit=2)['hits'],
            pool_limit=plan['configuration']['policy']['pool_limit'],
            review_limit=plan['configuration']['policy']['review_limit'],
        )
        identity = RunIdentity(
            directory.name, plan['query_id'], whole.source_hash, fingerprint(lexical.binding),
            fingerprint(lexical.index_binding), fingerprint(plan), fingerprint(plan['effective_controller']),
            transport.prompt_fingerprint, tools.fingerprint, transport.tokenizer_fingerprint,
        )

        def raw_reader(case):
            name = 'data/task1_train_files_2026/cases/' + case
            if Path(case).name != case or name not in plan['manifest']['files']:
                raise RuntimeError('Unknown source')
            path = root / name
            if storage.digest(path) != plan['manifest']['files'][name]['sha256']:
                raise RuntimeError('Source drift')
            return path.read_bytes()

        survey = live.survey_runtime_options(options)
        engine = engine_module.Engine(
            job / 'session', identity=identity, tools=tools, count_tokens=transport.count_tokens,
            raw_reader=raw_reader, config=UnlimitedAdaptiveConfig(**cfg['adaptive_config']),
            initial_observation=initial, query_excerpt=whole, hybrid_search=hybrid,
            counter_binding=fingerprint([transport.tokenizer_fingerprint, transport.prompt_fingerprint]),
            execution_mode='live', run_binding={'local_plan': plan}, gate_enabled=True,
            controller_budget=UnlimitedBudget(**cfg['budget']), embedding_profile=lexical.manifest['profile'],
            input_policy=policy, survey_completion_policy=options['survey_completion_policy'],
            decision_contract=citation_contract.VERSION, loop_guard_mode=options['loop_guard_mode'],
            source_query_contract=options['source_query_contract'], selector=select_supported_cases,
            selector_fingerprint=selector_fingerprint(), dual_search=dual,
            action_contract_enabled=bool(options.get('action_contract_enabled', True)),
            grammar_compat_enabled=bool(options.get('grammar_compat_enabled', True)),
            **survey,
            **{key: options[key] for key in (
                'query_source_context_policy', 'survey_batch_locality',
                'evidence_continuity_policy', 'survey_integrity_policy',
                'generation_recovery_policy', 'retrieval_policy', 'compact_case_profile',
            ) if key in options},
        )
        telemetry_engine.update(engine=engine, transport=transport)
        engine.identity_check_enabled = True
        engine.survey_first = True
        from pipeline_v2.experiments.cm4_modal_runtime.controller_budget import install_controller_budget
        install_controller_budget(engine, provider_usage=True)
        limits = helper_limits()
        from . import schema_recovery
        generic_history = (plan.get('history_source') or {}).get('version') == 'cm4-generic-continuation-v1'
        if generic_history and not recovery_rehearsal:
            from .migration import require_ready
            require_ready(directory.parent.parent, storage.read(directory.parent.parent / 'RUN.json'))
        context_history = (plan.get('history_source') or {}).get('version') == 'cm4-source-context-recovery-v1'
        if context_history and (directory.parent.parent / 'CONTEXT_IMPORTED.json').exists():
            from .source_context_recovery import validate_import, continuation_allowed
            validate_import(root, directory.parent.parent, require_fence=not recovery_rehearsal)
            engine._continuation_authorization = lambda state: continuation_allowed(state, plan['history_source'])
        history_bindings = schema_recovery.reviewed_bindings(root, directory, plan, require_fence=not recovery_rehearsal)
        history_validator = None
        if generic_history and (directory.parent.parent / 'MIGRATION_IMPORTED.json').exists():
            from .migration import validate_import, validate_cache_bindings
            if verification is not None:
                verification.guard(root, directory.parent.parent, case=directory, plan=plan,
                                   require_fence=not recovery_rehearsal)
            proof = validate_import(root, directory.parent.parent, require_fence=not recovery_rehearsal, verification=verification)
            if proof != plan['history_source']:
                raise ValueError('Generic continuation case descriptor differs')
            history_bindings = proof['helper_bindings']
            history_validator = lambda current, historical: validate_cache_bindings(current, historical, proof)
            if proof.get('response_schema_recovery') or proof.get('inherited_recovery_authorities'):
                from .response_schema_recovery import continuation_allowed
                engine._continuation_authorization = lambda state: continuation_allowed(state, proof)
        if history_bindings and not generic_history:
            engine._continuation_authorization = lambda state: schema_recovery.continuation_allowed(
                state, plan['history_source'])
        cache = CloudCacheManager(
            engine, root, plan['manifest'], work, checkpoint,
            allow_materialization=plan.get('acceptance_scope') != 'survey_only_v1',
            helper_limits=limits, execution_target=plan['execution_target'], fresh_query=plan['query_id'],
            resources=resources(plan), retrieval_policy=options['retrieval_policy'], allow_unlimited=True,
            reviewed_history_bindings=history_bindings,
            reviewed_history_code=(plan.get('history_source') or {}).get('original_case_code'),
            reviewed_history_validator=history_validator,
        )
        disable_qdrant_keepalive(cache)
        state = engine.state()
        cache.install(resuming=bool(state.usage()['requests'] or state.final))
        stack.callback(cache.close)
        yield engine, transport, cache, checkpoint


def reconcile_inflight(engine, transport):
    """Only raw bound to the original admission is recoverable; never repeat an attempted POST."""
    state = engine.state()
    if state.active_action:
        raise RuntimeError('Interrupted action outcome unknown; inspect before resume')
    admission = state.in_flight
    if not admission:
        return False
    request_id = admission['request_id']
    manifest = engine._manifest(admission)
    payload = admission['payload'].encode()
    schema = manifest['schema']
    spec = manifest['cm_prompt_spec']
    folder = transport.directory / request_id
    try:
        if not folder.exists():
            reply = transport.send_frozen(payload, request_id, schema, spec)
        else:
            reply = transport.recover_reply(payload, request_id, schema, spec)
    except TransportError as exc:
        if exc.unknown:
            raise RuntimeError('API outcome unknown; preserve attempt and never resend') from exc
        engine.reply(request_id, status='error', telemetry=exc, error=str(exc),
                     transport_metadata=transport.receipts[-1] if transport.receipts else {'backend': 'openrouter'})
    else:
        engine.reply(request_id, action=reply.action, telemetry=reply, transport_metadata=transport.receipts[-1])
    return True


def survey_scope_boundary(engine, cache, directory, plan):
    """Stop the survey-only writer before cache materialization or admission."""
    if plan.get('acceptance_scope') != 'survey_only_v1':
        return cache.boundary(engine)
    from pipeline_v2.experiments.context_manager_v2 import survey_completion
    context = engine.context()
    if context.get('survey', {}).get('phase', 'survey') == 'survey':
        return False
    state = engine.state()
    if state.in_flight or state.pending_action or state.active_action or state.final:
        raise LocalRunControl('PAUSED', 'survey_scope_unclean_boundary_v1')
    readiness = survey_completion.snapshot(engine, context)
    if not readiness['ready']:
        raise LocalRunControl('PAUSED', 'survey_scope_invalid_closure_v1')
    if cache.journal.admissions():
        raise LocalRunControl('PAUSED', 'survey_scope_helper_admission_detected_v1')
    storage.write(Path(directory) / 'SURVEY_ACCEPTANCE.json', {
        'version': 'cm4-survey-only-acceptance-v1', 'acceptance_scope': 'survey_only_v1',
        'scope_complete': True, 'workflow_complete': False, 'readiness': readiness,
        'helper_admissions': 0, 'helpers': cache.usage(), 'native_usage': state.usage(),
        'plan_sha256': fingerprint(plan),
    })
    raise LocalRunControl('PAUSED', 'acceptance_scope_reached')


def workflow_pause(directory, engine, diagnostic):
    """Keep semantic pause evidence outside transport exception handling."""
    storage.write(Path(directory) / 'survey-blockers' / (fingerprint(diagnostic) + '.json'), diagnostic)
    detail = diagnostic.get('code') or 'survey_workflow_blocked_v1'
    raise LocalRunControl('PAUSED', detail, diagnostic=diagnostic)


def _save_result(directory, engine, transport, cache, checkpoint):
    result = engine.inspect()
    result.update(controller_api_cost=transport.cost_summary(), helpers=cache.usage(), cpu_backend='local',
                  qdrant_backend='existing_local_read_only', operational_limits='unlimited')
    storage.write(directory / 'RESULT.json', result)
    try:
        write_status(directory, 'TERMINAL' if engine.state().final else 'BOUNDARY_COMPLETE',
                     workflow_complete=result.get('state', {}).get('workflow_complete', False))
    except WorkflowPaused as exc:
        result.update(runtime_status_persisted=False, detail=exc.detail)
    checkpoint('local_result_saved')
    return result


def execute(root, directory, *, mode='preflight', check_qdrant=False, verification=None):
    from pipeline_v2.experiments.context_manager_v2 import live
    from pipeline_v2.experiments.uncapped_probe.runner import Trace
    directory = Path(directory).resolve()
    if (directory / 'PLAN.json').is_file():
        preview = storage.read(directory / 'PLAN.json')
        if 'compact_survey' in preview.get('options', {}):
            from pipeline_v2.experiments.context_manager_v2.compact_survey.runtime import enforce_isolation
            enforce_isolation(root, directory)
    with writer_lock(directory) as lease, windows_io.extended_path_io(), ExitStack() as validation_scope:
        if mode != 'preflight' and ((directory.parent.parent / 'SCHEMA_CONTINUATION_TARGET.json').exists()
                                   or (directory.parent.parent / 'SCHEMA_CONTINUATION_TARGET.json.sha256').exists()):
            raise ValueError('Parent named run is fenced by a schema continuation target')
        if mode != 'preflight' and (directory.parent.parent / 'CONTINUATION_TARGET.json').exists():
            raise ValueError('Parent campaign is fenced by a continuation target')
        plan = plans.inspect(root, directory)
        if mode not in ('preflight', 'run', 'resume'):
            raise ValueError('Invalid local execution mode')
        if mode != 'preflight' and (plan.get('history_source') or {}).get('version') == 'cm4-generic-continuation-v1':
            from .migration import verification_session, require_ready
            manifest = storage.read(directory.parent.parent / 'RUN.json')
            if verification is None:
                verification = validation_scope.enter_context(verification_session(Path(root), directory.parent.parent, manifest, lease))
            verification.guard(root, directory.parent.parent, case=directory, plan=plan)
            require_ready(directory.parent.parent, manifest)
            if mode != 'resume':
                raise ValueError('Inherited generic continuation requires resume')
        elif mode != 'preflight' and (plan.get('history_source') or {}).get('version') == 'cm4-source-context-recovery-v1':
            from .source_context_recovery import validate_import
            validate_import(Path(root), directory.parent.parent)
            if mode != 'resume':
                raise ValueError('Inherited context recovery requires resume')
        elif mode != 'preflight' and (plan.get('history_source') or {}).get('version') == 'cm4-inline-release-schema-recovery-v1':
            from .schema_recovery import validate_import
            validate_import(Path(root), directory.parent.parent)
            if mode != 'resume':
                raise ValueError('Inherited schema recovery requires resume')
        elif mode != 'preflight' and plan.get('history_source') is not None:
            from .span_recovery import validate_import
            campaign_directory = directory.parent.parent
            validate_import(Path(root), campaign_directory,
                            storage.read(campaign_directory / 'CAMPAIGN.json'))
            if mode != 'resume':
                raise ValueError('Inherited local history requires resume, never a fresh run')
        if mode != 'preflight' and not plan['helpers_bound']:
            raise RuntimeError('Prepare with explicit helper binding records first')
        if check_qdrant or mode != 'preflight':
            qdrant_preflight(plan)
        if mode != 'preflight':
            windows_io.probe_long_paths(directory)
        generic_preflight = mode == 'preflight' and (plan.get('history_source') or {}).get('version') == 'cm4-generic-continuation-v1'
        with runtime(root, directory, plan, recovery_rehearsal=generic_preflight, verification=verification) as (engine, transport, cache, checkpoint):
            state = engine.state()
            if mode == 'preflight':
                if state.usage()['requests']:
                    raise RuntimeError('Use inspect for a started run')
                prepared = engine.prepare(admit=False)
                if prepared.get('status') != 'ready':
                    raise RuntimeError('Local first request is not ready')
                value = {
                    'status': 'PASS_LOCAL_OPENROUTER_PREPARE', 'provider_calls': 0,
                    'prepared_input_tokens': prepared['input_tokens'],
                    'controller_budget': plan['settings']['budget'],
                    'helper_limits': cache.journal.limits,
                    'local_upstream_retry': plan.get('local_upstream_retry', plans.LOCAL_UPSTREAM_RETRY),
                    'local_provider_wait': plan['local_provider_wait'],
                    'qdrant_connection_close': bool(plan.get('qdrant_connection_close', True)),
                    'helpers_bound': plan['helpers_bound'], 'qdrant_checked': check_qdrant,
                    'cpu_backend': 'local',
                }
                if 'acceptance_scope' in plan:
                    value.update(
                        acceptance_scope=plan['acceptance_scope'],
                        survey_integrity_policy=plan['options']['survey_integrity_policy'],
                        plan_sha256=fingerprint(plan),
                        helper_expectation=0 if plan['acceptance_scope'] == 'survey_only_v1' else 'dynamic',
                    )
                if 'generation_recovery_policy' in plan.get('options', {}):
                    value['generation_recovery_policy'] = plan['options']['generation_recovery_policy']
                storage.write(directory / 'PREFLIGHT.json', value)
                return value
            if state.final:
                result_path = directory / 'RESULT.json'
                if (mode != 'resume' or result_path.exists()
                        or result_path.with_name('RESULT.json.sha256').exists()):
                    raise RuntimeError('Run is terminal; inspect saved result/unknown outcome, never restart fresh here')
                if state.in_flight or state.pending_action or state.active_action:
                    raise RuntimeError('Terminal state has unsettled effects; inspect before result recovery')
                checkpoint('local_recover_terminal_result')
                return _save_result(directory, engine, transport, cache, checkpoint)
            if mode == 'run' and state.usage()['requests']:
                raise RuntimeError('Existing requests require resume')
            try:
                with local_run_controls(engine, directory):
                    if plan.get('acceptance_scope') == 'survey_only_v1':
                        survey_scope_boundary(engine, cache, directory, plan)
                    if mode == 'resume':
                        reconcile_inflight(engine, transport)
                    checkpoint('local_before_run')
                    loop_mode = plan.get('options', {}).get('loop_guard_mode', 'stop')
                    live.run_loop(
                        engine, transport, Trace(directory / 'work/native'),
                        max_turns=None,
                        loop_guard_mode=loop_mode,
                        boundary_complete=lambda e: survey_scope_boundary(e, cache, directory, plan),
                        workflow_pause=lambda e, d: workflow_pause(directory, e, d),
                    )
            except WorkflowPaused as exc:
                checkpoint('local_control_' + exc.status.lower())
                if exc.status == 'STOP_REQUESTED':
                    engine.stop('operator_stop_file')
                else:
                    try:
                        current = json.loads((directory / 'STATUS.json').read_bytes())
                    except (OSError, ValueError):
                        current = {}
                    if not isinstance(current, dict):
                        current = {}
                    details = {k: v for k, v in current.items()
                               if k not in ('version', 'status', 'updated_at_utc', 'detail', 'controller_api_cost', 'helpers')}
                    details.update(detail=exc.detail, controller_api_cost=transport.cost_summary(), helpers=cache.usage())
                    if exc.detail.startswith('status_write_failed:'):
                        return {'status': exc.status, **details, 'runtime_status_persisted': False}
                    try:
                        return write_status(directory, exc.status, **details)
                    except WorkflowPaused as status_error:
                        return {'status': status_error.status, **details, 'detail': status_error.detail,
                                'runtime_status_persisted': False}
            except BaseException:
                checkpoint('local_interrupted_preserve_state')
                raise
            return _save_result(directory, engine, transport, cache, checkpoint)
