"""CPU-only XGrammar 0.1.33 acceptance probe; never loads model weights."""
import argparse,json,socket,sys
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--site',type=Path,default=ROOT/'cache/cm4-decoder-cpu-0.1.33/site')
    args=parser.parse_args()
    # Read the actual production schema before loading isolated decoder deps.
    from pipeline_v2.experiments.context_manager_v2 import source_gate
    schemas={'historical':source_gate.query_schema(source_gate.LEGACY_QUERY_CONTRACT),
             'current':source_gate.query_schema()}
    from pipeline_v2.agent_harness.contracts import HarnessError
    host_rejections={}
    for key,value in (('empty',''),('whitespace','   ')):
        try:source_gate.validate_query_budget(value)
        except HarnessError:host_rejections[key]=True
        else:raise AssertionError('Host accepted a blank query')
    samples={'single_character':'R','standalone_query':'Find the source decision requiring notice and an opportunity to answer prejudicial evidence.',
        'quoted_authority':'Find the decision citing "Baker" on the interests of children.',
        'unicode_authority':'Justice Décary: discretion and the best interests of the child.',
        'multiline':'Notice and an opportunity to respond.\nFairness in the use of extrinsic evidence.',
        'empty':'','whitespace':'   '}
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
    from pipeline_v2.experiments.context_manager_v2.tests.test_retrieval_query_contract import RetrievalQueryContractTests
    transport=ModalQwenTransport(ROOT/'cache/tokenizers/qwen36_27b_fp8',
        remote_factory=lambda:(_ for _ in ()).throw(AssertionError('No provider')))
    policy=InputPolicy(transport,catalog_profile='compact_catalog_v2',instruction_profile='phase_instructions_v1',
        source_query_contract=source_gate.QUERY_CONTRACT,survey_completion_policy='model_controlled_v1')
    fixture=RetrievalQueryContractTests()
    with TemporaryDirectory(dir=ROOT/'cache')as directory,patch.object(socket.socket,'connect',side_effect=AssertionError('No network')):
        engine,_=fixture.make(directory,input_policy=policy)
        prepared=engine.prepare(admit=False)
        actual_schema=prepared['manifest']['schema']
        actual_actions={key:fixture.action(prepared,'assess_source_need',decision='search_needed',retrieval_query=text)
                        for key,text in samples.items()if key not in ('empty','whitespace')}
    sys.path.insert(0,str(args.site.resolve()))
    import xgrammar as xgr
    from xgrammar.testing import _is_grammar_accept_string
    if version('xgrammar')!='0.1.33':raise ValueError('Exact production decoder version required')
    matrix={}
    with patch.object(socket.socket,'connect',side_effect=AssertionError('No provider/network')):
        for name,schema in schemas.items():
            grammar=xgr.Grammar.from_json_schema(json.dumps(schema),any_whitespace=False,separators=(',',':'))
            matrix[name]={key:_is_grammar_accept_string(grammar,json.dumps(value,ensure_ascii=False,separators=(',',':')))
                          for key,value in samples.items()}
        integrated=xgr.Grammar.from_json_schema(json.dumps(actual_schema),any_whitespace=False,separators=(',',':'))
        integrated_results={key:_is_grammar_accept_string(integrated,json.dumps(action,ensure_ascii=False,separators=(',',':')))
                            for key,action in actual_actions.items()}
    assert matrix['historical']['single_character'] and not matrix['historical']['standalone_query']
    assert matrix['current']['standalone_query']
    for key in ('quoted_authority','unicode_authority','multiline'):
        assert matrix['current'][key], 'Current decoder rejects legal query text: '+key
    assert all(integrated_results.values()),'Assembled Engine schema rejects valid query action'
    result={'status':'PASS_EXACT_XGRAMMAR_CPU','xgrammar_version':version('xgrammar'),
        'decoder_format':{'any_whitespace':False,'separators':[',',':']},
        'schema':schemas,'acceptance':matrix,'host_nonblank_rejected':host_rejections,
        'actual_engine_action_acceptance':integrated_results,
        'actual_engine_schema_sha256':sha256(json.dumps(actual_schema,sort_keys=True).encode()).hexdigest(),
        'provider_calls':0,'model_loads':0,'network_calls':0}
    (OUT/'decoder-validation.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(result,indent=2))


if __name__=='__main__':main()
