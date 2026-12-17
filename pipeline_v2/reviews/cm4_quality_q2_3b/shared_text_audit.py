"""Actual Engine M2b.1 overlapping-evidence control with opt-in profile."""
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
from pipeline_v2.experiments.context_manager_v2 import passage_review, model_view, prompt_profiles
from pipeline_v2.reviews.cm4_quality_q2_3b.engine_fixture import make_engine,open_review,CANDIDATE
from pipeline_v2.reviews.cm4_quality_q2_3b.fixture_transport import transport,provider_body


def main():
    import argparse
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--main-root',type=Path,required=True);args=ap.parse_args()
    output=[]
    for mode in ('CORE','CORE_WITH_JUDGES'):
        with TemporaryDirectory(prefix='q23b-shared-source-') as directory:
            engine,tools,_=make_engine(directory,mode=mode);open_review(engine,tools)
            local=transport(directory,args.main_root)
            engine.input_policy=prompt_profiles.InputPolicy(local,catalog_profile='compact_catalog_v2',instruction_profile='phase_instructions_v1',decision_contract='citation_v1',citation_prompt_version='citation_v2')
            original=passage_review.compile_view
            def overlapping(e,state,context,query,byte_limit,**kwargs):
                payload,schema,handles,rows=original(e,state,context,query,byte_limit,**kwargs)
                rows=list(rows)
                for span in ([2200,3200],[2500,3500]):
                    record=passage_review._record(e,CANDIDATE,tools.b.source_hash,span,'Synthetic overlapping evidence fixture')
                    if record['ref'] not in {r['ref'] for r in rows}:rows.append(record)
                payload['excerpts']=deepcopy(rows)
                return payload,schema,handles,rows
            with patch.object(passage_review,'compile_view',side_effect=overlapping):
                option=engine.compact_case_profile;engine.compact_case_profile=None
                baseline=engine.prepare(admit=False);engine.compact_case_profile=option
                prepared=engine.prepare(admit=False)
            # A missing block would make this a vacuous M2b.1 test.
            assert baseline['payload'].get('candidate_text_blocks')
            assert prepared['payload']['candidate_text_blocks']==baseline['payload']['candidate_text_blocks']
            base_expanded=model_view.expand_candidate_text(baseline['payload'],baseline['manifest']['excerpts'],baseline['manifest']['wire_aliases'])
            expanded=model_view.expand_candidate_text(prepared['payload'],prepared['manifest']['excerpts'],prepared['manifest']['wire_aliases'])
            assert base_expanded is not None and expanded is not None
            cleaned=deepcopy(expanded);cleaned.pop('case_profile_hint',None)
            assert cleaned==base_expanded
            for key in ('schema','excerpts','wire_aliases','coverage','handles'):
                assert prepared['manifest'][key]==baseline['manifest'][key]
            body,tokens=provider_body(prepared,local)
            output.append(dict(mode=mode,shared_blocks=len(baseline['payload']['candidate_text_blocks']),
                expansion_exact=True,profile_outcome=engine.last_case_profile_outcome,
                evidence_changed=False,aliases_changed=False,byte_offsets_changed=False,input_tokens=tokens,
                provider_body_sha256=sha256(encode(body)).hexdigest(),provider_requests=0))
    (HERE/'SHARED_TEXT_TESTS.json').write_text(json.dumps(output,indent=2)+'\n',encoding='utf-8');print(json.dumps(output))


if __name__=='__main__':main()
