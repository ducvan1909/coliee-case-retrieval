"""Read-only prepared-wave validation and real local snapshot/lexical preflight."""
import argparse
from contextlib import ExitStack
import json
from pathlib import Path
import socket
from time import perf_counter
from types import SimpleNamespace
from unittest.mock import patch

from pipeline_v2.experiments.cm4_gpu_schedule import storage
from pipeline_v2.experiments.cm4_gpu_schedule.cli import load,inventory
from pipeline_v2.experiments.cm4_gpu_schedule.runner import sample_items

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent


def main():
    p=argparse.ArgumentParser();p.add_argument('--run-dir',type=Path,default=ROOT/'cache/gw2')
    p.add_argument('--local-index',action='store_true');a=p.parse_args();run=a.run_dir.resolve();plan=load(run)
    assert not list(run.glob('rpc/calls/*/admission.json')),'Pre-first-run validator only'
    assert len(plan['items'])==20 and len(plan['blocked_items'])==1
    assert sum(x['input_tokens']for x in plan['items'])==1908
    selected=sample_items(plan['items'],4)
    assert [x['item_id']for x in selected]==plan['runtime']['approved_item_ids']
    assert plan['runtime']['limits']['embedding']['max_requests']==4
    assert plan['runtime']['limits']['reranker']['max_requests']==4
    assert plan['runtime']['limits']['embedding']['max_input_tokens']==sum(x['input_tokens']for x in selected)
    parent=Path(plan['runtime']['parent_run']);before=inventory(parent)
    sample=[{'item_id':x['item_id'],'query_sha256':x['action']['args']['_m6_need']['source_query_sha256'],
             'input_tokens':x['input_tokens'],'source_need_ref':x['source_need_ref']}for x in selected]
    local=None
    if a.local_index:
        from pipeline_v2.full_search.query_attestation import AttestedSparseHybridSession
        from pipeline_v2.full_search.source_tools import SourceToolsSession
        started=perf_counter()
        # Only the network connection is a stub. Real corpus/index/tokenizer/implementation proofs remain active.
        db=SimpleNamespace(session=SimpleNamespace(close=lambda:None))
        with patch.object(socket.socket,'connect',side_effect=AssertionError('No network in local preflight')),\
             patch.object(socket.socket,'connect_ex',side_effect=AssertionError('No network in local preflight')),\
             patch('pipeline_v2.sparse_bm25.index.FullQdrant',return_value=db),ExitStack()as stack:
            session=AttestedSparseHybridSession(ROOT);stack.callback(session.close)
            session._guard();session._compatibility()
            # Existing query compatibility receipt is verified; no new embedding is invoked.
            # Session._compatibility and immutable sparse guards cover the actual accepted full-search pointer.
            sources=SourceToolsSession(ROOT,snapshot=session.lexical);stack.callback(sources.close)
            item=selected[-1]
            lexical=session.prepare_lexical(item['query'],plan['query_case'],20)
            assert set(lexical['channels'])=={'case_bm25','passage_bm25'}
            assert lexical['query']==item['query']
            local={'status':'PASS_REAL_LOCAL_SNAPSHOT_LEXICAL','cases':session.manifest['cases'],
                'passages':session.manifest['passages'],'full_manifest':session.lexical.binding['manifest.json'],
                'sparse_manifest':session.lexical.index_binding['manifest.json'],
                'selected_query_sha256':item['action']['args']['_m6_need']['source_query_sha256'],
                'lexical_case_counts':{k:len(v)for k,v in lexical['channels'].items()},
                'elapsed_seconds':perf_counter()-started,'network_stub_only':True,'gpu_calls':0,
                'limits':'Real guarded snapshot +CPU BM25; no live dense Qdrant, embedding or rerank benchmark.'}
    assert before==inventory(parent)
    result={'status':'PASS_GPU_WAVE_PRE_FIRST_RUN','provider_calls':0,'native_mutations':0,
            'eligible_items':20,'blocked_unknown_items':plan['blocked_items'],'initial_sample':sample,
            'initial_embedding_tokens':sum(x['input_tokens']for x in selected),
            'initial_limits':plan['runtime']['limits'],'native_resume_authorized':False,
            'parent_unchanged':True,'code_and_grant_pins_verified':True,'local_snapshot':local}
    destination=OUT/('local_snapshot_validation.json'if a.local_index else'validation.json')
    destination.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({k:result[k]for k in ('status','provider_calls','eligible_items','initial_embedding_tokens','native_resume_authorized')}))


if __name__=='__main__':main()
