"""Pinned OpenRouter controller with durable attempts and no automatic POST retry.

The inherited Qwen renderer is a local estimate, not remote runtime attestation.
Includes merged grammar-compat error-envelope handling so upstream HTTP 400
schema rejections are classified as openrouter_upstream_invalid_request rather
than openrouter_endpoint_mismatch.
"""
from dataclasses import dataclass
from copy import deepcopy
from decimal import Decimal
from hashlib import sha256
import json
import os
from pathlib import Path
import re
from time import perf_counter

import requests

from .contracts import HarnessError, ModelReply, TransportError, fingerprint
from .modal_qwen import ModalQwenTransport
from pipeline_v2.configuration.controller_api import api_settings, validate_api

INVALID_REQUEST_ERROR = 'openrouter_upstream_invalid_request'


@dataclass(frozen=True)
class OpenRouterModelReply(ModelReply):
    input_accounting: str = 'openrouter-provider-usage-v1'


class OpenRouterTransportError(TransportError):
    input_accounting = 'openrouter-provider-usage-v1'


class OpenRouterQwenTransport(ModalQwenTransport):
    backend = 'openrouter'

    def __init__(self, tokenizer_dir, *, model_profile, directory, checkpoint=lambda reason: None,
                 resources=None, session=None, allow_unlimited=False, **kwargs):
        self.api = validate_api(api_settings(model_profile), allow_unlimited=allow_unlimited)
        self.allow_unlimited = allow_unlimited
        reference = deepcopy(model_profile)
        reference.pop('transport')
        super().__init__(tokenizer_dir, model_profile=reference, **kwargs)
        self.directory = Path(directory) / 'openrouter_requests'
        self.checkpoint = checkpoint
        self.session = session or requests.Session()  # requests defaults to zero POST retries
        self.prompt_fingerprint = fingerprint({'renderer': self.prompt_fingerprint, 'api': self.api})

    def freeze_request(self, *args, **kwargs):
        value = super().freeze_request(*args, **kwargs)
        value['version'] = 'openrouter-frozen-prompt-v1'
        value['transport_fingerprint'] = fingerprint(self.api)
        return value

    def _request_body(self, prompt, schema, cap):
        body = {
            'model': self.api['model'],
            'messages': [{'role': 'user', 'content': prompt}],
            'temperature': 0,
            'max_tokens': cap,
            'stream': False,
            'reasoning': {'enabled': False},
            'response_format': {
                'type': 'json_schema',
                'json_schema': {'name': 'controller_action', 'strict': True, 'schema': schema},
            },
            'provider': {
                'only': [self.api['provider']],
                'allow_fallbacks': False,
                'require_parameters': True,
                'quantizations': ['fp8'],
                'max_price': {
                    'prompt': self.api['prompt_price_usd_per_million'],
                    'completion': self.api['completion_price_usd_per_million'],
                },
            },
        }
        if self.allow_unlimited and self.api['max_cost_usd'] is None:
            body['provider'].pop('max_price')
        return body

    def _write(self, path, value):
        from pipeline_v2.experiments.cm4_modal_runtime.bundle import write_once
        path.parent.mkdir(parents=True, exist_ok=True)
        write_once(path, value)

    def _send(self, payload, request_id, schema, receipt, *, frozen_spec=None):
        if not re.fullmatch('[a-f0-9]{64}', request_id):
            raise OpenRouterTransportError('openrouter_invalid_request_id')
        if frozen_spec is None:
            prompt, cap = self._request(payload)
            tokens = self._count_prompt(prompt)
        else:
            prompt, tokens = self.verify_frozen_request(payload, schema, frozen_spec)
            cap = frozen_spec['output_token_cap']
        if tokens + cap > self._context_tokens:
            raise OpenRouterTransportError('openrouter_local_context_limit')
        body = self._request_body(prompt, schema, cap)
        folder = self.directory / request_id
        receipt.update(
            backend=self.backend,
            local_estimated_input_tokens=tokens,
            transport_fingerprint=fingerprint(self.api),
            output_token_cap=cap,
        )
        if folder.exists():
            raise OpenRouterTransportError('openrouter_existing_attempt', unknown=True)
        key = os.environ.get('OPENROUTER_API_KEY')
        if not key:
            raise OpenRouterTransportError('openrouter_missing_auth')
        # Reserve the full configured input cap rather than assuming remote token parity.
        reserve = (
            Decimal(262144) * Decimal(str(self.api['prompt_price_usd_per_million']))
            + Decimal(cap) * Decimal(str(self.api['completion_price_usd_per_million']))
        ) / Decimal(1000000)
        previous = Decimal(0)
        for path in self.directory.glob('*/attempt.json'):
            attempt = json.loads(path.read_text(encoding='utf-8'))
            amount = Decimal(attempt['reserved_cost_usd'])
            saved = path.parent / 'response.json'
            if saved.is_file():
                try:
                    response_data = json.loads(json.loads(saved.read_text(encoding='utf-8'))['body'])
                    usage = response_data['usage']
                    counts = (usage['prompt_tokens'], usage['completion_tokens'])
                    if all(type(n) is int and n >= 0 for n in counts):
                        amount = (
                            Decimal(counts[0]) * Decimal(str(self.api['prompt_price_usd_per_million']))
                            + Decimal(counts[1]) * Decimal(str(self.api['completion_price_usd_per_million']))
                        ) / Decimal(1000000)
                        cost = usage.get('cost')
                        if type(cost) in (int, float) and Decimal(str(cost)).is_finite() and cost >= 0:
                            amount = max(amount, Decimal(str(cost)))
                except (KeyError, TypeError, ValueError):
                    pass
            previous += amount
        if self.api['max_cost_usd'] is not None and previous + reserve > Decimal(str(self.api['max_cost_usd'])):
            raise OpenRouterTransportError('openrouter_usd_budget_exhausted')
        self._write(
            folder / 'attempt.json',
            {
                'version': 'openrouter-attempt-v1',
                'request_id': request_id,
                'body': body,
                'body_sha256': fingerprint(body),
                'payload_sha256': sha256(payload).hexdigest(),
                'schema_sha256': fingerprint(schema),
                'local_estimated_input_tokens': tokens,
                'reserved_cost_usd': str(reserve),
                'transport_fingerprint': fingerprint(self.api),
            },
        )
        self.checkpoint('openrouter_attempt_before_post')
        receipt['submission_attempted'] = True
        started = perf_counter()
        try:
            response = self.session.post(
                self.api['base_url'] + '/chat/completions',
                json=body,
                headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'},
                timeout=(10, self.api['timeout_seconds']),
                allow_redirects=False,
            )
        except (Exception, KeyboardInterrupt) as exc:
            receipt['exception_type'] = type(exc).__name__
            raise OpenRouterTransportError('openrouter_response_unknown', unknown=True) from None
        elapsed = (perf_counter() - started) * 1000
        raw = {'status_code': response.status_code, 'body': response.text, 'http_elapsed_ms': elapsed}
        self._write(folder / 'response.json', raw)
        self.checkpoint('openrouter_raw_response_received')
        return self._reply(raw, receipt, cap)

    def _reply(self, raw, receipt, cap):
        receipt['http_elapsed_ms'] = raw['http_elapsed_ms']
        receipt['http_status'] = raw['status_code']
        try:
            data = json.loads(raw['body'])
        except ValueError:
            raise OpenRouterTransportError(
                'openrouter_http_error' if raw['status_code'] != 200 else 'openrouter_invalid_json',
                unknown=raw['status_code'] == 200,
            ) from None
        if not isinstance(data, dict):
            raise OpenRouterTransportError('openrouter_invalid_response_shape', unknown=True)

        # Inspect upstream error envelopes BEFORE checking model/provider identity
        # when model/provider are absent from the error response, while still
        # enforcing identity whenever reported.
        error = data.get('error')
        choices = data.get('choices')
        if (not isinstance(error, dict) and isinstance(choices, list)
                and len(choices) == 1 and isinstance(choices[0], dict)):
            error = choices[0].get('error')
        if isinstance(error, dict) and type(error.get('code')) is int:
            model_mismatch = data.get('model') is not None and data['model'] != self.api['model']
            provider_mismatch = (
                data.get('provider') is not None
                and str(data['provider']).lower() != self.api['provider'].lower()
            )
            if not model_mismatch and not provider_mismatch:
                if data.get('usage') is not None and not isinstance(data['usage'], dict):
                    raise OpenRouterTransportError('openrouter_invalid_usage', unknown=True)
                usage = data.get('usage') if isinstance(data.get('usage'), dict) else {}
                telemetry = {
                    'input_tokens': usage.get('prompt_tokens'),
                    'output_tokens': usage.get('completion_tokens'),
                    'latency_ms': None,
                }
                if any(
                    value is not None and (type(value) is not int or value < 0)
                    for value in (telemetry['input_tokens'], telemetry['output_tokens'])
                ):
                    raise OpenRouterTransportError('openrouter_invalid_usage', unknown=True)
                receipt.update(
                    telemetry,
                    upstream_error=deepcopy(error),
                    api_usage=usage,
                    reported_model=data.get('model'),
                    provider=data.get('provider'),
                    call_id=data.get('id'),
                    generation_id=data.get('id'),
                )
                self.last_call_id = data.get('id')
                if error['code'] == 400:
                    raise OpenRouterTransportError(INVALID_REQUEST_ERROR, **telemetry)
                if raw['status_code'] != 200 or error['code'] in (429, 502, 503, 504):
                    raise OpenRouterTransportError('openrouter_http_error', **telemetry)

        usage = data.get('usage') or {}
        if not isinstance(usage, dict):
            raise OpenRouterTransportError('openrouter_invalid_usage', unknown=True)
        telemetry = {
            'input_tokens': usage.get('prompt_tokens'),
            'output_tokens': usage.get('completion_tokens'),
            'latency_ms': None,
        }
        receipt.update(
            telemetry,
            api_usage=usage,
            reported_model=data.get('model'),
            provider=data.get('provider'),
            call_id=data.get('id'),
            generation_id=data.get('id'),
        )
        self.last_call_id = data.get('id')
        if raw['status_code'] != 200:
            raise OpenRouterTransportError('openrouter_http_error', **telemetry)
        if (
            data.get('model') != self.api['model']
            or str(data.get('provider', '')).lower() != self.api['provider'].lower()
            or not isinstance(data.get('id'), str)
            or not data['id'].strip()
        ):
            raise OpenRouterTransportError('openrouter_endpoint_mismatch', **telemetry)
        if any(type(telemetry[k]) is not int or telemetry[k] < 0 for k in ('input_tokens', 'output_tokens')):
            raise OpenRouterTransportError('openrouter_invalid_usage', **telemetry)
        choices = data.get('choices') or []
        choice = choices[0] if isinstance(choices, list) and len(choices) == 1 and isinstance(choices[0], dict) else {}
        receipt['finish_reason'] = choice.get('finish_reason')
        message = choice.get('message')
        text = message.get('content') if isinstance(message, dict) else None
        details = usage.get('completion_tokens_details') or {}
        reasoning = details.get('reasoning_tokens', 0) if isinstance(details, dict) else -1
        reasoning_present = bool(
            isinstance(message, dict) and (message.get('reasoning') or message.get('reasoning_details'))
        )
        receipt['reasoning_output_present'] = reasoning_present
        if (
            choice.get('finish_reason') == 'length'
            and isinstance(text, str)
            and bool(text.strip())
            and 0 < telemetry['output_tokens'] <= cap
            and isinstance(details, dict)
            and type(details.get('reasoning_tokens')) is int
            and details['reasoning_tokens'] == 0
            and not reasoning_present
        ):
            raise OpenRouterTransportError('openrouter_length_truncated', **telemetry)
        if (
            choice.get('finish_reason') != 'stop'
            or not isinstance(text, str)
            or not text.strip()
            or telemetry['output_tokens'] > cap
            or reasoning
            or reasoning_present
        ):
            raise OpenRouterTransportError('openrouter_incomplete_or_reasoning_output', **telemetry)
        # HTTP elapsed is not claimed as provider generation latency.
        return OpenRouterModelReply(action=text, **telemetry)

    def recover_reply(self, payload, request_id, schema, spec):
        prompt, _ = self.verify_frozen_request(payload, schema, spec)
        folder = self.directory / request_id
        attempt = json.loads((folder / 'attempt.json').read_text(encoding='utf-8'))
        body = self._request_body(prompt, schema, spec['output_token_cap'])
        if (
            attempt.get('version') != 'openrouter-attempt-v1'
            or attempt.get('request_id') != request_id
            or attempt.get('body') != body
            or attempt.get('body_sha256') != fingerprint(body)
            or attempt.get('payload_sha256') != sha256(payload).hexdigest()
            or attempt.get('schema_sha256') != fingerprint(schema)
            or attempt.get('transport_fingerprint') != fingerprint(self.api)
        ):
            raise OpenRouterTransportError('openrouter_recovery_binding_mismatch', unknown=True)
        if not (folder / 'response.json').is_file():
            raise OpenRouterTransportError('openrouter_response_unknown', unknown=True)
        receipt = {
            'request_id': request_id,
            'backend': self.backend,
            'submission_attempted': True,
            'local_estimated_input_tokens': spec['input_tokens'],
            'recovered_without_post': True,
        }
        self.receipts.append(receipt)
        return self._reply(json.loads((folder / 'response.json').read_text(encoding='utf-8')), receipt, spec['output_token_cap'])

    def cost_summary(self):
        rows = []
        for path in sorted(self.directory.glob('*/attempt.json')):
            attempt = json.loads(path.read_text(encoding='utf-8'))
            row = {
                'request_id': attempt['request_id'],
                'reserved_cost_usd': attempt['reserved_cost_usd'],
                'reported_cost_usd': None,
                'usage': None,
                'response_received': False,
            }
            saved = path.parent / 'response.json'
            if saved.is_file():
                raw = json.loads(saved.read_text(encoding='utf-8'))
                row['response_received'] = True
                row['http_elapsed_ms'] = raw['http_elapsed_ms']
                row['http_status'] = raw['status_code']
                try:
                    body = json.loads(raw['body'])
                    usage = body.get('usage') if isinstance(body, dict) else None
                    if isinstance(usage, dict):
                        row['usage'] = usage
                        cost = usage.get('cost')
                        if type(cost) in (int, float) and Decimal(str(cost)).is_finite() and cost >= 0:
                            row['reported_cost_usd'] = cost
                except ValueError:
                    pass
            rows.append(row)
        return {
            'version': 'openrouter-cost-v1',
            'requests': len(rows),
            'rows': rows,
            'known_cost_usd': str(
                sum((Decimal(str(r['reported_cost_usd'])) for r in rows if r['reported_cost_usd'] is not None), Decimal(0))
            ),
            'unknown_cost_requests': sum(r['reported_cost_usd'] is None for r in rows),
            'reserved_unknown_cost_usd': str(
                sum((Decimal(str(r['reserved_cost_usd'])) for r in rows if r['reported_cost_usd'] is None), Decimal(0))
            ),
            'max_cost_usd': self.api['max_cost_usd'],
            'local_counts_are_estimates': True,
        }
