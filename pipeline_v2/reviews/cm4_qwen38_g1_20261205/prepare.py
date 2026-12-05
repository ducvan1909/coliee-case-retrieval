"""Freeze twelve G1 schema probes from original evidence; no provider calls."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
from pipeline_v2.agent_harness.contracts import encode,fingerprint
from pipeline_v2.agent_harness.modal_qwen import ProfiledQwenTransport
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest,write_once
from pipeline_v2.experiments.cm4_modal_runtime import controller_smoke,query_replay_generation
from pipeline_v2.experiments.context_manager_v2 import source_gate
from pipeline_v2.experiments.context_manager_v2.engine import Engine

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]
AUDIT=ROOT/'cache/cm4-replay-deep-audit-20261204'
NOTICE=(' This is a finite G1 decoder/protocol smoke fixture, not a legal accuracy experiment. '
    'Use only the offered response schema. Some probes restrict an existing action or relation '
    'to exercise that decoder branch. Outputs are never dispatched to a case ledger, never used '
    'as gold, and do not certify grouping, coverage, or citation truth. Return complete JSON only.')


def only(schema,action,relation=None):
    branches=[deepcopy(b)for b in schema['anyOf']if b['properties']['action']['const']==action]
    if not branches:raise ValueError('Expected actual action schema absent: '+action)
    if relation is not None:
        for branch in branches:
            args=branch['properties']['args']
            # Adding a constraint retains the original native conditional clauses.
            args['properties']['citation_relation']['enum']=[relation]
    return {**{k:deepcopy(v)for k,v in schema.items()if k!='anyOf'},'anyOf':branches}


def main():
    binding=read_json(OUT/'TARGET_BINDING.json');snapshot=binding['configuration']
    profile=snapshot['models']['controller']
    tx=ProfiledQwenTransport(ROOT/profile['tokenizer_dir'],model_profile=profile,
        resources=snapshot['resources'],remote_factory=lambda:None,wait_seconds=None)
    probes=[];provenance=[]
    def add(ident,body,schema,instructions,origin,**details):
        body=deepcopy(body);body['max_output_tokens']=1024
        frozen=tx.freeze_request(encode(body),schema,instructions=instructions+NOTICE,
            profile_id='g1-'+ident,policy_fingerprint=fingerprint([controller_smoke.VERSION,ident]))
        prompt,tokens=tx.verify_frozen_request(encode(body),schema,frozen)
        probes.append({'id':ident,'rendered_prompt':prompt,'schema':schema,
            'expected_input_tokens':tokens,'max_output_tokens':1024,'semantic_claim':False})
        provenance.append({'id':ident,'origin':origin,'payload_sha256':frozen['payload_sha256'],
            'rendered_prompt_sha256':frozen['rendered_prompt_sha256'],'schema_sha256':fingerprint(schema),
            'input_tokens':tokens,'instructions_augmented_for_protocol_smoke':True,**details})
    current=read_json(OUT/'CURRENT_SURVEY_PACKET.json')
    instructions=current['manifest']['cm_prompt_spec']['instructions']
    add('survey-assessment',current['payload'],only(current['schema'],'assess_source_needs'),instructions,
        'actual current configured Engine.prepare, no admission',
        source_packet_sha256=digest(OUT/'CURRENT_SURVEY_PACKET.json'))
    add('survey-closure',current['payload'],only(current['schema'],'complete_source_survey'),instructions,
        'subset of actual current survey schema; forced closure action does not claim coverage')
    # A manual schema fixture uses literal A spans. It is not a model-selected group.
    raw=(ROOT/'data/task1_train_files_2026/cases/053591.txt').read_bytes()
    spans=[[7008,7125],[7125,7213]]
    rows=[{'ref':'g'+str(i),'case_id':'053591.txt','source_hash':sha256(raw).hexdigest(),
        'span_bytes':span,'text':raw[span[0]:span[1]].decode('utf-8')}for i,span in enumerate(spans,1)]
    group_fields={'source_need_refs':{'type':'array','minItems':2,'maxItems':3,
        'items':{'type':'string','enum':['g1','g2']}},'retrieval_query':source_gate.query_schema()}
    group_schema={'type':'object','anyOf':[Engine._branch('group_source_needs',group_fields)]}
    add('survey-grouping',{'query_id':'053591.txt','excerpts':rows,'source_group_fixture':
        'Manual offered refs for decoder coverage; no group is committed.'},group_schema,instructions,
        'manual branch fixture from Engine._branch and current source_gate.query_schema',
        schema_fixture=True,source_spans=spans,source_hash=sha256(raw).hexdigest())
    item={'id':'g1-query-fixture','source_decision_sha256':fingerprint(rows[0]),
        'proposition':{'source_ref':rows[0]['ref'],'span_bytes':spans[0],'text':rows[0]['text']},
        'a_supports':[],'raw_context':{'case_id':'053591.txt','source_hash':sha256(raw).hexdigest(),
            'span_bytes':[6705,7619],'text':raw[6705:7619].decode('utf-8')}}
    body,_=query_replay_generation.packet(item,tx)
    add('retrieval-query',body,deepcopy(query_replay_generation.SCHEMA),
        query_replay_generation.INSTRUCTIONS+' For this probe return a nonempty query of multiple words.',
        'current production query-generation schema with literal source evidence',
        postcheck='Host query budget448 and at least two words',source_hash=sha256(raw).hexdigest())
    escape_text='Décary: "notice"\nA fair opportunity to answer.'
    add('json-string-escaping',{'purpose':'Synthetic JSON string-format fixture only; not legal evidence',
        'required_string':escape_text},
        {'type':'object','properties':{'retrieval_query':{'type':'string','enum':[escape_text]}},
         'required':['retrieval_query'],'additionalProperties':False},
        'Return the exact offered string under retrieval_query. This tests JSON escaping, not legal content.',
        'explicit synthetic format-only probe; Unicode, quotation marks and newline must survive parsed JSON',
        schema_fixture=True,required_output_string=escape_text)
    def historic(ident,request,action=None,relation=None):
        payload=read_json(AUDIT/'verified-payloads'/f'{request}.json')
        manifest=read_json(AUDIT/'work/native/session/manifests'/f'{request}.json')
        if sha256(encode(payload)).hexdigest()!=manifest['payload_sha256']:
            # Frozen payload uses canonical compact JSON bytes.
            raise ValueError('Actual historical payload differs')
        schema=only(manifest['schema'],action,relation)if action else deepcopy(manifest['schema'])
        add(ident,payload,schema,manifest['cm_prompt_spec']['instructions'],
            'literal historical actual payload, re-rendered for3.8 with narrowed schema for protocol only',
            source_request_id=request,original_payload_sha256=manifest['payload_sha256'],
            original_schema_sha256=manifest['schema_sha256'],forced_relation=relation,
            native_phase=manifest['cm_prompt_spec']['profile_id'])
    historic('permit-selection','99d9bf1e2fd3cd046e2b12dc201db52f55541ca68f25ec08e9d9dc898c46d326',
        'search_cases_by_issue')
    historic('candidate-navigation','eff622d2b28472c9bce2fec6534bfc10871e3fe6a879e97ddfc584326dcc7be7',
        'open_candidate_passages')
    for label in ('cites_B','cites_other','unresolved'):
        historic('identity-'+label.replace('_','-'),'25d12ccf330e9ca9d026c5904855fbba5f0d5f54dc548e91538beb289743d10d',
            'conclude_candidate',label)
    for label in ('cites_other','unresolved'):
        historic('direct-'+label.replace('_','-'),'c8303126ffaf76cea7fbc7ef022861a0c2495b4d0f1f0f9f8a0cbd43a14e6f94',
            'conclude_candidate',label)
    observed=read_json(OUT/'TARGET_OBSERVATIONS.json')
    plan={'version':controller_smoke.VERSION,'run_id':'g1-qwen38-ducvan122006-20261205-01',
        'profile':'ducvan122006','configuration':snapshot,
        'controller_source_sha256':observed['roles']['controller']['expected_source_sha256'],
        'expected_xgrammar_version':'0.1.33','max_generation_calls':len(probes),
        'max_runtime_calls':1,'allow_provider_execution':True,'probes':probes}
    controller_smoke.validate_plan(plan,ROOT)
    input_total=sum(p['expected_input_tokens']for p in probes)
    budget={'max_runtime_inspection_calls':1,'max_generation_calls':len(probes),
        'max_generation_input_tokens':input_total,'max_generation_output_tokens':1024*len(probes),
        'max_retries':0,'host_deadline':None,'provider_function_timeout_seconds':profile['serving']['timeout'],
        'gpu':'L40S','gpu_billed_seconds':None,'money_cost':None,'request_cap_is_not_a_money_cap':True,
        'embedding_calls':0,'reranker_calls':0,'case_admissions':0,'E1_E2_authorized':False}
    for name,value in [('G1_PLAN.json',plan),('INPUT_MANIFEST.json',{'probes':provenance,
            'source_boundaries_preserved':True,'semantic_quality_claim':False}),('COST_BUDGET.json',budget)]:
        write_once(OUT/name,value)
    print(json.dumps({'probes':len(probes),'input_token_cap':input_total,
        'output_token_cap':budget['max_generation_output_tokens'],'model_calls_executed':0}))


if __name__=='__main__':main()
