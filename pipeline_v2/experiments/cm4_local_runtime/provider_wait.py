"""Local-only durable outage recovery. No automatic resend of unknown outcomes."""
from contextlib import contextmanager
from datetime import datetime, timezone
from decimal import Decimal
from email.utils import parsedate_to_datetime
from hashlib import sha256
import json
import math
import os
from pathlib import Path
import random
import re
from time import perf_counter, time

from pipeline_v2.agent_harness.contracts import WorkflowPaused, fingerprint


POLICY = {'version': 'local-provider-wait-v1', 'delays_seconds': [30, 60, 120, 300],
          'jitter_fraction': 0.2, 'poll_seconds': 1, 'retry_on_unknown': False}


class LocalRunControl(WorkflowPaused):
    def __init__(self, status, detail, diagnostic=None):
        super().__init__(status, detail, diagnostic=diagnostic)


def validate_policy(value):
    if not isinstance(value, dict) or set(value) != set(POLICY) or value['version'] != POLICY['version'] or value['retry_on_unknown'] is not False:
        raise ValueError('Invalid local provider wait policy')
    delays = value['delays_seconds']
    def number(n):
        return type(n) in (int, float) and math.isfinite(n)
    if (not isinstance(delays, list) or not delays or any(not number(n) or n <= 0 or n > 86400 for n in delays)
            or delays != sorted(delays) or not number(value['jitter_fraction']) or not 0 <= value['jitter_fraction'] <= 1
            or not number(value['poll_seconds']) or not 0 < value['poll_seconds'] <= 60):
        raise ValueError('Invalid local provider wait intervals')
    return value


def write_status(directory, status, **details):
    """Mutable observational status; attempts/native ledger remain authoritative."""
    directory = Path(directory)
    path = directory / 'STATUS.json'
    temporary = directory / 'STATUS.json.tmp'
    value = {'version': 'local-runtime-status-v1', 'status': status, 'updated_at_utc': datetime.now(timezone.utc).isoformat(), **details}
    try:
        directory.mkdir(parents=True, exist_ok=True)
        with temporary.open('w', encoding='utf-8') as stream:
            json.dump(value, stream, sort_keys=True, ensure_ascii=False, allow_nan=False)
            stream.flush()
            os.fsync(stream.fileno())
        os.replace(temporary, path)
    except OSError as exc:
        raise LocalRunControl('PAUSED', 'status_write_failed:' + type(exc).__name__) from exc
    return value


def retry_after(raw, now):
    if raw.get('status_code') not in (429, 503):
        return 0
    value = raw.get('headers', {}).get('retry-after')
    if not isinstance(value, str):
        return 0
    try:
        seconds = float(value)
    except ValueError:
        try:
            date = parsedate_to_datetime(value)
            if date.tzinfo is None:
                date = date.replace(tzinfo=timezone.utc)
            seconds = date.timestamp() - now
        except (ValueError, TypeError, OverflowError):
            return 0
    return max(0, seconds) if math.isfinite(seconds) else 0


@contextmanager
def local_run_controls(engine, directory):
    """Escape the shared loop's broad transport catch before it writes a receipt."""
    original_reply, original_prepare = engine.reply, engine.prepare
    original_execute = getattr(engine, 'execute_pending', None)
    def check_pause():
        if (Path(directory) / 'PAUSE').is_file():
            raise LocalRunControl('PAUSED', 'operator_pause_at_boundary')
    def reply(*args, **kwargs):
        exc = kwargs.get('telemetry')
        if isinstance(exc, WorkflowPaused):
            raise exc
        return original_reply(*args, **kwargs)
    def prepare(*args, **kwargs):
        check_pause()
        return original_prepare(*args, **kwargs)
    def execute(*args, **kwargs):
        check_pause()
        return original_execute(*args, **kwargs)
    engine.reply, engine.prepare = reply, prepare
    if original_execute is not None:
        engine.execute_pending = execute
    try:
        check_pause()
        yield
    finally:
        engine.reply, engine.prepare = original_reply, original_prepare
        if original_execute is not None:
            engine.execute_pending = original_execute


