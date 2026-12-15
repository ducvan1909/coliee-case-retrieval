"""Read-only historical M2b.1 replay. Requires the existing local audit and E1 assets."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

MAIN = Path('E:/Git/coliee-case-retrieval')
ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(MAIN / 'pipeline_v2/reviews/cm4_single_review_audit_20261215/SCRIPTS'))
from audit_common import QwenTokenCounter, PRIORITY_E1_CASES, load_json, encode_compact, ASSET_SHA256
from pipeline_v2.experiments.context_manager_v2.model_view import deduplicate_candidate_text, expand_candidate_text
from pipeline_v2.experiments.context_manager_v2.action_contract import visible_refs

DELIMITER = '\n\nM4 payload (JSON):\n'


def replay():
    counter = QwenTokenCounter()
    total = Counter()
    reasons = Counter()
    named = {}
    rows = []
    started_cpu, started_wall = time.process_time(), time.perf_counter()
    for case in PRIORITY_E1_CASES:
        native = case.case_dir / 'work/native'
        for path in sorted((native / 'openrouter_requests').glob('*/attempt.json')):
            attempt = load_json(path)
            messages = attempt['body']['messages']
            index = next(i for i, m in enumerate(messages) if DELIMITER in m.get('content', ''))
            prefix, payload_text = messages[index]['content'].split(DELIMITER, 1)
            wire = json.loads(payload_text)
            assert encode_compact(wire) == payload_text, 'Historical serialization mismatch'
            request_id = attempt.get('request_id', path.parent.name)
            manifest = load_json(native / 'session/manifests' / (request_id + '.json'))
            canonical, aliases = manifest['excerpts'], manifest.get('wire_aliases', {})
            context = wire.get('m6', {}).get('cm_context', {})
            review = context.get('mode') in ('assessment', 'identity_check')
            before = counter.count_messages(messages)
            packed = deduplicate_candidate_text(wire, canonical, aliases)
            assert expand_candidate_text(packed, canonical, aliases) == wire, request_id
            assert visible_refs(packed, canonical, aliases) == visible_refs(wire, canonical, aliases), request_id
            proposal = packed is not wire
            changed = deepcopy(messages)
            changed[index]['content'] = prefix + DELIMITER + encode_compact(packed)
            proposed = counter.count_messages(changed) if proposal else before
            selected = proposal and proposed < before
            after = proposed if selected else before
            total.update(attempts=1, review_attempts=int(review), opportunities=int(proposal), selected=int(selected),
                         tokens_before=before, tokens_after=after,
                         review_tokens_before=before if review else 0, review_tokens_after=after if review else 0,
                         eligible_tokens_before=before if proposal else 0, eligible_tokens_after=after if proposal else 0,
                         selected_tokens_before=before if selected else 0, selected_tokens_after=after if selected else 0)
            reasons['selected' if selected else ('no_net_gain' if proposal else 'no_safe_overlap_or_not_review')] += 1
            if proposal:
                descriptor = {'candidate_text_guidance': packed['candidate_text_guidance'],
                    'candidate_text_blocks': {k: {f: v for f, v in b.items() if f != 'text'}
                                              for k, b in packed['candidate_text_blocks'].items()},
                    'text_block_assignments': [r.get('text_block') for r in packed['excerpts'] if 'text_block' in r]}
                total['proposed_descriptor_standalone_tokens'] += counter.count_raw_text(encode_compact(descriptor))
                if selected:
                    total['selected_descriptor_standalone_tokens'] += counter.count_raw_text(encode_compact(descriptor))
            pair = (case.query_id, context.get('candidate_id'))
            if pair in (('053591.txt', '030760.txt'), ('053591.txt', '086229.txt'),
                        ('053591.txt', '045501.txt'), ('024310.txt', '064454.txt')) and review:
                value = named.setdefault(' / '.join(pair), Counter())
                value.update(attempts=1, opportunities=int(proposal), selected=int(selected), before=before, after=after)
            rows.append({'request_id': request_id, 'attempt': path.parent.name,
                         'run': case.run_name, 'wire_sha256': sha256(payload_text.encode()).hexdigest(),
                         'proposed_sha256': sha256(encode_compact(packed).encode()).hexdigest(),
                         'schema_sha256': manifest.get('schema_sha256'), 'before': before,
                         'proposed': proposed, 'after': after, 'selected': selected})
    return {'kind': 'REPLAYED historical fixed-window representation; no provider calls',
            'assets': ASSET_SHA256, 'totals': dict(total), 'decisions': dict(reasons),
            'named_pairs': {k: dict(v) for k, v in named.items()},
            'cpu_seconds': time.process_time() - started_cpu, 'wall_seconds': time.perf_counter() - started_wall,
            'audit_rows_sha256': sha256(encode_compact(rows).encode()).hexdigest(),
            'scope': 'All physical attempts, including failed/retry attempts; unchanged schema/messages outside payload',
            'descriptor_metric': 'Standalone JSON token count of introduced metadata/guidance without literal text; nonadditive',
            'requests_saved': 0, 'new_provider_requests': 0, 'new_helper_requests': 0}


if __name__ == '__main__':
    print(json.dumps(replay(), indent=2))
