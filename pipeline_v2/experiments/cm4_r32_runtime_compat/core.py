"""Raw Git source, filesystem and isolated import/API evidence for R3.2b.3a."""
from __future__ import annotations
import argparse
import hashlib
import io
import json
import os
from pathlib import Path, PurePosixPath
import re
import subprocess
import sys
import tempfile

RUNTIMES = ('638ebda3692a0a97057db63a38004526883d7a71',
            'a250c887cd636630c6b33bcf67c2e17d1c06d528',
            'fcd2e0ffeab91742978bb5a20b3db72934b0a77c')
CASE_RUNTIME = dict(zip(('024310.txt','053591.txt','016438.txt','038947.txt','028250.txt'),
                       (RUNTIMES[0],RUNTIMES[0],RUNTIMES[1],RUNTIMES[2],RUNTIMES[2])))
API = {
 'pipeline_v2.experiments.context_manager_v2.engine': ['Engine'],
 'pipeline_v2.agent_harness.ledger': ['Ledger'],
 'pipeline_v2.agent_harness.contracts': ['RunIdentity'],
 'pipeline_v2.experiments.cm4_local_runtime.runner': ['durable_api_transport','reconcile_inflight'],
 'pipeline_v2.experiments.context_manager_v2.prompt_profiles': ['InputPolicy'],
 'pipeline_v2.experiments.context_manager_v2.live': ['survey_runtime_options'],
}

def sha(data):
    return hashlib.sha256(data).hexdigest()

def safe_name(name):
    p = PurePosixPath(name)
    if not isinstance(name, str) or not name or '\\' in name or ':' in name or p.is_absolute() or '..' in p.parts or p.as_posix() != name:
        raise ValueError('Unsafe source path: ' + repr(name))
    return name

def git(repo, *args, input=None):
    return subprocess.run(['git','-C',str(repo),*args], input=input, stdout=subprocess.PIPE,
                          stderr=subprocess.PIPE, check=True).stdout

def git_sources(repo, revision):
    """Return exact tracked Python blobs; no checkout, filters, corpus or assets."""
    if not re.fullmatch(r'[0-9a-f]{40}', revision):
        raise ValueError('A full Git commit ID is required')
    tree = git(repo,'ls-tree','-rz','--full-tree',revision)
    entries = []
    for record in tree.split(b'\0'):
        if not record:
            continue
        meta, raw = record.split(b'\t',1)
        mode, kind, oid = meta.decode('ascii').split()
        name = raw.decode('utf-8')
        if name.endswith('.py'):
            safe_name(name)
            if mode not in ('100644','100755') or kind != 'blob':
                raise ValueError('Nonregular Python source: '+name)
            entries.append((name,oid))
    raw = io.BytesIO(git(repo,'cat-file','--batch',input=''.join(oid+'\n' for _,oid in entries).encode('ascii')))
    sources = {}
    for name,oid in entries:
        header = raw.readline().decode('ascii').strip().split()
        if len(header)!=3 or header[:2]!=[oid,'blob']:
            raise ValueError('Invalid cat-file response: '+name)
        data = raw.read(int(header[2]))
        if len(data)!=int(header[2]) or raw.read(1)!=b'\n':
            raise ValueError('Truncated cat-file response')
        sources[name] = data
    if raw.read():
        raise ValueError('Unexpected cat-file data')
    return sources

def compare_sources(sources, code):
    rows=[]
    if not code:
        raise ValueError('Missing code pins')
    for name,expected in sorted(code.items()):
        safe_name(name)
        if not isinstance(expected,str) or not re.fullmatch('[0-9a-f]{64}',expected):
            raise ValueError('Invalid source digest: '+name)
        data=sources.get(name)
        actual=sha(data) if data is not None else None
        rows.append(dict(path=name,expected=expected,actual=actual,status='MISSING' if actual is None else 'MATCH' if actual==expected else 'MISMATCH'))
    return dict(total=len(rows),matched=sum(r['status']=='MATCH' for r in rows),
                missing=sum(r['status']=='MISSING' for r in rows),
                mismatched=sum(r['status']=='MISMATCH' for r in rows),rows=rows)

def validate_root(root, code):
    """Reusable fast check BEFORE pool allocation; repeat at preflight/execute.

    Caller must fail closed unless matched == total and missing/mismatched == 0.
    Both assets and execution roots must be checked independently.
    """
    root=Path(root).resolve(strict=True)
    sources={}
    for name in code:
        safe_name(name)
        path=(root/name).resolve()
        if not path.is_relative_to(root):
            raise ValueError('Source escapes root: '+name)
        if path.is_file():
            sources[name]=path.read_bytes()
    return compare_sources(sources,code)

