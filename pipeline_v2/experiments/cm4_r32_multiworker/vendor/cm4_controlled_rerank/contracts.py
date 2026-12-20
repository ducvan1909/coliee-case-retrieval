"""Immutable, label-free input and scorer contracts."""
from hashlib import sha256
import json, math
from pathlib import Path
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.context_manager_v2 import reranker_protocol as protocol
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_quality_r2_7b.build_inputs import documents_digest, no_duplicate_keys
VERSION = 'cm4-controlled-rerank-v1'
COUNTERS = ('requests', 'pairs', 'batches', 'tokens', 'attempts', 'retries', 'inflight')
UNSUPPORTED = ('cost_usd', 'gpu_seconds', 'startup_seconds', 'queue_seconds', 'idle_seconds', 'deadline_seconds')

def read(path):
    return json.loads(Path(path).read_text(encoding='utf-8'), object_pairs_hook=no_duplicate_keys)

def text_hash(text):
    return sha256(text.encode('utf-8')).hexdigest()

def scorer_config():
    from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_quality_r2_7b.token_limits import PREFIX, SUFFIX
    return {**{k.lower(): getattr(protocol, k) for k in ('APP_NAME', 'MODEL', 'REVISION', 'INSTRUCTION', 'MAX_TOKENS', 'BATCH_SIZE')}, 'padding_side': 'left', 'dtype': 'bfloat16', 'template_sha256': text_hash(PREFIX + '<Instruct>: {instruction}\n<Query>: {query}\n<Document>: {document}' + SUFFIX), 'protocol_sha256': sha256(Path(protocol.__file__).read_bytes()).hexdigest()}

def logical_id(arm, scorer):
    return fingerprint([{k: arm[k] for k in ('run_id', 'query_case_id', 'search_query_id', 'need_id', 'variant', 'query_sha256', 'documents_sha256', 'passages')}, scorer])

def scores_valid(scores, count):
    if not isinstance(scores, list) or len(scores) != count or any((type(s) not in (int, float) or not math.isfinite(s) for s in scores)):
        raise ValueError('Invalid finite score vector')

def costs(arm):
    lengths = arm['pair_tokens']
    batches = [lengths[i:i + 8] for i in range(0, len(lengths), 8)]
    return dict(requests=1, pairs=len(lengths), batches=len(batches), tokens=sum((max(b) * len(b) for b in batches)), attempts=1, retries=0, inflight=1)

