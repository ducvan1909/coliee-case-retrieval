"""Read-only production audit: disposable offline fixtures, no provider calls."""
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from jsonschema import Draft202012Validator
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.live import binding
from pipeline_v2.experiments.context_manager_v2 import source_gate
from pipeline_v2.experiments.context_manager_v2.tests.test_context_request_runtime import ContextRequestRuntimeTests
from pipeline_v2.experiments.context_manager_v2.tests.test_model_controlled_survey import ModelControlledSurveyTests
from pipeline_v2.experiments.context_manager_v2.tests.test_passage_review import PassageReviewTests
from pipeline_v2.experiments.context_manager_v2.tests.test_source_gate import screen
from pipeline_v2.experiments.context_manager_v2.tests.test_survey_read_fit import SurveyReadFitTests


def union_resolution():
    with TemporaryDirectory() as directory:
        engine, _ = SurveyReadFitTests().make(directory, 'First statement. Second statement.')
        engine.step(ContextRequestRuntimeTests().request)
        def settle(packet):
            segments = packet['payload']['m6']['source_gate_segments']
            refs = [key for key, row in segments.items()
                    if row['span_bytes'] in ([0,17], [17,34]) and not row.get('negative_only')]
            return choose(packet, 'assess_source_needs', items=[choose(packet, 'assess_source_need',
                paragraph_ref=segments[key]['paragraph_ref'], proposition_ref=key,
                decision='no_search_needed', attribution='court', context_complete=True,
                reason_code='facts', reason='Protocol fixture settles this exact span.')['args'] for key in refs])
        engine.step(settle)
        context = engine.context()
        progress = source_gate.progress(context, engine.harness.query_paragraphs)
        engine.step(lambda packet: choose(packet, 'complete_source_survey',
                                          reason='All fixture spans have accepted decisions.'))
        engine.step(lambda packet: choose(packet, 'finish_case_review', reason='complete_policy'))
        result = {'gate_rows': [{'status': row['status'], 'span': row['visible_span_bytes']}
                  for row in context['source_gate'].values()],
                  'context_request_status': context['survey']['context_requests'][0]['status'],
                  'progress': progress, 'final_stop': engine.state().final['stop_reason'],
                  'unresolved_ids': engine.state().final['unresolved_source_need_ids']}
        assert progress['paragraphs_screened'] == 1 and progress['unresolved_count'] == 1
        assert result['context_request_status'] == 'resolved' and result['final_stop'] == 'partial'
        return result


def repeated_repair():
    with TemporaryDirectory() as directory:
        engine, _ = ModelControlledSurveyTests().make(directory)
        engine.loop_guard_mode = 'warn'
        results = []
        for _ in range(4):
            packet = engine.prepare()
            single = choose(packet, 'assess_source_need', decision='no_search_needed',
                attribution='court', context_complete=True, reason_code='facts',
                reason='The exact offered span is used for a protocol probe.')
            action = choose(packet, 'assess_source_needs', items=[single['args'], single['args']])
            assert Draft202012Validator(packet['manifest']['schema']).is_valid(action)
            engine.reply(packet['request_id'], action)
            state = engine.state()
            results.append({'status': state.last_receipt['status'], 'terminal': state.final is not None,
                            'repair': state.last_receipt.get('cm_tool_repair')})
        assert all(row['repair']['retry_allowed'] and not row['terminal'] for row in results)
        assert len({row['repair']['scope'] for row in results}) == 1
        return {'attempts': results, 'source_gate_rows': len(engine.context().get('source_gate', {}))}


def quote_request():
    with TemporaryDirectory() as directory:
        engine, _ = SurveyReadFitTests().make(directory, 'First statement. Second statement.')
        def request(packet):
            action = ContextRequestRuntimeTests().request(packet)
            action['args']['proposition_quote'] = 'First statement.'
            return action
        before = engine.prepare(admit=False)
        def quote_count(packet):
            return sum(branch['properties']['action']['const'] in ('assess_source_need','assess_source_needs')
                       and 'proposition_quote' in str(branch) for branch in packet['manifest']['schema']['anyOf'])
        engine.step(request)
        after = engine.prepare(admit=False)
        result = {'before_quote_branches': quote_count(before), 'after_quote_branches': quote_count(after),
                  'accepted_span': next(iter(engine.context()['source_gate'].values()))['proposition']['span_bytes']}
        assert result['before_quote_branches'] > 0 and result['after_quote_branches'] == 0
        return result


def repeated_pin():
    with TemporaryDirectory() as directory:
        engine, tools = ModelControlledSurveyTests().make(directory)
        engine.step(lambda packet: screen(packet, tools.a.text))
        roots, revisions, statuses = [], [], []
        for _ in range(3):
            engine.step(lambda packet: choose(packet, 'select_source_group_root'))
            roots.append(engine.context()['survey']['group_root'])
            revisions.append(engine.context()['survey']['revision'])
            statuses.append(engine.events()[-1]['status'])
        assert len(set(roots)) == 1 and statuses == ['success'] * 3
        return {'roots': roots, 'revisions': revisions, 'statuses': statuses}


def attribution_reread():
    with TemporaryDirectory() as directory:
        fixture = PassageReviewTests()
        engine, _ = fixture.make_engine(directory)
        engine.identity_check_enabled = True
        fixture.start(engine)
        fixture.survey_then_open(engine, 'B_A')
        for _ in range(2):
            engine.step(lambda packet: choose(packet, 'read_passage_attribution'))
        engine.step(lambda packet: choose(packet, 'read_candidate_identity'))
        packet = engine.prepare(admit=False)
        tools = [row['name'] for row in packet['payload']['available_tools']]
        spans = [row['span_bytes'] for row in packet['payload']['excerpts'] if row['case_id'] == 'B_A']
        assert 'read_passage_attribution' not in tools and 'continue_raw_evidence' not in tools
        return {'current_b_spans': spans, 'attribution_context_span': [1120,4000], 'tools': tools,
                'limitation': 'Within-case search is an indirect escape; direct attribution reread is missing.'}


if __name__ == '__main__':
    frozen = binding()
    result = {'code_binding': frozen, 'findings': {
        'stale_union_resolved_need': union_resolution(), 'unbounded_same_scope_repair': repeated_repair(),
        'valid_context_quote_disables_quotes': quote_request(), 'repeated_identical_group_pin': repeated_pin(),
        'attribution_reread_route_missing': attribution_reread()},
        'production_files_changed': False, 'provider_calls': 0,
        'limitations': 'Disposable scripted protocol fixtures, not legal passages or semantic quality evidence; bounded audit, not proof of all host paths.'}
    assert frozen == binding(), 'Production changed during read-only audit'
    Path(__file__).with_name('findings.json').write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({'reproduced_findings': list(result['findings']), 'provider_calls': 0}))
