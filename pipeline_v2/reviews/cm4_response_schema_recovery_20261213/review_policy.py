"""Record the explicitly reviewed runtime and derived header transitions."""
from hashlib import sha256
from importlib.metadata import version
from pathlib import Path
import json
import subprocess

from pipeline_v2.agent_harness.contracts import fingerprint
from pipeline_v2.experiments.cm4_local_runtime import migration, train_run
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage

SOURCE_REVISION = 'e1418d0'


def main():
    root = Path.cwd()
    source = root / 'cache/cm4-runs/selected10-evidencefix-20261213'
    parent = storage.read(source / 'RUN.json')
    active = source / 'cases/0004-038947'
    plan = storage.read(active / 'PLAN.json')
    _, _, _, code = train_run._runtime_inputs(root, parent['config_path'], parent['helper_bindings'])
    policy = migration.read_policy(root)
    mappings = [parent['source_pins'], plan['manifest']['code']]
    for path in (active / 'work/waves').glob('*/plan.json'):
        bindings = storage.read(path)['bindings']
        mappings.extend(bindings.get(key, {}) for key in ('code', 'cloud_runtime'))
    for mapping in mappings:
        for name, previous in mapping.items():
            path = root / name
            if path.is_file() and storage.digest(path) != previous:
                pair = {'from': previous, 'to': storage.digest(path)}
                if pair not in policy['changes'].setdefault(name, []):
                    policy['changes'][name].append(pair)
    for name, pin in code.items():
        if name not in parent['source_pins']:
            pair = {'from': None, 'to': pin}
            if pair not in policy['changes'].setdefault(name, []):
                policy['changes'][name].append(pair)
    components = {}
    for name in migration.ASSESSMENT_HEADER_FILES:
        relative = 'pipeline_v2/agent_harness/' + name
        old = subprocess.check_output(['git', 'show', SOURCE_REVISION + ':' + relative], cwd=root)
        new = (root / relative).read_bytes()
        assert sha256(old).hexdigest() == plan['manifest']['code'][relative], relative
        if name != 'ledger.py':
            assert old == new, relative
        components[name] = {'from': sha256(old).hexdigest(), 'to': sha256(new).hexdigest(),
                            'from_normalized': sha256(old.replace(b'\r\n', b'\n')).hexdigest(),
                            'to_normalized': sha256(new.replace(b'\r\n', b'\n')).hexdigest()}
    recipe = {'version': migration.ASSESSMENT_HEADER_VERSION,
              'validator_version': 'm4-assessment-validator-v2', 'jsonschema_version': version('jsonschema'),
              'files': components}
    assert recipe['jsonschema_version'] == '4.26.0'
    policy['header_contract_transitions'] = [recipe]
    (root / migration.POLICY).write_text(json.dumps(policy, indent=2) + '\n', encoding='utf-8')
    print(json.dumps({'reviewed_transition': recipe['version'], 'fingerprints': {
        side: fingerprint([recipe['validator_version'], recipe['jsonschema_version'],
               {name: item[side + '_normalized'] for name, item in components.items()}])
        for side in ('from', 'to')}}, indent=2))


if __name__ == '__main__':
    main()