def load_plans(metadata_root, audit):
    """Read only plan source pins/options/settings metadata, never ledger/assets."""
    root=Path(metadata_root).resolve(strict=True)
    rows=json.loads(Path(audit).read_text(encoding='utf-8-sig'))['cases']
    plans=[]
    for row in rows:
        name=safe_name(row['plan_path'])
        path=(root/name).resolve(strict=True)
        if not path.is_relative_to(root) or path.name!='PLAN.json':
            raise ValueError('Plan outside metadata root')
        obj=json.loads(path.read_text(encoding='utf-8-sig'))
        plans.append(dict(query_case_id=row['query_case_id'],plan_path=name,
                          code=obj['manifest']['code'],settings=obj.get('settings',{}),options=obj.get('options',{})))
    if len(plans)!=5 or {p['query_case_id'] for p in plans}!=set(CASE_RUNTIME):
        raise ValueError('Audit must contain the exact five approved query case plans')
    return plans

def isolated_probe(root, code, requirements):
    payload=dict(root=str(root),code=code,api=API,requirements=requirements,
                 source_hashes={p.relative_to(root).as_posix():sha(p.read_bytes()) for p in Path(root).rglob('*.py')})
    script=Path(__file__).with_name('probe.py')
    env={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','WINDIR','PATH','TEMP','TMP','LANG')}
    proc=subprocess.run([sys.executable,'-I','-B',str(script)],input=json.dumps(payload).encode(),
                        stdout=subprocess.PIPE,stderr=subprocess.PIPE,cwd=root,env=env,timeout=120)
    if proc.returncode:
        return dict(status='BLOCKED_IMPORT',returncode=proc.returncode,error=proc.stderr.decode('utf-8',errors='replace')[-4000:])
    return json.loads(proc.stdout)

def audit_version(repo, revision, plans, guard_requirements=None):
    sources=git_sources(repo,revision)
    selected=[p for p in plans if CASE_RUNTIME[p['query_case_id']]==revision]
    rows=[]
    for plan in selected:
        rows.append(dict(query_case_id=plan['query_case_id'],plan_path=plan['plan_path'],git=compare_sources(sources,plan['code'])))
    if not rows:
        raise ValueError('No plans for runtime')
    code={}
    for plan in selected:
        for name,digest in plan['code'].items():
            if name in code and code[name]!=digest:
                raise ValueError('Conflicting pins within runtime: '+name)
            code[name]=digest
    with tempfile.TemporaryDirectory(prefix='cm4-r32-compat-') as temp:
        root=Path(temp)
        for name,data in sources.items():
            path=root/name
            path.parent.mkdir(parents=True,exist_ok=True)
            path.write_bytes(data)
        config=root/'pipeline_v2/configs/m3_full.json'
        config.parent.mkdir(parents=True,exist_ok=True)
        config.write_bytes(git(repo,'show',revision+':pipeline_v2/configs/m3_full.json'))
        filesystem=validate_root(root,code)
        compile_errors=[]
        for name,data in sources.items():
            try: compile(data,name,'exec')
            except (SyntaxError,ValueError) as exc: compile_errors.append(dict(path=name,error=str(exc)))
        probe=isolated_probe(root,code,(guard_requirements or {}).get(revision,[]))
        filesystem_after=validate_root(root,code)
    good=all(r['git']['matched']==r['git']['total'] for r in rows) and filesystem['matched']==filesystem['total'] and filesystem_after['matched']==filesystem_after['total']
    status='BLOCKED_SOURCE' if not good else 'BLOCKED_COMPILE' if compile_errors else probe['status']
    return dict(revision=revision,status=status,plans=rows,filesystem=filesystem,filesystem_after_probe=filesystem_after,
                source_files=len(sources),compile_errors=compile_errors,probe=probe,
                limitation='Python source snapshot only. No asset construction, network, provider, corpus or semantic-quality verification.')

def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--repo',required=True)
    parser.add_argument('--metadata-root',required=True)
    parser.add_argument('--audit',required=True)
    parser.add_argument('--guard-requirements',help='Reviewed versioned JSON mapping full runtime commit to requirement rows')
    parser.add_argument('--output',required=True)
    args=parser.parse_args(argv)
    plans=load_plans(args.metadata_root,args.audit)
    guards=json.loads(Path(args.guard_requirements).read_text(encoding='utf-8-sig')) if args.guard_requirements else {}
    result=dict(schema='cm4-r32-runtime-compat-v1',runtime_results=[audit_version(args.repo,r,plans,guards) for r in RUNTIMES],
                usage=dict(real_provider_requests=0,real_provider_tokens=0,real_retrieval_calls=0,
                           mock_usage_note='Synthetic source backend, search and reranker fixture only; no real dataset/model requests.'))
    result['status']='PASS' if all(r['status']=='PASS' for r in result['runtime_results']) else 'BLOCKED'
    output=Path(args.output)
    if output.exists(): raise ValueError('Refusing to overwrite report')
    output.parent.mkdir(parents=True,exist_ok=True)
    output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(status=result['status'],runtimes=[dict(revision=r['revision'],status=r['status']) for r in result['runtime_results']])))
    return 0 if result['status']=='PASS' else 2