def validate(bundle, *, real=False, check_tokens=False):
    if set(bundle) - {'version', 'mode', 'scorer', 'budget', 'arms', 'mock_plan', 'context_enabled', 'reuse_identical', 'tokenizer_dir', 'operator_authorized'}:
        raise ValueError('Unknown bundle field')
    if bundle.get('version') != VERSION or bundle.get('mode') not in ('mock', 'real'):
        raise ValueError('Unsupported bundle')
    for flag in ('context_enabled', 'reuse_identical', 'operator_authorized'):
        if flag in bundle and type(bundle[flag]) is not bool:
            raise ValueError('Boolean flag required: ' + flag)
    scorer = bundle['scorer']
    if any((scorer.get(k) != v for k, v in scorer_config().items())) or set(scorer) - set(scorer_config()) - {'function_id'}:
        raise ValueError('Scorer protocol drift')
    budget = bundle['budget']
    if set(budget) != set(COUNTERS + UNSUPPORTED + ('unsupported_ack',)):
        raise ValueError('Every budget key must be explicit')
    for k in COUNTERS:
        if type(budget[k]) is not int or budget[k] < 0:
            raise ValueError('Invalid counter budget')
    if budget['inflight'] < 1:
        raise ValueError('No in-flight capacity')
    for k in UNSUPPORTED:
        if budget[k] is not None:
            raise ValueError('Backend cannot enforce finite ' + k)
    if set(budget['unsupported_ack']) != set(UNSUPPORTED):
        raise ValueError('Unsupported limits require explicit acknowledgement')
    if bundle['mode'] == 'real':
        # Check every arm before loading tokenizer assets or constructing a client.
        for arm in bundle['arms']:
            if arm.get('new_mapping_status') != 'VERIFIED_PRE_SEND':
                raise ValueError('Verified pre-send lineage required for real execution')
            for field in ('original_preparation_binding', 'admission_sha256'):
                digest = arm.get(field)
                if (not isinstance(digest, str) or len(digest) != 64
                        or any(char not in '0123456789abcdef' for char in digest.lower())):
                    raise ValueError('Valid original lineage digest required: ' + field)
    required = {'BASELINE', 'PROPOSITION'}
    if bundle.get('context_enabled', False):
        required.add('CONTEXT')
    supplied = {}
    for arm in bundle['arms']:
        scope = tuple(arm[k] for k in ('run_id', 'query_case_id', 'search_query_id'))
        supplied.setdefault(scope, set()).add(arm['variant'])
    if any(not required <= variants for variants in supplied.values()):
        raise ValueError('Required paired arms missing: ' + ','.join(sorted(required)))
    seen = set()
    groups = {}
    scope_variants = {}
    scope_needs = {}
    case_cohorts = {}
    cohort_censoring = {}
    for arm in bundle['arms']:
        allowed = {'run_id', 'query_case_id', 'search_query_id', 'need_id', 'variant', 'query', 'query_sha256', 'documents', 'documents_sha256', 'passages', 'sources', 'pair_tokens', 'token_status', 'historical_mapping_status', 'cohort', 'cohort_censored', 'preparation', 'preparation_binding', 'new_mapping_status', 'original_preparation_binding', 'admission_sha256'}
        if set(arm) - allowed:
            raise ValueError('Forbidden execution input')
        cohort = arm.get('cohort')
        if not isinstance(cohort, str) or not cohort.strip():
            raise ValueError('Explicit cohort required')
        case_scope = (arm['run_id'], arm['query_case_id'])
        if case_scope in case_cohorts and case_cohorts[case_scope] != cohort:
            raise ValueError('Cohort changed within query case')
        case_cohorts[case_scope] = cohort
        if type(arm.get('cohort_censored')) is not bool:
            raise ValueError('Explicit cohort censoring flag required')
        if cohort in cohort_censoring and cohort_censoring[cohort] != arm['cohort_censored']:
            raise ValueError('Cohort censoring drift')
        cohort_censoring[cohort] = arm['cohort_censored']
        if arm['variant'] not in ('BASELINE', 'PROPOSITION', 'CONTEXT') or (arm['variant'] == 'CONTEXT' and (not bundle.get('context_enabled', False))):
            raise ValueError('Variant not enabled')
        if not isinstance(arm['query'], str) or not arm['query'].strip() or text_hash(arm['query']) != arm['query_sha256']:
            raise ValueError('Query binding')
        docs = arm['documents']
        passages = arm['passages']
        if arm['preparation'] != {'documents': docs, 'passages': passages} or fingerprint(arm['preparation']) != arm['preparation_binding']:
            raise ValueError('Original ordered preparation proof')
        if documents_digest(docs) != arm['documents_sha256'] or not docs or len(docs) != len(passages):
            raise ValueError('Document binding')
        refs = set()
        case_ranks = {}
        rank_cases = {}
        for index, (doc, p) in enumerate(zip(docs, passages)):
            if set(p) != {'document_index', 'case_id', 'case_rank', 'hit_ref', 'source_hash', 'span_bytes'} or p['document_index'] != index or type(p['document_index']) is not int:
                raise ValueError('Document index mapping')
            if type(p['case_rank']) is not int or not 1 <= p['case_rank'] <= 50 or p['hit_ref'] in refs:
                raise ValueError('Candidate rank/ref')
            if p['case_id'] in case_ranks and case_ranks[p['case_id']] != p['case_rank'] or (p['case_rank'] in rank_cases and rank_cases[p['case_rank']] != p['case_id']):
                raise ValueError('Candidate/rank not one-to-one')
            case_ranks[p['case_id']] = p['case_rank']
            rank_cases[p['case_rank']] = p['case_id']
            refs.add(p['hit_ref'])
            raw = arm['sources'][p['case_id']].encode('utf-8')
            span = p['span_bytes']
            if len(span) != 2 or any((type(n) is not int for n in span)) or (not 0 <= span[0] < span[1] <= len(raw)):
                raise ValueError('Source span')
            if sha256(raw).hexdigest() != p['source_hash'] or raw[span[0]:span[1]].decode('utf-8') != doc or fingerprint([p['case_id'], p['source_hash'], span]) != p['hit_ref']:
                raise ValueError('Source/ref binding')
        lengths = arm['pair_tokens']
        if len(lengths) != len(docs) or any((type(n) is not int or not 0 < n <= protocol.MAX_TOKENS for n in lengths)):
            raise ValueError('Token cap or coverage')
        if bundle['mode'] == 'mock' and arm['token_status'] != 'MOCK' or (bundle['mode'] == 'real' and arm['token_status'] != 'VERIFIED'):
            raise ValueError('Token provenance mode')
        scope = tuple((arm[k] for k in ('run_id', 'query_case_id', 'search_query_id', 'need_id')))
        if scope[:3] in scope_needs and scope_needs[scope[:3]] != scope[3]:
            raise ValueError('Need changed within search query')
        scope_needs[scope[:3]] = scope[3]
        variants = scope_variants.setdefault(scope[:3], set())
        if arm['variant'] in variants:
            raise ValueError('Duplicate scope/variant')
        variants.add(arm['variant'])
        signature = (arm['documents_sha256'], fingerprint(passages))
        if scope in groups and groups[scope] != signature:
            raise ValueError('Paired document/mapping drift')
        groups[scope] = signature
        ident = logical_id(arm, scorer)
        if ident in seen:
            raise ValueError('Duplicate logical arm')
        seen.add(ident)
        if bundle['mode'] == 'real' and (real or check_tokens):
            from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_quality_r2_7b.token_limits import load_local, check
            tokenizer = load_local(bundle.get('tokenizer_dir'))
            if tokenizer is None or check(arm['query'], docs, tokenizer)['pair_tokens'] != lengths:
                raise ValueError('Genuine local tokenizer verification required')
    if not seen:
        raise ValueError('Empty measurement')
    if any((not {'BASELINE', 'PROPOSITION'} <= variants for variants in scope_variants.values())):
        raise ValueError('Both paired arms required initially')
    if real and (bundle['mode'] != 'real' or bundle.get('operator_authorized') is not True or (not isinstance(scorer.get('function_id'), str)) or (not scorer.get('function_id', '').strip())):
        raise ValueError('Real execution requires explicit authorization/function')
    return bundle
