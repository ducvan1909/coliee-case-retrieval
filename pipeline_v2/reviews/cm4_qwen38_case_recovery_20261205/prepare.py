"""Local successor preparation; no provider/deployment or owner mutation."""
from pathlib import Path
import json
from pipeline_v2.experiments.cm4_modal_runtime.configured_recovery_operator import prepare

OUT = Path(__file__).resolve().parent
ROOT = OUT.parents[2]

if __name__ == '__main__':
    plan = prepare(ROOT, OUT)
    print(json.dumps({'status': 'LOCAL_PREPARED_SUCCESSOR', 'run_id': plan['run_id'],
                      'bundle_id': plan['bundle_id'], 'upload_bytes': plan['upload_bytes'],
                      'retained_owner': True, 'provider_calls': 0, 'deploy_calls': 0}), flush=True)
