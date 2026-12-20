"""Reviewed validator symbols extracted from recorded historical source."""

from pipeline_v2.agent_harness.contracts import fingerprint
from .contracts import scores_valid, read, costs


def signature(arm, bundle):
    return fingerprint([{k: arm[k] for k in ('run_id', 'query_case_id', 'search_query_id', 'need_id', 'query_sha256', 'documents_sha256', 'passages', 'pair_tokens')}, {k: arm.get(k) for k in ('preparation_binding', 'original_preparation_binding', 'admission_sha256', 'new_mapping_status')}, bundle['scorer'], bundle['mode']])

def receipt_valid(result, arm, logical, attempt, bundle, directory=None):
    if result.get('logical_id') != logical or result.get('attempt_id') != attempt or result.get('mode') != bundle['mode']:
        raise ValueError('Foreign receipt/attempt/mode')
    scorer = bundle['scorer']
    if result.get('model') != scorer['model'] or result.get('revision') != scorer['revision']:
        raise ValueError('Receipt scorer drift')
    scores_valid(result.get('scores'), len(arm['documents']))
    if type(result.get('pair_tokens')) is not list or any((type(n) is not int or not 0 < n <= scorer['max_tokens'] for n in result['pair_tokens'])) or result['pair_tokens'] != arm['pair_tokens']:
        raise ValueError('Receipt tokenizer drift')
    if type(result.get('input_tokens')) is not int or type(result.get('output_tokens')) is not int or result['input_tokens'] != sum(arm['pair_tokens']) or (result['output_tokens'] != 0):
        raise ValueError('Receipt token usage mismatch')
    if directory is not None:
        submission_path = directory / 'submission.json'
        if not submission_path.exists():
            paths = list((directory / 'client').glob('*/submission.json'))
            if len(paths) != 1:
                raise ValueError('Submission proof unavailable')
            submission_path = paths[0]
        submission = read(submission_path)
        if not result.get('call_id') or result['call_id'] != submission.get('call_id'):
            raise ValueError('Receipt call ID mismatch')
    padded = costs(arm)['tokens']
    if 'padded_input_tokens' in result and (type(result['padded_input_tokens']) is not int or result['padded_input_tokens'] != padded):
        raise ValueError('Padding/batch token mismatch')
    if bundle['mode'] == 'real':
        from pipeline_v2.experiments.context_manager_v2.reranker_modal import ModalReranker
        request = fingerprint([scorer[k] for k in ('app_name', 'model', 'revision', 'instruction', 'max_tokens', 'batch_size', 'function_id')] + [arm['query'], arm['documents']])
        ModalReranker._validate(result, request, len(arm['documents']))
