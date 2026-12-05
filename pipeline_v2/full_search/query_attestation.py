"""Query attestation adapter; durable submissions and budgets belong to RPCJournal."""
from hashlib import sha256
import json
from pathlib import Path
import math
from ..retrieval.common import M3Error
from ..retrieval.runtime import validate_response
from ..optimization_v2.runtime import alias_code
from ..retrieval.runtime import render_query


def validate_embedding_response(response,texts,kind,profile,tokenizer,code):
    """Shared attestation validation for live replies and recorded query batches."""
    vectors=validate_response(response,texts,kind,profile,tokenizer,alias_code(code))
    if response['descriptor'].get('gpu')!='NVIDIA L4':raise M3Error('Expected real L4 descriptor')
    for key in ('gpu_model_pool_seconds','peak_allocated_bytes','peak_reserved_bytes','device_total_bytes'):
        value=response.get(key)
        if type(value)not in(int,float)or not math.isfinite(value)or value<0:raise M3Error('Invalid V2 GPU metric: '+key)
    if not 0<response['device_total_bytes']or not response['peak_allocated_bytes']<=response['peak_reserved_bytes']<=response['device_total_bytes']:
        raise M3Error('Inconsistent V2 GPU memory metrics')
    return vectors



def attested_query_vector(attestation,query,profile,tokenizer,code):
    texts=attestation['texts'];response=attestation['response'];index=attestation['index']
    path=Path(attestation['raw_result_path']);raw=path.read_bytes()
    if (sha256(raw).hexdigest()!=attestation['raw_result_sha256'] or json.loads(raw)!=response
            or not isinstance(attestation.get('request_id'),str) or not attestation['request_id']
            or not isinstance(attestation.get('call_id'),str) or not attestation['call_id']
            or not isinstance(texts,list) or not 1<=len(texts)<=128
            or any(not isinstance(text,str) or not text.strip() for text in texts)
            or type(index)is not int or not 0<=index<len(texts) or texts[index]!=query):
        raise M3Error('Attested query vector raw/input/call binding differs')
    vectors=validate_embedding_response(response,texts,'query',profile,tokenizer,code)
    ids=tokenizer.backend.encode(render_query(query,profile),add_special_tokens=True).ids
    return vectors[index],{'kind':'attested_v2_query_embedding','request_id':attestation['request_id'],
        'call_id':attestation['call_id'],'batch_index':index,'batch_size':len(texts),
        'input_tokens':len(ids),'rendered_input_sha256':response['input_hashes'][index],
        'provider_result_sha256':attestation['raw_result_sha256'],'artifact_path':str(path)}


import time
from uuid import uuid4
from .hybrid import HybridSession, OUTPUT_CAP, POLICY, VERIFY_RECEIPT_SHA256, fuse_channels
from ..optimization_v2.common import implementation as v2_implementation
from ..passages import PinnedTokenizer
from ..source.core import canonical, digest


