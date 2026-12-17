"""Synthetic fixed-source Engine fixture. No corpus search or provider access."""
from hashlib import sha256
from pipeline_v2.agent_harness import RunIdentity, ToolResult
from pipeline_v2.agent_harness.selection import select_supported_cases, selector_fingerprint
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.tests.test_engine import count
from pipeline_v2.experiments.context_manager_v2.tests.test_source_gate import screen
from pipeline_v2.tests.test_m6_adaptive import Tools, source
from pipeline_v2.m6 import AdaptiveConfig

QUERY = '123456.txt'
CANDIDATE = '654321.txt'
OTHER = '654322.txt'
PROPOSITION = 'The Court compares the neutral citation, decision date and judges of the cited authority.'


class FixtureTools(Tools):
    fingerprint = 'q23b-synthetic-fixed-source-tools-v1'
    def __init__(self, proposition=PROPOSITION, query_header=None):
        super().__init__()
        self.proposition = proposition
        header = query_header if query_header is not None else 'Court: Federal Court\nNeutral citation: 2024 FC 17\nDecision date: 2024-03-14\nJudges: Justice Ana Ruiz\n'
        self.a = source(QUERY, header + '[1]\n' + proposition + '\n[2]\nThe rule preserves notice.\n')
        self.b = source(CANDIDATE, 'Court: Federal Court\nNeutral citation: 2023 FC 18\nDecision date: 2023-03-14\nJudges: Justice Mira Chen\n[1]\n' + 'The notice rule is applied. ' * 500 + '\n[2]\nReasons end.\n')
        self.c = source(OTHER, 'Court: Federal Court\nNeutral citation: 2022 FC 19\nDecision date: 2022-01-01\n[1]\nOther reasons.\n')
        self.rows = {r.case_id: r for r in (self.a, self.b, self.c)}
        raw = self.a.text.encode('utf-8')
        left = raw.index(proposition.encode('utf-8'))
        self.query_paragraphs = ({'handle': 'p000001', 'span_bytes': [left, left + len(proposition.encode('utf-8'))]},)
        self.reads = []

    def verify_source(self, case, digest):
        return case in self.rows and self.rows[case].source_hash == digest

    def open_source(self, args):
        self.reads.append(args)
        row = self.rows[args['case_id']]
        return ToolResult({'case_id': row.case_id}, (row,), (row.case_id,))

    def search_corpus(self, args):
        raise AssertionError('Only the fixed mock backend may supply fixture hits')


class FixedSearch:
    fingerprint = 'q23b-fixed-mock-search-v1'
    def __init__(self, tools):
        self.tools = tools
        self.calls = 0
    def remaining(self):
        return {'requests': 10, 'input_tokens': 100000}
    def usage(self):
        return {}
    def search(self, text, query_case, limit, action_id):
        self.calls += 1
        row = self.tools.b
        span = [2500, 2700]
        lead = {'case_id': row.case_id, 'source_hash': row.source_hash, 'span_bytes': span,
            'rank': 1, 'score': 1.0, 'open_ref': {'case_id': row.case_id,
                'source_hash': row.source_hash, 'passage_ids': ['synthetic-rule']}}
        return {'hits': [{'case_id': row.case_id, 'score': 1.0, 'channels': {'passage_bm25': lead}}],
            'query_case': query_case, 'query_sha256': sha256(text.encode('utf-8')).hexdigest(),
            'request_id': 'mock-search', 'timings': {}, 'policy': self.fingerprint,
            'execution_mode': 'offline', 'model_requests': 0,
            'channels': {'case_bm25': [], 'passage_bm25': [], 'dense_passage': []}}


def make_engine(directory, *, mode='OFF', proposition=PROPOSITION, engine_type=Engine, tools=None):
    tools = tools or FixtureTools(proposition)
    backend = FixedSearch(tools)
    identity = RunIdentity('q23b-synthetic-engine', QUERY, tools.a.source_hash,
        'synthetic-candidates', 'synthetic-index', 'synthetic-profile', 'synthetic-model',
        'synthetic-prompt', tools.fingerprint, 'synthetic-tokenizer')
    kwargs = {} if mode is None else {'compact_case_profile': {'version': 'cm4-compact-case-profile-v1', 'mode': mode}}
    engine = engine_type(directory, identity=identity, tools=tools, count_tokens=count,
        raw_reader=lambda case: tools.rows[case].text.encode('utf-8'),
        config=AdaptiveConfig(channel='hybrid'), hybrid_search=backend,
        gate_enabled=True, dual_search=DualSearch(lambda _, docs: [float(len(docs)-i) for i, _ in enumerate(docs)]),
        selector=select_supported_cases, selector_fingerprint=selector_fingerprint(), **kwargs)
    engine.identity_check_enabled = True
    engine.action_contract_enabled = True
    return engine, tools, backend


def open_review(engine, tools):
    engine.step(lambda p: screen(p, tools.proposition))
    engine.step(lambda p: choose(p, 'search_cases_by_issue', issue=tools.proposition, source_proposition=tools.proposition))
    engine.survey_first = True
    page = engine.prepare(admit=False)
    if any(t['name'] == 'show_context_page' for t in page['payload']['available_tools']):
        engine.step(lambda p: choose(p, 'show_context_page'))
        page = engine.prepare(admit=False)
    card = next(c for c in page['payload']['m6']['cm_page']['candidates'] if c['case_id'] == CANDIDATE)
    engine.step(choose(page, 'open_candidate_passages', candidate_ref=card['candidate_ref']))
    return engine.prepare(admit=False)
