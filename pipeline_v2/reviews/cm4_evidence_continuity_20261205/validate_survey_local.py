"""Check literal prefix preservation on the original query case, offline."""
from hashlib import sha256
import json
from pathlib import Path
from types import SimpleNamespace

from pipeline_v2.experiments.context_manager_v2 import evidence_continuity, citation_navigation
from pipeline_v2.experiments.context_manager_v2.engine import Engine
from pipeline_v2.experiments.context_manager_v2.passage_review import _contains
from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]


def main():
    raw = (ROOT / 'data/task1_train_files_2026/cases/053591.txt').read_bytes()
    digest = sha256(raw).hexdigest()
    engine = Engine.__new__(Engine)
    engine.evidence_continuity_policy = evidence_continuity.POLICY
    engine.harness = SimpleNamespace(identity=SimpleNamespace(query_id='053591.txt', query_source_hash=digest),
        query_paragraphs=citation_navigation.paragraphs(raw))
    engine.store = SimpleNamespace(raw_reader=lambda case: raw)
    primary = [[4178, 4256], [10475, 10691]]
    context = evidence_continuity.survey_prefix_spans(engine, primary)
    assert _contains([3940, 4178], context)
    for left, right in context:
        assert not any(max(left, a) < min(right, b) for a, b in primary)
        assert any(p['span_bytes'][0] <= left < right <= p['span_bytes'][1]
                   for p in engine.harness.query_paragraphs)
    proof = {'status': 'PASS_ORIGINAL_SURVEY_PREFIX', 'query_case_id': '053591.txt',
        'source_hash': digest, 'primary_spans': primary,
        'context': [{'span_bytes': [a, b], 'text': raw[a:b].decode('utf-8'),
                     'text_sha256': sha256(raw[a:b]).hexdigest()} for a, b in context],
        'officer_sentence_preserved': True, 'no_cross_paragraph_union': True,
        'no_primary_overlap': True, 'provider_calls': 0,
        'scope': 'literal prefix helper on original source; full survey projection checked by unit regression',
        'semantic_quality_claim': False}
    write_once(OUT / 'SURVEY_PREFIX_VALIDATION.json', proof)
    print(json.dumps({key: proof[key] for key in ('status', 'officer_sentence_preserved', 'provider_calls')}))


if __name__ == '__main__':
    main()