class AttestedQueryMixin:
    def prepare_lexical(self, query, query_case, limit=OUTPUT_CAP):
        """CPU-only preparation using the same guarded lexical channels as live search."""
        self._validate_input(query, query_case, limit)
        self._guard()
        channels,coverage,timings=self._lexical(query,query_case)
        value={'query':query,'query_case':query_case,'limit':limit,'channels':channels,
            'coverage':coverage,'timings':timings,'implementation_sha256':self.code_sha256,
            'full_manifest_sha256':self.lexical.binding['manifest.json'],
            'lexical_index_binding':getattr(self.lexical,'index_binding',None),
            'query_source_sha256':self.manifest['source_hashes'][query_case]}
        value['binding']=digest(canonical(value))
        return value

    def search_with_attested_query_vector(self, query, query_case, attestation, limit=OUTPUT_CAP, prepared=None):
        """Real query vector only; never the document-vector diagnostic route."""
        return self._attested_search(query,query_case,limit,None,attestation=attestation,prepared=prepared)

    def _attested_search(self, query, query_case, limit, passage_id, *, attestation=None, prepared=None):
        started = time.perf_counter()
        self._validate_input(query, query_case, limit)
        request_id = uuid4().hex
        self.last_request_id = request_id
        self._guard()
        if passage_id is not None:
            if not isinstance(passage_id, str) or not passage_id:
                raise M3Error('Invalid diagnostic passage ID')
            passage, = self.lexical.reader.get_many('passage', [passage_id])
            if passage['case_id'] != query_case:
                raise M3Error('Diagnostic passage must belong to the query case')
        if prepared is None:
            channels, coverage, timings = self._lexical(query, query_case)
        else:
            from copy import deepcopy
            value=deepcopy(prepared);binding=value.pop('binding',None)
            if (binding!=digest(canonical(value))or value['query']!=query or value['query_case']!=query_case
                    or value['limit']!=limit or value['implementation_sha256']!=self.code_sha256
                    or value['full_manifest_sha256']!=self.lexical.binding['manifest.json']
                    or value['lexical_index_binding']!=getattr(self.lexical,'index_binding',None)
                    or value['query_source_sha256']!=self.manifest['source_hashes'][query_case]):
                raise M3Error('Prepared lexical query/source/snapshot binding differs')
            channels,coverage,timings=value['channels'],value['coverage'],value['timings']
        self._guard()
        check_started = time.perf_counter()
        self._check_db()
        timings['dense_readiness_seconds'] = time.perf_counter() - check_started
        embed_started = time.perf_counter()
        if attestation is not None:
            self._compatibility()
            tokenizer=PinnedTokenizer(self.root,'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json')
            vector,provenance=attested_query_vector(attestation,query,self.profile,tokenizer,v2_implementation())
        elif passage_id is None:
            vector, provenance = self._query_embedding(query, query_case, request_id)
        else:
            vector = self.vectors.select([passage_id])[passage_id]
            provenance = {'kind': 'cached_document_vector_diagnostic', 'passage_id': passage_id,
                          'source_hash': passage['source_hash'], 'span_bytes': passage['span_bytes'],
                          'input_sha256': passage['exact_input_sha256']}
        timings['query_vector_seconds'] = time.perf_counter() - embed_started
        channels['dense_passage'], coverage['dense_passage'], dense_timings = self._dense(vector, query_case)
        timings.update(dense_timings)
        self._guard()
        if passage_id is None:
            self._compatibility()
        hits = fuse_channels(channels, limit)
        timings['total_seconds'] = time.perf_counter() - started
        return {
            'status': 'ok', 'request_id': request_id, 'policy': POLICY,
            'execution_mode': 'real_query' if passage_id is None else 'cached_vector_diagnostic',
            'query_case': query_case, 'query_sha256': digest(query.encode('utf-8')),
            'query_vector': provenance, 'model_requests': int(passage_id is None and attestation is None),
            'eligible_case_universe': self.manifest['cases'] - 1,
            'full_manifest_sha256': self.lexical.binding['manifest.json'],
            'full_verification_receipt_sha256': VERIFY_RECEIPT_SHA256,
            'embedding_fingerprint': self.fingerprint, 'collection': self.manifest['collection'],
            'implementation_sha256': self.code_sha256,
            'readiness_scope': 'historical_full_verify_plus_live_schema_count_and_returned_hit_checks',
            'session_initialization_seconds': self.initialization_seconds,
            'hits': hits, 'channels': channels, 'coverage': coverage, 'timings': timings,
        }



class AttestedHybridSession(AttestedQueryMixin, HybridSession):
    pass


from ..sparse_bm25.index import SparseHybridSession


class AttestedSparseHybridSession(AttestedQueryMixin, SparseHybridSession):
    def search_with_attested_query_vector(self, query, query_case, attestation, limit=OUTPUT_CAP, prepared=None):
        result=super().search_with_attested_query_vector(query,query_case,attestation,limit,prepared)
        result['lexical_backend']='eager_sparse_float64_mmap_v1'
        result['sparse_manifest_sha256']=self.lexical.index_binding['manifest.json']
        return result
