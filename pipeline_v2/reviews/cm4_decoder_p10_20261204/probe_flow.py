"""Actual Engine reads/reentry under P10, scripted actions and no provider."""
from copy import deepcopy
import json,socket
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch
from pipeline_v2.experiments.context_manager_v2.tests.test_shared_catalog_aliasing import SharedCatalogAliasingTests
from pipeline_v2.experiments.context_manager_v2.tests import test_passage_review as fixtures
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
from pipeline_v2.experiments.context_manager_v2 import citation_contract,source_gate
from pipeline_v2.experiments.context_manager_v2.cli import choose

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    SharedCatalogAliasingTests.setUpClass()
    helper=SharedCatalogAliasingTests()
    checks={}
    with (TemporaryDirectory(dir=ROOT/'cache')as directory,
          patch.object(socket.socket,'connect',side_effect=AssertionError('No network/provider')),
          patch.object(socket.socket,'connect_ex',side_effect=AssertionError('No network/provider'))):
        engine,tools=helper.make_closed_survey(directory)
        before=deepcopy(engine.context());events=engine.events();usage=engine.state().usage()
        policy=InputPolicy(helper.transport,catalog_profile='compact_catalog_v2',instruction_profile='phase_instructions_v1',
            survey_completion_policy='model_controlled_v1',decision_contract=citation_contract.VERSION,
            citation_prompt_version='citation_v2',source_query_contract=source_gate.QUERY_CONTRACT)
        def construct(*a,**kw):
            return Engine(*a,**kw,input_policy=policy,decision_contract=citation_contract.VERSION,
                survey_completion_policy='model_controlled_v1',source_query_contract=source_gate.QUERY_CONTRACT)
        with patch.object(fixtures,'Engine',side_effect=construct):
            restored,_=fixtures.PassageReviewTests().make_engine(directory,tools=tools)
        restored.survey_first=True;restored.identity_check_enabled=True
        assert restored.context()==before and restored.events()==events and restored.state().usage()==usage
        preview=restored.prepare(admit=False)
        assert 'resume_source_survey' not in str(preview['payload'])
        checks['new_engine_reentry_exact_context_events_usage']=True
        engine=restored
        engine.step(lambda p:choose(p,'search_cases_by_issue'))
        engine.step(lambda p:choose(p,'open_candidate_passages'))
        source=deepcopy(engine.context()['source_gate']);survey=deepcopy(engine.context()['survey'])
        read_actions=[]
        for name in ('read_query_citation_context','read_passage_attribution'):
            p=engine.prepare(admit=False)
            assert name in {x['name']for x in p['payload']['available_tools']},name+' was lost after closure'
            engine.step(lambda p,n=name:choose(p,n))
            assert engine.context()['survey']['phase']=='retrieval'
            assert engine.context()['survey']['closures']==survey['closures']
            assert engine.context()['source_gate']==source
            assert engine.context()['survey']['revision']==survey['revision']
            assert 'resume_source_survey' not in str(engine.prepare(admit=False)['payload'])
            read_actions.append(name)
        checks['reads_after_closure_preserve_locked_source_and_closure']=read_actions
        checks['closure_count']=len(engine.context()['survey']['closures'])
    value={'status':'PASS_ACTUAL_ENGINE_P10_FLOW','checks':checks,'provider_calls':0,'network_calls':0,
           'fixture':'Scripted hybrid scores and actions; actual Engine/InputPolicy/pinned tokenizer; no legal quality claim'}
    (OUT/'flow-validation.json').write_text(json.dumps(value,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(value,indent=2))


if __name__=='__main__':main()
