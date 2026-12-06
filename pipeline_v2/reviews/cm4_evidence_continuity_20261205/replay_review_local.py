"""Counterfactual wire compilation of original review states; no model or ledger writes.

The original events/manifests/raw cases are read only. A detached Engine view
uses the real compile_view, projection, InputPolicy and pinned Qwen3.8 tokenizer.
This measures mechanics/token fit, never what the model would choose next.
"""
from copy import deepcopy
import argparse
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
from types import MethodType, SimpleNamespace

from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.agent_harness.ledger import RunState
from pipeline_v2.agent_harness.modal_qwen import ProfiledQwenTransport
from pipeline_v2.experiments.context_manager_v2 import passage_review, query_review, citation_navigation
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2.model_view import project
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json, digest, write_once

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]
SOURCE = ROOT / 'cache/cm4-qwen38-gatefix-loop-20261205/restored/work'
SESSION = SOURCE / 'native/session'
REQUESTS = (236, 237, 238)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--output', type=Path, default=OUT / 'REVIEW_WIRE_REPLAY.json')
    output_path = parser.parse_args().output
    spec = read_json(SOURCE / 'configured-spec.json')
    configuration = spec['configuration']
    transport = ProfiledQwenTransport(ROOT / spec['model_pin']['tokenizer_dir'],
        model_profile=spec['model_pin'], resources=configuration['resources'], remote_factory=lambda: None)
    db = sqlite3.connect((SESSION / 'events.sqlite3').as_uri() + '?mode=ro', uri=True)
    try:
        events = [json.loads(row[0]) for row in db.execute('SELECT record FROM events ORDER BY seq')]
    finally:
        db.close()
    audit = read_json(ROOT / 'pipeline_v2/reviews/cm4_qwen38_loop_audit_20261205/representative_requests.json')
    manifests = {number: read_json(SESSION / 'manifests' / (audit[str(number)]['request_id'] + '.json'))
                 for number in REQUESTS}
    raw_cache = {}
    def raw(case):
        if case not in raw_cache:
            raw_cache[case] = (ROOT / 'data/task1_train_files_2026/cases' / case).read_bytes()
        return raw_cache[case]
    def verify(row):
        source = raw(row['case_id'])
        left, right = row['span_bytes']
        value = source[left:right]
        if (sha256(source).hexdigest() != row['source_hash'] or value.decode('utf-8') != row['text']
                or sha256(value).hexdigest() != row['text_sha256']):
            raise HarnessError('Counterfactual evidence source changed')
    def contains(rows, case, span):
        return passage_review._contains(span, [row['span_bytes'] for row in rows if row['case_id'] == case])
    results = []
    for number in (237, 238):
        original = manifests[number]
        index = next(i for i, event in enumerate(events)
                     if event['kind'] == 'request_admitted' and event['request_id'] == original['request_id'])
        prefix = events[:index]
        state = RunState(prefix)
        context = deepcopy(original['context'])
        queries = query_review.queries(prefix, context)
        query = queries['da8a70b2953f427d42028b11ba20e4dac7c4586ead01d2ff15e584b3475131a8']
        before_context = deepcopy(context)
        shadow = Engine.__new__(Engine)
        shadow.harness = SimpleNamespace(identity=SimpleNamespace(
            query_id='053591.txt', query_source_hash=sha256(raw('053591.txt')).hexdigest()),
            budget=SimpleNamespace(max_output_tokens=1024))
        shadow.harness.query_paragraphs = citation_navigation.paragraphs(raw('053591.txt'))
        shadow.store = SimpleNamespace(raw_reader=raw, verify=verify)
        shadow._events = lambda: prefix
        shadow._feedback = lambda context: deepcopy(audit[str(number)]['wire_context']['last_action_feedback'])
        shadow._payload_base = MethodType(Engine._payload_base, shadow)
        shadow.page_size = 5
        shadow.identity_check_enabled = True
        shadow._decision_contract = 'citation_v1'
        shadow._citation_prompt_version = 'citation_v2'
        shadow.query_source_context_policy = 'writer_source_v1'
        shadow.survey_first = True
        shadow._branch = Engine._branch
        for policy_name in ('legacy_v1', 'paired_source_v1'):
            trial = deepcopy(context)
            shadow.evidence_continuity_policy = policy_name
            shadow.input_policy = InputPolicy(transport, catalog_profile='compact_catalog_v2',
                instruction_profile='phase_instructions_v1', survey_completion_policy='model_controlled_v1',
                decision_contract='citation_v1', citation_prompt_version='citation_v2',
                source_query_contract='cm4-source-bound-v5', evidence_continuity_policy=policy_name)
            if policy_name == 'paired_source_v1' and number == 238:
                # New policy would have retained the query context actually
                # received at request237 before selecting candidate identity.
                previous_local = deepcopy(manifests[237]['context']['passage_session'])
                passage_review._capture_comparison_context(shadow, query, previous_local, '006222.txt', manifests[237])
                trial['passage_session']['comparison_context'] = previous_local['comparison_context']
            unchanged = deepcopy(trial)
            payload, schema, handles, rows = passage_review.compile_view(shadow, state, trial, query, 5000)
            assert trial == unchanged, 'Compile preview mutated detached context'
            wire, wire_schema, aliases = project(payload, schema, compact_v2=True)
            rendered, tokens, frozen = shadow.input_policy.prepare(wire, wire_schema)
            identity_options = [target for target in handles.values()
                                if str(target.get('kind', '')).startswith('Literal candidate opening')]
            result = {'request_ordinal': number, 'policy': policy_name, 'input_tokens': tokens,
                'fits_8500': tokens <= 8500,
                'query_subject_visible': contains(rendered['excerpts'], '053591.txt', [3940, 4178]),
                'candidate_opening_visible': contains(rendered['excerpts'], '006222.txt', [0, 900]),
                'source_rows': [{'case_id': row['case_id'], 'span_bytes': row['span_bytes'],
                                 'source_hash': row['source_hash'], 'text_sha256': row['text_sha256']} for row in rows],
                'identity_options': identity_options, 'payload_sha256': frozen['payload_sha256'],
                'rendered_prompt_sha256': frozen['rendered_prompt_sha256'],
                'schema_sha256': frozen['schema_sha256'], 'wire': rendered, 'schema': wire_schema,
                'preview_context_unchanged': True, 'new_provider_calls': 0}
            if policy_name == 'paired_source_v1':
                assert result['query_subject_visible'] and result['candidate_opening_visible'] and result['fits_8500']
            results.append(result)
        assert context == before_context
    proof = {'status': 'PASS_COUNTERFACTUAL_REVIEW_WIRE_MECHANICS', 'results': results,
        'source_manifests': {str(n): {'request_id': manifests[n]['request_id'],
            'sha256': digest(SESSION / 'manifests' / (manifests[n]['request_id'] + '.json'))} for n in REQUESTS},
        'mode': 'detached historical context plus new policy; not original admitted input, not inference',
        'new_model_calls': 0, 'historical_ledger_mutations': 0, 'semantic_quality_claim': False}
    write_once(output_path, proof)
    print(json.dumps({'status': proof['status'], 'rows': [{k:v for k,v in row.items()
        if k in ('request_ordinal','policy','input_tokens','query_subject_visible','candidate_opening_visible')}
        for row in results], 'new_model_calls': 0}))


if __name__ == '__main__':
    main()
