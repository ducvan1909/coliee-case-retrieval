"""Reviewed validator symbols extracted from recorded historical source."""

from pipeline_v2.agent_harness.contracts import fingerprint
from .engine import receipt_valid


def validate_receipt(receipt,arm,logical,attempt,bundle,directory=None):
    receipt_valid(receipt,arm,logical,attempt,bundle,directory)
    expected=fingerprint([bundle['scorer'][k] for k in ('app_name','model','revision','instruction','max_tokens','batch_size','function_id')]+[arm['query'],arm['documents']])
    if ('request_id' in receipt or bundle['mode']=='real') and receipt.get('request_id')!=expected:
        raise ValueError('Receipt request fingerprint mismatch')
