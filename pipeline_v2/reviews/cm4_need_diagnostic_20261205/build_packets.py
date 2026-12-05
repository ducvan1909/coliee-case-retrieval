"""Build source-grounded diagnostic packets locally, with no provider calls."""
from hashlib import sha256
import json
from pathlib import Path

from pipeline_v2.experiments.context_manager_v2 import source_gate

ROOT = Path(__file__).resolve().parents[3]
OUT = Path(__file__).resolve().parent
AUDIT = ROOT / 'pipeline_v2/reviews/cm4_source_authority_audit_20261205/findings.json'
SOURCE = 'data/task1_train_files_2026/cases/053591.txt'


def build():
    raw = (ROOT / SOURCE).read_bytes()
    audit = json.loads(AUDIT.read_bytes())
    if sha256(raw).hexdigest() != audit['source_hash']:
        raise ValueError('Query case differs from audited source')
    packets = []
    for name in ('N03', 'N10', 'N13', 'N15'):
        row = next(r for r in audit['findings'] if r['audit_id'] == name)
        actual = row['actual_rendered_input']
        original = [r['span_bytes'] for r in actual['excerpts_delivered']]
        expanded = list(original)
        full = row['source_a']['paragraph_span_bytes']
        if full not in expanded:
            expanded.append(full)
        merged = []
        for left, right in sorted(expanded):
            if merged and left <= merged[-1][1]:
                merged[-1][1] = max(merged[-1][1], right)
            else:
                merged.append([left, right])
        expanded = merged
        refs = {}

        def add(span):
            key = tuple(span)
            refs.setdefault(key, f'span-{span[0]}-{span[1]}')
            return refs[key]

        def choices(spans):
            excerpts, paragraphs = [], {}
            for i, span in enumerate(spans):
                ref = f'excerpt-{i}'
                excerpts.append({'ref': ref, 'case_id': '053591.txt',
                                 'source_hash': audit['source_hash'], 'span_bytes': span,
                                 'text': raw[span[0]:span[1]].decode('utf-8')})
                paragraphs[ref] = {'source_ref': ref, 'span_bytes': span}
            payload = {'excerpts': excerpts, 'm6': {'a_paragraphs': paragraphs},
                       'query_id': '053591.txt', 'query_source_hash': audit['source_hash'],
                       'current_payload_source_refs': [r['ref'] for r in excerpts]}
            generated = source_gate.segments(payload)
            spans_out = {tuple(r['span_bytes']) for r in generated.values()}
            spans_out.update(tuple(s) for s in spans)
            return [{'id': add(list(s)), 'span_bytes': list(s),
                     'roles': ['proposition', 'citation', 'attribution', 'group_member']}
                    for s in sorted(spans_out)]

        original_choices = choices(original)
        expanded_choices = choices(expanded)
        main = row['source_a']['main_proposition_span_bytes']
        supports = []
        if name == 'N10':
            # One conservative reviewer hypothesis; do not infer the masked names
            # or force two independent citation targets from the nested syntax.
            start = raw.index(b'the officer applied', full[0], full[1])
            end = raw.index(b' and that the degree', start, full[1])
            main = [start, end]
            citation = [raw.index(b'<FRAGMENT_SUPPRESSED>', end, full[1]), full[1]]
            supports = [(citation, 'citation')]
        elif name == 'N13':
            supports = [([8591, 8765], 'attribution'), ([8868, 9212], 'citation'),
                        ([9774, 9918], 'citation')]
        elif name == 'N15':
            main = [10693, 10892]
            supports = [([10475, 10693], 'attribution')]
        # Diagnostic literal subspans are offered symmetrically wherever visible.
        # This is not a replay of the historical selector catalog.
        for selected, _role in [(main, 'proposition'), *supports]:
            for visible, offered in [(original, original_choices), (expanded, expanded_choices)]:
                if any(a <= selected[0] < selected[1] <= b for a, b in visible):
                    choice = {'id': add(selected), 'span_bytes': selected,
                              'roles': ['proposition', 'citation', 'attribution', 'group_member']}
                    if choice not in offered:
                        offered.append(choice)
        notes = {
            'N03': 'Clearer control: correctness standard for questions of natural justice, fairness and the hardship test. Do not infer suppressed case names.',
            'N10': 'Party submission about hardship; retain both visible reporters without asserting that they identify two independent targets. Narrow legal-test span is one reviewer hypothesis; the full hardship formulation is an acceptable alternative. Retrieval IDs are historical scoring aids, not span-level gold.',
            'N13': 'Distinguish PRRA risk from humanitarian hardship; outer Lagace citation and nested 2007 reporter must remain distinguishable. Above references need preceding context. Grouping and exact target remain reviewable.',
            'N15': 'Decary is the outer quoted speaker; Suresh and Baker occur inside the quotation. Do not equate inner mention with the outer source. Source name is suppressed and exact target remains unresolved.',
        }[name]
        reference = {'proposition_ref': add(main),
                     'supports': [{'ref': add(s), 'role': role} for s, role in supports],
                     'search_queries': [raw[main[0]:main[1]].decode('utf-8'),
                                        raw[full[0]:full[1]].decode('utf-8')],
                     'review_status': 'reviewed', 'notes': notes}
        packets.append({'id': name, 'query_case_id': '053591.txt', 'source_path': SOURCE,
                        'task_scope': {'span_bytes': full, 'paragraph_label': row['source_a']['paragraph_num']},
                        'source_sha256': audit['source_hash'], 'original_spans': original,
                        'expanded_spans': expanded, 'original_choices': original_choices,
                        'expanded_choices': expanded_choices, 'reference': reference,
                        'target_case_ids': ['009880.txt', '036378.txt'] if name == 'N10' else [],
                        'provenance': {'audit_path': AUDIT.relative_to(ROOT).as_posix(),
                                       'audit_sha256': sha256(AUDIT.read_bytes()).hexdigest(),
                                       'historical_manifest': row['artifacts']['manifest'],
                                       'historical_manifest_sha256': sha256((ROOT / row['artifacts']['manifest']).read_bytes()).hexdigest(),
                                       'selector_policy': 'current_sentence_segments_plus_literal_diagnostic_spans',
                                       'native_replay': False,
                                       'reference_kind': 'assistant_reviewed_diagnostic_hypothesis_not_gold'}})
    OUT.mkdir(parents=True, exist_ok=True)
    path = OUT / 'packets.json'
    encoded = (json.dumps(packets, ensure_ascii=False, indent=2) + '\n').encode('utf-8')
    if path.exists() and path.read_bytes() != encoded:
        raise ValueError('Existing packets differ; use a new version instead of overwriting')
    path.write_bytes(encoded)
    print(json.dumps({'packets': len(packets), 'sha256': sha256(encoded).hexdigest(),
                      'provider_calls': 0}))


if __name__ == '__main__':
    build()
