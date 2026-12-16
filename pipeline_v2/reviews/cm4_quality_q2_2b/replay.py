"""Offline replay of ONLY the two authorized old AG directories; no inference.

Run from the review-quality checkout with the repository venv. Stage snapshots
are immutable audit code, not alternative production feature flags.
"""
import argparse
import csv
import hashlib
import importlib.util
import json
from pathlib import Path
import shutil
import sys

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT))
PACKAGE = 'pipeline_v2.experiments.context_manager_v2'

def load(name, path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    sys.modules[name] = mod
    spec.loader.exec_module(mod)
    return mod

def main():
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--old-root', type=Path, required=True)
    ap.add_argument('--stage', required=True)
    ap.add_argument('--snapshot', action='store_true')
    args = ap.parse_args()
    if not args.stage.replace('_', '').isalnum():
        ap.error('stage must be alphanumeric/underscore')
    old = args.old_root.resolve()
    ref = old/'pipeline_v2/reviews/cm4_profile_reference_offline_20261216'
    ev = old/'pipeline_v2/reviews/cm4_profile_eval_f03d4a1'
    proof = json.loads((HERE/'INPUT_CHECKSUMS.json').read_text(encoding='utf-8'))
    # Verify the sealed checksums again through the original checksum files.
    for folder, frozen in zip((ref, ev), proof):
        if hashlib.sha256((folder/'CHECKSUMS.sha256').read_bytes()).hexdigest() != frozen['checksums_sha256']:
            raise ValueError('checksum manifest changed')
        for line in (folder/'CHECKSUMS.sha256').read_text(encoding='utf-8').splitlines():
            if not line.strip():
                continue
            digest, relative = line.split(maxsplit=1)
            path = (folder/relative.lstrip('*')).resolve()
            if not path.is_relative_to(folder.resolve()):
                raise ValueError('checksum path escapes authorized directory')
            if hashlib.sha256(path.read_bytes()).hexdigest() != digest.lower():
                raise ValueError('old input checksum mismatch: '+str(path))
    stage = HERE/'stages'/args.stage
    stage.mkdir(parents=True, exist_ok=True)
    production = ROOT/'pipeline_v2/experiments/context_manager_v2'
    if args.snapshot:
        for name in ('case_identity_profile.py', 'case_identity_rules.py'):
            if (production/name).exists():
                if (stage/name).exists():
                    raise ValueError('refuse to overwrite stage snapshot')
                shutil.copyfile(production/name, stage/name)
    from pipeline_v2.experiments.context_manager_v2 import whole_case_source_index as idx
    if (stage/'case_identity_rules.py').exists():
        load(PACKAGE+'.case_identity_rules', stage/'case_identity_rules.py')
    cip = load(PACKAGE+'._q22b_stage_profile', stage/'case_identity_profile.py')
    predictor = load('_old_predictor', ev/'predict_profiles.py')
    config = json.loads((ev/'eval_config.json').read_text(encoding='utf-8'))
    if hashlib.sha256(Path(idx.__file__).read_bytes()).hexdigest() != config['expected_index_sha256']:
        raise ValueError('Q2.1 index differs from pinned evaluation version')
    if args.stage == 'baseline' and hashlib.sha256((stage/'case_identity_profile.py').read_bytes()).hexdigest() != config['expected_extractor_sha256']:
        raise ValueError('baseline extractor differs from f03d4a1')
    digest_paths = [stage/'case_identity_profile.py', production/'whole_case_source_index.py']
    if (stage/'case_identity_rules.py').exists():
        digest_paths.append(stage/'case_identity_rules.py')
    predictor.load_isolated_modules = lambda root, config: (cip, idx, {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest()
        for p in digest_paths})
    sys.argv = ['predict_profiles', '--inventory', str(ref/'SAMPLE_INVENTORY.csv'),
                '--corpus-dir', str(old/'data/task1_train_files_2026/cases'),
                '--config', str(ev/'eval_config.json'), '--code-root', str(ROOT),
                '--output-dir', str(stage)]
    predictor.main()
    meta_path = stage/'PREDICTIONS_META.json'
    meta = json.loads(meta_path.read_text(encoding='utf-8'))
    meta['reference_evaluation_commit'] = meta.pop('target_commit')
    meta['stage'] = args.stage
    meta['checkpoint_not_independent_validation'] = True
    meta_path.write_text(json.dumps(meta, indent=2)+'\n', encoding='utf-8')
    scorer = load('_old_scorer', ev/'score_profiles.py')
    summary = scorer.run_scoring(stage/'PREDICTIONS.jsonl', ref/'LABELS.jsonl',
        ref/'EVIDENCE.jsonl', ref/'HARD_NEGATIVES.csv', ev/'eval_config.json', stage)
    if args.stage == 'baseline':
        summary['old_predictions_equal'] = [json.loads(x) for x in (stage/'PREDICTIONS.jsonl').read_text(encoding='utf-8').splitlines()] == [json.loads(x) for x in (ev/'PREDICTIONS.jsonl').read_text(encoding='utf-8').splitlines()]
        for name in ('FIELD_METRICS.csv','ERRORS.csv','HARD_NEGATIVE_RESULTS.csv','P1_STATUS.csv'):
            def rows(p):
                with p.open(encoding='utf-8', newline='') as f:
                    return list(csv.DictReader(f))
            summary[name+'_equal'] = rows(stage/name) == rows(ev/name)
    (stage/'SUMMARY.json').write_text(json.dumps(summary, indent=2)+'\n', encoding='utf-8')
    print(json.dumps(summary))

if __name__ == '__main__':
    main()
