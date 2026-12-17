"""Local adapter fixture: real project/freeze/formatter, synthetic source proof.

The constructed proof is NOT an Engine delivery/receipt and cannot authorize
an operational request. Only the separate pending Engine fixture tests runtime.
"""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

from pipeline_v2.agent_harness.contracts import encode, fingerprint
from pipeline_v2.agent_harness.openrouter_qwen import OpenRouterQwenTransport
from pipeline_v2.experiments.context_manager_v2 import model_view, prompt_profiles
from pipeline_v2.experiments.context_manager_v2.case_identity_profile import build_profile
from .prototype import SourceBinding, SelectionContext
from .offline_adapter import ProfileInput

ROOT=Path(__file__).resolve().parents[3]
MAIN_ROOT=Path('E:/Git/coliee-case-retrieval')
QUERY_RAW=b'Court: Federal Court\nCase name: Aurora v. Agency\nDecision date: 2024-03-14\nJudges: Justice Ana Ruiz\nNeutral citation: 2024 FC 17\n[1] Reasons.\n'
CANDIDATE_RAW='Court: Federal Court of Appeal\nCase name: Aurora v. Agency\nDecision date: 2023-03-14\nJudges: Justice Émile Roy\nNeutral citation: 2023 FCA 18\n[1] Reasons.\n'.encode('utf-8')

class NoNetwork:
    def __getattr__(self,name):
        raise AssertionError('Network/provider calls are forbidden in prototype fixtures')

def transport(directory,main_root=MAIN_ROOT):
    profile=json.loads((ROOT/'pipeline_v2/configs/models/controller-qwen38-openrouter.json').read_text(encoding='utf-8'))
    def forbidden():raise AssertionError('Inference is forbidden')
    return OpenRouterQwenTransport(main_root/profile['tokenizer_dir'],model_profile=profile,
        directory=directory,remote_factory=forbidden,session=NoNetwork(),allow_unlimited=True)

def make_fixture(directory, *, main_root=MAIN_ROOT, feedback=None, query_raw=QUERY_RAW,
                 candidate_raw=CANDIDATE_RAW, max_payload_tokens=8500):
    """Return (fake_engine, real_prepared_wire, two bound ProfileInput objects)."""
    local=transport(directory,main_root)
    policy=prompt_profiles.InputPolicy(local,instruction_profile='phase_instructions_v1',
        decision_contract='citation_v1',citation_prompt_version='citation_v2')
    rows=[];inputs=[]
    for cid,role,raw in (('123456.txt','query case',query_raw),('654321.txt','candidate case',candidate_raw)):
        digest=sha256(raw).hexdigest();version='q23a-synthetic-v1'
        host=build_profile(cid,role,version,digest,raw)
        inputs.append(ProfileInput(host,raw,SourceBinding(cid,role,version,digest),SelectionContext(('court','case_name','decision_date','judges','neutral_citation'))))
        rows.append(dict(case_id=cid,source_hash=digest,source_version=version,span_bytes=[0,len(raw)],
            text=raw.decode('utf-8'),text_sha256=digest,ref=fingerprint([cid,digest]),
            provenance={'source_label':'Synthetic own-case header'}))
    tools=[{'name':name,'description':'Synthetic fixture control','parameters':{'type':'object','properties':{}}}
           for name in ('return_to_candidates','release_requested_evidence')]
    payload=dict(query_id='123456.txt',max_output_tokens=64,excerpts=deepcopy(rows),available_tools=tools,
        m6={'cm_context':{'mode':'assessment','candidate_id':'654321.txt'},'requested_evidence':{'fixture':'pending'}},
        last_action_feedback=feedback or {})
    schema={'type':'object','properties':{'action':{'type':'string'}},'required':['action'],'additionalProperties':False}
    wire,schema,aliases=model_view.project(payload,schema)
    wire,_,spec=policy.prepare(wire,schema,max_payload_tokens=100000)
    request_id=fingerprint([wire,schema,'synthetic-not-admitted'])
    proof=dict(binding={'query_case_id':'123456.txt','query_source_hash':inputs[0].binding.source_hash,
        'candidate_id':'654321.txt','candidate_source_hash':inputs[1].binding.source_hash},
        request_id=request_id,revision=1,payload_sha256=sha256(encode(wire)).hexdigest(),schema_sha256=fingerprint(schema))
    manifest=dict(request_id=request_id,context={'revision':1,'candidate_id':'654321.txt','mode':'assessment'},
        source_revision='synthetic-not-a-campaign-prefix',schema=schema,wire_aliases=aliases,
        excerpts=rows,cm_prompt_spec=spec,review_evidence_visibility=proof)
    prepared=dict(status='ready',admitted=False,payload=wire,manifest=manifest)
    engine=SimpleNamespace(input_policy=policy,harness=SimpleNamespace(budget=SimpleNamespace(max_payload_tokens=max_payload_tokens)))
    engine.prepare=lambda *,admit=False: deepcopy(prepared) if not admit else (_ for _ in ()).throw(AssertionError('Admission forbidden'))
    return engine,prepared,tuple(inputs)

def make_actual_pending_engine(directory,main_root=MAIN_ROOT):
    from pipeline_v2.experiments.context_manager_v2.tests.test_review_evidence_lifecycle import opened_pending
    _,engine,_=opened_pending(directory)
    engine.input_policy=prompt_profiles.InputPolicy(transport(directory,main_root),
        instruction_profile='phase_instructions_v1',decision_contract='citation_v1',citation_prompt_version='citation_v2')
    return engine
