"""Read-only actual-source CPU/token audit. No model generation or network."""
from hashlib import sha256
from pathlib import Path
from statistics import median
from tempfile import TemporaryDirectory
from time import perf_counter
from unittest.mock import patch
import json
import math
import re
import socket
import sys

ROOT=Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
HERE=Path(__file__).resolve().parent
from pipeline_v2.agent_harness.contracts import encode
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
from pipeline_v2.experiments.context_manager_v2 import engine as engine_module
from pipeline_v2.experiments.context_manager_v2.source_boundaries import BoundaryIndex
from pipeline_v2.experiments.context_manager_v2.survey_priority import PriorityIndex
from pipeline_v2.experiments.context_manager_v2.survey_need_priority import NeedIndex
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fixture
from pipeline_v2.tests.test_m6_adaptive import source


def samples(fn,count):
    values=[]
    for _ in range(count):
        start=perf_counter();fn();values.append((perf_counter()-start)*1000)
    return {'samples':count,'median_ms':median(values),
            'p95_ms':sorted(values)[max(0,math.ceil(.95*len(values))-1)]}


def main():
    raw=(ROOT/'data/task1_train_files_2026/cases/053591.txt').read_bytes()
    digest=sha256(raw).hexdigest()
    assert digest=='3bef0cb1fb1c9d34fe4f393f96912cec8532b71f5c93e12c2b29e9ba7c4cb989'
    starts=[m.start() for m in re.finditer(rb'(?m)^\[\d+\]',raw)]
    paragraphs=[{'handle':f'p{i+1:06}','span_bytes':[a,b]}
                for i,(a,b) in enumerate(zip(starts,[*starts[1:],len(raw)]))]
    pending=[p['span_bytes'] for p in paragraphs]
    index=PriorityIndex(raw,paragraphs)
    need=NeedIndex(raw,index.units)
    # This is a literal query fixture, never a claim that a model approved it.
    start=raw.index(b'[21]');end=raw.index(b'[22]',start)
    literal=raw[start:end].decode('utf-8')
    context={'source_gate':{'literal-fixture':{'status':'approved','source_hash':digest,
        'decision_revision':1,'proposition':{'text':literal}}}}
    relevance,_=need.relevance(context,digest)
    def recompute():
        need.cached.clear();need.relevance(context,digest)
    result={'case_id':'053591','source_hash':digest,'bytes':len(raw),
        'paragraph_units':len(paragraphs),'paragraph_metadata':'literal numbered-marker spans; not imported from a sealed run',
        'index_build':samples(lambda:PriorityIndex(raw,paragraphs),30),
        'boundary_build':samples(lambda:BoundaryIndex(raw),30),
        'bm25_build':samples(lambda:NeedIndex(raw,index.units),30),
        'bm25_recompute_literal_query':samples(recompute,100),
        'bm25_cached_literal_query':samples(lambda:need.relevance(context,digest),100),
        'selection':{mode:samples(lambda mode=mode:index.order(pending,mode=mode,relevance=relevance),200)
            for mode in ('source_order','mechanical_priority_v1','mechanical_need_local_v1')}}
    boundary=BoundaryIndex(raw)
    stop=boundary.window_end(start,end)
    old=start+1024
    result['paragraph_21_window']={'start':start,'old_end':old,
        'old_tail':raw[old-28:old].decode('utf-8'),'new_end':stop,
        'new_tail':raw[max(start,stop-48):stop].decode('utf-8'),
        'new_end_is_sentence_boundary':stop in boundary.sentences}
    reporter=raw.index(b'D.L\r\n.\r\nR (4th')
    result['protected_reporter']={'span_bytes':[reporter,reporter+len(b'D.L\r\n.\r\nR (4th) 139')],
        'internal_sentence_cuts':[v for v in boundary.sentences if reporter<v<reporter+len(b'D.L\r\n.\r\nR (4th) 139')]}
    tokenizer=ModalQwenTransport(ROOT/'cache/tokenizers/qwen36_27b_fp8',
        remote_factory=lambda:(_ for _ in ()).throw(AssertionError('No providers')))
    result['prepare_same_immutable_source']={}
    constructor=engine_module.Engine
    for mode in ('source_order','mechanical_priority_v1','mechanical_need_observe_v1','mechanical_need_local_v1'):
        with TemporaryDirectory() as directory:
            tools=fixture.PassageTools();tools.a=source('A',raw.decode('utf-8'))
            tools.query_paragraphs=tuple(paragraphs)
            with patch.object(fixture,'Engine',side_effect=lambda *a,**kw:constructor(*a,**kw,
                survey_completion_policy='model_controlled_v1',survey_read_order=mode,
                survey_boundary_policy='sentence_v1')):
                engine,_=fixture.PassageReviewTests().make_engine(directory,tools=tools)
            engine.survey_first=True;engine.identity_check_enabled=True
            engine.harness.count_tokens=tokenizer.count_tokens
            engine.input_policy=InputPolicy(tokenizer,catalog_profile='compact_catalog_v1',
                instruction_profile='phase_instructions_v1',survey_completion_policy='model_controlled_v1')
            before=encode(engine.events())
            start_time=perf_counter();packet=engine.prepare(admit=False)
            cold_ms=(perf_counter()-start_time)*1000
            data=samples(lambda:engine.prepare(admit=False),10)
            assert before==encode(engine.events())
            spec=packet['manifest']['cm_prompt_spec']
            tokenizer.verify_frozen_request(encode(packet['payload']),packet['manifest']['schema'],spec)
            data.update(cold_first_prepare_ms=cold_ms,input_tokens=spec['input_tokens'],
                windows=[r['span_bytes'] for r in packet['payload']['excerpts']],
                preview_did_not_admit=True,approved_needs=0)
            result['prepare_same_immutable_source'][mode]=data
    result.update(network_connections_prohibited=True,model_requests=0,
        semantic_quality_evaluated=False,memory_measured=False,
        limitations='Fresh fixture aliases A to the original source; local tokenization/preview only. No provider latency or token savings measured.')
    (HERE/'source_audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,ensure_ascii=True))


if __name__=='__main__':
    def prohibit(*args,**kwargs):raise AssertionError('Network prohibited')
    with patch.object(socket.socket,'connect',prohibit),patch.object(socket.socket,'connect_ex',prohibit):
        main()
