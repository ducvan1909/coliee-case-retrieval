"""Compact ON through pending/release and simulated repair feedback, offline only."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.context_manager_v2 import passage_review,prompt_profiles
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.reviews.cm4_quality_q2_3b.engine_fixture import make_engine,open_review
from pipeline_v2.reviews.cm4_quality_q2_3b.fixture_transport import transport,provider_body


def main():
    import argparse
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--main-root',type=Path,required=True);args=ap.parse_args()
    results=[]
    for mode in ('CORE','CORE_WITH_JUDGES'):
        for frame in ('tool_repair','batch_length_recovery','generation_repair'):
            with TemporaryDirectory(prefix='q23b-repair-frame-') as directory:
                engine,tools,_=make_engine(directory,mode=mode);open_review(engine,tools)
                local=transport(directory,args.main_root)
                engine.input_policy=prompt_profiles.InputPolicy(local,instruction_profile='phase_instructions_v1',decision_contract='citation_v1',citation_prompt_version='citation_v2')
                original=passage_review.compile_view
                def feedback(e,state,context,query,byte_limit,**kwargs):
                    payload,schema,handles,rows=original(e,state,context,query,byte_limit,**kwargs)
                    payload['last_action_feedback'][frame]={'reason':'Synthetic repair fixture','max_items':1}
                    return payload,schema,handles,rows
                with patch.object(passage_review,'compile_view',side_effect=feedback):
                    option=engine.compact_case_profile;engine.compact_case_profile=None
                    baseline=engine.prepare(admit=False);engine.compact_case_profile=option
                    prepared=engine.prepare(admit=False)
                restored=deepcopy(prepared['payload']);restored.pop('case_profile_hint',None)
                assert restored==baseline['payload']
                assert prepared['manifest']['cm_prompt_spec']['instructions']==baseline['manifest']['cm_prompt_spec']['instructions']
                assert prompt_profiles.RECOVERY in prepared['manifest']['cm_prompt_spec']['instructions']
                provider_body(prepared,local)
                results.append(dict(mode=mode,frame=frame,classification='SIMULATED_FEEDBACK_ACTUAL_ENGINE',
                    profile_outcome=engine.last_case_profile_outcome,evidence_preserved=True,instructions_preserved=True,provider_calls=0))
        with TemporaryDirectory(prefix='q23b-pending-release-') as directory:
            engine,tools,_=make_engine(directory,mode=mode);open_review(engine,tools)
            local=transport(directory,args.main_root)
            engine.input_policy=prompt_profiles.InputPolicy(local,catalog_profile='compact_catalog_v2',instruction_profile='phase_instructions_v1',decision_contract='citation_v1',citation_prompt_version='citation_v2')
            engine.step(lambda p:choose(p,'read_passage_attribution'))
            option=engine.compact_case_profile;engine.compact_case_profile=None
            baseline=engine.prepare(admit=False);engine.compact_case_profile=option
            pending=engine.prepare(admit=False)
            names={t['name'] for t in pending['payload']['available_tools']}
            assert 'release_requested_evidence' in names and 'conclude_candidate' not in names
            cleaned=deepcopy(pending['payload']);cleaned.pop('case_profile_hint',None)
            assert cleaned==baseline['payload']
            assert pending['manifest']['schema']==baseline['manifest']['schema']
            provider_body(pending,local)
            before_requests=engine.state().usage()['requests']
            engine.step(lambda p:choose(p,'release_requested_evidence',reason='Synthetic local explicit release of the remaining requested scope.'))
            after=engine.prepare(admit=False)
            provider_body(after,local)
            requests=engine.context()['passage_session']['review_evidence']['read_requests']
            assert any(r['status']=='released' for r in requests)
            assert engine.state().usage()['requests']==before_requests+1
            assert not engine.context().get('candidate_conclusions')
            results.append(dict(mode=mode,frame='pending_then_explicit_release',classification='ACTUAL_ENGINE_SCRIPTED_LOCAL_ACTION',
                pending_profile_outcome='included' if 'case_profile_hint' in pending['payload'] else 'omitted',
                pending_no_conclude=True,schema_preserved=True,release_state_verified=True,mock_admissions_for_one_scripted_action=1,profile_extra_admissions=0,
                provider_calls=0,conclusion_created=False))
    (HERE/'RECOVERY_TESTS.json').write_text(json.dumps(results,indent=2)+'\n',encoding='utf-8');print(json.dumps(results))


if __name__=='__main__':main()
