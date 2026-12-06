"""Actual Engine source-survey fixture over pinned query case byte intervals."""
from hashlib import sha256
from pathlib import Path

from pipeline_v2.agent_harness import RunIdentity, SourceExcerpt, ToolResult
from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.agent_harness.modal_qwen import ProfiledQwenTransport
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
from pipeline_v2.experiments.context_manager_v2 import source_gate, citation_contract
from pipeline_v2.m6 import AdaptiveConfig
from copy import deepcopy


class NativeFixtureInputPolicy(InputPolicy):
    """Common diagnostic focus metadata; native schema and dispatch unchanged."""
    def __init__(self,*args,packet,raw,**kwargs):
        self.task_focus={'span_bytes':list(packet['focal_span']),
                         'text':raw[slice(*packet['focal_span'])].decode('utf-8'),
                         'instruction':'Assess the source need in this focal query case span; other delivered excerpts are context. Use the offered native actions.'}
        super().__init__(*args,**kwargs)

    def prepare(self,payload,schema,max_payload_tokens=8500):
        payload=deepcopy(payload)
        payload['source_need_diagnostic_focus']=self.task_focus
        return super().prepare(payload,schema,max_payload_tokens)


class NativeFixtureEngine(Engine):
    """Constrain only initial fixture delivery; native fitting/catalog/dispatch stay real."""
    def __init__(self,*args,packet,**kwargs):
        self.fixture_packet=packet
        super().__init__(*args,**kwargs)

    def _next_model_survey_read(self,state,context,progress_warning):
        spans=self.fixture_packet['visible_spans']
        if len(spans)!=1:raise RuntimeError('Stage1 native fixture currently requires one declared source window')
        span=spans[0]
        physical=next((p for p in self.fixture_packet['paragraph_spans']if p[0]<=span[0]<span[1]<=p[1]),None)
        if physical is None:raise RuntimeError('Declared source window has no physical paragraph binding')
        return self._fit_model_survey_read(state,context,span,progress_warning,
                                           logical_scope=physical,origin='explicit')


class SourceTools:
    """Real source bytes, mechanical fixture navigation; retrieval is forbidden."""
    def __init__(self, root, packet):
        self.packet = packet
        self.raw = (Path(root) / packet['source_path']).read_bytes()
        self.case_id = packet.get('query_case_id', Path(packet['source_path']).name)
        self.source_hash = sha256(self.raw).hexdigest()
        if self.source_hash != packet['source_sha256']:
            raise ValueError('Source packet hash differs')
        self.fingerprint = fingerprint(['source-need-native-fixture-v1', self.source_hash, packet['visible_spans'], packet['focal_span']])
        self.query_paragraphs = tuple({'handle': f'p{i+1:06d}', 'span_bytes': span}
            for i, span in enumerate(packet.get('paragraph_spans', [packet['focal_span']])))
        self.byte_budget = 0

    def excerpt(self, span):
        raw = self.raw[slice(*span)]
        return SourceExcerpt(self.case_id, self.source_hash, tuple(span), raw.decode('utf-8'), sha256(raw).hexdigest())

    def query_start(self):
        return ToolResult({'kind': 'query_map', 'items': []}, tuple(self.excerpt(s) for s in self.packet['visible_spans'])), self.excerpt([0,len(self.raw)])

    def verify_source(self, case_id, digest):
        return case_id == self.case_id and digest == self.source_hash

    def open_query(self, args):
        span = args.get('span_bytes')
        if span is None:raise RuntimeError('Native fixture read needs explicit resolved byte span; sequence stage is not admitted')
        return ToolResult({'kind': 'fixture_query_read', 'requested_args': args}, (self.excerpt(span),))

    def expand_source(self, args):
        return self.open_query(args)

    def forbidden(self, *args, **kwargs):
        raise RuntimeError('Retrieval/candidate reads forbidden in source-need stage1')
    search_corpus = search_case = open_source = forbidden


