"""Read-only historical Q1 audit; outputs only to the Q1 report directory."""
import argparse
from collections import Counter
from hashlib import sha256
import csv
import json
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[3]))
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import phase_for, registry


def audit(main, compact, output):
    runs = [('E1_053591', compact, 'compact-survey-e1-053591-v4-20261215', '0001-053591'),
            ('E1_024310', compact, 'compact-survey-e1-2cases-v2-20261214', '0001-024310'),
            ('PROD_053591', main, 'selected10-evidencefix-20261213', '0002-053591'),
            ('PROD_024310', main, 'selected10-evidencefix-20261213', '0001-024310')]
    rows, missing, distributions = [], [], {}
    template = registry(decision_contract='citation_v1', citation_prompt_version='citation_v2')['templates']['candidate_evidence']
    tokenizer = None
    tokenizer_path = main / 'cache/tokenizers/qwen38_27b_fp8/tokenizer.json'
    if tokenizer_path.exists():
        digest = sha256(tokenizer_path.read_bytes()).hexdigest()
        if digest != '0997f410c57a1f4e53b09e4be8f4a172d90edd9564368fb0847030937229b9f3':
            raise ValueError('Unexpected tokenizer hash')
        from tokenizers import Tokenizer
        tokenizer = Tokenizer.from_file(str(tokenizer_path))
    for label, root, run, case in runs:
        native = root / 'cache/cm4-runs' / run / 'cases' / case / 'work/native'
        if not native.exists():
            missing.append(str(native)); continue
        counts = Counter()
        for path in sorted((native / 'openrouter_requests').glob('*/attempt.json')):
            attempt = json.loads(path.read_bytes()); request_id = attempt['request_id']
            manifest_path = native / 'session/manifests' / (request_id + '.json')
            if not manifest_path.exists():
                missing.append(str(manifest_path)); continue
            manifest = json.loads(manifest_path.read_bytes())
            contents = [m.get('content', '') for m in attempt['body'].get('messages', [])]
            text = next((s for s in contents if '\n\nM4 payload (JSON):\n' in s), '')
            if not text:
                missing.append(str(path)); continue
            instructions, raw = text.split('\n\nM4 payload (JSON):\n', 1); wire = json.loads(raw)
            spec = manifest.get('cm_prompt_spec') or {}
            if spec and instructions != spec['instructions']:
                raise ValueError('Final instructions mismatch: ' + str(path))
            m6 = wire.get('m6', {}); mode = m6.get('cm_context', {}).get('mode', '')
            names = [t['name'] for t in wire.get('available_tools', [])]
            feedback = wire.get('last_action_feedback', {})
            recovery = any(feedback.get(k) for k in ('tool_repair', 'generation_repair', 'batch_length_recovery'))
            profile = spec.get('profile_id', 'unverified'); pending = m6.get('requested_evidence', [])
            current = phase_for(wire)
            response_path = path.parent / 'response.json'
            call_id, action, status, input_tokens, output_tokens, latency = '', '', '', '', '', ''
            if response_path.exists():
                response = json.loads(response_path.read_bytes()); status = response.get('status_code', '')
                latency = response.get('http_elapsed_ms', ''); body = response.get('body', {})
                if isinstance(body, str):
                    body = json.loads(body)
                call_id = body.get('id', ''); usage = body.get('usage') or {}
                input_tokens, output_tokens = usage.get('prompt_tokens', ''), usage.get('completion_tokens', '')
                reply = ((body.get('choices') or [{}])[0].get('message') or {}).get('content', '')
                try:
                    action = json.loads(reply).get('action', '')
                except (ValueError, AttributeError):
                    if 'release_requested_evidence' in reply:
                        action = 'release_requested_evidence'
            kind = 'repair' if recovery else ('pending' if pending else 'normal')
            counts[(mode, profile, kind)] += 1
            delta = ''
            if current == 'candidate_evidence' and tokenizer:
                delta = len(tokenizer.encode(template).ids) - len(tokenizer.encode(instructions).ids)
            rows.append(dict(run=run, cohort=label, query_case=wire.get('query_id', ''),
                candidate_case=m6.get('cm_context', {}).get('candidate_id', ''), request_id=request_id,
                attempt=path.parent.name, call_id=call_id, mode=mode, category=kind,
                policy_fingerprint=spec.get('policy_fingerprint', ''), profile_actual=profile,
                instructions_sha256=sha256(instructions.encode()).hexdigest(), tools='|'.join(names),
                pending_keys='|'.join(r['request_key'] for r in pending),
                visible_refs='|'.join(r['ref'] for r in wire.get('excerpts', [])),
                current_router_on_historical_wire=current, action=action,
                fallback_reason=('observed pending + no finalize; operator policy requires separate check' if pending and profile == 'full' else
                    'full/unknown requires operator configuration' if profile == 'full' else 'phase route'),
                recovery=str(recovery), instruction_token_delta=delta, physical_status=status,
                input_tokens=input_tokens, output_tokens=output_tokens, http_elapsed_ms=latency,
                source_attempt=str(path), source_manifest=str(manifest_path)))
        distributions[label] = {'|'.join(k): v for k, v in sorted(counts.items())}
    output.mkdir(parents=True, exist_ok=True)
    if rows:
        with (output / 'ROUTING.csv').open('w', newline='', encoding='utf-8') as stream:
            writer = csv.DictWriter(stream, fieldnames=list(rows[0])); writer.writeheader(); writer.writerows(rows)
    summary = dict(distributions=distributions, physical_attempt_rows=len(rows), missing=missing,
        historical_wire_reroutes=sum(r['current_router_on_historical_wire'] == 'candidate_evidence' for r in rows),
        release_actions=sum(r['action'] == 'release_requested_evidence' for r in rows),
        tokenizer_sha256=sha256(tokenizer_path.read_bytes()).hexdigest() if tokenizer else None,
        instruction_token_delta_histogram=dict(Counter(str(r['instruction_token_delta']) for r in rows if r['instruction_token_delta'] != '')),
        note='No inference; historical-wire routing only, not post-M2a full-state replay; token delta excludes chat/payload/schema and recovery supplements.')
    summary['cohorts'] = {}
    for label, *_ in runs:
        selected = [r for r in rows if r['cohort'] == label]
        review = [r for r in selected if r['mode'] in ('assessment', 'identity_check')]
        summary['cohorts'][label] = dict(physical_attempts=len(selected),
            logical_requests=len({r['request_id'] for r in selected}),
            logical_review_requests=len({r['request_id'] for r in review}),
            physical_assessment=sum(r['mode']=='assessment' for r in selected),
            retry_attempts=sum('-retry' in r['attempt'] for r in selected),
            release_actions=sum(r['action']=='release_requested_evidence' for r in selected),
            non200_attempts=sum(r['physical_status'] != 200 for r in selected),
            known_input_tokens=sum(r['input_tokens'] for r in selected if isinstance(r['input_tokens'], int)),
            known_output_tokens=sum(r['output_tokens'] for r in selected if isinstance(r['output_tokens'], int)),
            unknown_usage_attempts=sum(not isinstance(r['input_tokens'], int) for r in selected),
            http_elapsed_ms_sum=sum(r['http_elapsed_ms'] for r in selected if isinstance(r['http_elapsed_ms'], (int,float))))
    (output / 'HISTORICAL_SUMMARY.json').write_text(json.dumps(summary, indent=2), encoding='utf-8')
    print(json.dumps(summary, indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--main-root', type=Path, default=Path('E:/Git/coliee-case-retrieval'))
    parser.add_argument('--compact-root', type=Path, default=Path('C:/Users/ducva/.codex/worktrees/compact-survey/coliee-case-retrieval'))
    parser.add_argument('--output', type=Path, default=Path(__file__).parent)
    args = parser.parse_args(); audit(args.main_root, args.compact_root, args.output)
