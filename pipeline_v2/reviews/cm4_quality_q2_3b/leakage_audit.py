"""Poison actual host objects, then inspect full serialized mock provider surfaces."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from pipeline_v2.agent_harness.contracts import encode
from pipeline_v2.experiments.context_manager_v2 import case_identity_profile as identity, case_profile_projection as projection, prompt_profiles
from pipeline_v2.reviews.cm4_quality_q2_3b.engine_fixture import make_engine, open_review, FixtureTools
from pipeline_v2.reviews.cm4_quality_q2_3b.fixture_transport import transport, provider_body

KEY='PRIVATE_Q23B_KEY_C9F7'
VALUE='PRIVATE_Q23B_VALUE_F5E1'


def main():
    import argparse
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--main-root',type=Path,required=True)
    args=ap.parse_args()
    results=[]
    for mode in ('CORE','CORE_WITH_JUDGES'):
        for adverse in ('included','budget','projection_error'):
            for feedback in ('plain','progress_warning'):
                with TemporaryDirectory(prefix='q23b-leakage-') as directory:
                    engine,tools,_=make_engine(directory,mode=mode);open_review(engine,tools)
                    local=transport(directory,args.main_root)
                    engine.input_policy=prompt_profiles.InputPolicy(local,instruction_profile='phase_instructions_v1',
                        decision_contract='citation_v1',citation_prompt_version='citation_v2')
                    original=identity.build_profile;dirty=[]
                    def poisoned(*a,**kw):
                        host=original(*a,**kw)
                        metadata={KEY:{'nested':[{'debug':VALUE,'cache':{KEY:VALUE}}]}}
                        object.__setattr__(host,KEY,deepcopy(metadata))
                        for field in host.fields:
                            object.__setattr__(field,KEY,deepcopy(metadata))
                            for value in field.values:
                                object.__setattr__(value,KEY,deepcopy(metadata))
                                object.__setattr__(value,'reason',value.reason+' '+VALUE)
                        assert KEY in vars(host) and VALUE in repr(vars(host)[KEY])
                        assert all(KEY in vars(f) for f in host.fields)
                        assert all(KEY in vars(v) and VALUE in v.reason for f in host.fields for v in f.values)
                        dirty.append(host)
                        return host
                    original_prepare=engine.input_policy.prepare
                    def limited(payload,schema,*,max_payload_tokens):
                        if 'case_profile_hint' in payload:
                            raise prompt_profiles.PromptBudgetExceeded(VALUE)
                        return original_prepare(payload,schema,max_payload_tokens=max_payload_tokens)
                    original_project=projection.project
                    def maybe_error(*a,**kw):
                        if adverse=='projection_error':raise ValueError(KEY+' '+VALUE)
                        return original_project(*a,**kw)
                    with patch.object(identity,'build_profile',side_effect=poisoned),patch.object(projection,'project',side_effect=maybe_error):
                        if adverse=='budget':engine.input_policy.prepare=limited
                        prepared=engine.prepare(admit=False,progress_warning={'reason':'Synthetic repeated read'} if feedback=='progress_warning' else None)
                    assert dirty, 'Canary injection must reach a real profile construction'
                    body,tokens=provider_body(prepared,local)
                    surfaces={'provider_body':body,'payload':prepared['payload'],'schema':prepared['manifest']['schema'],
                        'frozen_spec':prepared['manifest']['cm_prompt_spec'],'feedback':prepared['payload'].get('last_action_feedback'),
                        'tools':prepared['payload'].get('available_tools'),'host_outcome':engine.last_case_profile_outcome}
                    leaked={name:any(marker in json.dumps(value,ensure_ascii=False) for marker in (KEY,VALUE)) for name,value in surfaces.items()}
                    assert not any(leaked.values()), leaked
                    assert ('case_profile_hint' in prepared['payload'])==(adverse=='included')
                    results.append(dict(mode=mode,adverse=adverse,feedback=feedback,host_objects_poisoned=len(dirty),
                        injected_levels=['profile','field','value','reason','nested_unknown_key_and_value'],canary_present_before_projection=True,
                        profile_included='case_profile_hint' in prepared['payload'],outcome=engine.last_case_profile_outcome,
                        full_surface_leaks=leaked,input_tokens=tokens,provider_body_sha256=sha256(encode(body)).hexdigest()))
                print(mode,adverse,feedback,'PASS',flush=True)
    # A literal name present in source is not host metadata and must survive.
    with TemporaryDirectory(prefix='q23b-source-control-') as directory:
        literal='Justice SourceCanary'
        tools=FixtureTools(query_header='Court: Federal Court\nNeutral citation: 2024 FC 17\nDecision date: 2024-03-14\nJudges: '+literal+'\n')
        engine,_,_=make_engine(directory,mode='CORE_WITH_JUDGES',tools=tools);open_review(engine,tools)
        local=transport(directory,args.main_root);engine.input_policy=prompt_profiles.InputPolicy(local,instruction_profile='phase_instructions_v1',decision_contract='citation_v1',citation_prompt_version='citation_v2')
        prepared=engine.prepare(admit=False);body,_=provider_body(prepared,local)
        assert literal in tools.a.text and literal in prepared['payload']['case_profile_hint'] and literal in json.dumps(body)
        control=dict(literal=literal,in_original_source=True,in_profile_hint=True,in_provider_body=True)
    result=dict(cases=results,literal_source_control=control,leaks=0,provider_requests=0,
        note='Actual host objects and final provider formatter. Scans key/value bytes on all listed surfaces; preserves legitimate source literals and existing evidence metadata.')
    (HERE/'LEAKAGE_TESTS.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')


if __name__=='__main__':main()