def waiting_transport(base, *, policy, directory, checkpoint, sleeper, clock=None, jitter=None):
    """Return a subclass retaining the pinned renderer and shared validation rules."""
    from pipeline_v2.agent_harness.openrouter_qwen import OpenRouterTransportError
    from .runner import is_known_transient_upstream
    policy = validate_policy(policy)
    directory = Path(directory)
    clock = clock or time
    jitter = jitter or random.random

    class WaitingLocalAPI(base):
        def _transient(self, raw, exc):
            if not is_known_transient_upstream(raw, exc):
                return False
            try:
                data = json.loads(raw['body'])
            except ValueError:
                return raw['status_code'] != 200
            if not isinstance(data, dict):
                return False
            if ('model' in data and data['model'] != self.api['model']) or ('provider' in data and str(data['provider']).lower() != self.api['provider'].lower()):
                return False
            usage = data.get('usage')
            if usage is not None:
                if not isinstance(usage, dict):
                    return False
                for key in ('prompt_tokens', 'completion_tokens'):
                    if key in usage and (type(usage[key]) is not int or usage[key] < 0):
                        return False
                details = usage.get('completion_tokens_details') or {}
                if not isinstance(details, dict) or details.get('reasoning_tokens', 0) != 0:
                    return False
            choices = data.get('choices') or []
            if not isinstance(choices, list):
                return False
            for choice in choices:
                if not isinstance(choice, dict) or choice.get('finish_reason') not in (None, 'error'):
                    return False
                message = choice.get('message') or {}
                if not isinstance(message, dict) or message.get('reasoning') or message.get('reasoning_details'):
                    return False
            return True

        def _control(self, status, detail, request_id=None, **details):
            write_status(directory, status, detail=detail, request_id=request_id, **details)
            checkpoint('local_' + status.lower())
            raise LocalRunControl(status, detail)

        def _operator(self, request_id):
            if (directory / 'work/native/STOP').is_file():
                self._control('STOP_REQUESTED', 'operator_stop_file', request_id)
            if (directory / 'PAUSE').is_file():
                self._control('PAUSED', 'operator_pause', request_id)

        def _binding(self, payload, request_id, schema, spec):
            if not re.fullmatch('[a-f0-9]{64}', request_id):
                raise OpenRouterTransportError('openrouter_invalid_request_id')
            if spec is None:
                prompt, cap = self._request(payload)
                tokens = self._count_prompt(prompt)
            else:
                prompt, tokens = self.verify_frozen_request(payload, schema, spec)
                cap = spec['output_token_cap']
            if tokens + cap > self._context_tokens:
                raise OpenRouterTransportError('openrouter_local_context_limit')
            body = self._request_body(prompt, schema, cap)
            reserve = (Decimal(262144) * Decimal(str(self.api['prompt_price_usd_per_million'])) + Decimal(cap) * Decimal(str(self.api['completion_price_usd_per_million']))) / Decimal(1000000)
            return {'version': 'openrouter-attempt-v1', 'request_id': request_id, 'body': body,
                    'body_sha256': fingerprint(body), 'payload_sha256': sha256(payload).hexdigest(),
                    'schema_sha256': fingerprint(schema), 'local_estimated_input_tokens': tokens,
                    'reserved_cost_usd': str(reserve), 'transport_fingerprint': fingerprint(self.api)}, cap

        def _wait(self, folder, raw, request_id, index):
            path = folder / 'wait.json'
            raw_hash = fingerprint(raw)
            if path.exists():
                try:
                    wait = json.loads(path.read_bytes())
                except (OSError, ValueError):
                    self._control('WAITING_RECONCILIATION', 'invalid_wait_binding', request_id)
                if (not isinstance(wait, dict) or set(wait) != {'version', 'request_id', 'retry_index', 'raw_sha256', 'policy_sha256', 'scheduled_at', 'retry_at'}
                        or wait['version'] != 'local-provider-wait-v1' or wait['request_id'] != request_id
                        or type(wait['retry_index']) is not int or wait['retry_index'] != index or wait['raw_sha256'] != raw_hash or wait['policy_sha256'] != fingerprint(policy)
                        or any(type(wait[k]) not in (int, float) or not math.isfinite(wait[k]) for k in ('scheduled_at', 'retry_at'))
                        or wait['retry_at'] < wait['scheduled_at']):
                    self._control('WAITING_RECONCILIATION', 'invalid_wait_binding', request_id)
                baseline = policy['delays_seconds'][min(index, len(policy['delays_seconds']) - 1)]
                minimum = max(baseline, retry_after(raw, raw['received_at']))
                maximum = max(baseline * (1 + policy['jitter_fraction']), retry_after(raw, raw['received_at']))
                if (wait['scheduled_at'] != raw['received_at'] or wait['retry_at'] < wait['scheduled_at'] + minimum - 1e-6
                        or wait['retry_at'] > wait['scheduled_at'] + maximum + 1e-6):
                    self._control('WAITING_RECONCILIATION', 'invalid_wait_binding', request_id)
            else:
                now = raw['received_at']
                delay = policy['delays_seconds'][min(index, len(policy['delays_seconds']) - 1)]
                draw = jitter()
                if type(draw) not in (int, float) or not math.isfinite(draw) or not 0 <= draw <= 1:
                    raise ValueError('Invalid jitter source')
                delay = max(delay * (1 + policy['jitter_fraction'] * draw), retry_after(raw, now))
                wait = {'version': 'local-provider-wait-v1', 'request_id': request_id, 'retry_index': index,
                        'raw_sha256': raw_hash, 'policy_sha256': fingerprint(policy), 'scheduled_at': now, 'retry_at': now + delay}
                self._write(path, wait)
                checkpoint('openrouter_wait_scheduled')
            write_status(directory, 'WAITING_PROVIDER', request_id=request_id, retry_count=index,
                         next_retry_at=wait['retry_at'], http_status=raw['status_code'])
            while clock() < wait['retry_at']:
                self._operator(request_id)
                try:
                    sleeper(min(policy['poll_seconds'], max(0, wait['retry_at'] - clock())))
                except KeyboardInterrupt:
                    self._control('PAUSED', 'operator_interrupt_during_provider_wait', request_id,
                                  retry_count=index, next_retry_at=wait['retry_at'])
            self._operator(request_id)

        def _continue(self, payload, request_id, schema, receipt, spec, *, recover):
            binding, cap = self._binding(payload, request_id, schema, spec)
            receipt.update(backend=self.backend, local_estimated_input_tokens=binding['local_estimated_input_tokens'],
                           transport_fingerprint=fingerprint(self.api), output_token_cap=cap)
            base_folder = self._attempt_folder(request_id, 0)
            if recover and not base_folder.is_dir():
                self._control('WAITING_RECONCILIATION', 'missing_original_attempt', request_id)
            candidates = list(self.directory.glob(request_id + '-retry*'))
            indices = []
            for candidate in candidates:
                match = re.fullmatch(re.escape(request_id) + r'-retry([1-9][0-9]*)', candidate.name)
                if not match or not candidate.is_dir():
                    self._control('WAITING_RECONCILIATION', 'invalid_attempt_chain', request_id)
                indices.append(int(match.group(1)))
            indices.sort()
            if indices != list(range(1, len(indices) + 1)) or (indices and not base_folder.is_dir()):
                self._control('WAITING_RECONCILIATION', 'invalid_attempt_chain', request_id)
            if base_folder.exists() and not recover:
                self._control('WAITING_RECONCILIATION', 'existing_attempt_requires_resume', request_id)
            failed = []
            index = 0
            posts_this_invocation = 0
            while True:
                folder = self._attempt_folder(request_id, index)
                expected = {**binding, **({'retry_index': index} if index else {})}
                if folder.exists():
                    try:
                        attempt = json.loads((folder / 'attempt.json').read_bytes())
                    except (OSError, ValueError):
                        self._control('WAITING_RECONCILIATION', 'missing_or_invalid_attempt', request_id)
                    if (attempt != expected or type(attempt.get('retry_index', 0)) is not int
                            or type(attempt.get('local_estimated_input_tokens')) is not int):
                        self._control('WAITING_RECONCILIATION', 'attempt_binding_mismatch', request_id)
                    if not (folder / 'response.json').is_file():
                        self._control('WAITING_RECONCILIATION', 'openrouter_response_unknown', request_id, retry_count=index)
                    try:
                        raw = json.loads((folder / 'response.json').read_bytes())
                    except (OSError, ValueError):
                        self._control('WAITING_RECONCILIATION', 'invalid_saved_response', request_id)
                else:
                    self._operator(request_id)
                    key = os.environ.get('OPENROUTER_API_KEY')
                    if not key:
                        raise OpenRouterTransportError('openrouter_missing_auth')
                    write_status(directory, 'RUNNING', request_id=request_id, retry_count=index, stage='controller_preparing_submission')
                    self._write(folder / 'attempt.json', expected)
                    checkpoint('openrouter_attempt_before_post')
                    receipt.update(submission_attempted=True, retry_count=index)
                    started = perf_counter()
                    try:
                        posts_this_invocation += 1
                        response = self.session.post(
                            self.api['base_url'] + '/chat/completions', json=binding['body'],
                            headers={'Authorization': 'Bearer ' + key, 'Content-Type': 'application/json'},
                            timeout=(10, self.api['timeout_seconds']), allow_redirects=False)
                    except (Exception, KeyboardInterrupt) as exc:
                        receipt.update(exception_type=type(exc).__name__, prior_failed_attempts=failed)
                        self._control('WAITING_RECONCILIATION', 'openrouter_response_unknown', request_id, retry_count=index)
                    headers = getattr(response, 'headers', {}) or {}
                    raw = {'status_code': response.status_code, 'body': response.text, 'http_elapsed_ms': (perf_counter() - started) * 1000, 'received_at': clock(),
                           'headers': {str(k).lower(): str(v) for k, v in headers.items() if str(k).lower() in ('retry-after', 'x-request-id')}}
                    self._write(folder / 'response.json', raw)
                    checkpoint('openrouter_raw_response_received')
                if (not isinstance(raw, dict) or type(raw.get('status_code')) is not int or not isinstance(raw.get('body'), str)
                        or not isinstance(raw.get('headers'), dict)
                        or any(type(raw.get(k)) not in (int, float) or not math.isfinite(raw[k]) or raw[k] < 0 for k in ('received_at', 'http_elapsed_ms'))):
                    self._control('WAITING_RECONCILIATION', 'invalid_saved_response', request_id)
                attempt_receipt = {'request_id': request_id, 'backend': self.backend, 'submission_attempted': True,
                                   'local_estimated_input_tokens': binding['local_estimated_input_tokens'],
                                   'transport_fingerprint': fingerprint(self.api), 'output_token_cap': cap, 'retry_index': index}
                try:
                    reply = self._reply(raw, attempt_receipt, cap)
                except OpenRouterTransportError as exc:
                    if exc.unknown:
                        self._control('WAITING_RECONCILIATION', str(exc), request_id, retry_count=index)
                    receipt.update(attempt_receipt, retry_count=index, prior_failed_attempts=failed)
                    if not self._transient(raw, exc):
                        if index < len(indices):
                            self._control('WAITING_RECONCILIATION', 'retry_after_nontransient_error', request_id)
                        raise
                    failed.append(self._failed_summary(folder, raw, attempt_receipt, str(exc), index))
                    self._wait(folder, raw, request_id, index)
                    index += 1
                    continue
                if index < len(indices):
                    self._control('WAITING_RECONCILIATION', 'retry_after_success', request_id)
                receipt.update(attempt_receipt, retry_count=index, prior_failed_attempts=failed,
                               recovered_without_post=recover and posts_this_invocation == 0,
                               recovery_invocation=recover, posts_this_invocation=posts_this_invocation)
                write_status(directory, 'RUNNING', request_id=request_id, retry_count=index, stage='controller_response_received')
                return reply

        def _send(self, payload, request_id, schema, receipt, *, frozen_spec=None):
            return self._continue(payload, request_id, schema, receipt, frozen_spec, recover=False)

        def recover_reply(self, payload, request_id, schema, spec):
            receipt = {'request_id': request_id, 'backend': self.backend, 'submission_attempted': False}
            self.receipts.append(receipt)
            return self._continue(payload, request_id, schema, receipt, spec, recover=True)

    return WaitingLocalAPI