class NoSearch:
    fingerprint = 'source-need-stage1-no-retrieval-v1'
    def usage(self):return {}
    def remaining(self):return {'requests':0,'input_tokens':0}
    def search(self,*args,**kwargs):raise RuntimeError('Stage1 cannot retrieve')


def build_engine(root, packet, configuration, directory, policy='legacy_v1'):
    root = Path(root)
    tools = SourceTools(root, packet)
    model = configuration['models']['controller']
    transport = ProfiledQwenTransport(root/model['tokenizer_dir'],model_profile=model,
        resources=configuration['resources'],remote_factory=lambda:None,wait_seconds=None)
    inputs = NativeFixtureInputPolicy(transport,packet=packet,raw=tools.raw,catalog_profile='compact_catalog_v2',instruction_profile='phase_instructions_v1',
        survey_completion_policy='model_controlled_v1', decision_contract=citation_contract.VERSION,
        citation_prompt_version='citation_v2',source_query_contract=source_gate.QUERY_CONTRACT,
        source_need_decision_policy=policy)
    identity = RunIdentity('source-need-stage1-'+packet['id'], tools.case_id,tools.source_hash,
        'no-candidates','no-index','native-survey',model['model'],inputs.fingerprint,tools.fingerprint,transport.tokenizer_fingerprint)
    def read_query_source(case):
        if case!=tools.case_id:raise RuntimeError('Stage1 cannot read candidate sources')
        return tools.raw
    engine = NativeFixtureEngine(directory,packet=packet,identity=identity,tools=tools,count_tokens=transport.count_tokens,
        raw_reader=read_query_source,config=AdaptiveConfig(channel='hybrid'),hybrid_search=NoSearch(),
        gate_enabled=True,dual_search=DualSearch(lambda *args:(_ for _ in ()).throw(RuntimeError('No reranker'))),
        input_policy=inputs,survey_completion_policy='model_controlled_v1',decision_contract=citation_contract.VERSION,
        source_query_contract=source_gate.QUERY_CONTRACT)
    engine.survey_first=True
    return engine, inputs


def freeze(root,packet,configuration,directory,policy='legacy_v1'):
    engine,inputs=build_engine(root,packet,configuration,directory,policy)
    prepared=engine.prepare(admit=False)
    if prepared['status']!='ready':raise RuntimeError('Native packet not ready: '+packet['id']+' '+str(prepared))
    actual=sorted([list(row['span_bytes'])for row in prepared['payload'].get('excerpts',[])])
    expected=sorted(packet['visible_spans'])
    if actual!=expected:raise RuntimeError('Native fixture delivered different source windows: '+packet['id']+' '+str(actual)+' != '+str(expected))
    raw=(Path(root)/packet['source_path']).read_bytes()
    for row in prepared['payload']['excerpts']:
        if row['text']!=raw[slice(*row['span_bytes'])].decode('utf-8'):raise RuntimeError('Native visible source text differs')
    focal=packet['focal_span']
    if not any(s[0]<=focal[0]<focal[1]<=s[1]for s in actual):raise RuntimeError('Diagnostic focus includes undelivered source bytes')
    manifest=prepared['manifest']
    return engine,prepared


def evaluate_action(root,packet,configuration,directory,action,policy='legacy_v1'):
    engine,prepared=freeze(root,packet,configuration,directory,policy)
    before=engine.context()
    performed=action['action']in('assess_source_need','assess_source_needs')
    if performed:engine.step(action)
    feedback=[{key:event.get(key)for key in('kind','status','reason','error','error_type')}
              for event in engine.events()if event.get('kind')in('request_result','action_result')]
    return {'proposed_action':action,'context_before':before,'context_after':engine.context(),
            'state_after':engine.state().snapshot(),'events':engine.events(),
            'schema':prepared['manifest']['schema'],'payload':prepared['payload'],
            'host_feedback':feedback,
            'host_dispatch_performed':performed,
            'alternative_action_execution':'NOT_EXECUTED_STAGE2_GATED'if not performed else None}
