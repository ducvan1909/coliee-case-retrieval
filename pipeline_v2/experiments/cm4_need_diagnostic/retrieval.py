"""Lexical/dense diagnostics with configured once-only query embedding effects."""
from hashlib import sha256
from pathlib import Path
from time import perf_counter

from .core import (ROOT, claim, default_methods, effect, fingerprint, read_json,
                   report, require, validate_plan, write_once, smoke)


def corpus_pins(root):
    from pipeline_v2.sparse_bm25.index import load_profile
    from pipeline_v2.experiments.cm4_modal_runtime.bundle import digest
    root = Path(root)
    profile = load_profile(root)
    names = [f"{profile[key]}/{name}" for key in ('full_run', 'index_dir') for name in ('manifest.json', 'seal.json')]
    names.append('cache/f053591b/manifest.json')
    return {name: digest(root / name) for name in names}


def query_inventory(plan, controller_report):
    require(controller_report['plan_sha256'] == fingerprint(plan), 'controller report belongs to another plan')
    texts = {}
    for row in controller_report['rows']:
        bound = row.get('binding')
        if row['status'] == 'success' and bound and bound['decision'] == 'search_needed':
            for branch in ('source_query', 'retrieval_query'):
                text = bound[branch]
                key = sha256(text.encode()).hexdigest()
                entry = texts.setdefault(key, {'query_sha256': key, 'text': text, 'origins': []})
                entry['origins'].append({'effect_id': row['id'], 'packet_id': row['packet_id'],
                                         'branch': branch, 'query_case_id': bound['query_case_id']})
    for packet in plan['packets']:
        for index, text in enumerate(packet['reference']['search_queries']):
            key = sha256(text.encode()).hexdigest()
            texts.setdefault(key, {'query_sha256': key, 'text': text, 'origins': []})['origins'].append({
                'packet_id': packet['id'], 'reference_query': index, 'branch': 'reviewer_reference',
                'query_case_id': packet['query_case_id']})
    require(len(texts) <= plan['max_embedding_calls'], 'unique retrieval texts exceed finite allowance')
    return [texts[key] for key in sorted(texts)]


def snapshot(session):
    return {'full_binding': session.lexical.binding, 'sparse_binding': session.lexical.index_binding,
            'embedding_fingerprint': session.fingerprint, 'collection': session.manifest['collection'],
            'backend': getattr(session, 'diagnostic_backend', 'qdrant')}


def make_session(plan, root):
    from pipeline_v2.sparse_bm25.index import SparseHybridSession
    from pipeline_v2.m6_hybrid import M6Qdrant
    require(plan['corpus_pins'] == corpus_pins(root), 'retrieval corpus pins changed')
    session = SparseHybridSession(root)
    try:
        old = session.db
        session.db = M6Qdrant(plan['execution']['configuration']['resources']['qdrant_url'],
                              session.manifest['collection'], session.fingerprint, session.dimensions,
                              timeout=old.timeout)
        old.session.close()
        # All readiness, schema/count and compatibility checks precede paid effects.
        session._guard()
        session._compatibility()
        session._check_db()
        configured = plan['execution']['configuration']['models']['embedding']
        require(configured['model'] == session.profile['embedding']['model']
                and configured['revision'] == session.profile['embedding']['revision'],
                'configured embedding model differs from corpus encoding')
        return session
    except BaseException:
        session.close()
        raise


