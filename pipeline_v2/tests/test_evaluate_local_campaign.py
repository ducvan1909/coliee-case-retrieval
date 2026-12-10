"""Independent offline campaign evaluation regression checks."""
from hashlib import sha256
import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest

from pipeline_v2.agent_harness.contracts import HarnessError, SourceExcerpt
from pipeline_v2.experiments import evaluate_local_campaign as evaluator
from pipeline_v2.experiments.cm4_local_runtime import campaign
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.experiments.context_manager_v2 import citation_contract


class EvaluateLocalCampaignTests(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.directory = Path(self.temp.name) / 'campaign'
        self.corpus = Path(self.temp.name) / 'data/task1_train_files_2026/cases'
        self.corpus.mkdir(parents=True)
        self.labels = Path(self.temp.name) / 'gold.json'
        self.gold = {qid: ['000001', '000003.txt'] for qid in campaign.LOCKED_TEN}
        self.labels.write_text(json.dumps(self.gold), encoding='utf-8')

    def fixture(self, *, partial=False, prediction=('000001.txt', '000002.txt'), mutate=None, terminal=True):
        cases, plans = [], {}
        for index, qid in enumerate(campaign.LOCKED_TEN, 1):
            relative = f'cases/{index:02d}-{Path(qid).stem}'
            query_text = 'Query case refers to a source.'
            query_digest = sha256(query_text.encode()).hexdigest()
            (self.corpus / qid).write_bytes(query_text.encode())
            query_record = SourceExcerpt(qid, query_digest, (0, len(query_text)),
                                         query_text, query_digest).to_record()
            catalog = {query_record['ref']: query_record}
            edges = {}
            for candidate in prediction:
                text = 'Candidate case source identity and legal rule.'
                digest = sha256(text.encode()).hexdigest()
                (self.corpus / candidate).write_bytes(text.encode())
                record = SourceExcerpt(candidate, digest, (0, len(text)), text, digest).to_record()
                catalog[record['ref']] = record
                edges[candidate] = {
                    'contract_version': citation_contract.VERSION, 'status': 'final',
                    'citation_relation': 'cites_B', 'candidate_id': candidate, 'target_status': 'bound',
                    'a_refs': [query_record['ref']], 'identity_refs': [record['ref']],
                    'b_refs': [record['ref']], 'source_binding': {
                        'query_source_hash': query_digest, 'candidate_source_hash': digest},
                }
            row = {'query_id': qid, 'run_relative': relative, 'source_sha256': query_digest}
            cases.append(row)
            plan = {'query_id': qid, 'source_sha256': query_digest}
            case_dir = self.directory / relative
            storage.write(case_dir / 'PLAN.json', plan)
            plans[qid] = storage.digest(case_dir / 'PLAN.json')
            if not terminal:
                continue
            context = {'citation_edges': edges}
            citation = citation_contract.reduce(context)
            final = {**citation, 'fallback': False, 'semantic_review_status': 'resolved',
                     'stop_reason': 'partial' if partial else 'complete',
                     'review_status': 'partial_deferred_searches' if partial else 'complete'}
            result = {'context': context, 'state': {
                'config': {'cm23': {'run_binding': {'local_plan': plan}}},
                'workflow_complete': not partial, 'survey_scope': 'full',
                **final, 'source_catalog': catalog,
                'delivered_source_refs': list(catalog)}}
            if mutate is not None:
                mutate(result)
            storage.write(case_dir / 'RESULT.json', result)
        manifest = {'version': campaign.VERSION, 'scope': 'full_case_v1', 'cases': cases,
                    'root': self.temp.name}
        storage.write(self.directory / 'CAMPAIGN.json', manifest)
        storage.write(self.directory / 'READY.json', {
            'campaign_sha256': storage.digest(self.directory / 'CAMPAIGN.json'), 'case_plans': plans})

    def test_complete_micro_counts_and_id_normalization(self):
        self.fixture()
        report = evaluator.evaluate(self.directory, self.labels)
        self.assertEqual(report['scored_cases'], 10)
        self.assertEqual(report['campaign_micro'], evaluator.metrics(10, 10, 10))
        self.assertEqual(report['cases'][0]['false_positives'], ['000002.txt'])
        self.assertEqual(report['cases'][0]['false_negatives'], ['000003.txt'])

    def test_accepted_partial_retains_partial_status(self):
        self.fixture(partial=True)
        report = evaluator.evaluate(self.directory, self.labels)
        self.assertEqual(report['accepted_partial_cases'], 10)
        self.assertEqual(report['cases'][0]['status'], 'ACCEPTED_PARTIAL')

    def test_no_terminal_results_preserves_denominator(self):
        self.fixture(terminal=False)
        report = evaluator.evaluate(self.directory, self.labels)
        self.assertEqual(len(report['cases']), 10)
        self.assertEqual(report['scored_cases'], 0)
        self.assertIsNone(report['campaign_micro'])

    def test_missing_gold_keeps_metrics_unknown(self):
        self.fixture()
        report = evaluator.evaluate(self.directory, self.labels.with_name('absent.json'))
        self.assertFalse(report['gold_available'])
        self.assertEqual(report['scored_cases'], 0)
        self.assertIsNone(report['campaign_micro'])

    def test_result_prediction_disagreement_rejected(self):
        self.fixture(mutate=lambda result: result['state'].update(prediction=['000003.txt']))
        with self.assertRaises(ValueError):
            evaluator.evaluate(self.directory, self.labels)

    def test_modified_result_bytes_rejected(self):
        self.fixture()
        path = next(self.directory.glob('cases/*/RESULT.json'))
        path.write_bytes(path.read_bytes() + b' ')
        with self.assertRaises(HarnessError):
            evaluator.evaluate(self.directory, self.labels)

    def test_invalid_gold_id_rejected(self):
        self.fixture()
        self.gold[campaign.LOCKED_TEN[0]] = ['bad-id']
        self.labels.write_text(json.dumps(self.gold), encoding='utf-8')
        with self.assertRaises(ValueError):
            evaluator.evaluate(self.directory, self.labels)

    def test_changed_corpus_bytes_rejected(self):
        self.fixture()
        (self.corpus / '000001.txt').write_bytes(b'Changed candidate case source.')
        with self.assertRaises((ValueError, HarnessError)):
            evaluator.evaluate(self.directory, self.labels)

    def test_undelivered_positive_evidence_rejected(self):
        self.fixture(mutate=lambda result: result['state'].update(delivered_source_refs=[]))
        with self.assertRaises((ValueError, HarnessError)):
            evaluator.evaluate(self.directory, self.labels)

    def test_positive_edge_without_evidence_rejected(self):
        def remove_refs(result):
            for edge in result['context']['citation_edges'].values():
                edge['a_refs'] = []
                edge['identity_refs'] = []
        self.fixture(mutate=remove_refs)
        with self.assertRaises((ValueError, HarnessError)):
            evaluator.evaluate(self.directory, self.labels)


if __name__ == '__main__':
    unittest.main()
