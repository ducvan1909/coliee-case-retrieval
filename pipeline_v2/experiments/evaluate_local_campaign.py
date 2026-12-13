"""Read a sealed ten-query-case campaign and evaluate its predictions offline."""
import argparse
from functools import lru_cache
from hashlib import sha256
import json
from pathlib import Path
import re

from pipeline_v2.agent_harness.ledger import Ledger
from pipeline_v2.experiments.cm4_local_runtime import campaign
from pipeline_v2.experiments.cm4_local_runtime.case_artifacts import resolve_case
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.experiments.cm4_modal_runtime.evaluation import LABELS
from pipeline_v2.experiments.context_manager_v2 import citation_contract
from pipeline_v2.experiments.context_manager_v2.evidence import EvidenceStore


def case_ids(values):
    if not isinstance(values, list):
        raise ValueError('Expected a list of candidate case IDs')
    if not all(isinstance(x, str) and re.fullmatch(r'[0-9]{6}(?:\.txt)?', x) for x in values):
        raise ValueError('Invalid candidate case ID')
    return {x.removesuffix('.txt') + '.txt' for x in values}


def metrics(tp, fp, fn):
    return {'tp': tp, 'fp': fp, 'fn': fn,
            'precision': tp / (tp + fp) if tp + fp else 0.0,
            'recall': tp / (tp + fn) if tp + fn else 0.0,
            'f1': 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0}


def verify_positive_edges(context, state, query_id, sources, source_hash):
    @lru_cache(maxsize=32)
    def raw(case_id):
        if not re.fullmatch(r'[0-9]{6}\.txt', case_id):
            raise ValueError('Invalid source case ID')
        return (sources / case_id).read_bytes()

    store = EvidenceStore(raw)
    catalog = state.get('source_catalog', {})
    delivered = set(state.get('delivered_source_refs', []))
    for edge in citation_contract.decisions(context):
        if edge['citation_relation'] != 'cites_B':
            continue
        candidate = edge['candidate_id']
        if (candidate == query_id or edge.get('target_status') != 'bound'
                or not edge.get('a_refs') or not edge.get('identity_refs')):
            raise ValueError('Positive citation requires a bound target and evidence for both cases')
        for field, owner in (('a_refs', query_id), ('identity_refs', candidate), ('b_refs', candidate)):
            for ref in edge[field]:
                record = catalog.get(ref)
                if (not record or ref not in delivered or record.get('case_id') != owner
                        or (owner == query_id and record.get('source_hash') != source_hash)):
                    raise ValueError('Citation evidence is missing or belongs to a different case')
                store.verify(record)


def evaluate(directory, labels):
    directory = Path(directory).resolve()
    manifest = storage.read(directory / 'CAMPAIGN.json')
    expected = [(qid, f'cases/{i:02d}-{Path(qid).stem}') for i, qid in enumerate(campaign.LOCKED_TEN, 1)]
    if (manifest.get('version') != campaign.VERSION or manifest.get('scope') != 'full_case_v1'
            or [(r['query_id'], r['run_relative']) for r in manifest['cases']] != expected):
        raise ValueError('Expected the locked full-case campaign')
    ready = storage.read(directory / 'READY.json')
    manifest_hash = storage.digest(directory / 'CAMPAIGN.json')
    if ready['campaign_sha256'] != manifest_hash:
        raise ValueError('READY is bound to a different campaign')
    return _evaluate_cases(directory, labels, manifest, ready, manifest_hash, expected)


def evaluate_run(directory, labels):
    from pipeline_v2.experiments.cm4_local_runtime import train_run
    directory = Path(directory).resolve()
    manifest = train_run.read_run(directory)
    ready = {'case_plans': {}}
    for row in manifest['cases']:
        path = resolve_case(directory, row, manifest).path('PLAN.json', required=False)
        if path.exists():
            storage.read(path)
            ready['case_plans'][row['query_id']] = storage.digest(path)
    expected = [(row['query_id'], row['run_relative']) for row in manifest['cases']]
    return _evaluate_cases(directory, labels, manifest, ready, storage.digest(directory / 'RUN.json'), expected, allow_unprepared=True)


