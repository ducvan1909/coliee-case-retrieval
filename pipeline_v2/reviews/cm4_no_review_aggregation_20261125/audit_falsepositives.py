"""Read-only original-source audit of each comparison's first non-gold result."""
from hashlib import sha256
import json
from pathlib import Path

from pipeline_v2.experiments.cm4_no_review.evaluate import freeze
from pipeline_v2.experiments.context_manager_v1.core import write_once

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
RUN = ROOT / 'cache/cm4-no-review-021095-reason-dual-aitestvip1-20261125'
INPUT_FREEZE = ROOT / 'pipeline_v2/reviews/cm4_no_review_20261125/eval-20261125-182822088-freeze.json'
ARTIFACT = OUT / 'run-final'


def read(path):
    return json.loads(path.read_bytes())


def record(raw, case, span):
    start, end = span
    text = raw[start:end].decode('utf-8')
    return {'case_id': case, 'source_sha256': sha256(raw).hexdigest(),
            'span_bytes': [start, end], 'text': text,
            'text_sha256': sha256(raw[start:end]).hexdigest(),
            'start_line': raw[:start].count(b'\n') + 1}


def around(raw, span, padding=800):
    start = raw.rfind(b'\n', 0, max(0, span[0] - padding)) + 1
    end = raw.find(b'\n', min(len(raw), span[1] + padding))
    return [start, len(raw) if end < 0 else end + 1]


def main():
    assert freeze(RUN) == read(INPUT_FREEZE), 'Original frozen run changed'
    config, seal = read(ARTIFACT / 'config.json'), read(ARTIFACT / 'seal.json')
    for name, key in [('config.json', 'config_sha256'), ('rankings.json', 'rankings_sha256')]:
        assert sha256((ARTIFACT / name).read_bytes()).hexdigest() == seal[key]
    metrics = read(ARTIFACT / 'metrics.json')
    assert metrics['seal_sha256'] == sha256((ARTIFACT / 'seal.json').read_bytes()).hexdigest()
    survey = read(RUN / 'survey.json')
    corpus = ROOT / 'data/task1_train_files_2026/cases'
    a_raw = (corpus / survey['query_case']).read_bytes()
    observations = {
        '064690.txt': (
            'Winning B [57] applies the clearly-wrong rule to Prothonotary Tabib and Novopharm. '
            'A context [18] attributes the quoted test to a Federal Court of Appeal source. '
            'The observed passage is a matching rule/application, without a bridge identifying B as that source.'),
        '060567.txt': (
            'Winning B [9] states the same rule and ends with a masked (F.C.A.) citation. '
            'B opening describes Blanchard J reviewing a motion about the Mattel opponent name. '
            'The passage itself cites an appellate source; matching its words does not identify B as that source.'),
        '012856.txt': (
            'B header identifies Federal Court, Teitelbaum J, August 17, 2006. In outer [22], '
            'B agrees with Justice Beaudry and reproduces numbered material whose [12] cites '
            'Justice John M. Evans, [2002] F.C.J. No. 1112 (F.C.A.). A [21] asks for a Federal '
            'Court of Appeal source. The strongest hit is nested authority text, while B own '
            'header identifies a different court/judge. This is concrete quotation/source-identity '
            'confusion for the inspected need, not a whole-A absence proof.'),
    }
    entries = []
    for mode in ('single', 'dual'):
        for method in ('global_max', 'need_rrf'):
            row = metrics['modes'][mode]['methods'][method]['first_false_positive']
            winner = row['winning_hit']
            permit = survey['closure']['permits'][winner['permit_id']]
            decision = permit['decision']
            hit = winner['hit']
            raw = (corpus / row['case_id']).read_bytes()
            assert sha256(raw).hexdigest() == hit['source_hash']
            assert sha256(a_raw).hexdigest() == winner['a_source_hash']
            assert record(a_raw, survey['query_case'], winner['a_primary_span_bytes'])['text'] == decision['proposition']['text']
            assert permit['query_text'] == winner['source_query_text']
            header_end = raw.find(b'\n', min(3000, len(raw)))
            header_end = len(raw) if header_end < 0 else header_end + 1
            entries.append({'mode': mode, 'method': method, 'candidate': row['case_id'],
                'rank': row['rank'], 'aggregate_score': row['score'],
                'contributing_need_groups': len(row['contributions']),
                'audited_winning_permit': winner['permit_id'],
                'winning_group_rank': winner.get('rank'),
                'winning_reranker_score': hit['score'],
                'model_reason': decision['reason'], 'locked_query': permit['query_text'],
                'a_primary': record(a_raw, survey['query_case'], winner['a_primary_span_bytes']),
                'a_nearby': record(a_raw, survey['query_case'], around(a_raw, winner['a_primary_span_bytes'])),
                'b_passage': record(raw, row['case_id'], hit['span_bytes']),
                'b_nearby': record(raw, row['case_id'], around(raw, hit['span_bytes'])),
                'b_opening': record(raw, row['case_id'], [0, header_end]),
                'observations': observations[row['case_id']],
                'status': 'outside_gold; manual local source audit, not new gold or model inference',
                'limit': 'Examined winning passage and bounded context only; no claim that B is absent elsewhere in A.'})
    result = {'query_id': survey['query_case'],
        'selection_policy': 'highest-ranked outside-gold case for each mode/method, fixed before raw inspection',
        'entries': entries, 'unique_cases': sorted({entry['candidate'] for entry in entries}),
        'new_provider_calls': 0, 'original_freeze_verified': True,
        'config_sha256': seal['config_sha256'], 'rankings_sha256': seal['rankings_sha256'],
        'metrics_sha256': sha256((ARTIFACT / 'metrics.json').read_bytes()).hexdigest()}
    write_once(OUT / 'false_positive_audit.json', result)
    assert freeze(RUN) == read(INPUT_FREEZE), 'Original run changed during audit'
    print(json.dumps({'entries': len(entries), 'cases': result['unique_cases'], 'new_provider_calls': 0}))


if __name__ == '__main__':
    main()
