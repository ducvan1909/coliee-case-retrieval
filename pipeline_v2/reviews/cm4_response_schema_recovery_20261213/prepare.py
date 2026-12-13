"""Prepare the audited named-run continuation offline; never execute inference."""
import json
from pathlib import Path

from pipeline_v2.experiments.cm4_local_runtime import migration
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage


def main():
    root = Path.cwd()
    baseline = storage.read(root / 'cache/cm4-response-schema-audit-20261213/BASELINE.json')
    source = Path(baseline['source'])
    if storage.digest(source / 'RUN.json') != baseline['source_run_sha256']:
        raise ValueError('Audited source RUN changed')
    for row in baseline['cases']:
        for name, pin in row['hashes'].items():
            if storage.digest(source / row['run_relative'] / name) != pin:
                raise ValueError('Audited source artifact changed: ' + row['query_id'] + '/' + name)
    value = migration.migrate(root, source.name, storage_mode='reference')
    storage.write(root / 'cache/cm4-response-schema-audit-20261213/PREPARED.json', value)
    print(json.dumps({key: value.get(key) for key in (
        'status', 'name', 'run', 'resume_command', 'storage_mode', 'accounting_scope',
        'guard', 'controller_caps', 'provider_calls', 'modal_calls')}, indent=2))


if __name__ == '__main__':
    main()
