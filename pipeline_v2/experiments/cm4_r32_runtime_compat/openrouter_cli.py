"""Offline OpenRouter snapshot matrix. Never prepares or operates campaigns."""
import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
from .core import CASE_RUNTIME, RUNTIMES, git_sources, git, sha, validate_root


AUDIT_PATH = 'pipeline_v2/reviews/cm4_r32b2_ag_verification_20261220/CODE_PIN_AUDIT.json'


def historical_profiles(metadata_root):
    """Read only controller/tokenizer metadata; never operate the historical run."""
    root = Path(metadata_root).resolve()
    audit_path = root / AUDIT_PATH
    audit_bytes = audit_path.read_bytes()
    audit = json.loads(audit_bytes)
    groups = {}
    seen = set()
    for row in audit['cases']:
        case = row['query_case_id']
        if case not in CASE_RUNTIME:
            continue
        if case in seen:
            raise ValueError('Duplicate query case profile metadata')
        seen.add(case)
        path = (root / row['plan_path']).resolve()
        if not path.is_relative_to(root):
            raise ValueError('Profile metadata path outside metadata root')
        raw = path.read_bytes()
        source = json.loads(raw)
        if source['query_id'] != case:
            raise ValueError('Profile metadata query case mismatch')
        original = source['effective_controller']
        keys = ('app','assets','context_tokens','gpu','image','model','output_tokens','revision',
                'serving','structured_outputs','tokenizer_dir','transport','vllm_version')
        profile = {key:original[key] for key in keys if key in original}
        api_keys = ('backend','base_url','completion_price_usd_per_million','max_cost_usd',
                    'model','prompt_price_usd_per_million','provider','quantization','timeout_seconds')
        profile['transport'] = {key:original['transport'][key] for key in api_keys}
        plan = dict(settings=dict(tokenizer_dir=source['settings']['tokenizer_dir']),effective_controller=profile)
        revision = CASE_RUNTIME[case]
        group = groups.setdefault(revision, dict(plan=plan,sources=[]))
        if group['plan'] != plan:
            raise ValueError('Historical controller profiles disagree within runtime')
        group['sources'].append(dict(query_case_id=case,path=str(path),sha256=sha(raw)))
    if seen != set(CASE_RUNTIME):
        raise ValueError('Missing mandatory historical query case metadata')
    return groups, dict(path=str(audit_path),sha256=sha(audit_bytes))


def matrix(repo, assets_root, revisions=None, modes=None, metadata_root=None):
    results=[]
    try:
        profiles, audit_source = historical_profiles(metadata_root or assets_root)
        profile_error = None
    except (OSError, ValueError, KeyError, TypeError) as exc:
        profiles, audit_source = {}, None
        profile_error = "UNKNOWN: historical pilot profile: " + type(exc).__name__ + ": " + str(exc)
    helper_root=Path(__file__).parent
    helper_names=('openrouter_cli.py','openrouter_probe.py','openrouter_guard.py','delivery_guard.py','core.py')
    helper_before={name:sha((helper_root/name).read_bytes()) for name in helper_names}
    for revision in (revisions or RUNTIMES):
        sources=git_sources(repo,revision)
        pins={name:sha(data) for name,data in sources.items()}
        profile=json.loads(git(repo,'show',revision+':pipeline_v2/configs/models/controller-qwen38-openrouter.json'))
        plan=dict(settings=dict(tokenizer_dir='cache/tokenizers/qwen38_27b_fp8'),effective_controller=profile)
        group = profiles.get(revision)
        if group is not None:
            plan = group['plan']
        profile_evidence = dict(status='HISTORICAL_PLAN_VERIFIED' if group else 'UNKNOWN_SOURCE_CONFIG_FALLBACK',
            audit=audit_source,sources=group['sources'] if group else [],
            effective_controller=plan['effective_controller'],tokenizer_dir=plan['settings']['tokenizer_dir'],error=profile_error)
        with tempfile.TemporaryDirectory(prefix='r32b5-snapshot-') as temp:
            root=Path(temp)
            for name,data in sources.items():
                path=root/name; path.parent.mkdir(parents=True,exist_ok=True); path.write_bytes(data)
            path=root/'pipeline_v2/configs/m3_full.json';path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(git(repo,'show',revision+':pipeline_v2/configs/m3_full.json'))
            before=validate_root(root,pins)
            env={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','WINDIR','PATH','TEMP','TMP','LANG')}
            env['OPENROUTER_API_KEY']='offline-fixed-placeholder'
            child=subprocess.run([sys.executable,'-I','-B',str(Path(__file__).with_name('openrouter_probe.py'))],
                input=json.dumps(dict(root=str(root),assets_root=str(Path(assets_root).resolve()),plan=plan,modes=modes,
                    adapter_root=str(Path(__file__).parent.resolve()))).encode(),stdout=subprocess.PIPE,stderr=subprocess.PIPE,
                cwd=root,env=env,timeout=180)
            after=validate_root(root,pins)
            probe=json.loads(child.stdout) if child.returncode==0 else dict(status='BLOCKED_PROBE',error=child.stderr.decode(errors='replace')[-6000:])
        results.append(dict(profile_evidence=profile_evidence,revision=revision,filesystem_before=before,filesystem_after=after,probe=probe))
    helper_after={name:sha((helper_root/name).read_bytes()) for name in helper_names}
    metadata_unchanged=all(sha(Path(source['path']).read_bytes())==source['sha256'] for group in profiles.values() for source in group['sources']) and (audit_source is None or sha(Path(audit_source['path']).read_bytes())==audit_source['sha256'])
    verified=bool(profiles) and profile_error is None and metadata_unchanged and helper_before==helper_after and all(r['profile_evidence']['status']=='HISTORICAL_PLAN_VERIFIED' and r['probe']['status']=='OFFLINE_MATRIX_VERIFIED' and r['filesystem_before']['matched']==r['filesystem_before']['total'] and r['filesystem_after']['matched']==r['filesystem_after']['total'] for r in results)
    return dict(status='BLOCKED_NOT_CERTIFIED',technical_status='OFFLINE_MATRIX_VERIFIED' if verified else 'BLOCKED_PROBE',helper_sources_before=helper_before,helper_sources_after=helper_after,operational_status='BLOCKED_WAITING_AG',metadata_unchanged=metadata_unchanged,mandatory_unknown=[] if verified else [profile_error or 'mandatory offline probe failure'],runtime_results=results,real_provider_requests=0,
        real_provider_tokens=0,real_retrieval_calls=0,scope='Native HTTP simulation; historical body audit and historical refit UNKNOWN')


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',required=True)
    parser.add_argument('--assets-root',required=True)
    parser.add_argument('--output',required=True)
    parser.add_argument('--metadata-root',help='Read-only historical PLAN metadata root; defaults to assets root')
    args=parser.parse_args(argv)
    result=matrix(args.repo,args.assets_root,metadata_root=args.metadata_root)
    with Path(args.output).open('x',encoding='utf-8',newline='\n') as stream:
        stream.write(json.dumps(result,ensure_ascii=False,indent=2)+'\n')
    print(json.dumps(dict(status=result['status'],runtimes=[r['probe']['status'] for r in result['runtime_results']])))
    return 2

if __name__=='__main__':
    raise SystemExit(main())
