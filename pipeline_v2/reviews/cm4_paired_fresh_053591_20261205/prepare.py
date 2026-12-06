"""Create local immutable preparation only; no Modal deployment or inference."""
import json
from .package import prepare

if __name__ == '__main__':
    plan = prepare()
    print(json.dumps({'status': 'LOCAL_PREPARED', 'run_id': plan['run_id'],
                      'configured_version': plan['configured_version'], 'upload_bytes': plan['upload_bytes'],
                      'archive_upload_reused': True, 'provider_calls': 0, 'deploy_calls': 0}))