def run_retrieval(plan, directory, *, root=ROOT, owners=None, method_factory=None, resolve=None,
                  wait=None, collect_only=False, session_factory=None, backend='offline'):
    """Never rerank, never reconstruct corpus, never retry an uncertain embedding."""
    validate_plan(plan, root)
    directory = Path(directory)
    controller = report(plan, directory, root=root)
    require(controller['status'] in ('CONTROLLER_COMPLETE_REVIEW_PENDING', 'CONTROLLER_TERMINAL_REVIEW_PENDING'),
            'all controller cells must be terminal before freezing retrieval inventory; unknowns block')
    inventory = query_inventory(plan, controller)
    from pipeline_v2.experiments.context_manager_v2.source_gate import validate_query_budget
    for row in inventory:
        validate_query_budget(row['text'])
    # Explicit local prerequisite; missing Qdrant exits before owner/provider lookup.
    require(backend in ('offline', 'qdrant'), 'unknown retrieval backend')
    if session_factory is None and backend == 'offline':
        from .offline_dense import make_offline_session
        session_factory = make_offline_session
    session = (session_factory or make_session)(plan, root)
    session.diagnostic_backend = backend
    try:
        binding = snapshot(session)
        record = {'version': 'cm4-need-diagnostic-retrieval-v1', 'plan_sha256': fingerprint(plan),
                  'inventory': inventory, 'snapshot': binding, 'channel_budget': 100, 'dense_raw_cap': 4096,
                  'rank_unit': 'unique_candidate_cases', 'reranker_calls': 0,
                  'controller_status': controller['status'],
                  'excluded_cells': [{'id': r['id'], 'status': r['status'], 'decision': (r.get('binding') or {}).get('decision')}
                                     for r in controller['rows'] if r['status'] != 'success'
                                     or not r.get('binding') or r['binding'].get('decision') != 'search_needed']}
        inventory_path = directory / 'retrieval-inventory.json'
        if inventory_path.exists():
            require(read_json(inventory_path) == record, 'retrieval inventory/snapshot changed')
        else:
            require(not collect_only, 'collection cannot create retrieval inventory')
            write_once(inventory_path, record)
        owners = smoke._default_owners(plan['execution']) if owners is None else owners
        if collect_only:
            from .core import FENCE
            require(owners.get(FENCE + plan['run_id']) is not None, 'collection cannot recreate remote grant')
        claim(plan, directory, owners)
        methods = method_factory or default_methods(plan)
        resolve = resolve or smoke._resolve
        wait = wait or (lambda call, telemetry: smoke._wait(plan['execution'], call, telemetry))
        from pipeline_v2.passages import PinnedTokenizer
        from pipeline_v2.retrieval.runtime import validate_response
        from pipeline_v2.optimization_v2.runtime import alias_code
        from pipeline_v2.optimization_v2.common import implementation
        tokenizer = PinnedTokenizer(root, 'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json')
        code = alias_code(implementation())
        results, collected, invalid_embeddings = [], [], []
        for row in inventory:
            ident = 'emb-' + row['query_sha256'][:32]
            folder = directory / 'effects' / ident
            outpath = directory / 'retrieval' / (row['query_sha256'] + '.json')
            if collect_only and not (folder / 'admission.json').exists():
                continue
            validate = lambda raw, text=row['text']: validate_response(raw, [text], 'query', session.profile, tokenizer, code)
            try:
                raw = effect(plan, directory, ident, 'embedding', 'generate', [[row['text']], 'query'],
                             validate, owners, methods, resolve, wait, collect_only=collect_only)
            except Exception:
                receiptpath = folder / 'receipt.json'
                if receiptpath.exists() and read_json(receiptpath).get('status') == 'invalid':
                    invalid_embeddings.append(ident)
                    continue
                raise
            vector = validate(raw)[0]
            collected.append((row, raw, vector))
        if hasattr(session, 'prepare_dense_batch'):
            inputs = [(vector, query_case) for row, raw, vector in collected
                      if not (directory / 'retrieval' / (row['query_sha256'] + '.json')).exists()
                      for query_case in sorted({o['query_case_id'] for o in row['origins']})]
            if inputs:
                session.prepare_dense_batch(inputs)
        for row, raw, vector in collected:
            outpath = directory / 'retrieval' / (row['query_sha256'] + '.json')
            if outpath.exists():
                result = read_json(outpath)
                require(result['plan_sha256'] == fingerprint(plan) and result['query'] == row
                        and result['embedding_raw_sha256'] == fingerprint(raw) and result['snapshot'] == binding,
                        'saved retrieval result changed')
            else:
                start = perf_counter()
                # Exclusion is bound separately for each query case even when query text is shared.
                groups = {}
                for query_case in sorted({o['query_case_id'] for o in row['origins']}):
                    lexical, lex_coverage, lex_timings = session._lexical(row['text'], query_case)
                    dense, dense_coverage, dense_timings = session._dense(vector, query_case)
                    channels = {**lexical, 'dense_passage': dense}
                    targets = sorted({target for p in plan['packets'] if p['query_case_id'] == query_case
                                      and any(o['packet_id'] == p['id'] for o in row['origins']) for target in p['target_case_ids']})
                    for hits in channels.values():
                        ids = [h['case_id'] for h in hits]
                        require(query_case not in ids and len(ids) == len(set(ids)) and len(ids) <= 100,
                                'retrieval returned query case, duplicates or exceeded budget')
                    groups[query_case] = {'channels': channels, 'coverage': {**lex_coverage, 'dense_passage': dense_coverage},
                        'timings': {**lex_timings, **dense_timings},
                        'target_ranks': {case: {channel: next((i for i, h in enumerate(hits, 1) if h['case_id'] == case), None)
                                               for channel, hits in channels.items()} for case in targets},
                        'target_rank_null_means': 'outside_returned_top100; full rank not measured',
                        'gold_claim': False}
                session._guard()
                result = {'plan_sha256': fingerprint(plan), 'query': row, 'snapshot': binding,
                          'embedding_raw_sha256': fingerprint(raw), 'groups': groups,
                          'retrieval_seconds': perf_counter() - start, 'reranker_calls': 0}
                outpath.parent.mkdir(parents=True, exist_ok=True)
                write_once(outpath, result)
            results.append(result)
        return {'status': 'RETRIEVAL_COMPLETE_FOR_VALID_CELLS_REVIEW_PENDING' if len(results) == len(inventory) else 'INCOMPLETE',
                'unique_search_texts': len(inventory), 'collected_search_texts': len(results),
                'invalid_embedding_effects': invalid_embeddings,
                'dense_batch_statistics': getattr(session, 'batch_statistics', None),
                'controller_status': controller['status'], 'excluded_cells': record['excluded_cells'],
                'results': results, 'usage': report(plan, directory, root=root)['embedding_usage'],
                'reranker_calls': 0, 'semantic_quality': 'NOT_ASSESSED'}
    finally:
        session.close()
