"""Bounded OpenRouter/Chutes FP8 strict-schema smoke check. Defaults to --dry-run (0 network)."""
import argparse
from copy import deepcopy
import json
from pathlib import Path

from jsonschema import Draft202012Validator

from pipeline_v2.agent_harness.contracts import TransportError, encode, fingerprint
from pipeline_v2.configuration import load_configuration
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from pipeline_v2.experiments.context_manager_v2 import citation_contract, grammar_compat
from . import __main__ as cli, plan as plans, runner


def smoke_cases(max_output_tokens=128):
    """Representative Engine-shaped schemas: survey union, citation union, and release/grammar-compat."""
    survey_schema = {
        'type': 'object',
        'anyOf': [
            {
                'type': 'object',
                'properties': {
                    'action': {'type': 'string', 'const': 'assess_source_need'},
                    'args': {
                        'type': 'object',
                        'properties': {
                            'decision': {'type': 'string', 'enum': ['search_needed', 'no_search_needed']},
                            'source_ref': {'type': 'string', 'enum': ['s1']},
                            'reason': {'type': 'string', 'minLength': 4, 'maxLength': 120},
                        },
                        'required': ['decision', 'source_ref', 'reason'],
                        'additionalProperties': False,
                    },
                },
                'required': ['action', 'args'],
                'additionalProperties': False,
            },
            {
                'type': 'object',
                'properties': {
                    'action': {'type': 'string', 'const': 'read_more_context'},
                    'args': {
                        'type': 'object',
                        'properties': {
                            'reason': {'type': 'string', 'minLength': 4, 'maxLength': 120},
                        },
                        'required': ['reason'],
                        'additionalProperties': False,
                    },
                },
                'required': ['action', 'args'],
                'additionalProperties': False,
            },
        ],
    }
    citation_args = citation_contract.native_parameters(['a1'], ['b_id1'], ['b_rule1'], target_status='bound')
    citation_schema = {
        'type': 'object',
        'properties': {
            'action': {'type': 'string', 'const': 'conclude_candidate'},
            'args': citation_args,
        },
        'required': ['action', 'args'],
        'additionalProperties': False,
    }
    release_schema = grammar_compat.compatible_schema({
        'type': 'object',
        'properties': {
            'action': {'type': 'string', 'const': 'release_requested_evidence'},
            'args': {
                'type': 'object',
                'properties': {
                    'request_key': {'type': 'string', 'enum': ['req-1']},
                    'reason': {'type': 'string', 'minLength': 4, 'maxLength': 160, 'pattern': r'^\S[\s\S]{2,}\S$'},
                },
                'required': ['request_key', 'reason'],
                'additionalProperties': False,
            },
        },
        'required': ['action', 'args'],
        'additionalProperties': False,
    })
    return [
        {
            'name': 'survey_union',
            'payload': {
                'max_output_tokens': max_output_tokens,
                'task': 'Return one JSON action matching the schema. Choose assess_source_need with decision=no_search_needed, source_ref=s1, and a short reason.',
                'available_refs': ['s1'],
            },
            'schema': survey_schema,
        },
        {
            'name': 'citation_nested_anyof',
            'payload': {
                'max_output_tokens': max_output_tokens,
                'task': 'Return conclude_candidate with citation_relation=unresolved, a_refs=["a1"], identity_refs=[], b_refs=[], and a short reason.',
                'a_refs': ['a1'], 'identity_refs': ['b_id1'], 'b_refs': ['b_rule1'],
            },
            'schema': citation_schema,
        },
        {
            'name': 'release_grammar_compat',
            'payload': {
                'max_output_tokens': max_output_tokens,
                'task': 'Return release_requested_evidence with request_key=req-1 and a concise reason.',
                'request_keys': ['req-1'],
            },
            'schema': release_schema,
        },
    ]


