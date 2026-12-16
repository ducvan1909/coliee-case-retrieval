"""Read-only M2c.2 replay: exact 6d65d1b baseline, same historical windows/actions."""
from collections import Counter
from copy import deepcopy
from hashlib import sha256
import json
from pathlib import Path
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, 'E:/Git/coliee-case-retrieval/pipeline_v2/reviews/cm4_single_review_audit_20261215/SCRIPTS')
from audit_common import QwenTokenCounter, PRIORITY_E1_CASES, load_json, encode_compact, ASSET_SHA256
from pipeline_v2.reviews.cm4_review_efficiency_m2c1.replay import template_pairs
from pipeline_v2.experiments.context_manager_v2.input_compaction import compact_review_instructions, expand_tool_descriptors
from pipeline_v2.experiments.context_manager_v2.model_view import deduplicate_candidate_text, expand_candidate_text
from pipeline_v2.experiments.context_manager_v2.action_contract import visible_refs
from pipeline_v2.experiments.context_manager_v2 import review_schema, prompt_profiles

BASE = '6d65d1bbf52a765be16fdbe80b0e6f97a49dac68'
DELIMITER = '\n\nM4 payload (JSON):\n'
PHASES = ('candidate_review','identity_only','candidate_list')


def replay():
    counter, mappings = QwenTokenCounter(), template_pairs()
    totals, reasons, by_phase, named = Counter(), Counter(), {}, {}
    audit_rows = []
    cpu, wall = time.process_time(), time.perf_counter()
    for case in PRIORITY_E1_CASES:
        native = case.case_dir / 'work/native'
        plan = load_json(case.case_dir / 'PLAN.json')
        assert plan['options']['catalog_profile']=='compact_catalog_v2'
        assert plan['options']['instruction_profile']=='phase_instructions_v1'
        attempts = sorted((native / 'openrouter_requests').glob('*/attempt.json'))
        if not attempts:
            raise FileNotFoundError(native)
        for path in attempts:
            attempt = load_json(path)
            request_id = attempt.get('request_id',path.parent.name)
            manifest = load_json(native / 'session/manifests' / (request_id+'.json'))
            messages = attempt['body']['messages']
            index = next(i for i,m in enumerate(messages) if DELIMITER in m.get('content',''))
            old_instructions, literal = messages[index]['content'].split(DELIMITER,1)
            wire = json.loads(literal)
            assert encode_compact(wire)==literal, request_id
            assert manifest['cm_prompt_spec']['instructions']==old_instructions, request_id
            assert attempt['body']['response_format']['json_schema']['schema']==manifest['schema'], request_id
            phase = manifest['cm_prompt_spec']['profile_id']
            instructions = old_instructions
            if phase in PHASES:
                matches = [text for text in mappings[phase] if old_instructions.startswith(text)]
                assert matches, 'Unknown historical review template'
                previous = max(matches,key=len)
                instructions = mappings[phase][previous]+old_instructions[len(previous):]
            original = compact_review_instructions(wire,instructions,phase)
            canonical, aliases = manifest['excerpts'],manifest.get('wire_aliases',{})
            cache = {}
            def count(value):
                body = encode_compact(value)
                if body not in cache:
                    changed = deepcopy(messages)
                    changed[index]['content'] = instructions+DELIMITER+body
                    cache[body] = counter.count_messages(changed)
                return cache[body]
            def schema_gate(value):
                if phase not in PHASES:
                    return value
                normalized = review_schema.expand(value)
                proposed = review_schema.propose(normalized)
                if proposed is not normalized and count(proposed)<count(normalized):
                    return proposed
                return normalized
            old_proposal = deduplicate_candidate_text(original,canonical,aliases)
            old_selected = old_proposal is not original and count(old_proposal)<count(original)
            baseline = old_proposal if old_selected else original
            before = count(baseline)
            proposed = review_schema.propose(baseline) if phase in PHASES else baseline
            supported = proposed is not baseline
            fixed = proposed if supported and count(proposed)<before else baseline
            # Simulate actual M2b.1 sequence: new policy first, dedup, new policy
            # again after restoring descriptors, then the existing equality gate.
            legacy = schema_gate(original)
            candidate = deduplicate_candidate_text(legacy,canonical,aliases)
            new_selected = False
            final = legacy
            if candidate is not legacy:
                candidate = schema_gate(candidate)
                if count(candidate)<count(legacy) and expand_candidate_text(candidate,canonical,aliases)==legacy:
                    final,new_selected = candidate,True
            after = count(final)
            restored_old = expand_tool_descriptors(expand_candidate_text(baseline,canonical,aliases))
            restored_new = expand_tool_descriptors(review_schema.expand(expand_candidate_text(final,canonical,aliases)))
            assert restored_new==restored_old, request_id
            assert visible_refs(final,canonical,aliases)==visible_refs(baseline,canonical,aliases),request_id
            assert prompt_profiles.phase_for(final)==prompt_profiles.phase_for(baseline),request_id
            assert schema_gate(final)==final,request_id
            chosen = review_schema.MARKER in final.get('m6',{})
            changed = after!=before
            totals.update(attempts=1,base_tokens=before,after_tokens=after,
                fixed_selection_after_tokens=count(fixed),eligible_attempts=int(supported),selected_attempts=int(chosen),
                old_candidate_dedup=int(old_selected),new_candidate_dedup=int(new_selected),
                gate_interactions=int(final!=fixed),changed_attempts=int(changed),
                eligible_base_tokens=before if supported else 0,eligible_after_tokens=after if supported else 0,
                selected_base_tokens=before if chosen else 0,selected_after_tokens=after if chosen else 0,
                regressed_attempts=int(after>before))
            if chosen:
                totals['selected_legend_standalone_tokens'] += counter.count_raw_text(
                    encode_compact({review_schema.MARKER:final['m6'][review_schema.MARKER]}))
            reasons['selected' if chosen else ('nonpositive_net_tokens' if supported else
                'full_or_nonreview' if phase not in PHASES else 'unsupported_or_no_projection')] += 1
            value = by_phase.setdefault(phase,Counter())
            value.update(attempts=1,before=before,after=after,supported=int(supported),selected=int(chosen))
            pair=(case.query_id,manifest['context'].get('passage_session',{}).get('candidate_id'))
            if pair in (('053591.txt','030760.txt'),('053591.txt','086229.txt'),
                        ('053591.txt','045501.txt'),('024310.txt','064454.txt')):
                value=named.setdefault(' / '.join(pair),Counter())
                value.update(attempts=1,before=before,after=after,selected=int(chosen))
            audit_rows.append({'run':case.run_name,'request_id':request_id,'attempt':path.parent.name,
                'before_payload_sha256':sha256(encode_compact(baseline).encode()).hexdigest(),
                'after_payload_sha256':sha256(encode_compact(final).encode()).hexdigest(),
                'schema_sha256':manifest['schema_sha256'],'before':before,'after':after,
                'selected':chosen,'old_dedup':old_selected,'new_dedup':new_selected})
    assert totals['attempts']==704 and totals['base_tokens']==3091734,'Historical scope or 6d65d1b baseline drift'
    return {'kind':'REPLAYED explicit opt-in experiment; runtime default remains legacy/off',
        'base':BASE,'assets':ASSET_SHA256,'notation_version':review_schema.VERSION,
        'default_behavior':{'review_schema_compaction':False,'after_tokens':totals['base_tokens'],
            'tokens_saved':0,'extra_projection_freezes':0,
            'basis':'Derived from unchanged default path; exact frozen-base InputPolicy comparison in tests'},
        'experiment':{'review_schema_compaction':True,'additional_final_window_proposals':totals['eligible_attempts']},
        'totals':dict(totals),'decisions':dict(reasons),'phases':{k:dict(v) for k,v in by_phase.items()},
        'named_pairs':{k:dict(v) for k,v in named.items()},
        'audit_rows_sha256':sha256(encode_compact(audit_rows).encode()).hexdigest(),
        'cpu_seconds':time.process_time()-cpu,'wall_seconds':time.perf_counter()-wall,
        'new_provider_calls':0,'new_helper_calls':0,'requests_saved':0,
        'limits':'Local tokenizer; legend count standalone nonadditive; schema/actions/refs/evidence retained; no live cost or quality claim.'}


if __name__=='__main__':
    print(json.dumps(replay(),indent=2))
