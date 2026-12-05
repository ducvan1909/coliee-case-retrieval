"""Cloud helper waves with globally budgeted, checkpointed same-call recovery.

Legacy GPU wave artifacts remain immutable. This orchestrator reuses every sealed
CPU stage and stops the entire wave after any uncertain provider outcome.
"""
from copy import deepcopy
from pathlib import Path
from time import perf_counter

from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.experiments.cm4_modal_runtime.compute.journal import RPCJournal
from pipeline_v2.experiments.cm4_modal_runtime.compute.runner import WaveRunner, existing_result
from pipeline_v2.experiments.context_manager_v2.reranker_protocol import (
    APP_NAME, MODEL, REVISION, INSTRUCTION, MAX_TOKENS, BATCH_SIZE,
)


class FatalCheckpointError(BaseException):
    """Never swallowed by a per-item Exception handler."""


class HelperCapacityError(HarnessError):
    pass


class CheckpointJournal(RPCJournal):
    def __init__(self, directory, limits, checkpoint):
        super().__init__(directory, limits)
        self.checkpoint = checkpoint
        self.failed = False

    def preflight(self, component, requests):
        """Check the whole burst before admitting a prefix of its requests."""
        if self.failed:
            raise FatalCheckpointError('Checkpoint failure is latched')
        caps = self.limits[component]
        rows = {row['request_id']: row for row in self.admissions() if row['component'] == component}
        prospective = {}
        for key, payload, reservation in requests:
            if key in rows:
                old = rows[key]
                if old['payload_sha256'] != fingerprint(payload) or old['reservation'] != reservation:
                    raise HarnessError('Existing burst admission binding differs')
                if not (self.folder(key)/'submission.json').exists():
                    raise HarnessError('Burst includes an unknown admission; no resend')
            else:
                value = {'request_id': key, 'payload_sha256': fingerprint(payload), 'reservation': reservation}
                if key in prospective and prospective[key] != value:
                    raise HarnessError('Conflicting duplicate burst reservation')
                prospective[key] = value
        all_rows = [*rows.values(), *prospective.values()]
        if len(all_rows) > caps['max_requests']:
            raise HelperCapacityError(component+' request capacity before burst')
        for field, name in (('input_tokens', 'max_input_tokens'), ('reserved_tokens', 'max_reserved_tokens'),
                            ('logical_items', 'max_logical_items')):
            if name in caps and sum(row['reservation'].get(field, 0) for row in all_rows) > caps[name]:
                raise HelperCapacityError(component+' capacity before burst: '+name)

    def sync(self, reason):
        if self.failed:
            raise FatalCheckpointError('Checkpoint failure is latched')
        try:
            self.checkpoint(reason)
        except BaseException as exc:
            self.failed = True
            raise FatalCheckpointError('Cloud helper checkpoint failed: '+reason) from exc

    def submit(self, key, component, payload, reservation, spawn):
        if self.failed:
            raise FatalCheckpointError('Checkpoint failure is latched')
        def durable_spawn(value):
            self.sync('helper_admitted')
            return spawn(value)
        result = super().submit(key, component, payload, reservation, durable_spawn)
        self.sync('helper_spawned')
        return result

    def collect(self, key, resolve, validate, wait=None):
        if self.failed:
            raise FatalCheckpointError('Checkpoint failure is latched')
        def durable_validate(raw):
            self.sync('helper_raw')
            return validate(raw)
        try:
            return super().collect(key, resolve, durable_validate, wait)
        finally:
            if (self.folder(key)/'receipt.json').exists() and not self.failed:
                self.sync('helper_receipt')