def _evaluate_cases(directory, labels, manifest, ready, manifest_hash, expected, *, allow_unprepared=False):
    raw = Path(labels).read_bytes() if Path(labels).is_file() else None
    gold = json.loads(raw) if raw is not None else {}
    if not isinstance(gold, dict):
        raise ValueError('Expected a mapping from query case IDs to candidate case labels')
    gold_by_query = {}
    for qid, _ in expected:
        for key in (qid, qid.removesuffix('.txt')):
            if key in gold:
                ids = case_ids(gold[key])
                if qid in gold_by_query and ids != gold_by_query[qid]:
                    raise ValueError('Conflicting labels for query case: ' + qid)
                gold_by_query[qid] = ids
    rows = []
    for row in manifest['cases']:
        qid = row['query_id']
        resolved = resolve_case(directory, row, manifest)
        plan_path = resolved.path('PLAN.json', required=False)
        if allow_unprepared and not plan_path.exists():
            rows.append({'query_id': qid, 'status': 'NOT_STARTED',
                         'gold_available': qid in gold_by_query, 'metrics': None})
            continue
        plan = resolved.read_json('PLAN.json')
        if (plan['query_id'] != qid or plan['source_sha256'] != row['source_sha256']
                or ready['case_plans'][qid] != storage.digest(plan_path)):
            raise ValueError('Unbound query case plan: ' + qid)
        result = campaign._result(directory, row)
        summary = campaign.summarize_case(row, result)
        record = {'query_id': qid, 'status': summary['status'], 'gold_available': qid in gold_by_query, 'metrics': None}
        rows.append(record)
        if result is None:
            continue
        record['result_sha256'] = storage.digest(resolved.path('RESULT.json'))
        if summary['status'] not in ('COMPLETE', 'ACCEPTED_PARTIAL'):
            continue
        state = result['state']
        final = state.get('final') or state
        citation = citation_contract.reduce(result['context'])
        if (any(final.get(k) != v for k, v in citation.items())
                or state['prediction'] != citation['prediction']
                or final.get('fallback') is not False):
            raise ValueError('Final prediction differs from accepted citation decisions: ' + qid)
        sources = Path(manifest['root']) / 'data/task1_train_files_2026/cases'
        verify_positive_edges(result['context'], state, qid, sources, plan['source_sha256'])
        predicted = case_ids(citation['prediction'])
        record.update(prediction=sorted(predicted), semantic_review_status=final['semantic_review_status'],
                      unresolved_citation_decisions=citation['unresolved_citation_decisions'])
        if qid not in gold_by_query:
            continue
        truth = gold_by_query[qid]
        events = Ledger(resolved.path('work/native/session/events.sqlite3', required=resolved.reference is not None).parent).read()
        record['shortlist_recall'] = None
        if events:
            native_plan = events[0]['config']['cm23']['run_binding']['local_plan']
            if native_plan != plan:
                raise ValueError('Retrieval ledger belongs to a different plan: ' + qid)
            from pipeline_v2.experiments.context_manager_v2.query_review import queries
            retrieved = {case for query in queries(events, result['context']).values()
                         for case in query['candidate_ids']}
            record['shortlist_size'] = len(retrieved)
            record['shortlist_gold_hits'] = len(retrieved & truth)
            if truth:
                record['shortlist_recall'] = len(retrieved & truth) / len(truth)
        record.update(metrics=metrics(len(predicted & truth), len(predicted - truth), len(truth - predicted)),
                      false_positives=sorted(predicted - truth), false_negatives=sorted(truth - predicted))
    scored = [r['metrics'] for r in rows if r['metrics'] is not None]
    return {'campaign_sha256': manifest_hash, 'labels_sha256': sha256(raw).hexdigest() if raw is not None else None,
            'gold_available': len(gold_by_query) == len(expected), 'cases': rows, 'scored_cases': len(scored),
            'selected_cases': len(rows), 'gold_cases': len(gold_by_query),
            'complete_cases': sum(r['status'] == 'COMPLETE' for r in rows),
            'unfinished_cases': sum(r['status'] not in ('COMPLETE', 'ACCEPTED_PARTIAL') for r in rows),
            'accepted_partial_cases': sum(r['status'] == 'ACCEPTED_PARTIAL' for r in rows),
            'campaign_micro': metrics(*(sum(m[k] for m in scored) for k in ('tp', 'fp', 'fn')))
                              if len(scored) == len(rows) else None}


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--campaign-dir', required=True, type=Path)
    parser.add_argument('--labels', type=Path, default=Path(LABELS))
    options = parser.parse_args()
    print(json.dumps(evaluate(options.campaign_dir, options.labels), indent=2))
