"""Replay recorded source decisions locally, then request real missing context."""
from copy import deepcopy
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipeline_v2.agent_harness.contracts import encode
from pipeline_v2.experiments.context_manager_v2 import survey_policy
from pipeline_v2.experiments.context_manager_v2.cli import choose
from pipeline_v2.experiments.context_manager_v2.live import binding
from pipeline_v2.experiments.context_manager_v2.tests.test_context_request_progress import ContextRequestProgressTests


if __name__ == '__main__':
    ContextRequestProgressTests.setUpClass()
    probe = ContextRequestProgressTests()
    with TemporaryDirectory() as directory:
        engine, _, transport = probe.make(directory)
        probe.replay_first_three(engine)
        before = engine.context()
        fourth = engine.prepare(admit=False)
        fourth_spans = [row['span_bytes'] for row in fourth['manifest']['excerpts']]
        assert any(left <= 1899 and right > 1953 for left, right in fourth_spans)
        assert engine.context() == before
        ctx = engine.context()
        ctx.update(mode='query_span', stage='ready', query_span_record=survey_policy.record(engine, [1899,1953]),
                   survey_read_request=[1899,1953], survey_read={})
        engine._runtime.context = deepcopy(ctx)
        tiny = engine.prepare()
        assert tiny['payload']['excerpts'][0]['span_bytes'] == [1899,1953]
        action = json.loads(probe.replies[3]['raw_model_reply'])
        action['args']['paragraph_ref'] = next(iter(tiny['payload']['m6']['a_paragraphs']))
        engine.reply(tiny['request_id'], action)
        engine.execute_pending()
        ctx = engine.context()
        before_exposure = deepcopy(engine._runtime.delivered)
        expanded = engine.prepare(admit=False)
        offered = [row['span_bytes'] for row in expanded['manifest']['excerpts']]
        assert any(left <= 1899 and right > 1953 for left,right in offered)
        assert engine.context() == ctx and engine._runtime.delivered == before_exposure
        frozen_tokens = transport.verify_frozen_request(encode(expanded['payload']),
            expanded['manifest']['schema'], expanded['manifest']['cm_prompt_spec'])[1]
        admitted = engine.prepare()
        assert admitted['payload'] == expanded['payload']
        assert engine._runtime.delivered == before_exposure
        assert engine.inspect()['source_survey']['coverage']['assessed_bytes'] == 1897
        assert not engine.harness.hybrid_search.queries
        report = {'code_binding': binding(), 'source_sha256': engine.harness.identity.query_source_hash,
            'recorded_model_decisions_replayed': 3, 'decisions_are_gold': False,
            'full_historical_ledger_replay': False, 'raw_map_scope': 'fixture with exact historical paragraph 1/2 extents',
            'natural_fourth_source_spans': fourth_spans, 'natural_fourth_input_tokens': fourth['input_tokens'],
            'injected_old_fragment': [1899,1953], 'context_request_decision': action['args']['decision'],
            'expanded_source_spans': offered, 'expanded_frozen_input_tokens': frozen_tokens,
            'requested_span': expanded['manifest']['dispatch_m6']['survey_read']['requested_span'],
            'assessed_bytes_unchanged': 1897, 'unresolved_need_count': sum(
                row['status']=='unresolved' for row in engine.context()['source_gate'].values()),
            'preview_read_only': True, 'admission_matches_preview': True,
            'exposure_unchanged_until_reply': True, 'new_provider_calls': 0,
            'context_requests': engine.context()['survey'].get('context_requests', []),
            'limitations': 'Scripted offline replies and fixture retrieval; not live quality or a full historical replay.'}
    target = Path(__file__).with_name('progress_final.json')
    target.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding='utf-8')
    print(json.dumps({key:report[key] for key in ('natural_fourth_source_spans','natural_fourth_input_tokens',
        'expanded_source_spans','expanded_frozen_input_tokens','assessed_bytes_unchanged','new_provider_calls')}))
