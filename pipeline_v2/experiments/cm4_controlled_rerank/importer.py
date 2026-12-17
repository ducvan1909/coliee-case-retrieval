"""CPU adapter from R2.7b history/inputs/sidecar and original preparation locators."""
from pathlib import Path
from hashlib import sha256
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.reviews.cm4_quality_r2_7b.inventory import lines
from pipeline_v2.reviews.cm4_quality_r2_5.audit_data import read, raw_bytes
from pipeline_v2.experiments.context_manager_v2.reranker_input_builder import build_variants, VERSION
from pipeline_v2.reviews.cm4_quality_r2_7b.token_limits import load_local, check
from .contracts import validate, text_hash, documents_digest

def key(r):
    return tuple((r[k] for k in ('run_id', 'query_case_id', 'search_query_id')))

def index(rows, variant=False):
    out = {}
    for row in rows:
        identity = key(row) + (row['variant'],) if variant else key(row)
        if identity in out:
            raise ValueError('Duplicate imported scope')
        out[identity] = row
    return out

def builder_input(prepared, query, raw):
    """Mirror the tracked R2.7b adapter's query-only projection, not caller metadata."""
    need = prepared['need']
    source = need['a_sources'][0]
    anchor = need['a_anchor']
    fields = ('role', 'text', 'span_bytes', 'source_hash', 'case_id', 'ref')
    supports = [{k: r[k] for k in fields if k in r} for r in need.get('a_supports', [])]
    for row, original in zip(supports, need.get('a_supports', [])):
        row['ref'] = original.get('ref', original.get('source_ref'))
    context = need.get('query_source_context') or {}
    bound = (need.get('a_paragraph') or {}).get('paragraph_span_bytes')
    span = anchor['span_bytes']
    if bound and context.get('source_hash') == source['source_hash'] and context.get('writer_request_id') and (context.get('query_case') == source['case_id']):
        eligible = [r for r in context.get('rows', []) if r.get('source_hash') == source['source_hash'] and r.get('case_id') == source['case_id'] and (bound[0] <= r['span_bytes'][0] < r['span_bytes'][1] <= bound[1]) and (r['span_bytes'][1] <= span[0] or r['span_bytes'][0] >= span[1])]
        eligible.sort(key=lambda r: (min(abs(r['span_bytes'][1] - span[0]), abs(r['span_bytes'][0] - span[1])), r['span_bytes']))
        supports.extend(({k: v for k, v in dict(row, role='context').items() if k in fields} for row in eligible[:2]))
    return {'baseline_query': query, 'baseline_query_sha256': text_hash(query), 'retrieval_query': need.get('retrieval_query'), 'source_bound': bool(need.get('source_bound')), 'source_query_contract': need.get('source_query_contract'), 'source_query_text': need.get('source_query_text'), 'source': {'case_id': source['case_id'], 'source_hash': source['source_hash'], 'text': raw.decode('utf-8')}, 'proposition': {'text': raw[slice(*anchor['span_bytes'])].decode('utf-8'), 'span_bytes': anchor['span_bytes'], 'ref': anchor['source_ref'], 'case_id': source['case_id'], 'source_hash': source['source_hash']}, 'supports': supports}

