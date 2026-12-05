"""Measure production V2 transforms on immutable saved V1 wire inputs, offline.

This is a prompt-size experiment, not a canonical Engine dispatch or quality test.
Run from repo root with python -m pipeline_v2.reviews.cm4_input_compaction_20261204.benchmark.
"""
from collections import defaultdict
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import socket
from unittest.mock import patch

from pipeline_v2.agent_harness.contracts import encode
from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport,PAYLOAD_HEADER
from pipeline_v2.experiments.context_manager_v2.model_view import _project_v2
from pipeline_v2.experiments.context_manager_v2.catalog_descriptor import compact
from pipeline_v2.experiments.context_manager_v2.input_compaction import expand_tool_descriptors

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]
SAMPLES=ROOT/'pipeline_v2/reviews/cm4_053591_independent_deep_20261203/input-audit/samples.json'


def main():
    with patch.object(socket.socket,'connect',side_effect=AssertionError('No network')),patch.object(
            socket.socket,'connect_ex',side_effect=AssertionError('No network')):
        transport=ModalQwenTransport(ROOT/'cache/tokenizers/qwen36_27b_fp8',
            remote_factory=lambda:(_ for _ in()).throw(AssertionError('No provider')))
        rows=[];groups=defaultdict(list)
        for sample in json.loads(SAMPLES.read_bytes())['samples']:
            raw=(ROOT/sample['path']).read_bytes()
            assert sha256(raw).hexdigest()==sample['blob_ref']['sha256']
            attempt=json.loads(raw);prompt,schema=attempt['payload']['args'][:2]
            assert sha256(prompt.encode()).hexdigest()==sample['prompt_sha256']
            instructions,body=prompt.split(PAYLOAD_HEADER,1);original=json.loads(body)
            assert instructions+PAYLOAD_HEADER+encode(original).decode()==prompt
            before=deepcopy(original),deepcopy(schema)
            assert transport._count_prompt(prompt)==sample['input_tokens']
            # Saved input is already projected V1: do not rebuild source structure.
            projected,new_schema,aliases=_project_v2(original,schema)
            rendered=compact(projected,'compact_catalog_v2')
            assert (original,schema)==before
            assert compact(rendered,'compact_catalog_v2')==rendered
            expected=compact(projected,'compact_catalog_v1')
            assert expand_tool_descriptors(rendered)['available_tools']==expected['available_tools']
            for old,new in zip(original['excerpts'],rendered['excerpts'],strict=True):
                assert old['text']==new['text'] and old['span_bytes']==new['span_bytes']
                assert aliases.get(new['ref'],new['ref'])==old['ref']
                assert ('structure' in old)==('structure' in new)
                assert len(old.get('structure',[]))==len(new.get('structure',[]))
            def restore(node):
                if isinstance(node,dict):return {k:restore(v)for k,v in node.items()}
                if isinstance(node,list):return [restore(v)for v in node]
                return aliases.get(node,node)if isinstance(node,str)else node
            assert restore(new_schema)==schema
            tokens=transport._count_prompt(instructions+PAYLOAD_HEADER+encode(rendered).decode())
            row={'path':sample['path'],'phase':sample['profile'],'before':sample['input_tokens'],
                 'after':tokens,'saved':sample['input_tokens']-tokens,'aliases':len(aliases)}
            rows.append(row);groups[row['phase']].append(row)
        summary={phase:{'samples':len(values),'before':sum(r['before']for r in values),
                       'after':sum(r['after']for r in values)}for phase,values in groups.items()}
        for values in summary.values():
            values.update(before_mean=values['before']/values['samples'],
                          after_mean=values['after']/values['samples'],
                          reduction_pct=100*(1-values['after']/values['before']))
        result={'scope':'12 captured V1 prompts; unchanged instructions; production V2 transforms only',
            'inference_requests':0,'tokenizer_fingerprint':transport.tokenizer_fingerprint,
            'samples_sha256':sha256(SAMPLES.read_bytes()).hexdigest(),'rows':rows,'summary':summary,
            'total_before':sum(r['before']for r in rows),'total_after':sum(r['after']for r in rows),
            'checks':['saved blob/prompt hashes','baseline token parity','source text/span/ref preservation',
                      'structure entry counts','decoder alias roundtrip','descriptor lossless/idempotent',
                      'input immutability','network blocked']}
        (OUT/'tokens.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
        print(json.dumps({k:v for k,v in result.items()if k not in('rows',)},indent=2))


if __name__=='__main__':main()
