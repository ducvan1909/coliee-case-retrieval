"""Create synthetic native LIVE fixtures only, never a real campaign."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
import json
import os
import shutil
import subprocess
import sys


def create(output, *, repo, assets_root, metadata_root=None, cases=None):
    from . import controller
    from pipeline_v2.experiments.cm4_r32_runtime_compat.core import git_sources, git
    output=Path(output).resolve();repo=Path(repo).resolve();assets=Path(assets_root).resolve()
    if output.exists():raise ValueError('Fresh synthetic fixture output required')
    output.mkdir(parents=True);pilot=output/'pilot';pilot.mkdir()
    meta=Path(metadata_root or assets)
    audit=json.loads((meta/'pipeline_v2/reviews/cm4_r32b2_ag_verification_20261220/CODE_PIN_AUDIT.json').read_bytes())
    actual={r['query_case_id']:json.loads((meta/r['plan_path']).read_bytes()) for r in audit['cases']}
    selected=cases or list(controller.CASE_RUNTIME)
    approved={
        '016438.txt':('PROD_SELECTED10_EVFIX','3a111eb63a705ff7794113ab4112e9d0ebbc825a1aadecc18fbf6fbe9c431595'),
        '024310.txt':('PROD_SELECTED10_EVFIX','1817549ab2003a96c8aa1b4a2fab81476ed02aef6a56d9462d3825f195b129fd'),
        '028250.txt':('PROD_CONTINUE_C74BFD','93fa25daad49ad8819d67e8bc36dec7186d07e216df96d95e1f9d258e4a1e058'),
        '038947.txt':('PROD_CONTINUE_C74BFD','b2a2fa522f2ec8ed22932a95b9ed18e662adf675720d78f7828171dfa031c81f'),
        '053591.txt':('PROD_SELECTED10_EVFIX','f5ec8c8d69bfe189d4c5134c4fe659a5b1491af6eff6c8789f8972d0871a55f9')}
    views={};sessions=[];prefixes={}
    for revision in controller.RUNTIMES:
        root=output/'runtime-views'/revision;root.mkdir(parents=True)
        source=git_sources(repo,revision)
        for name,raw in source.items():
            p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(raw)
        tree=git(repo,'ls-tree','-r','--name-only',revision).decode().splitlines()
        for name in tree:
            if name.startswith('pipeline_v2/configs/') and name.endswith('.json'):
                p=root/name;p.parent.mkdir(parents=True,exist_ok=True);p.write_bytes(git(repo,'show',revision+':'+name))
        relevant=[case for case in selected if controller.CASE_RUNTIME[case]==revision]
        sample=actual[next(case for case in controller.CASE_RUNTIME if controller.CASE_RUNTIME[case]==revision)]
        tokenizer=sample['settings']['tokenizer_dir']
        for name,pin in sample['effective_controller']['assets'].items():
            original=assets/tokenizer/name
            if sha256(original.read_bytes()).hexdigest()!=pin:raise ValueError('Controller fixture asset drift')
            p=root/tokenizer/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(original,p)
        lock=json.loads((root/'pipeline_v2/configs/qwen3_embedding_4b_tokenizer.lock.json').read_bytes())
        for name,pin in lock['files'].items():
            original=assets/lock['assets_dir']/name
            if sha256(original.read_bytes()).hexdigest()!=pin['sha256']:raise ValueError('Embedding fixture asset drift')
            p=root/lock['assets_dir']/name;p.parent.mkdir(parents=True,exist_ok=True);shutil.copyfile(original,p)
        snapshot=dict(full_manifest_sha256=sha256(b'fixture-full').hexdigest(),sparse_manifest_sha256=sha256(b'fixture-sparse').hexdigest(),embedding_fingerprint='fixture-embedding',collection='fixture-only')
        candidates={case:['candidate1-'+case,'candidate2-'+case] for case in relevant}
        data=root/'data/task1_train_files_2026/cases';data.mkdir(parents=True)
        for case in relevant:
            (data/case).write_text('The Court applied the notice fairness rule in this dispute.',encoding='utf-8')
            for candidate in candidates[case]:
                (data/candidate).write_text(candidate+' identity header. '+'background '*1700,encoding='utf-8')
        dump(root/'FIXTURE_ASSETS.json',{'snapshot':snapshot,'candidates':candidates})
        views[revision]={'assets_root':str(root),'executing_root':str(root)}
        for case in relevant:
            orig=actual[case]
            plan={k:deepcopy(orig[k]) for k in ('settings','options','configuration','effective_controller')}
            files={p.relative_to(root).as_posix():{'sha256':sha256(p.read_bytes()).hexdigest()} for p in data.iterdir()}
            plan.update(query_id=case,source_sha256=files['data/task1_train_files_2026/cases/'+case]['sha256'],manifest={'code':orig['manifest']['code'],'files':files,'retrieval':{'expected_snapshot':snapshot}})
            directory=output/'seeds'/case
            request=dict(runtime_root=str(root),adapter_root=str(repo),code={n:sha256(b).hexdigest() for n,b in source.items()},directory=str(directory),pilot_root=str(pilot),plan=plan,run_id=approved[case][0],search_query_id=approved[case][1])
            env={k:v for k,v in os.environ.items() if k.upper() in ('SYSTEMROOT','WINDIR','PATH','TEMP','TMP','LANG')}
            command=[sys.executable,'-I','-X','utf8','-B',str(Path(__file__).with_name('fixture_bootstrap.py'))]
            result=subprocess.run(command,input=json.dumps(request),text=True,encoding='utf-8',capture_output=True,env=env,cwd=root,timeout=120)
            if result.returncode:raise RuntimeError('Fixture seed failed '+case+': '+result.stderr[-8000:])
            seeded=json.loads(result.stdout);prefix_id=sha256((case+seeded['prefix_sha256']).encode()).hexdigest()
            prefixes[prefix_id]={'prefix_sha256':seeded['prefix_sha256'],'source_ledger_sha256':'synthetic-'+case,'usage':{'status':'KNOWN','usage':seeded['usage']},'shared_prefix_counted_once':True}
            for variant in ('BASELINE','CONTEXT'):
                sid=sha256(json.dumps(['cm4-r32-pilot',seeded['scope'],variant],sort_keys=True,separators=(',',':'),ensure_ascii=False).encode()).hexdigest()
                directory=pilot/'sessions'/sid
                immutable={p.relative_to(directory).as_posix():sha256(p.read_bytes()).hexdigest() for p in directory.rglob('*') if p.is_file() and 'native' not in p.relative_to(directory).parts}
                sessions.append(dict(session_id=sid,scope=seeded['scope'],variant=variant,runtime=revision,prefix_id=prefix_id,prefix_event_count=seeded['prefix_events'],files=immutable,initial_head=seeded.get('head')))
    package=Path(__file__).parent
    manifest={'schema':'cm4-r32-native-pilot-v1','profile':'TEST_NATIVE','physical_root':str(pilot),'assets_root':str(assets),'runtime_views':views,'policy':{'profile':'TEST_NATIVE','model':sample['effective_controller']['transport']['model'],'max_requests':20,'input_token_cap':8500,'output_token_cap':1024},'sessions':sessions,'prefix_accounting':prefixes,'candidate_pair_counts':{'BASELINE':len(selected)*2,'CONTEXT':len(selected)},'runtime_ready':False,'factory_code':{p.name:sha256(p.read_bytes()).hexdigest() for p in (package/'vendor/cm4_r32_pilot').glob('*.py')},'fixture_only':True}
    if hasattr(controller,'runner_binding'):manifest['runner_binding']=controller.runner_binding()
    dump(pilot/'MANIFEST.json',manifest)
    # SQLite creation is explicit for fresh synthetic output, never a recovery path.
    import sqlite3
    db=sqlite3.connect(pilot/'registry.sqlite3')
    db.executescript('PRAGMA synchronous=FULL; CREATE TABLE meta(key TEXT PRIMARY KEY,value TEXT NOT NULL); CREATE TABLE sessions(id TEXT PRIMARY KEY,state TEXT NOT NULL,requests INTEGER NOT NULL,head TEXT); CREATE TABLE attempts(id TEXT PRIMARY KEY,session_id TEXT NOT NULL,native_id TEXT NOT NULL,binding TEXT NOT NULL,state TEXT NOT NULL,reservation TEXT NOT NULL,receipt TEXT,UNIQUE(session_id,native_id));')
    db.execute('INSERT INTO meta VALUES (?,?)',('manifest_sha256',sha256((pilot/'MANIFEST.json').read_bytes()).hexdigest()))
    for s in sessions:
        raw=(pilot/'sessions'/s['session_id']/'prefix.jsonl').read_bytes();events=[json.loads(line) for line in raw.splitlines()]
        head=sha256(json.dumps(events,sort_keys=True,ensure_ascii=False,separators=(',',':')).encode()).hexdigest()
        db.execute('INSERT INTO sessions VALUES (?,?,?,?)',(s['session_id'],'ACTIVE',0,head))
    db.commit();db.close()
    return pilot


def dump(path,value):
    Path(path).write_bytes((json.dumps(value,ensure_ascii=False,sort_keys=True)+'\n').encode())


def refresh_pristine_binding(pilot):
    """Rebind code of a synthetic zero-attempt fixture only; never reset state."""
    from . import controller
    import sqlite3
    pilot=Path(pilot).resolve(strict=True)
    m=json.loads((pilot/'MANIFEST.json').read_bytes())
    if m.get('profile')!='TEST_NATIVE' or m.get('fixture_only') is not True or m['physical_root']!=str(pilot):
        raise ValueError('Only an owned pristine synthetic fixture can be rebound')
    if (pilot/'SEALED.json').exists():raise ValueError('Sealed input cannot be rebound')
    db=sqlite3.connect((pilot/'registry.sqlite3').as_uri()+'?mode=rw',uri=True)
    try:
        if db.execute('SELECT count(*) FROM attempts').fetchone()[0] or db.execute('SELECT sum(requests) FROM sessions').fetchone()[0]:
            raise ValueError('Fixture already has request attempts; no rebinding allowed')
        if any(p.stat().st_size for p in pilot.glob('sessions/*/HTTP_FIXTURE.jsonl')):
            raise ValueError('Fixture has HTTP history')
        for session in m['sessions']:
            path=pilot/'sessions'/session['session_id']/'native/events.sqlite3'
            with sqlite3.connect(path.as_uri()+'?mode=ro',uri=True) as native:
                rows=native.execute('SELECT record FROM events WHERE seq > ?', (session['prefix_event_count'],)).fetchall()
                if any(json.loads(raw)['kind']=='request_admitted' for raw, in rows):raise ValueError('Unregistered native admission')
        m['runner_binding']=controller.runner_binding()
        package=Path(__file__).parent/'vendor/cm4_r32_pilot'
        m['factory_code']={p.name:sha256(p.read_bytes()).hexdigest() for p in package.glob('*.py')}
        dump(pilot/'MANIFEST.json',m)
        db.execute('UPDATE meta SET value=? WHERE key="manifest_sha256"',(sha256((pilot/'MANIFEST.json').read_bytes()).hexdigest(),));db.commit()
    finally:db.close()
    return pilot


if __name__=='__main__':
    import argparse
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--output',required=True);p.add_argument('--repo',required=True);p.add_argument('--assets-root',required=True)
    a=p.parse_args();print(create(a.output,repo=a.repo,assets_root=a.assets_root))