def run_smoke(root, out_dir, *, config=plans.RECOVERY_ENTRY, live=False, max_output_tokens=128, session=None):
    root, out_dir = Path(root).resolve(), Path(out_dir).resolve()
    if out_dir.exists() and any(out_dir.iterdir()):
        raise ValueError('Smoke output directory must be empty')
    entry = plans._entry(root, config)
    snapshot = load_configuration(root, config=entry['configuration']).snapshot()
    controller = deepcopy(snapshot['models']['controller'])
    controller['transport']['max_cost_usd'] = None
    mini_plan = {
        'settings': {'tokenizer_dir': controller['tokenizer_dir']},
        'effective_controller': controller,
    }
    transport = runner.durable_api_transport(root, out_dir, mini_plan, runner.checkpoint_writer(out_dir),
                                             max_upstream_retries=0)
    if session is not None:
        transport.session = session
    rows = []
    for case in smoke_cases(max_output_tokens=max_output_tokens):
        payload = encode(case['payload'])
        spec = transport.freeze_request(payload, case['schema'])
        request_id = fingerprint(['cm4-local-chutes-smoke-v1', case['name'], payload.decode('utf-8'), case['schema']])
        row = {
            'name': case['name'],
            'request_id': request_id,
            'local_estimated_input_tokens': spec['input_tokens'],
            'max_output_tokens': spec['output_token_cap'],
            'live': bool(live),
        }
        if not live:
            prompt, _ = transport.verify_frozen_request(payload, case['schema'], spec)
            body = transport._request_body(prompt, case['schema'], spec['output_token_cap'])
            row.update(status='DRY_RUN', model=body['model'], provider=body['provider'],
                       reasoning=body['reasoning'], strict_schema=body['response_format']['json_schema']['strict'])
            rows.append(row)
            continue
        try:
            reply = transport.send_frozen(payload, request_id, case['schema'], spec)
        except TransportError as exc:
            receipt = transport.receipts[-1] if transport.receipts else {}
            row.update(status='UNKNOWN' if exc.unknown else 'ERROR', error=str(exc),
                       http_status=receipt.get('http_status'), reported_model=receipt.get('reported_model'),
                       provider=receipt.get('provider'), finish_reason=receipt.get('finish_reason'),
                       provider_input_tokens=receipt.get('input_tokens'),
                       provider_output_tokens=receipt.get('output_tokens'),
                       http_elapsed_ms=receipt.get('http_elapsed_ms'))
        else:
            receipt = transport.receipts[-1]
            parsed = json.loads(reply.action)
            Draft202012Validator(case['schema']).validate(parsed)
            grammar_compat.check_reason(parsed)
            usage = receipt.get('api_usage') or {}
            details = usage.get('completion_tokens_details') or {}
            row.update(status='PASS', schema_valid=True, reported_model=receipt.get('reported_model'),
                       provider=receipt.get('provider'), finish_reason=receipt.get('finish_reason'),
                       provider_input_tokens=reply.input_tokens, provider_output_tokens=reply.output_tokens,
                       reasoning_tokens=details.get('reasoning_tokens', 0) if isinstance(details, dict) else None,
                       reported_cost_usd=usage.get('cost'), http_elapsed_ms=receipt.get('http_elapsed_ms'))
        rows.append(row)
    summary = {
        'version': 'cm4-local-chutes-smoke-v1',
        'mode': 'live' if live else 'dry_run',
        'all_passed': all(r['status'] in ('PASS', 'DRY_RUN') for r in rows),
        'cases': rows,
        'cost_summary': transport.cost_summary() if live else {'requests': 0, 'known_cost_usd': '0'},
    }
    storage.write(out_dir / 'SUMMARY.json', summary)
    return summary


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--root', type=Path, default=Path.cwd())
    parser.add_argument('--out-dir', type=Path, required=True)
    parser.add_argument('--config', default=plans.RECOVERY_ENTRY)
    parser.add_argument('--max-output-tokens', type=int, default=128)
    parser.add_argument('--live', action='store_true', help='Send paid smoke requests to OpenRouter/Chutes')
    args = parser.parse_args(argv)
    root = args.root.resolve()
    entry = plans._entry(root, args.config)
    if args.live:
        with cli.credentials(root, entry['configuration']):
            summary = run_smoke(root, args.out_dir, config=args.config, live=True,
                                max_output_tokens=args.max_output_tokens)
    else:
        summary = run_smoke(root, args.out_dir, config=args.config, live=False,
                            max_output_tokens=args.max_output_tokens)
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0 if summary['all_passed'] else 1


if __name__ == '__main__':
    raise SystemExit(main())
