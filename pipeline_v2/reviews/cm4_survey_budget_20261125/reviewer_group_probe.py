"""Reproduce independent synthetic eight-member paging/restart review."""
from pathlib import Path
from tempfile import TemporaryDirectory
from copy import deepcopy
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.context_manager_v2.tests import test_model_controlled_survey as mf, test_passage_review as pf
from pipeline_v2.tests import test_m4_modal_qwen as tf
from pipeline_v2.tests.test_m6_adaptive import source
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.tests.test_source_gate import screen
from pipeline_v2.agent_harness.contracts import encode
from pipeline_v2.experiments.context_manager_v2.live import binding


def make(root, tools):
    engine, _ = mf.ModelControlledSurveyTests().make(root / 'session', tools)
    transport = tf.ModalQwenTransportTests().build_transport(root,
        lambda: (_ for _ in ()).throw(AssertionError('provider forbidden')))
    transport._count_prompt = lambda prompt: len(prompt.encode()) // 8 + 1
    engine.input_policy = InputPolicy(transport, catalog_profile='compact_catalog_v1',
        instruction_profile='phase_instructions_v1', survey_completion_policy='model_controlled_v1')
    return engine, transport


def canonical(packet, ref):
    return packet['manifest']['wire_aliases'].get(ref, ref)


def wire(packet, ref):
    return next((key for key, value in packet['manifest']['wire_aliases'].items() if value == ref), ref)


if __name__ == '__main__':
    with TemporaryDirectory() as d:
        root, tools = Path(d), pf.PassageTools()
        texts = [f'The Court relied on the notice authority for point {i}.' for i in range(8)]
        tools.a = source('A', '\n'.join(texts))
        position, paragraphs = 0, []
        for index, text in enumerate(texts):
            paragraphs.append({'handle': f'p{index:06}', 'span_bytes': [position, position + len(text.encode())]})
            position += len(text.encode()) + 1
        tools.query_paragraphs = tuple(paragraphs)
        engine, transport = make(root, tools)
        for _ in texts:
            engine.step(lambda packet: screen(packet, 'unused'))
        assert len(engine.context()['source_gate']) == 8
        packet = engine.prepare(admit=False)
        root_ref = canonical(packet, next(iter(packet['payload']['m6']['survey_browser']['needs']['items'])))
        engine.step(lambda packet: choose(packet, 'select_source_group_root', source_need_ref=wire(packet, root_ref)))
        for page in (0, 5):
            packet = engine.prepare(admit=False)
            if packet['payload']['m6']['survey_browser']['needs']['offset'] != page:
                target = packet['payload']['m6']['survey_browser']['needs']['pages'][0]
                engine.step(lambda packet: choose(packet, 'show_survey_page', page_ref=target))
            for _ in range(8):
                packet = engine.prepare(admit=False)
                branch = next((item for item in packet['manifest']['schema']['anyOf']
                    if item['properties']['action']['const'] == 'group_source_needs'), None)
                if branch is None:
                    break
                refs = branch['properties']['args']['properties']['source_need_refs']['items']['enum']
                others = [ref for ref in refs if canonical(packet, ref) != root_ref]
                if not others:
                    break
                engine.step(lambda packet, refs=[wire(packet, root_ref), *others[:2]]: choose(packet,
                    'group_source_needs', source_need_refs=refs,
                    reason='Scripted protocol fixture confirms one source authority.'))
        assert len(engine.context()['source_gate'][root_ref]['group_members']) == 8
        packet = engine.prepare(admit=False)
        assert packet['payload']['m6']['survey_browser']['needs']['selected_group_root']['member_count'] == 8
        coverage, revision = engine.inspect()['source_survey']['coverage'], engine.context()['survey']['revision']
        engine.step(lambda packet: choose(packet, 'show_source_need_details',
            source_need_ref=wire(packet, root_ref), member_offset=5))
        packet = engine.prepare(admit=False)
        detail = packet['payload']['m6']['survey_browser']['need_details']
        assert detail['member_count'] == 8 and len(detail['members']) == 3
        assert all(row.get('read_ref') for row in detail['members'].values())
        assert engine.context()['survey']['revision'] == revision
        assert engine.inspect()['source_survey']['coverage'] == coverage
        state, events = deepcopy(engine.context()), engine.events()
        assert engine.prepare(admit=False)['payload'] == packet['payload'] and engine.events() == events
        restarted, transport = make(root, tools)
        assert restarted.context() == state
        restored = restarted.prepare(admit=False)
        assert restored['payload'] == packet['payload']
        transport.verify_frozen_request(encode(restored['payload']), restored['manifest']['schema'],
                                        restored['manifest']['cm_prompt_spec'])
        ref = next(iter(restored['payload']['m6']['survey_browser']['need_details']['members'].values()))['read_ref']
        restarted.step(lambda packet: choose(packet, 'read_survey_region', region_ref=ref))
        restored = restarted.prepare(admit=False)
        assert 'need_details' not in restarted.context()['survey']
        row = restored['manifest']['excerpts'][0]
        start, end = row['span_bytes']
        assert row['text'] == tools.a.text.encode()[start:end].decode()
        receipt = {'code_binding': binding(), 'status': 'passed', 'group_members': 8,
            'visible_detail_members': 3, 'cross_page_root_and_read_routes': True,
            'preview_read_only': True, 'restart_exact': True, 'frozen_body_verified': True,
            'source_slice_verified': True, 'detail_expires_after_read': True, 'provider_requests': 0,
            'limitations': 'Synthetic protocol decisions/source/retrieval and fixture token counter; not semantic grouping or live quality.'}
    Path(__file__).with_name('reviewer_group.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
    print(json.dumps({key: value for key, value in receipt.items() if key != 'code_binding'}))
