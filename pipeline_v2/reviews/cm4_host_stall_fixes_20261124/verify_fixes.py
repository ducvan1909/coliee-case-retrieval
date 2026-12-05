"""Acceptance counterparts of the five preserved audit failures; no providers."""
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import HarnessError
from pipeline_v2.experiments.context_manager_v2 import source_gate, survey_policy
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.live import binding
from pipeline_v2.experiments.context_manager_v2.tests.test_context_request_runtime import ContextRequestRuntimeTests
from pipeline_v2.experiments.context_manager_v2.tests.test_model_controlled_survey import ModelControlledSurveyTests
from pipeline_v2.experiments.context_manager_v2.tests.test_passage_review import PassageReviewTests, PassageTools
from pipeline_v2.experiments.context_manager_v2.tests.test_source_gate import screen
from pipeline_v2.experiments.context_manager_v2.tests.test_survey_read_fit import SurveyReadFitTests
from pipeline_v2.tests.test_m6_adaptive import source


def h1():
    with TemporaryDirectory() as directory:
        engine, _ = SurveyReadFitTests().make(directory, 'First statement. Second statement.')
        engine.step(ContextRequestRuntimeTests().request)
        def settle(packet):
            segments = packet['payload']['m6']['source_gate_segments']
            refs = [ref for ref,row in segments.items()
                    if row['span_bytes'] in ([0,17],[17,34]) and not row.get('negative_only')]
            return choose(packet, 'assess_source_needs', items=[choose(packet, 'assess_source_need',
                paragraph_ref=segments[ref]['paragraph_ref'], proposition_ref=ref,
                decision='no_search_needed', attribution='court', context_complete=True,
                reason_code='facts', reason='Protocol fixture settles this exact span.')['args'] for ref in refs])
        engine.step(settle)
        ctx = engine.context()
        progress = source_gate.progress(ctx, engine.harness.query_paragraphs)
        assert progress['unresolved_count'] == 0
        parent = next(row for row in ctx['source_gate'].values() if row.get('context_request'))
        assert parent['status'] == 'superseded' and len(parent['replacement_refs']) == 2
        engine.step(lambda p: choose(p, 'complete_source_survey', reason='Fixture target has accepted child decisions.'))
        engine.step(lambda p: choose(p, 'finish_case_review', reason='complete_policy'))
        assert engine.state().final['stop_reason'] == 'complete'
        return {'parent_status': parent['status'], 'replacement_count': 2, 'unresolved_count': 0,
                'final_stop': engine.state().final['stop_reason']}


def h2():
    with TemporaryDirectory() as directory:
        engine, _ = ModelControlledSurveyTests().make(directory)
        engine.loop_guard_mode = 'warn'
        repairs = []
        for _ in range(2):
            packet = engine.prepare()
            single = choose(packet, 'assess_source_need', decision='no_search_needed',
                attribution='court', context_complete=True, reason_code='facts',
                reason='The exact offered span is used for a protocol probe.')
            invalid = choose(packet, 'assess_source_needs', items=[single['args'],single['args']])
            assert Draft202012Validator(packet['manifest']['schema']).is_valid(invalid)
            engine.reply(packet['request_id'], invalid)
            repairs.append(deepcopy(engine.state().last_receipt['cm_tool_repair']))
        assert engine.state().final is None
        assert not engine.context().get('source_gate')
        restored, _ = ModelControlledSurveyTests().make(directory)
        packet = restored.prepare(admit=False)
        names = {row['name'] for row in packet['payload']['available_tools']}
        assert 'assess_source_needs' not in names and 'assess_source_need' in names
        restored.step(lambda p: choose(p, 'assess_source_need', decision='no_search_needed',
            attribution='court', context_complete=True, reason_code='facts',
            reason='Use the single-span fallback for this protocol fixture.'))
        assert any(row['status'] == 'screened' for row in restored.context()['source_gate'].values())
        return {'same_error_receipts': len(repairs), 'batch_removed_after_restart': True,
                'single_fallback_executed': True, 'receipts': repairs}


