"""Independent review reproduction: wire clipping cannot permit a duplicate quote."""
from pathlib import Path
from tempfile import TemporaryDirectory
import json
import sys

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.context_manager_v2.tests.test_survey_budget_projection import SurveyBudgetIntegrationTests
from pipeline_v2.experiments.context_manager_v2.tests.test_source_gate import screen
from pipeline_v2.experiments.context_manager_v2.tests.test_context_request_runtime import ContextRequestRuntimeTests
from pipeline_v2.experiments.context_manager_v2 import source_gate
from pipeline_v2.experiments.context_manager_v2.live import binding


if __name__ == '__main__':
    with TemporaryDirectory() as d:
        text = 'The Court required notice before the hearing. The parties disputed the proper authority.'
        engine, tools, transport = SurveyBudgetIntegrationTests().make(Path(d), text)
        engine.step(lambda packet: screen(packet, 'unused'))
        accepted = next(iter(engine.context()['source_gate'].values()))['proposition']
        engine.step(ContextRequestRuntimeTests().request)
        packet = engine.prepare(admit=False)
        manifest = packet['manifest']
        rows, m6 = manifest['excerpts'], manifest['dispatch_m6']
        assert rows[0]['text'] == text
        assert m6['settled_source_spans'] == [accepted['span_bytes']]
        canonical = {'query_id': 'A', 'query_source_hash': tools.a.source_hash, 'excerpts': rows,
            'current_payload_source_refs': [row['ref'] for row in rows], 'm6': m6}
        args = {'paragraph_ref': next(iter(m6['a_paragraphs'])), 'decision': 'search_needed',
            'proposition_quote': accepted['text'], 'attribution': 'court',
            'reason_code': 'authority_reference', 'reason': 'Scripted duplicate protocol probe.',
            'context_complete': True}
        result = source_gate.evaluate_bound(canonical, args, tools.query_paragraphs)
        assert result['validation_message'] == 'This exact source span has already been processed; select another span.'
        receipt = {'code_binding': binding(), 'status': 'passed',
            'canonical_settled_spans': m6['settled_source_spans'], 'full_paragraph_reread': True,
            'duplicate_quote_rejected': True, 'provider_requests': 0,
            'limitations': 'Synthetic protocol text, fixture transport/token counter; not legal quality or original-source measurement.'}
    Path(__file__).with_name('reviewer_duplicate.json').write_text(json.dumps(receipt, indent=2), encoding='utf-8')
    print(json.dumps({key: value for key, value in receipt.items() if key != 'code_binding'}))
