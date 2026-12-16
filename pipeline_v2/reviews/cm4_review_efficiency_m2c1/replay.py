"""Read-only fixed-window M2c.1 replay against exact ac2bca2 prompt profiles."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
from itertools import product
import json
from pathlib import Path
import subprocess
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
MAIN = Path('E:/Git/coliee-case-retrieval')
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(MAIN / 'pipeline_v2/reviews/cm4_single_review_audit_20261215/SCRIPTS'))
from audit_common import QwenTokenCounter, PRIORITY_E1_CASES, load_json, encode_compact, ASSET_SHA256
from pipeline_v2.experiments.context_manager_v2 import prompt_profiles, citation_contract, source_gate
from pipeline_v2.experiments.context_manager_v2.input_compaction import compact_review_instructions
from pipeline_v2.experiments.context_manager_v2.model_view import deduplicate_candidate_text, expand_candidate_text
from pipeline_v2.experiments.context_manager_v2.action_contract import visible_refs

BASE = 'ac2bca2f685608e2e6273e93a67aa4ed6f384cfc'
DELIMITER = '\n\nM4 payload (JSON):\n'
PHASES = ('candidate_review', 'identity_only', 'candidate_list')


def template_pairs():
    source = subprocess.check_output(['git', 'show', BASE + ':pipeline_v2/experiments/context_manager_v2/prompt_profiles.py'])
    namespace = {'__name__': 'frozen_m2c1_base', '__package__': prompt_profiles.__package__}
    exec(compile(source, '<ac2bca2-prompt-profiles>', 'exec'), namespace)
    pairs = {p: {} for p in PHASES}
    for survey, contract, citation, query_contract, decision in product(
            ('full_coverage', 'model_controlled_v1'), citation_contract.CONTRACTS,
            ('citation_v1', 'citation_v2'), source_gate.QUERY_CONTRACTS,
            ('legacy_v1', 'source_need_decision_v1')):
        args = (survey, contract, citation, query_contract, decision)
        try:
            old = namespace['registry'](*args)
            new = prompt_profiles.registry(*args)
        except Exception as exc:
            if isinstance(exc, (ValueError,)) or type(exc).__name__ == 'HarnessError':
                continue
            raise
        for phase in PHASES:
            before, after = old['templates'][phase], new['templates'][phase]
            previous = pairs[phase].setdefault(before, after)
            assert previous == after, 'Ambiguous historical instruction mapping'
    return pairs


def replay():
    counter, mappings = QwenTokenCounter(), template_pairs()
    totals, phases, edits, known = Counter(), {}, Counter(), Counter()
    audit_rows, named = [], {}
    cpu, wall = time.process_time(), time.perf_counter()
    for case in PRIORITY_E1_CASES:
        native = case.case_dir / 'work/native'
        attempts = sorted((native / 'openrouter_requests').glob('*/attempt.json'))
        if not attempts:
            raise FileNotFoundError(native)
        for path in attempts:
            attempt = load_json(path)
            request_id = attempt.get('request_id', path.parent.name)
            manifest = load_json(native / 'session/manifests' / (request_id + '.json'))
            messages = attempt['body']['messages']
            index = next(i for i, m in enumerate(messages) if DELIMITER in m.get('content', ''))
            instructions, literal = messages[index]['content'].split(DELIMITER, 1)
            wire = json.loads(literal)
            assert encode_compact(wire) == literal, request_id
            spec = manifest['cm_prompt_spec']
            assert spec['instructions'] == instructions, request_id
            phase = spec['profile_id']
            canonical, aliases = manifest['excerpts'], manifest.get('wire_aliases', {})
            def count(text, value):
                changed = deepcopy(messages)
                changed[index]['content'] = text + DELIMITER + encode_compact(value)
                return counter.count_messages(changed)
            original = counter.count_messages(messages)
            proposed = deduplicate_candidate_text(wire, canonical, aliases)
            old_gate = proposed is not wire and count(instructions, proposed) < original
            base_wire = proposed if old_gate else wire
            before = count(instructions, base_wire)
            new_instructions = instructions
            if phase in PHASES:
                matches = [v for v in mappings[phase] if instructions.startswith(v)]
                if matches:
                    old_template = max(matches, key=len)
                    new_instructions = mappings[phase][old_template] + instructions[len(old_template):]
                    known['known_review_template'] += 1
                else:
                    known['unknown_review_template_unchanged'] += 1
            else:
                known['nonreview_or_full_template_unchanged'] += 1
            projected = compact_review_instructions(base_wire, new_instructions, phase)
            fixed_after = count(new_instructions, projected)
            instruction_only = count(new_instructions, base_wire)
            payload_only = count(instructions, projected)
            # Separately check the real M2b.1 gate on the newly compacted legacy wire.
            new_legacy = compact_review_instructions(wire, new_instructions, phase)
            new_proposed = deduplicate_candidate_text(new_legacy, canonical, aliases)
            new_legacy_count = count(new_instructions, new_legacy)
            new_proposed_count = count(new_instructions, new_proposed)
            new_gate = new_proposed is not new_legacy and new_proposed_count < new_legacy_count
            actual_wire = new_proposed if new_gate else new_legacy
            after = new_proposed_count if new_gate else new_legacy_count
            assert after == fixed_after and actual_wire == projected, 'Dedup selection interaction requires separate analysis'
            assert visible_refs(projected, canonical, aliases) == visible_refs(base_wire, canonical, aliases), request_id
            expanded_old = expand_candidate_text(base_wire, canonical, aliases)
            expanded_new = expand_candidate_text(projected, canonical, aliases)
            assert expanded_old.get('excerpts', []) == expanded_new.get('excerpts', []), request_id
            expected = deepcopy(base_wire)
            if 'guidance' in expected.get('last_action_feedback', {}) and 'guidance' not in projected.get('last_action_feedback', {}):
                expected['last_action_feedback'].pop('guidance')
                edits['duplicate_feedback_guidance'] += 1
            if 'label' in expected.get('m6', {}).get('source_survey', {}) and 'label' not in projected.get('m6', {}).get('source_survey', {}):
                expected['m6']['source_survey'].pop('label')
                edits['duplicate_survey_label'] += 1
            assert expected == projected, request_id
            assert prompt_profiles.phase_for(base_wire) == prompt_profiles.phase_for(projected), request_id
            assert compact_review_instructions(projected, new_instructions, phase) == projected, request_id
            if instructions != new_instructions:
                title = 'You are the COLIEE source-retrieval controller. '
                assert instructions.count(title) == 2 and new_instructions.count(title) == 1, request_id
                second = instructions.index(title, len(title))
                assert instructions[:second] + instructions[second+len(title):] == new_instructions, request_id
                edits['duplicate_controller_title'] += 1
            changed = after != before
            totals.update(attempts=1, historical_tokens=original, base_tokens=before, after_tokens=after,
                          instructions_only_tokens=instruction_only, payload_only_tokens=payload_only,
                          eligible_attempts=int(changed), old_dedup_selected=int(old_gate), new_dedup_selected=int(new_gate),
                          eligible_base_tokens=before if changed else 0, eligible_after_tokens=after if changed else 0)
            value = phases.setdefault(phase, Counter())
            value.update(attempts=1, before=before, after=after, changed=int(changed))
            pair = (case.query_id, manifest['context'].get('passage_session', {}).get('candidate_id'))
            if pair in (('053591.txt', '030760.txt'), ('053591.txt', '086229.txt'),
                        ('053591.txt', '045501.txt'), ('024310.txt', '064454.txt')):
                value = named.setdefault(' / '.join(pair), Counter())
                value.update(attempts=1, before=before, after=after)
            audit_rows.append({'request_id': request_id, 'attempt': path.parent.name, 'run': case.run_name,
                'before_payload_sha256': sha256(encode_compact(base_wire).encode()).hexdigest(),
                'after_payload_sha256': sha256(encode_compact(projected).encode()).hexdigest(),
                'schema_sha256': manifest['schema_sha256'], 'before': before, 'after': after,
                'old_instructions_sha256': sha256(instructions.encode()).hexdigest(),
                'new_instructions_sha256': sha256(new_instructions.encode()).hexdigest()})
    assert totals['attempts'] == 704 and totals['base_tokens'] == 3101238, 'Incomplete or changed baseline'
    return {'kind': 'REPLAYED fixed historical windows; base ac2bca2 with M2b.1 token gate',
        'base': BASE, 'assets': ASSET_SHA256, 'totals': dict(totals), 'phases': {k: dict(v) for k, v in phases.items()},
        'edits': dict(edits), 'instruction_mapping': dict(known), 'named_pairs': {k: dict(v) for k, v in named.items()},
        'audit_rows_sha256': sha256(encode_compact(audit_rows).encode()).hexdigest(),
        'cpu_seconds': time.process_time() - cpu, 'wall_seconds': time.perf_counter() - wall,
        'new_provider_calls': 0, 'new_helper_calls': 0, 'requests_saved': 0,
        'limits': 'Local tokenizer, unchanged historical schema/actions/windows; not live provider cost or semantic quality.'}


if __name__ == '__main__':
    print(json.dumps(replay(), indent=2))
