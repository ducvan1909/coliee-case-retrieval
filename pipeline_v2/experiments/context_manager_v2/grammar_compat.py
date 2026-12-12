"""Chutes/XGrammar JSON-Schema compatibility and durable invalid-request checks.

Integrated directly into context_manager_v2 rather than monkey-patched via
overlay scopes:
- Strips conflicting `pattern` keywords from string schemas that already carry
  `minLength`/`maxLength` bounds (rejected by Chutes XGrammar with HTTP 200 +
  error 400).
- Enforces the corresponding content checks on the host in `check_reason`.
- Detects confirmed upstream invalid-request receipts so the runtime pauses
  nonterminally across restarts instead of terminalizing.
"""
import re

from jsonschema.exceptions import ValidationError
from pipeline_v2.agent_harness.contracts import WorkflowPaused

VERSION = 'cm4-chutes-grammar-compat-v1'
INVALID_REQUEST = 'openrouter_upstream_invalid_request'


def compatible_schema(value, field=None):
    """Preserve length bounds and move conflicting text-pattern checks to host."""
    if isinstance(value, list):
        return [compatible_schema(item, field) for item in value]
    if not isinstance(value, dict):
        return value
    result = {key: compatible_schema(item, key) for key, item in value.items()}
    if 'pattern' in result and ('minLength' in result or 'maxLength' in result):
        supported = (
            (field == 'reason' and result['pattern'] == r'^\S[\s\S]{2,}\S$'
             and result.get('minLength') == 4 and result.get('maxLength') == 160)
            or (field == 'unresolved_reason' and result['pattern'] == r'\S'
                and result.get('minLength') == 1 and result.get('maxLength') == 240)
        )
        if not supported:
            raise WorkflowPaused('PAUSED', 'grammar_compat:unsupported_pattern_length_constraint')
        result.pop('pattern')
    return result


def check_reason(action, *, unresolved=False, passage_mode=False):
    args = action.get('args', {})
    if action.get('action') == 'release_requested_evidence':
        reason = args.get('reason')
        if (not isinstance(reason, str) or not 4 <= len(reason) <= 160
                or re.fullmatch(r'\S[\s\S]{2,}\S', reason) is None):
            raise ValidationError('Evidence release requires a bounded explicit reason')
    if action.get('action') == 'conclude_search_query' and unresolved:
        reason = args.get('reason' if passage_mode else 'unresolved_reason')
        if not isinstance(reason, str) or not reason.strip():
            raise ValidationError('Unresolved query requires a disposition reason')


def invalid_request_receipt(receipt):
    return bool(
        receipt
        and receipt.get('error') == INVALID_REQUEST
        and receipt.get('status') == 'error'
    )
