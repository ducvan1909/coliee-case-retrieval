"""CPU grammar acceptance for the exact replay-generation schema."""
import json,socket,sys
from importlib.metadata import version
from pathlib import Path
from unittest.mock import patch
from pipeline_v2.experiments.cm4_modal_runtime.query_replay_generation import SCHEMA

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    sys.path.insert(0,str(ROOT/'cache/cm4-decoder-cpu-0.1.33/site'))
    import xgrammar as xgr
    from xgrammar.testing import _is_grammar_accept_string as accept
    assert version('xgrammar')=='0.1.33'
    texts=['Find the decision requiring notice and an opportunity to answer prejudicial evidence.',
           'Justice DÃ©cary on "Baker" and the best interests of children.',
           'Procedural fairness.\nOpportunity to correct adverse evidence.']
    with patch.object(socket.socket,'connect',side_effect=AssertionError('No provider')):
        grammar=xgr.Grammar.from_json_schema(json.dumps(SCHEMA),any_whitespace=False,separators=(',',':'))
        results=[accept(grammar,json.dumps({'retrieval_query':t},ensure_ascii=False,separators=(',',':')))for t in texts]
    assert all(results)
    value={'status':'PASS_REPLAY_GENERATION_XGRAMMAR_CPU','version':version('xgrammar'),
        'schema':SCHEMA,'long_quoted_unicode_multiline':results,'paid_provider_calls':0,'model_loads':0,'network_calls':0}
    (OUT/'decoder-validation.json').write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(value,indent=2))


if __name__=='__main__':main()