def load(history_path, inputs_path, sidecar_path, bindings_path, source_root, config):
    history = index(lines(history_path))
    sidecars = index(lines(sidecar_path), True)
    bindings = index(lines(bindings_path))
    inputs = lines(inputs_path)
    index(inputs, True)
    selected = [row for row in inputs if row['variant'] != 'ATTRIBUTION'
                and (row['variant'] != 'CONTEXT' or config.get('context_enabled', False))]
    if {key(row) for row in selected} != set(history):
        raise ValueError('Imported search query coverage differs from history')
    output = {**config, 'arms': []}
    cohorts = output.pop('cohort_by_run')
    censoring = output.pop('censored_by_run')
    tokenizer = load_local(config.get('tokenizer_dir')) if config['mode'] == 'real' else None
    for row in inputs:
        if row['variant'] == 'ATTRIBUTION' or (row['variant'] == 'CONTEXT' and (not config.get('context_enabled', False))):
            continue
        identity = key(row)
        h = history[identity]
        binding = bindings[identity]
        side = sidecars[identity + (row['variant'],)]
        if row['status'] not in ('READY', 'IDENTICAL') or row['builder_version'] != VERSION:
            raise ValueError('Builder ineligible/version')
        if row['need_id'] != h['need_id'] or row['need_id'] != side['need_id']:
            raise ValueError('Need mismatch')
        prepared = read(binding['prepared_path'])
        unsigned = dict(prepared)
        signed = unsigned.pop('binding')
        if binding['need_id'] != row['need_id'] or prepared.get('need', {}).get('source_need_id') != row['need_id']:
            raise ValueError('Preparation need mismatch')
        if fingerprint(unsigned) != signed or signed != binding['prepared_binding'] or signed != h['original_preparation_binding']:
            raise ValueError('Original preparation binding')
        admission = read(binding['admission_path'])
        if sha256(raw_bytes(binding['admission_path'])).hexdigest() != binding['admission_sha256']:
            raise ValueError('Admission hash')
        need = prepared['need']
        retrieval_proof = (need.get('retrieval_query_provenance') or {}).get('retrieval_query_sha256')
        if retrieval_proof and retrieval_proof != text_hash(need.get('retrieval_query', '')):
            raise ValueError('Approved retrieval query hash mismatch')
        if need.get('source_query_sha256') and need['source_query_sha256'] != text_hash(prepared['query']):
            raise ValueError('Source-bound query hash mismatch')
        docs = prepared['documents']
        if admission['request_id'] != binding['request_id'] or admission['payload']['documents'] != docs or admission['payload']['query'] != prepared['query']:
            raise ValueError('Admission mismatch')
        expected = {v['variant']: v for v in build_variants(h['builder_input'])}[row['variant']]
        if expected['rerank_query'] != row['rerank_query'] or text_hash(row['rerank_query']) != row['query_sha256']:
            raise ValueError('Builder text changed')
        mapping = [{k: p[k] for k in ('hit_ref', 'case_id', 'source_hash', 'span_bytes')} for p in prepared['passages']]
        if h['documents'] != docs or side['documents'] != docs or side['document_mapping'] != mapping or (h['document_mapping'] != mapping) or (documents_digest(docs) != row['documents_sha256']):
            raise ValueError('Document order/ref changed')
        source = h['builder_input']['source']
        case = source['case_id']
        if case != row['query_case_id'] or Path(case).name != case or raw_bytes(Path(source_root) / case) != source['text'].encode():
            raise ValueError('Query source changed')
        if builder_input(prepared, admission['payload']['query'], raw_bytes(Path(source_root) / case)) != h['builder_input']:
            raise ValueError('Builder inputs differ from original pre-rerank need')
        passages = [dict(document_index=i, **{k: p[k] for k in ('case_id', 'case_rank', 'hit_ref', 'source_hash', 'span_bytes')}) for i, p in enumerate(prepared['passages'])]
        sources = {}
        for p in passages:
            case = p['case_id']
            if Path(case).name != case:
                raise ValueError('Unsafe source path')
            sources[case] = raw_bytes(Path(source_root) / case).decode('utf-8')
        token = check(row['rerank_query'], docs, tokenizer) if config['mode'] == 'real' else {'pair_tokens': [config['mock_pair_tokens']] * len(docs)}
        if token['pair_tokens'] is None:
            raise ValueError('Tokenizer unavailable; import blocked')
        proof = {'documents': docs, 'passages': passages}
        output['arms'].append({**{k: row[k] for k in ('run_id', 'query_case_id', 'search_query_id', 'need_id', 'variant', 'query_sha256', 'documents_sha256')}, 'query': row['rerank_query'], 'documents': docs, 'passages': passages, 'sources': sources, 'preparation': proof, 'preparation_binding': fingerprint(proof), 'pair_tokens': token['pair_tokens'], 'token_status': 'MOCK' if config['mode'] == 'mock' else 'VERIFIED', 'historical_mapping_status': h.get('historical_mapping_status', 'UNKNOWN')})
        output['arms'][-1].update(cohort=cohorts[row['run_id']], cohort_censored=censoring[row['run_id']], new_mapping_status='VERIFIED_PRE_SEND', original_preparation_binding=signed, admission_sha256=binding['admission_sha256'])
    output.pop('mock_pair_tokens', None)
    validate(output)
    return output
