"""Portable hidden compute, current native permits, and bounded cloud waves.

Cache reads never create evidence or consume a permit. Only the normal native
successful-action reducer may publish and consume a materialized result.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.experiments.cm4_modal_runtime.compute.cache import HiddenCache, CachedDualSearch
from pipeline_v2.experiments.cm4_modal_runtime.compute.core import freeze, canonical_action, action_binding
from pipeline_v2.experiments.cm4_modal_runtime.compute.integration import reconcile
from pipeline_v2.experiments.context_manager_v2 import source_gate, survey_policy
from .bundle import project_origin_path, contained
from .cloud_wave import CheckpointJournal, CloudWaveRunner, FatalCheckpointError, HelperCapacityError


def verify_legacy_bindings(root, manifest, plan):
    """Project declared old paths without rewriting any old plan or result."""
    root = Path(root)
    bindings = plan['bindings']
    if bindings['snapshot'] != manifest['retrieval']['expected_snapshot']:
        raise HarnessError('Legacy retrieval snapshot differs')
    for oldpath, expected in bindings['code'].items():
        path = project_origin_path(oldpath, manifest, root)
        from pipeline_v2.compatibility.cm4_sources import source_digest
        relative=path.relative_to(root).as_posix()
        if path.is_symlink() or source_digest(root,relative,expected) != expected:
            raise HarnessError('Legacy compute code differs: '+str(path))
    return _verify_configuration_bindings(root, manifest, plan)


def _verify_configuration_bindings(root, manifest, plan):
    """Verify model/corpus pins independently of code-path encoding."""
    root = Path(root)
    bindings = plan['bindings']
    if bindings['snapshot'] != manifest['retrieval']['expected_snapshot']:
        raise HarnessError('Retrieval snapshot differs')
    embedding = bindings['embedding']
    for name, expected in embedding['implementation'].items():
        path = contained(root, name)
        if name not in manifest['files'] or path.is_symlink() or storage.digest(path) != expected:
            raise HarnessError('Legacy embedding implementation differs: '+name)
    full = contained(root, manifest['retrieval']['full_run']+'/manifest.json')
    if storage.digest(full) != bindings['snapshot']['full_manifest_sha256']:
        raise HarnessError('Legacy full-search manifest differs')
    if json.loads(full.read_bytes())['profile'] != embedding['profile']:
        raise HarnessError('Legacy embedding profile differs')
    if embedding['function_id'] != plan['runtime']['embedding_function_id']:
        raise HarnessError('Legacy embedding function pin differs')
    from pipeline_v2.experiments.context_manager_v2 import reranker_protocol as protocol
    expected_rank = {'function_id': plan['runtime']['reranker_function_id'],
        'model': protocol.MODEL, 'revision': protocol.REVISION,
        'batch_size': protocol.BATCH_SIZE, 'max_tokens': protocol.MAX_TOKENS}
    if bindings['reranker'] != expected_rank:
        raise HarnessError('Legacy reranker protocol differs')
    spec_path = contained(root, manifest['parent_spec'])
    expected_spec = manifest['files'][manifest['parent_spec']]['sha256']
    if storage.digest(spec_path) != expected_spec:
        raise HarnessError('Parent function-pin spec differs')
    spec = json.loads(spec_path.read_bytes())
    if spec['options']['reranker_function_id'] != expected_rank['function_id']:
        raise HarnessError('Parent reranker function pin differs')
    return deepcopy(bindings)


FRESH_CODE_KEY_KIND = 'repo-relative-posix-v1'


def verify_fresh_bindings(root, manifest, plan):
    """Check new source identities without interpreting them as origin paths."""
    from pathlib import PurePosixPath
    from .source_closure import source_closure
    root = Path(root).resolve()
    bindings = plan['bindings']
    if bindings.get('code_key_kind') != FRESH_CODE_KEY_KIND:
        raise HarnessError('Fresh compute code key encoding differs')
    code = bindings['code']
    if set(code) != source_closure(root):
        raise HarnessError('Fresh compute source inventory differs')
    for name, expected in code.items():
        relative = PurePosixPath(name)
        if (relative.is_absolute() or relative.as_posix() != name
                or '\\' in name or ':' in name or '..' in relative.parts):
            raise HarnessError('Fresh compute source key is not repo-relative: '+name)
        record = manifest['files'].get(name, {})
        path = contained(root, name)
        if (manifest['code'].get(name) != expected or record.get('sha256') != expected
                or path.is_symlink() or storage.digest(path) != expected):
            raise HarnessError('Fresh compute source is not declared/pinned: '+name)
    return _verify_configuration_bindings(root, manifest, plan)


def fresh_compute_bindings(root,manifest,plan):
    """New compute identity over unchanged model/index parameters, no old results.

    The sealed old plan is only a configuration template. Current declared code
    hashes describe NEW materialization; this never blesses an old cache hit.
    """
    root=Path(root).resolve();projected=deepcopy(plan)
    from .source_closure import source_closure
    # The old plan supplies unchanged corpus/model configuration, never the
    # executable code identity of a new fresh run.
    active=source_closure(root)
    projected['bindings']['code']={}
    projected['bindings']['code_key_kind']=FRESH_CODE_KEY_KIND
    for name in sorted(active):
        pin=manifest['code'].get(name);record=manifest['files'].get(name,{})
        path=contained(root,name)
        if pin is None or record.get('sha256')!=pin or storage.digest(path)!=pin:
            raise HarnessError('Fresh compute source is not declared/pinned: '+name)
        projected['bindings']['code'][name]=pin
    return verify_fresh_bindings(root,manifest,projected)



def standalone_embedding_implementation(root, manifest):
    """Bind remote engine/wrapper pins to the sealed full-corpus implementation.

    The embedding profile contains model semantics, not implementation hashes.
    The full manifest's top-level implementation is the attestation authority.
    """
    from .compute.providers import EMBEDDING_ATTESTATION_PATHS, validate_embedding_code
    root = Path(root).resolve()
    full_path = contained(root, manifest['retrieval']['full_run'] + '/manifest.json')
    if storage.digest(full_path) != manifest['retrieval']['expected_snapshot']['full_manifest_sha256']:
        raise HarnessError('Full-search manifest differs from expected snapshot')
    full = json.loads(full_path.read_bytes())
    implementation = full.get('implementation')
    if not isinstance(implementation, dict):
        raise HarnessError('Full-search manifest is missing embedding implementation pins')
    pins = {name: implementation.get(name) for name in EMBEDDING_ATTESTATION_PATHS}
    validate_embedding_code(pins)
    for name, expected in pins.items():
        record = manifest['files'].get(name, {})
        path = contained(root, name)
        if (record.get('sha256') != expected or path.is_symlink()
                or not path.is_file() or storage.digest(path) != expected
                or record.get('bytes') != path.stat().st_size):
            raise HarnessError('Embedding implementation is not declared/pinned: ' + name)
    return pins


def standalone_fresh_bindings(root, manifest, execution_target):
    """Build verified fresh compute bindings directly from local M3 manifests without legacy cache/gw3."""
    from .source_closure import source_closure
    from pipeline_v2.experiments.context_manager_v2 import reranker_protocol as protocol
    root = Path(root).resolve()
    active = source_closure(root)
    code = {}
    for name in sorted(active):
        pin = manifest['code'].get(name)
        record = manifest['files'].get(name, {})
        path = contained(root, name)
        if pin is None or record.get('sha256') != pin or storage.digest(path) != pin:
            raise HarnessError('Fresh compute source is not declared/pinned: ' + name)
        code[name] = pin
    full_path = contained(root, manifest['retrieval']['full_run'] + '/manifest.json')
    expected_snap = manifest['retrieval']['expected_snapshot']
    if storage.digest(full_path) != expected_snap['full_manifest_sha256']:
        raise HarnessError('Full-search manifest differs from expected snapshot')
    full = json.loads(full_path.read_bytes())
    emb_impl = standalone_embedding_implementation(root, manifest)
    fids = (execution_target or {}).get('function_ids', {})
    return {
        'code_key_kind': FRESH_CODE_KEY_KIND,
        'code': code,
        'snapshot': deepcopy(expected_snap),
        'embedding': {
            'function_id': fids.get('embedding'),
            'profile': deepcopy(full['profile']),
            'implementation': emb_impl,
        },
        'reranker': {
            'function_id': fids.get('reranker'),
            'model': protocol.MODEL,
            'revision': protocol.REVISION,
            'batch_size': protocol.BATCH_SIZE,
            'max_tokens': protocol.MAX_TOKENS,
        },
    }


class CacheRegistry:
    def __init__(self, bindings, validate_context=None):
        self.validate_context=validate_context
        self.bindings, self.caches = bindings, []
        self.accepted_bindings = [deepcopy(bindings)]

    def accept(self, bindings):
        if bindings not in self.accepted_bindings:
            self.accepted_bindings.append(deepcopy(bindings))

    def add(self, cache):
        if cache.plan['bindings'] not in self.accepted_bindings:
            raise HarnessError('Foreign cloud cache pins')
        if all(x.directory != cache.directory for x in self.caches):
            self.caches.append(cache)

    def ready(self, context):
        if self.validate_context:context=self.validate_context(context) or context
        ready = {}
        for cache in self.caches:
            for item in cache.items.values():
                key = item['source_need_ref']
                permit = survey_policy.permit(context, key)
                if (permit is not None and permit['decision_fingerprint'] == item['decision_fingerprint']
                        and context.get('survey', {}).get('completion') == item['binding']['closure_id']
                        and cache.path(item['item_id']).exists()):
                    # Validate the sealed binding before advertising workflow capacity.
                    value = storage.read(cache.path(item['item_id']))
                    if (value['item_id'] != item['item_id'] or value['plan_sha256'] != cache.plan_hash
                            or value['binding'] != item['binding']):
                        raise HarnessError('Ready cache binding differs')
                    ready.setdefault(key, item)
        return ready

    def lookup(self, action, current_context, raw_reader, bindings=None):
        if self.validate_context:current_context=self.validate_context(current_context) or current_context
        if bindings != self.bindings:
            raise HarnessError('Current cloud compute pins differ')
        for cache in self.caches:
            value = cache.lookup(action, current_context, raw_reader, cache.plan['bindings'])
            if value is not None:
                return value
        return None


class CacheBackend:
    def __init__(self, original, manager):
        self.original, self.manager = original, manager

    def remaining(self):
        ready = self.manager.registry.ready(self.manager.engine.context())
        return {'requests': len(ready), 'input_tokens': sum(x['input_tokens'] for x in ready.values())}

    def provider_remaining(self):
        return self.original.remaining()

    def usage(self):
        return self.original.usage()

    def close(self):
        return self.original.close()

    def search(self, *args, **kwargs):
        raise HarnessError('Cache miss requires a new cloud wave; no on-demand GPU call')


class CloudCacheManager:
    def __init__(self, engine, root, manifest, workdir, checkpoint,
                 *, allow_materialization=False, helper_limits=None, historical_manifest_path=None,
                 execution_target=None, historical_manifest_paths=(), fresh_query=None, resources=None,
                 checkpoint_source=None, catalog_recovery=None, retrieval_policy="locked_source_v1",
                 allow_unlimited=False, reviewed_history_bindings=(), reviewed_history_code=None,
                 reviewed_history_validator=None):
        self.engine, self.root = engine, Path(root)
        self.manifest, self.workdir, self.checkpoint = manifest, Path(workdir), checkpoint
        from .retrieval_policy import validate_policy, HISTORICAL_SOURCE_POLICY
        self.retrieval_policy=validate_policy(retrieval_policy)
        if self.retrieval_policy!=HISTORICAL_SOURCE_POLICY and fresh_query is None:
            raise HarnessError('New dual policy requires fresh-query namespace')
        self.allow_materialization = allow_materialization
        if fresh_query is not None and (not isinstance(fresh_query,str) or Path(fresh_query).name!=fresh_query or not fresh_query.endswith('.txt')):
            raise HarnessError('Fresh cache query must be a case filename')
        self.fresh_query=fresh_query
        if fresh_query is not None and (historical_manifest_path is not None or historical_manifest_paths):
            raise HarnessError('Fresh case must not import historical cache bindings')
        self.execution_target = deepcopy(execution_target)
        self.resources = deepcopy(resources)
        limits = helper_limits if helper_limits is not None else {
            k: deepcopy(manifest['remaining_budgets'][k]) for k in ('embedding', 'reranker')}
        self.journal = CheckpointJournal(self.workdir/'helper-rpc', deepcopy(limits), checkpoint,
                                         allow_unlimited=allow_unlimited)
        # Refuse a new allowance over an existing journal, even if no new RPC is needed.
        allowance = self.workdir/'helper-allowance.json'
        if allowance.exists():
            if storage.read(allowance) != limits:
                raise HarnessError('Global helper allowance changed')
        else:
            storage.write(allowance, limits)
        if 'cache/gw3/plan.json' in manifest.get('files', {}):
            plan_path = self.root/'cache/gw3/plan.json'
            row = manifest['files']['cache/gw3/plan.json']
            if storage.digest(plan_path) != row['sha256']:
                raise HarnessError('Legacy wave plan differs from bundle')
            legacy_plan = storage.read(plan_path)
            bindings = (fresh_compute_bindings(self.root,manifest,legacy_plan) if fresh_query is not None
                        else verify_legacy_bindings(self.root, manifest, legacy_plan))
            self.legacy_plan = ({'query_case':fresh_query,'blocked_items':[]} if fresh_query is not None else legacy_plan)
        else:
            if fresh_query is None:
                raise HarnessError('Standalone compute bindings require a fresh_query namespace')
            plan_path = None
            bindings = standalone_fresh_bindings(self.root, manifest, execution_target)
            self.legacy_plan = {'query_case': fresh_query, 'blocked_items': []}
        def validate_context(context):
            if self.retrieval_policy!='locked_source_v1':
                from .retrieval_policy import verify_accepted
                return verify_accepted(context,self.engine._events(),self.retrieval_policy)
        self.registry = CacheRegistry(bindings,validate_context=validate_context)
        if fresh_query is None and plan_path is not None:self.registry.add(HiddenCache(plan_path.parent, self.legacy_plan))
        if execution_target is not None:
            if execution_target.get('version') == 'cm4-configured-target-v1':
                from .configured import validate_target
                validate_target(execution_target)
            else:
                from .account_migration import validate_target
                validate_target(self.root, execution_target)
            # Registry lookup keeps the historical result bindings, while only
            # newly frozen plans use the current account's method IDs.
            current = deepcopy(bindings)
            current['embedding']['function_id'] = execution_target['function_ids']['embedding']
            current['reranker']['function_id'] = execution_target['function_ids']['reranker']
            self.registry.bindings = current
        self.new_bindings = self._runtime_bindings(require=allow_materialization)
        self.registry.accept(self.new_bindings)
        for historical_binding in reviewed_history_bindings:
            from pipeline_v2.experiments.cm4_local_runtime.schema_recovery import validate_cache_bindings
            if reviewed_history_validator is None:
                validate_cache_bindings(self.new_bindings, historical_binding, reviewed_history_code)
            else:
                reviewed_history_validator(self.new_bindings, historical_binding)
            self.registry.accept(historical_binding)
        if catalog_recovery is not None:
            if checkpoint_source is not None or fresh_query is None:
                raise HarnessError('Catalog recovery requires its own verified fresh-query cache bridge')
            from .catalog_recovery import accepted_cache_bindings
            for historical_binding in accepted_cache_bindings(self.root, self.manifest, catalog_recovery):
                # Preserve exact full historical bindings; never replace old pins
                # with the current worker's code identity to make a cache hit fit.
                self.registry.accept(historical_binding)
        if checkpoint_source is not None:
            from .live_checkpoint import inspect_source,SOURCE_BUNDLE
            from .bundle import read_json
            part=checkpoint_source
            inspect_source(self.root,part['source_work'],part['source_m3'],
                part['source_manifest_path'],part['contract'])
            if storage.digest(part['source_manifest_path'])!=SOURCE_BUNDLE:
                raise HarnessError('Checkpoint source cache manifest differs')
            historical=read_json(part['source_manifest_path'])
            code={n:h for n,h in historical['code'].items()
                if n.startswith(('pipeline_v2/experiments/cm4_modal_runtime/',
                    'pipeline_v2/deployments/modal_cm4_runtime/'))or n=='pipeline_v2/full_search/local_fast.py'}
            self.registry.accept({**deepcopy(self.registry.bindings),'cloud_runtime':code})
        if historical_manifest_path is not None:
            from .recovery import known
            if storage.digest(historical_manifest_path) != known.MANIFEST_SHA:
                raise HarnessError('Recovery historical Input manifest differs')
            from .bundle import read_json
            historical = read_json(historical_manifest_path)
            code = {n:h for n,h in historical['code'].items()
                if n.startswith(('pipeline_v2/experiments/cm4_modal_runtime/', 'pipeline_v2/deployments/modal_cm4_runtime/'))
                or n == 'pipeline_v2/full_search/local_fast.py'}
            self.registry.accept({**deepcopy(bindings), 'cloud_runtime': code})
        if historical_manifest_paths:
            from .account_migration import BUNDLE_SHA, OLDWAVE_SHA
            from .pre_effect import BUNDLE as PRE_EFFECT_BUNDLE
            from pipeline_v2.deployments.modal_cm4_runtime.gen272_rehearsal_service import BUNDLE as CLEAN_SOURCE_BUNDLE
            from .bundle import read_json
            for historical_path in historical_manifest_paths:
                if storage.digest(historical_path) not in (BUNDLE_SHA, OLDWAVE_SHA, PRE_EFFECT_BUNDLE, CLEAN_SOURCE_BUNDLE):
                    raise HarnessError('Account migration historical Input manifest differs')
                historical = read_json(historical_path)
                code = {n:h for n,h in historical['code'].items()
                    if n.startswith(('pipeline_v2/experiments/cm4_modal_runtime/', 'pipeline_v2/deployments/modal_cm4_runtime/'))
                    or n == 'pipeline_v2/full_search/local_fast.py'}
                self.registry.accept({**deepcopy(bindings), 'cloud_runtime':code})
        for path in sorted((self.workdir/'waves').glob('*/plan.json')):
            self._runtime_bindings(require=True)
            plan = storage.read(path)
            if (plan.get('retrieval_policy','locked_source_v1')!=self.retrieval_policy
                    or plan['runtime']['limits'] != limits or plan['query_case']!=self.legacy_plan['query_case']):
                raise HarnessError('Persisted cloud wave allowance differs')
            self.registry.add(HiddenCache(path.parent, plan))
        self.installed = False
        self._session = self._sources = None
        self._reads = 0

    def _runtime_bindings(self, *, require):
        compatibility=set(self.manifest.get('layer',{}).get('historical_compatibility_files',[]))
        names = {name: value for name, value in self.manifest['code'].items()
            if name not in compatibility and (name.startswith(('pipeline_v2/experiments/cm4_modal_runtime/',
                                'pipeline_v2/deployments/modal_cm4_runtime/'))
            or name == 'pipeline_v2/full_search/local_fast.py')}
        required = {'pipeline_v2/experiments/cm4_modal_runtime/'+name+'.py'
                    for name in ('cache_bridge', 'cloud_wave', 'continuation')}
        required.add('pipeline_v2/full_search/local_fast.py')
        if require and not required.issubset(names):
            raise HarnessError('New materialization runtime code is absent from bundle inventory')
        if require:
            for name, expected in names.items():
                if (name not in self.manifest['files']
                        or self.manifest['files'][name]['sha256'] != expected
                        or storage.digest(contained(self.root, name)) != expected):
                    raise HarnessError('New cloud runtime code differs: '+name)
        return {**deepcopy(self.registry.bindings), 'cloud_runtime': names}

    def raw_reader(self, case):
        if not isinstance(case, str) or Path(case).name != case or not case.endswith('.txt'):
            raise HarnessError('Raw source must be a case filename')
        name = 'data/task1_train_files_2026/cases/'+case
        if name not in self.manifest['files']:
            raise HarnessError('Raw source outside sealed inventory')
        raw = contained(self.root, name).read_bytes()
        if sha256(raw).hexdigest() != self.manifest['files'][name]['sha256']:
            raise HarnessError('Cloud cache source differs')
        return raw

    def install(self,*,resuming=False):
        state = self.engine.state()
        if (state.active_action
                or (not resuming and (state.in_flight or state.pending_action or state.final))):
            raise HarnessError('Cloud cache install requires a clean native boundary')
        if self.installed or getattr(self.engine, '_gpu_wave_installed', False):
            raise HarnessError('Cloud cache already installed')
        if self.engine.harness.identity.query_id != self.legacy_plan['query_case']:
            raise HarnessError('Cloud cache belongs to another query')
        if not self.engine.dual_search:
            raise HarnessError('Native citation DualSearch is required')
        self._old_dual = self.engine.dual_search
        self._old_backend = getattr(self.engine.harness, 'hybrid_search', None)
        self.engine.dual_search = CachedDualSearch(self._old_dual, self.registry,
            self.engine.context, self.raw_reader, bindings=lambda: self.registry.bindings)
        self._adapter = self.engine.dual_search
        if self._old_backend is not None:
            self.engine.harness.hybrid_search = CacheBackend(self._old_backend, self)
        self._old_visible = source_gate.visible_permits
        def visible(payload, context, *, status='approved'):
            if status != 'approved':
                return self._old_visible(payload, context, status=status)
            ready = self.registry.ready(context)
            gates = context.get('source_gate', {})
            view = {**context, 'source_gate': {
                **{k: v for k, v in gates.items() if k in ready},
                **{k: v for k, v in gates.items() if k not in ready}}}
            result = self._old_visible(payload, view, status=status)
            return {k: v for k, v in result.items() if k in ready}
        self._visible = visible
        source_gate.visible_permits = visible
        self.engine._gpu_wave_installed = self.installed = True
        return self

    def missing_plan(self, context):
        """Freeze current valid decisions while excluding all materialized hits."""
        if self.retrieval_policy!='locked_source_v1':
            from .retrieval_policy import verify_accepted
            context=verify_accepted(context,self.engine._events(),self.retrieval_policy)
        ready = self.registry.ready(context)
        blocked = set(ready)
        blocked.update(x['source_need_ref'] for x in self.legacy_plan.get('blocked_items', []))
        plan = freeze(context, self.legacy_plan['query_case'],
            self.raw_reader(self.legacy_plan['query_case']), self.new_bindings, blocked_refs=blocked,
            retrieval_policy=self.retrieval_policy)
        plan['runtime'] = {'limits': deepcopy(self.journal.limits),
            'embedding_function_id': self.registry.bindings['embedding']['function_id'],
            'reranker_function_id': self.registry.bindings['reranker']['function_id'],
            'exclusive_scaler_default': False}
        return plan

    def _resources(self):
        if self._session is not None:
            return self._session, self._sources
        from pipeline_v2.full_search.local_fast import FastAttestedSparseHybridSession
        from pipeline_v2.full_search.source_tools import SourceToolsSession
        from pipeline_v2.m6_hybrid import M6Qdrant
        session = FastAttestedSparseHybridSession(self.root,
            **({'vector_cache_bytes':self.resources['vector_cache_mib']*1024**2,
                'vector_workers':self.resources['vector_workers']} if self.resources else {}))
        actual = {'full_manifest_sha256': session.lexical.binding['manifest.json'],
            'sparse_manifest_sha256': session.lexical.index_binding['manifest.json'],
            'embedding_fingerprint': session.fingerprint, 'collection': session.manifest['collection']}
        if actual != self.registry.bindings['snapshot']:
            session.close()
            raise HarnessError('Active cloud retrieval differs from cache pins')
        previous = session.db
        from pipeline_v2.deployments.modal_cm4_runtime.qdrant_service import sidecar_endpoint
        endpoint = sidecar_endpoint(self.resources)[0] if self.resources else session.profile['qdrant']['url']
        session.db = M6Qdrant(endpoint, session.manifest['collection'],
            session.fingerprint, session.dimensions, timeout=previous.timeout)
        previous.session.close()
        self._session = session
        self._sources = SourceToolsSession(self.root, snapshot=session.lexical)
        return self._session, self._sources

    def boundary(self, engine):
        if engine is not self.engine or not self.installed:
            raise HarnessError('Foreign or uninstalled cloud cache boundary')
        if not self.allow_materialization:
            return False
        self._runtime_bindings(require=True)
        state = engine.state()
        if state.in_flight or state.pending_action or state.active_action or state.final:
            raise HarnessError('Cloud wave requires a clean native boundary')
        # A prior uncertain admission halts the whole scheduler before any new call.
        for admission in self.journal.admissions():
            folder = self.journal.folder(admission['request_id'])
            if not (folder/'submission.json').exists():
                raise HarnessError('Unknown helper admission; no new wave or resend')
            if (folder/'receipt.json').exists() and storage.read(folder/'receipt.json')['status'] != 'success':
                raise HarnessError('Invalid helper receipt; inspect before further cloud work')
        plan = self.missing_plan(engine.context())
        if not plan['items']:
            return False
        # Resume a partially published wave without discarding its immutable CPU
        # stages merely because its completed items are now registry hits.
        wanted = {x['item_id'] for x in plan['items']}
        candidates=self.registry.caches if self.fresh_query is not None else self.registry.caches[1:]
        for existing in reversed(candidates):
            if (existing.plan['bindings'] != self.new_bindings
                    or existing.plan['closure_id'] != plan['closure_id']):
                continue
            unfinished = {key for key in existing.items if not existing.path(key).exists()}
            if unfinished == wanted:
                plan = existing.plan
                break
        # Closure + exact item identities define the immutable new plan namespace.
        wave_id = fingerprint(plan)
        directory = self.workdir/'waves'/wave_id
        storage.write(directory/'plan.json', plan)
        cache = HiddenCache(directory, plan)
        self.registry.add(cache)
        self.journal.sync('helper_plan')
        from pipeline_v2.experiments.cm4_modal_runtime.compute.providers import ModalEmbedding, ModalRanking
        from pipeline_v2.passages import PinnedTokenizer
        session, sources = self._resources()
        tokenizer = PinnedTokenizer(self.root, 'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json')
        embedding = ModalEmbedding(session.profile, tokenizer,
            self.registry.bindings['embedding']['implementation'], plan['runtime']['embedding_function_id'])
        ranking = ModalRanking(plan['runtime']['reranker_function_id'])
        if self.execution_target is not None:
            # Defer metadata lookup until the provider actually submits. The
            # historical cache path never hydrates an old account's method.
            def pinned_handle(provider, app_name, class_name, method_name):
                def handle():
                    if provider.method is None:
                        import modal
                        instance = modal.Cls.from_name(app_name, class_name,
                            environment_name=self.execution_target['environment'])()
                        method = getattr(instance, method_name).hydrate()
                        if method.object_id != provider.function_id:
                            raise HarnessError('Current account helper function pin differs')
                        provider.instance, provider.method = instance, method
                    return provider.method
                return handle
            embedding_cfg = session.profile['embedding']
            from pipeline_v2.experiments.context_manager_v2.reranker_protocol import APP_NAME as RANK_APP
            if self.execution_target.get('version') == 'cm4-configured-target-v1':
                from .configured import lookup
                def configured_handle(provider, role):
                    def handle():
                        if provider.method is None:
                            import modal
                            provider.method, provider.instance = lookup(modal, self.execution_target, role, return_instance=True)
                        return provider.method
                    return handle
                embedding.handle = configured_handle(embedding, 'embedding')
                ranking.handle = configured_handle(ranking, 'reranker')
            else:
                embedding.handle = pinned_handle(embedding, embedding_cfg['modal_app'], embedding_cfg['modal_class'], 'encode')
                ranking.handle = pinned_handle(ranking, RANK_APP, 'Reranker', 'score')
        # One writer owns all closure waves. Per-RPC locks remain independent.
        from pipeline_v2.experiments.cm4_modal_runtime.compute.journal import RPCJournal
        with RPCJournal(self.workdir/'wave-owner', {}).lock():
            try:
                CloudWaveRunner(directory, plan, session, self.raw_reader,
                    lambda case, text: sources.search_case(case, text, limit=2)['hits'],
                    embedding, ranking, journal=self.journal, checkpoint=self.checkpoint).run()
            except HelperCapacityError as exc:
                engine.stop('helper_budget_before_burst: '+str(exc), status='budget')
                self.journal.sync('helper_budget_stop')
                return True
        return False

    def usage(self):
        components = self.journal.usage()
        rows = list(components.values())
        context = self.engine.context()
        missing = self.missing_plan(context)
        ready = self.registry.ready(context)
        # Ready gates excluded mechanically from the freeze are not blocked work.
        blocked = [x for x in missing['blocked_items'] if x['source_need_ref'] not in ready]
        result={'components': deepcopy(components),
            'ready_items': len(ready), 'current_missing_items': len(missing['items']),
            'blocked_items': len(blocked), 'blocked_refs': blocked,
            'known_input_tokens': sum(x['known_input_tokens'] for x in rows),
            'known_output_tokens': sum(x['known_output_tokens'] for x in rows),
            'remote_provider_seconds': sum(x['provider_seconds'] for x in rows),
            'unknown': {k: any(x['unknown_'+k+'_calls'] for x in rows)
                        for k in ('input', 'output', 'provider_time')},
            'cache_reads': getattr(getattr(self, '_adapter', None), 'hits', 0),
            'reconciliation': [reconcile(cache, self.engine._events()) for cache in self.registry.caches],
            'ownership': 'New helper admissions charged once globally; legacy helpers already in campaign; cache reads charge zero.'}
        if self.retrieval_policy!='locked_source_v1':result['retrieval_policy']=self.retrieval_policy
        return result

    def close(self):
        if self.installed:
            if source_gate.visible_permits is self._visible:
                source_gate.visible_permits = self._old_visible
            if self.engine.dual_search is self._adapter:
                self.engine.dual_search = self._old_dual
            if isinstance(getattr(self.engine.harness, 'hybrid_search', None), CacheBackend):
                if self.engine.harness.hybrid_search.manager is self:
                    self.engine.harness.hybrid_search = self._old_backend
            self.engine._gpu_wave_installed = False
            self.installed = False
        if self._sources is not None:
            self._sources.close()
            self._sources = None
        if self._session is not None:
            self._session.close()
            self._session = None
