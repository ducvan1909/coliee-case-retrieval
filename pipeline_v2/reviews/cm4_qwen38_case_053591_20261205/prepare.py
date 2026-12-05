"""Local-only immutable preparation for query case 053591.txt."""
from pathlib import Path
import json
from pipeline_v2.experiments.cm4_modal_runtime.configured_operator import prepare

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]

if __name__ == '__main__':
    plan = prepare(ROOT, OUT)
    print(json.dumps({'status': 'LOCAL_PREPARED', 'run_id': plan['run_id'],
                      'query_id': plan['query_id'], 'upload_bytes': plan['upload_bytes'],
                      'budgets': plan['budgets'], 'provider_calls': 0, 'deploy_calls': 0}))