def h4():
    with TemporaryDirectory() as directory:
        engine, _ = SurveyReadFitTests().make(directory, 'First statement. Second statement.')
        def request(packet):
            action = ContextRequestRuntimeTests().request(packet)
            action['args']['proposition_quote'] = 'First statement.'
            return action
        engine.step(request)
        packet = engine.prepare(admit=False)
        count = sum(branch['properties']['action']['const'] in ('assess_source_need','assess_source_needs')
                    and 'proposition_quote' in str(branch) for branch in packet['manifest']['schema']['anyOf'])
        assert count > 0
        return {'quote_branches_retained': count,
                'selector_resolution': next(iter(engine.context()['source_gate'].values())).get('selector_resolution')}


def h5():
    with TemporaryDirectory() as directory:
        engine, tools = ModelControlledSurveyTests().make(directory)
        engine.step(lambda p: screen(p, tools.a.text))
        engine.step(lambda p: choose(p, 'select_source_group_root'))
        before = engine.context()
        packet = engine.prepare(admit=False)
        assert not any(tool['name'] == 'select_source_group_root' for tool in packet['payload']['available_tools'])
        ctx = deepcopy(before)
        try:
            engine._execute_survey_action(ctx,engine._state(),'select_source_group_root',
                {'source_need_ref':ctx['survey']['group_root']},packet['manifest'],'direct-noop-probe')
        except HarnessError:
            pass
        else:
            raise AssertionError('Identical pin bypass was not rejected')
        assert ctx == before and engine.context() == before
        return {'same_pin_not_offered': True, 'host_bypass_rejected': True, 'state_unchanged': True}


def h3(real_source=False):
    with TemporaryDirectory() as directory:
        fixture, tools = PassageReviewTests(), PassageTools()
        digest = None
        if real_source:
            path = ROOT / 'data/task1_train_files_2026/cases/070847.txt'
            raw = path.read_bytes()
            tools.b = source('B_A', raw.decode('utf-8'))
            digest = sha256(raw).hexdigest()
        engine, _ = fixture.make_engine(directory, tools=tools)
        engine.identity_check_enabled = True
        fixture.start(engine)
        fixture.survey_then_open(engine,'B_A')
        for _ in range(2):
            engine.step(lambda p: choose(p,'read_passage_attribution'))
        engine.step(lambda p: choose(p,'read_candidate_identity'))
        packet = engine.prepare(admit=False)
        assert any(tool['name']=='read_passage_attribution' for tool in packet['payload']['available_tools'])
        before = survey_policy.union(engine._runtime.delivered.get(('B_A',tools.b.source_hash),[]))
        engine.step(lambda p: choose(p,'read_passage_attribution'))
        reopened = engine.prepare(admit=False)
        b_rows = [row for row in reopened['manifest']['excerpts'] if row['case_id']=='B_A']
        assert any(row['span_bytes'][0] >= 900 for row in b_rows)
        for row in b_rows:
            left,right = row['span_bytes']
            assert row['text'] == tools.b.text.encode()[left:right].decode('utf-8')
            assert row['source_hash'] == tools.b.source_hash
        engine.step(lambda p: choose(p,'return_to_candidates',reason='End this offline reread protocol probe.'))
        after = survey_policy.union(engine._runtime.delivered.get(('B_A',tools.b.source_hash),[]))
        assert before == after, 'Reread incorrectly added new historical coverage'
        return {'attribution_reread_offered': True, 'reread_spans': [row['span_bytes'] for row in b_rows],
                'new_source_coverage': False, 'source_sha256': digest or tools.b.source_hash,
                'original_case_bytes': '070847.txt' if real_source else None,
                'scope': 'Raw source/protocol only; scripted A decision and fixture retrieval are not legal quality evidence.'}


if __name__ == '__main__':
    frozen = binding()
    results = {'H1':h1(), 'H2':h2(), 'H4':h4(), 'H5':h5(), 'H3':h3(), 'H3_original_B':h3(True)}
    assert frozen == binding()
    report = {'code_binding':frozen, 'findings_before':'../cm4_host_stall_audit_20261124/findings.json',
              'acceptance':results, 'provider_calls':0,
              'limitations':'Disposable scripted acceptance, not full historical replay or semantic inference.'}
    Path(__file__).with_name('acceptance_final.json').write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps({'accepted':list(results),'provider_calls':0}))