class CloudWaveRunner(WaveRunner):
    def __init__(self, *args, journal, checkpoint, **kwargs):
        super().__init__(*args, **kwargs)
        self.journal, self.checkpoint = journal, checkpoint

    def run(self, *, count=None, batch_size=1):
        if count is not None or batch_size != 1:
            raise HarnessError('Cloud closure waves require all missing singleton queries')
        from .retrieval_policy import DUAL_POLICIES, proof_field, need_branches, HISTORICAL_SOURCE_POLICY, validate_policy
        policy=validate_policy(self.plan.get('retrieval_policy',HISTORICAL_SOURCE_POLICY))
        for item in self.plan['items']:
            if policy in DUAL_POLICIES:
                need=item['action']['args']['_m6_need']
                texts=dict(need_branches(need,item['query']))
                binding=item['binding']
                if (need.get('retrieval_policy')!=policy or binding.get('retrieval_policy')!=policy
                        or binding.get('retrieval_branches')!=texts
                        or binding.get(proof_field(policy))!=need.get(proof_field(policy))
                        or item['item_id']!=fingerprint(binding)
                        or set(item.get('branches',{}))!=set(texts)
                        or binding.get('branch_inputs')!=item.get('branches')):
                    raise HarnessError('Dual wave branch binding differs')
                for name,text in texts.items():
                    row=item['branches'][name]
                    from hashlib import sha256
                    if (row.get('query')!=text or row.get('query_sha256')!=sha256(text.encode()).hexdigest()
                            or type(row.get('input_tokens'))is not int or row['input_tokens']<1):
                        raise HarnessError('Dual wave branch text/token binding differs')
            elif 'branches' in item or item['action']['args']['_m6_need'].get('retrieval_policy'):
                raise HarnessError('Historical wave must not reinterpret dual item')
        storage.write(self.directory/'execution.json', {
            'plan_sha256': fingerprint(self.plan), 'batch_size': 1,
            'partitions': [[x['item_id']] for x in self.plan['items']],
        })
        parents = [x for x in self.plan['items'] if not existing_result(self.cache, x)]
        items = []
        for parent in parents:
            if 'branches' not in parent:
                items.append(parent)
                continue
            for name, branch in parent['branches'].items():
                items.append({**parent, **branch, 'item_id':fingerprint([parent['item_id'],name]),
                              'parent_item_id':parent['item_id'], 'branch_name':name})
        def item_base(item):
            if 'parent_item_id' in item:
                return self.directory/'items'/item['parent_item_id'][:16]/'branches'/item['branch_name']
            return self.directory/'items'/item['item_id'][:16]
        def prepared_path(item):
            parent=item.get('parent_item_id',item['item_id'])
            return self.directory/'items'/parent[:16]/'prepared.json'
        def stage_identity(item,path):
            return {'policy':policy,'plan_sha256':fingerprint(self.plan),
                    'parent_item_id':item.get('parent_item_id',item['item_id']),
                    'branch_name':item.get('branch_name'),'query':item['query'],
                    'stage':path.name,'parent_binding':item['binding']}
        def write_stage(item,path,value):
            storage.write(path,value)
            if policy in DUAL_POLICIES:
                storage.write(path.with_suffix('.binding.json'),{
                    'identity':stage_identity(item,path),'content_sha256':storage.digest(path)})
        def read_stage(item,path):
            value=storage.read(path)
            if policy in DUAL_POLICIES:
                sealpath=path.with_suffix('.binding.json')
                if not sealpath.exists():raise HarnessError('Dual branch stage lacks identity seal')
                seal=storage.read(sealpath)
                if seal!={'identity':stage_identity(item,path),'content_sha256':storage.digest(path)}:
                    raise HarnessError('Dual branch stage identity/content differs')
                if path.name=='hybrid.json':
                    from hashlib import sha256
                    if (value.get('query_case')!=self.plan['query_case']
                            or value.get('query_sha256')!=sha256(item['query'].encode()).hexdigest()):
                        raise HarnessError('Persisted hybrid belongs to another query branch')
            return value
        def completed_stage(item):
            base=item_base(item)
            return prepared_path(item).exists() or (base/'hybrid.json').exists() or (base/'vector.json').exists()
        if policy in DUAL_POLICIES:
            # A known exhausted downstream budget must stop before upstream paid
            # embeddings. Before passages exist reserve a conservative upper
            # bound: 50 pool cases, at most three channel leads per branch.
            anticipated=[]
            for parent in parents:
                path=prepared_path(parent)
                if path.exists():
                    value=read_stage(parent,path);query=value['query'];documents=value['documents']
                    if not documents:continue
                    key=fingerprint([APP_NAME,MODEL,REVISION,INSTRUCTION,MAX_TOKENS,
                        BATCH_SIZE,self.plan['runtime']['reranker_function_id'],query,documents])
                    payload={'request_id':key,'query':query,'documents':documents,
                             'binding':self.plan['bindings']['reranker']}
                    tokens=MAX_TOKENS*len(documents)
                else:
                    key=fingerprint(['prospective-dual-rank',parent['item_id']])
                    payload={'prospective_item':parent['item_id']}
                    tokens=MAX_TOKENS*50*3*len(parent['branches'])
                anticipated.append((key,payload,{'reserved_tokens':tokens,'logical_items':1}))
            self.journal.preflight('reranker',anticipated)
        started = perf_counter()
        times, lexical, prepared, requests = {}, {}, {}, []
        index = len(list((self.directory/'runs').glob('*.json')))+1
        stage, current = 'initial', None
        try:
            phase = perf_counter()
            embedding_burst = []
            for item in items:
                base = item_base(item)
                if completed_stage(item):
                    continue
                payload = {'texts': [item['query']], 'kind': 'query',
                           'binding': self.plan['bindings']['embedding']}
                embedding_burst.append((fingerprint(['embedding', payload]), payload,
                    {'input_tokens': item['input_tokens'], 'logical_items': 1}))
            self.journal.preflight('embedding', embedding_burst)
            for item in items:
                current, stage = item['item_id'], 'embedding_submit'
                base = item_base(item)
                # A finished dense/prepared stage needs no embedding RPC lookup.
                if completed_stage(item):
                    continue
                payload = {'texts': [item['query']], 'kind': 'query',
                           'binding': self.plan['bindings']['embedding']}
                key = fingerprint(['embedding', payload])
                self.journal.submit(key, 'embedding', payload,
                    {'input_tokens': item['input_tokens'], 'logical_items': 1}, self.embedding.submit)
                requests.append((item, key, payload))
            for item in items:
                current, stage = item['item_id'], 'lexical'
                base = item_base(item)
                if prepared_path(item).exists() or (base/'hybrid.json').exists():
                    continue
                path = base/'lexical.json'
                value = read_stage(item,path) if path.exists() else self.session.prepare_lexical(
                    item['query'], self.plan['query_case'], 20)
                write_stage(item,path,value)
                value['channels'] = {name: value['channels'][name]
                    for name in ('case_bm25', 'passage_bm25')}
                lexical[current] = value
            for item, key, payload in requests:
                current, stage = item['item_id'], 'embedding_collect'
                raw = self.journal.collect(key, self.embedding.resolve,
                    lambda raw, p=payload: self.embedding.validate(raw, p), self.wait)
                rawpath = self.journal.folder(key)/'raw.json'
                submission = storage.read(self.journal.folder(key)/'submission.json')
                write_stage(item,item_base(item)/'vector.json', {
                    'texts': payload['texts'], 'response': raw, 'index': 0, 'request_id': key,
                    'call_id': submission['call_id'], 'raw_result_path': str(rawpath.resolve()),
                    'raw_result_sha256': storage.digest(rawpath),
                })
            times['embedding_wave_with_lexical_seconds'] = perf_counter()-phase
            phase = perf_counter()
            hybrid_results = {}
            for item in items:
                current, stage = item['item_id'], 'dense_and_passages'
                base = item_base(item)
                if prepared_path(item).exists():
                    continue
                if (base/'hybrid.json').exists():
                    result = read_stage(item,base/'hybrid.json')
                else:
                    attestation = read_stage(item,base/'vector.json')
                    rawpath = self.journal.folder(attestation['request_id'])/'raw.json'
                    if storage.digest(rawpath) != attestation['raw_result_sha256']:
                        raise HarnessError('Portable embedding raw seal differs')
                    attestation = {**attestation, 'raw_result_path': str(rawpath.resolve())}
                    result = self.session.search_with_attested_query_vector(item['query'],
                        self.plan['query_case'], attestation, limit=20, prepared=lexical[current])
                    from pipeline_v2.m6_hybrid import fuse_m6_channels
                    result['hits'] = fuse_m6_channels(result['channels'], 50)
                    write_stage(item,base/'hybrid.json',result)
                # JSON's sorted keys must not change passage tie ordering on resume.
                channels = result['channels']
                if set(channels) != {'case_bm25', 'passage_bm25', 'dense_passage'}:
                    raise HarnessError('Unexpected persisted retrieval channels')
                result['channels'] = {name: channels[name] for name in
                    ('case_bm25', 'passage_bm25', 'dense_passage')}
                for hit in result['hits']:
                    if 'channels' in hit:
                        hit['channels'] = {name: hit['channels'][name] for name in
                            ('case_bm25', 'passage_bm25', 'dense_passage') if name in hit['channels']}
                hybrid_results[current] = result
            for item in parents:
                current, stage = item['item_id'], 'prepare_passages'
                path=prepared_path(item)
                if path.exists():
                    prepared[current]=read_stage(item,path)
                    continue
                if 'branches' in item:
                    results={branch['query']:hybrid_results[fingerprint([current,name])]
                             for name,branch in item['branches'].items()}
                else:
                    results={item['query']:hybrid_results[current]}
                def branch(action):
                    text=action['args']['text']
                    if text not in results:
                        raise HarnessError('Unexpected cloud query branch')
                    from pipeline_v2.m6_hybrid import observation
                    return observation(deepcopy(results[text]), action['args']['_m6_need'])
                value = self.dual.prepare(item['action'], branch, self.raw_reader)
                write_stage(item,path,value)
                prepared[current] = value
            times['dense_cpu_seconds'] = perf_counter()-phase
            requests, phase = [], perf_counter()
            rank_burst = []
            for item in parents:
                value = prepared[item['item_id']]
                query, documents = value['query'], value['documents']
                if documents:
                    key = fingerprint([APP_NAME, MODEL, REVISION, INSTRUCTION, MAX_TOKENS,
                        BATCH_SIZE, self.plan['runtime']['reranker_function_id'], query, documents])
                    payload = {'request_id': key, 'query': query, 'documents': documents,
                               'binding': self.plan['bindings']['reranker']}
                    rank_burst.append((key, payload,
                        {'reserved_tokens': MAX_TOKENS*len(documents), 'logical_items': 1}))
            self.journal.preflight('reranker', rank_burst)
            for item in parents:
                current, stage = item['item_id'], 'reranker_submit'
                value = prepared[current]
                query, documents = value['query'], value['documents']
                if not documents:
                    self.cache.put(current, self.dual.finish(value, []))
                    self.journal.sync('helper_cache')
                    continue
                key = fingerprint([APP_NAME, MODEL, REVISION, INSTRUCTION, MAX_TOKENS,
                    BATCH_SIZE, self.plan['runtime']['reranker_function_id'], query, documents])
                payload = {'request_id': key, 'query': query, 'documents': documents,
                           'binding': self.plan['bindings']['reranker']}
                self.journal.submit(key, 'reranker', payload,
                    {'reserved_tokens': MAX_TOKENS*len(documents), 'logical_items': 1}, self.reranker.submit)
                requests.append((item, key, payload))
            for item, key, payload in requests:
                current, stage = item['item_id'], 'reranker_collect'
                raw = self.journal.collect(key, self.reranker.resolve,
                    lambda raw, p=payload: self.reranker.validate(raw, p), self.wait)
                self.cache.put(current, self.dual.finish(prepared[current], raw['scores']))
                self.journal.sync('helper_cache')
            times['reranker_wave_seconds'] = perf_counter()-phase
        except BaseException as exc:
            storage.write(self.directory/'runs'/f'{index:04d}.json', {
                'status': 'stopped', 'item_id': current, 'stage': stage,
                'error_type': type(exc).__name__, 'message': str(exc),
                'usage': self.journal.usage(), 'elapsed_seconds': perf_counter()-started,
                'semantic_mutations': 0, 'safe_to_resend': False,
            })
            raise
        result = {'status': 'success', 'materialized': sum(existing_result(self.cache, x)
            for x in self.plan['items']), 'usage': self.journal.usage(), 'timing': times,
            'elapsed_seconds': perf_counter()-started, 'semantic_mutations': 0,
            'paid_unused_status': 'Reconcile durable native receipts before counting consumed work.'}
        storage.write(self.directory/'runs'/f'{index:04d}.json', result)
        self.journal.sync('helper_wave_complete')
        return result
