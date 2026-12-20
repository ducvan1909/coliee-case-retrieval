"""R3.2b.4 offline matrix; prototype result is separate from operational certification."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from .core import RUNTIMES, git_sources, git, sha, validate_root, compare_sources, load_plans, CASE_RUNTIME


def matrix(repo, plans=None):
    results = []
    for revision in RUNTIMES:
        sources = git_sources(repo, revision)
        selected = [p for p in (plans or []) if CASE_RUNTIME[p['query_case_id']] == revision]
        pins = {}
        for plan in selected:
            for name, digest in plan['code'].items():
                if name in pins and pins[name] != digest:
                    raise ValueError('Conflicting historical pins')
                pins[name] = digest
        # Without historical PLAN metadata this only measures exact Git blobs.
        code = pins or {name:sha(data) for name,data in sources.items()}
        with tempfile.TemporaryDirectory(prefix='cm4-r32b4-') as temporary:
            root = Path(temporary)
            for name, data in sources.items():
                path = root/name
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(data)
            config = root/'pipeline_v2/configs/m3_full.json'
            config.parent.mkdir(parents=True, exist_ok=True)
            config.write_bytes(git(repo, 'show', revision+':pipeline_v2/configs/m3_full.json'))
            before = validate_root(root, code)
            env = {k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','WINDIR','PATH','TEMP','TMP','LANG')}
            process = subprocess.run([sys.executable,'-I','-B',str(Path(__file__).with_name('delivery_probe.py'))],
                input=json.dumps({'root':str(root), 'guard':str(Path(__file__).with_name('delivery_guard.py').resolve())}).encode(), stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                cwd=root, env=env, timeout=120)
            after = validate_root(root, code)
            probe = json.loads(process.stdout) if process.returncode == 0 else {'status':'BLOCKED_PROBE','error':process.stderr.decode(errors='replace')[-3000:]}
        results.append(dict(revision=revision, historical_plan_pins=bool(pins),
                            git=compare_sources(sources,code),filesystem_before=before,filesystem_after=after,probe=probe))
    return dict(status='PROTOTYPE_GUARD_VERIFIED' if all(r['probe']['status']=='PROTOTYPE_GUARD_VERIFIED' and all(r[key]['matched']==r[key]['total'] and r[key]['total']>0 and not r[key]['missing'] and not r[key]['mismatched'] for key in ('git','filesystem_before','filesystem_after')) for r in results) else 'BLOCKED_PROBE', operational_status='BLOCKED_NOT_CERTIFIED',runtime_results=results,
                real_provider_requests=0,real_provider_tokens=0,real_retrieval_calls=0)


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo', required=True)
    parser.add_argument('--metadata-root')
    parser.add_argument('--audit')
    parser.add_argument('--output', required=True)
    args = parser.parse_args(argv)
    if bool(args.metadata_root) != bool(args.audit):
        parser.error('--metadata-root and --audit must be supplied together')
    result = matrix(args.repo, load_plans(args.metadata_root,args.audit) if args.audit else None)
    with Path(args.output).open('x', encoding='utf-8') as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print(json.dumps({'status':result['status']}))
    return 0 if result['status']=='PROTOTYPE_GUARD_VERIFIED' else 2


if __name__ == '__main__':
    raise SystemExit(main())
