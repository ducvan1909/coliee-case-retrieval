"""Cross-checkout paired orchestration; fixed-module subprocess workers only."""
import ast
import json
import os
from pathlib import Path
import subprocess
from tempfile import TemporaryDirectory
from statistics import median
from .replay import ROOT,digest,fingerprint,git,inspect,write_json,runtime_files
from .controlled import checked,matrix,seal
from .paired_semantics import canonical_evidence,NORMALIZATION
VERSION='cm4-p12-m1-paired-v1'
MODULE='pipeline_v2.experiments.cm4_p11_context_profiling'
RUNTIME=('pipeline_v2/experiments/cm4_modal_runtime/controller_budget.py','pipeline_v2/experiments/context_manager_v2/runtime_snapshot.py')
BASE='58383f0b7fcb1973a8de1e3d11de42c3d866c8ce'
M1='53761fc5801dcd7b1dcf92b3a73ed31838c5e533'
UNSUPPORTED={'events-growing_state-2000','fullness-50','fullness-75','fullness-95','lifecycle-cold'}

def load(path):return json.loads(Path(path).read_bytes())

def fresh(output):
    output=Path(output).resolve()
    if output.exists():raise ValueError('Fresh paired output required')
    output.mkdir(parents=True)
    return output

def symbol(source,name):
    nodes=[n for n in ast.walk(ast.parse(source)) if isinstance(n,ast.FunctionDef) and n.name==name]
    return ast.dump(nodes[0],include_attributes=False) if len(nodes)==1 else None

def branch_binding(label,expected_sha):
    if label not in ('C0','C1') or len(expected_sha)!=40 or git('rev-parse','HEAD')!=expected_sha:
        raise ValueError('Executing checkout HEAD differs from explicit branch pin')
    files={name:digest(ROOT/name) for name in runtime_files()}
    dirty=git('status','--porcelain','--untracked-files=all','--','pipeline_v2')
    if any(line[3:].endswith(('.py','.json')) for line in dirty.splitlines()):
        raise ValueError('Dirty or untracked executable/schema source in checkout')
    for name in RUNTIME:
        current=(ROOT/name).read_text(encoding='utf-8-sig');reference=git('show',(BASE if label=='C0' else M1)+':'+name)
        target='_usage_reason' if name==RUNTIME[0] else 'request_budget_limits'
        if symbol(current,target)!=symbol(reference,target):raise ValueError('Wrong '+label+' runtime symbol: '+target)
        expected_tree=ast.parse(git('show',BASE+':'+name))
        if label=='C1':
            reference_tree=ast.parse(reference)
            replacement=next(n for n in ast.walk(reference_tree) if isinstance(n,ast.FunctionDef) and n.name==target)
            if name==RUNTIME[0]:
                expected_tree.body=[replacement if isinstance(n,ast.FunctionDef) and n.name==target else n for n in expected_tree.body]
                expected_tree.body.insert(2,ast.parse('from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import StateView').body[0])
            else:
                cls=next(n for n in expected_tree.body if isinstance(n,ast.ClassDef) and n.name=='StateView')
                cls.body.insert(next(i for i,n in enumerate(cls.body) if isinstance(n,ast.FunctionDef) and n.name=='__init__')+1,replacement)
        if ast.dump(ast.parse(current),include_attributes=False)!=ast.dump(expected_tree,include_attributes=False):
            raise ValueError('Runtime file differs beyond exact M1 change: '+name)
    toolkit={}
    for name in git('ls-files','pipeline_v2/experiments/cm4_p11_context_profiling').splitlines():
        if name.endswith(('.py','.json','.md')):
            body=(ROOT/name).read_bytes()
            import hashlib
            blob=hashlib.sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()
            committed=git('rev-parse',expected_sha+':'+name)
            if blob!=committed:raise ValueError('Dirty/unpinned toolkit: '+name)
            toolkit[name]=digest(ROOT/name)
    from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import StateView
    if hasattr(StateView,'request_budget_limits')!=(label=='C1'):raise ValueError('Wrong branch accessor presence')
    from pipeline_v2.experiments.context_manager_v2.engine import code_binding
    return {'label':label,'source_revision':expected_sha,'runtime_files':files,'toolkit_files':toolkit,'code_binding':code_binding()}

def compare_bindings(first,second):
    if first['label']!='C0' or second['label']!='C1':raise ValueError('C0/C1 labels required')
    if first['toolkit_files']!=second['toolkit_files']:raise ValueError('C0/C1 toolkit differs')
    a,b=first['runtime_files'],second['runtime_files'];changes={n for n in set(a)|set(b) if a.get(n)!=b.get(n)}
    if {n for n in changes if '/tests/' not in n}!=set(RUNTIME):raise ValueError('Runtime difference must be exactly the two M1 files')
    if any('/tests/' in n and n!='pipeline_v2/experiments/context_manager_v2/tests/test_review_budget_view.py' for n in changes):raise ValueError('Unexpected test difference')
    return sorted(changes)

def pair_plan(matrix_path,metrics_path,output,branches,points=None,survey=False,repeats=5):
    if digest(matrix_path)!='515fa39675f82cc41db5cfb01431ddf0313b03a68b6f718dc20b4ded93d568e7' or digest(metrics_path)!='705953282b13194a542e9e218423de1708b9af0c116d26bc65299d88c47c0426':
        raise ValueError('Accepted AG input checksum mismatch')
    if set(branches)!={'C0','C1'}:raise ValueError('Exactly C0/C1 branches required')
    original=load(matrix_path);metrics=load(metrics_path)
    with TemporaryDirectory() as temp:expected=matrix(Path(temp)/'matrix',1729,5)
    if original!=expected:raise ValueError('AG matrix differs from unchanged seed=1729 repeats=5 plan')
    rows=metrics['points']
    if len({r['point_id'] for r in rows})!=len(rows):raise ValueError('Duplicate AG point IDs')
    passed={r['point_id']:r for r in rows if r['status']=='PASS'}
    if len(passed)!=25 or {r['point_id'] for r in rows if r['status']=='UNSUPPORTED'}!=UNSUPPORTED:raise ValueError('Expected 25 PASS and five unchanged UNSUPPORTED IDs')
    planned={p['point_id']:p for p in original['points']}
    for key,row in passed.items():
        requested=planned[key]['controls'];realized=row['controls']
        if key=='fullness-25':
            if realized!={**requested,'lead_bytes':100}:raise ValueError('AG realized fullness controls differ')
        elif realized!=requested:raise ValueError('AG controls differ: '+key)
    selected=list(points) if points else [p['point_id'] for p in original['points'] if p['point_id'] in passed]
    if len(set(selected))!=len(selected) or not set(selected)<=set(passed):raise ValueError('Only locked AG PASS IDs may be selected')
    if survey:selected.append('phase-survey')
    if repeats<1:raise ValueError('Positive repeats required')
    for branch in branches.values():
        branch['checkout']=str(Path(branch['checkout']).resolve());branch['python']=str(Path(branch['python']).resolve())
        if len(branch['sha'])!=40:raise ValueError('Full branch SHA required')
    if branches['C0']['checkout']==branches['C1']['checkout']:raise ValueError('Two isolated checkouts required')
    root=fresh(output)
    value={'version':VERSION,'matrix_sha256':digest(matrix_path),'metrics_sha256':digest(metrics_path),'matrix':original,
        'accepted_realized_controls':{key:row['controls'] for key,row in passed.items()},'locked_pass_ids':list(passed),'unchanged_unsupported_ids':sorted(UNSUPPORTED),'selected_ids':selected,
        'survey_extra_ids':['phase-survey'] if survey else [],'repeats':repeats,'branches':branches,'normalization':NORMALIZATION}
    write_json(root/'PAIR_PLAN.json',value);(root/'matrix').mkdir();write_json(root/'matrix/MATRIX.json',original);seal(root/'matrix');seal(root)
    return {'status':'PLANNED','plan':str(root/'PAIR_PLAN.json'),'selected_ids':selected}

def invoke(branch,arguments,log):
    env=os.environ.copy();env.pop('PYTHONPATH',None);env['PYTHONDONTWRITEBYTECODE']='1'
    command=[branch['python'],'-B','-m',MODULE,*map(str,arguments)]
    result=subprocess.run(command,cwd=branch['checkout'],env=env,capture_output=True,text=True)
    log.parent.mkdir(parents=True,exist_ok=True)
    write_json(log,{'command':command,'cwd':branch['checkout'],'returncode':result.returncode,'stdout':result.stdout,'stderr':result.stderr})
    if result.returncode:raise ValueError('Paired subprocess failed; see '+str(log))

def build_pair(plan_path,output):
    plan=checked_pair(plan_path);root=fresh(output)
    for label,branch in plan['branches'].items():
        invoke(branch,['build-matrix','--matrix',Path(plan_path).resolve().parent/'matrix/MATRIX.json','--output',root/label,'--points',*plan['selected_ids']],root/(label+'-build-log.json'))
    value={'version':VERSION,'plan':str(Path(plan_path).resolve()),'plan_sha256':digest(plan_path),'fixtures':{label:str(root/label/'FIXTURES.json') for label in ('C0','C1')}}
    write_json(root/'PAIR_FIXTURES.json',value);seal(root);return {'status':'BUILT','fixtures':str(root/'PAIR_FIXTURES.json')}

def checked_pair(path):
    path=Path(path);checks=load(path.parent/'CHECKSUMS.json')
    for name,expected in checks.items():
        target=(path.parent/name).resolve()
        if not target.is_relative_to(path.parent.resolve()) or not target.is_file() or digest(target)!=expected:raise ValueError('Paired checksum mismatch: '+name)
    if path.name not in checks:raise ValueError('Unsealed paired document')
    value=load(path)
    if value['version']!=VERSION:raise ValueError('Paired version mismatch')
    if 'branches' in value:
        with TemporaryDirectory() as temp:expected=matrix(Path(temp)/'matrix',1729,5)
        ids={r['point_id'] for r in expected['points']}-UNSUPPORTED-{'phase-survey'}
        if value.get('matrix')!=expected or set(value.get('locked_pass_ids',[]))!=ids:raise ValueError('Pair plan changed accepted definitions')
        realized={r['point_id']:{**r['controls'],**({'lead_bytes':100} if r['point_id']=='fullness-25' else {})} for r in expected['points'] if r['point_id'] in ids}
        if value.get('accepted_realized_controls')!=realized:raise ValueError('Pair plan changed accepted realized controls')
        if value.get('survey_extra_ids') not in ([],['phase-survey']) or set(value.get('selected_ids',[]))-ids-set(value.get('survey_extra_ids',[])):raise ValueError('Pair plan changed allowed selection')
        if value['branches']['C0']['checkout']==value['branches']['C1']['checkout']:raise ValueError('Two isolated checkouts required')
    from jsonschema import Draft202012Validator,ValidationError
    schema=load(Path(__file__).with_name('paired.schema.json'))
    try:Draft202012Validator(schema).validate(value)
    except ValidationError as exc:raise ValueError('Paired schema invalid: '+exc.message) from exc
    if path.name=='WORKER.json':
        sample=value['sample'];raw=value['raw_evidence']
        if sample['status']!=(raw.get('result') or {}).get('status','exception') or sample['error']!=raw['error'] or not all(sample['cleanup'].values()):
            raise ValueError('Worker sample/raw status, exception or cleanup mismatch')
        canonical=canonical_evidence(value['raw_evidence'],value['binding']['code_binding'])
        if canonical!=value['semantic'] or fingerprint(canonical)!=value['semantic_sha256']:
            raise ValueError('Worker raw evidence/semantic digest mismatch')
    return value

def budget_probe(label):
    from .controlled_fixture import DEFAULT_CONTROLS,construct_controlled,bootstrap
    from .fixture import synthetic_tokenizer
    from .replay import setup_counter
    from .isolation import offline_guard
    from .profiler import CallProfiler
    with TemporaryDirectory(prefix='p12-path-') as temp:
        root=Path(temp);cfg=synthetic_tokenizer(root)
        with offline_guard(root):
            counter=setup_counter({'counter':cfg},root)
            try:
                engine=construct_controlled(DEFAULT_CONTROLS,root/'session',counter);bootstrap(engine,DEFAULT_CONTROLS)
                profiler=CallProfiler()
                with profiler:result=engine.prepare(admit=True)
                calls=profiler.report(0,0)['functions']
            finally:counter.restore()
    usage=sum(r['calls'] for r in calls if r['function']=='_usage_reason' and r['file'].replace('\\','/').endswith('/controller_budget.py'))
    accessor=sum(r['calls'] for r in calls if r['function']=='request_budget_limits' and r['file'].replace('\\','/').endswith('/runtime_snapshot.py'))
    if result['status']!='ready' or usage<1 or (accessor>0)!=(label=='C1'):raise ValueError('Admitting branch budget path probe failed')
    return {'status':'PASS','admit':True,'separate_from_timing':True,'usage_reason_calls':usage,'request_budget_limits_calls':accessor}

def worker(plan_path,fixtures_path,label,point_id,output,kind='verify'):
    plan=checked_pair(plan_path);binding=branch_binding(label,plan['branches'][label]['sha']);bundle=checked(fixtures_path,points=[point_id])
    rows=[p for p in bundle['points'] if p['point_id']==point_id]
    if len(rows)!=1:raise ValueError('Exactly one fixture point required')
    point=rows[0];expected=next(p for p in plan['matrix']['points'] if p['point_id']==point_id)
    if point_id not in plan['selected_ids'] or point['controls']!=plan['accepted_realized_controls'].get(point_id,expected['controls']) or point['status']!='SUPPORTED':raise ValueError('Unsupported or changed fixture controls')
    spec_path=Path(fixtures_path).parent/point['spec'];inspection,spec,events=inspect(spec_path)
    if inspection['status']!='READY':raise ValueError('Fixture revision/hash/boundary verification failed: '+str(inspection))
    if spec['source_revision']!=binding['source_revision'] or spec['runtime_files']!=binding['runtime_files']:raise ValueError('Fixture does not bind branch runtime')
    from .measurement import run_sample
    sample=run_sample(spec_path,spec,events,len(events),point['controls']['lifecycle'],instrumented=kind=='profiled',allocation=kind=='allocation',admit=kind!='verify',paired_capture=True)
    evidence=sample.pop('paired_evidence');normalized=canonical_evidence(evidence,binding['code_binding'])
    result={'version':VERSION,'status':'PASS','binding':binding,'point_id':point_id,'controls':point['controls'],'fixture_sha256':digest(spec_path),
        'fixture_events_sha256':digest(spec_path.parent/spec['events']),'kind':kind,'raw_evidence':evidence,'semantic':normalized,'semantic_sha256':fingerprint(normalized),'sample':sample}
    if kind=='verify':result['budget_probe']=budget_probe(label)
    if sample['error'] or sample['status']!='ready' or not all(sample['cleanup'].values()):result['status']='BLOCKED'
    root=fresh(output);write_json(root/'WORKER.json',result);seal(root);return {'status':result['status'],'worker':str(root/'WORKER.json')}

def pair_inputs(plan_path,fixtures_path):
    plan=checked_pair(plan_path);fixtures=checked_pair(fixtures_path)
    if fixtures['plan_sha256']!=digest(plan_path):raise ValueError('Fixture pair plan digest mismatch')
    return plan,fixtures

def run_workers(plan,fixtures,plan_path,root,point,kind,order):
    results={}
    for label in order:
        directory=root/label
        invoke(plan['branches'][label],['pair-worker','--plan',Path(plan_path).resolve(),'--fixtures',fixtures['fixtures'][label],
            '--branch',label,'--point',point,'--kind',kind,'--output',directory],root/(label+'-log.json'))
        results[label]=checked_pair(directory/'WORKER.json')
    compare_bindings(results['C0']['binding'],results['C1']['binding'])
    differences=[key for key in set(results['C0']['semantic'])|set(results['C1']['semantic']) if results['C0']['semantic'].get(key)!=results['C1']['semantic'].get(key)]
    if differences or any(v['status']!='PASS' for v in results.values()):
        write_json(root/'PARITY_FAILURE.json',{'point_id':point,'kind':kind,'differences':differences})
        raise ValueError('Paired semantic/exception/accounting parity failed: '+str(root))
    return results

def verify_pair(plan_path,fixtures_path,output,points=None):
    plan,fixtures=pair_inputs(plan_path,fixtures_path);root=fresh(output);rows=[];selected=points or plan['selected_ids']
    if not set(selected)<=set(plan['selected_ids']):raise ValueError('Point outside pair plan')
    for point in selected:
        runs=run_workers(plan,fixtures,plan_path,root/point,point,'verify',['C0','C1'])
        rows.append({'point_id':point,'semantic_sha256':runs['C0']['semantic_sha256'],'budget_probes':{k:v['budget_probe'] for k,v in runs.items()}})
    value={'version':VERSION,'status':'PASS','points':rows,'plan_sha256':digest(plan_path),'normalization':NORMALIZATION}
    write_json(root/'PAIR_VERIFICATION.json',value);seal(root);return value

def run_paired(plan_path,fixtures_path,output,points=None,repeats=None,allocation=False):
    plan,fixtures=pair_inputs(plan_path,fixtures_path);root=fresh(output);samples=[]
    selected=points or plan['selected_ids'];count=repeats if repeats is not None else plan['repeats']
    if not set(selected)<=set(plan['selected_ids']) or count<1:raise ValueError('Invalid paired selection/repeats')
    value={'version':VERSION,'status':'RUNNING','plan_sha256':digest(plan_path),'samples':samples,'allocation_separate':allocation,
        'primary_metric':'unprofiled admitting Engine.prepare wall_ns; no path probe in primary interval','normalization':NORMALIZATION,
        'usage':{'provider_requests':0,'helper_requests':0,'provider_cost':0}}
    for repeat in range(count):
        order=['C0','C1'] if repeat%2==0 else ['C1','C0']
        for point in selected:
            pairroot=root/point/str(repeat)
            try:
                verification=run_workers(plan,fixtures,plan_path,pairroot/'verification',point,'verify',order)
                passes={}
                for kind in ['baseline','profiled']+(['allocation'] if allocation else []):
                    passes[kind]=run_workers(plan,fixtures,plan_path,pairroot/kind,point,kind,order)
                for label in ('C0','C1'):
                    expected=passes['baseline'][label]['semantic']
                    if any(run[label]['semantic']!=expected for run in passes.values()):raise ValueError('Within-branch profiling/allocation semantic parity failed')
                samples.append({'point_id':point,'repeat':repeat,'seed':1729,'mode':passes['baseline']['C0']['sample']['mode'],
                    'execution_order':order,'pass_order':list(passes),'status':'PASS','verification':{label:verification[label]['budget_probe'] for label in order},
                    'workers':{kind:{label:str(pairroot/kind/label/'WORKER.json') for label in order} for kind in passes}})
            except (ValueError,OSError) as exc:
                value['status']='BLOCKED';value['blocker']={'point_id':point,'repeat':repeat,'reason':str(exc),'partial_artifacts':str(pairroot)}
                write_json(root/'PAIRED_RUNS.json',value);seal(root);return value
            write_json(root/'PAIRED_RUNS.json',value)
    value['status']='PASS';write_json(root/'PAIRED_RUNS.json',value);seal(root);return value

def sample_metrics(worker):
    sample=worker['sample'];prepare=sample['prepare'];profile=sample.get('profile') or {};functions=profile.get('functions',[])
    return {'wall_ns':prepare['wall_ns'],'cpu_ns':prepare['cpu_ns'],'rss_before_bytes':prepare['rss_before_bytes'],
        'rss_after_bytes':prepare['rss_after_bytes'],'rss_delta_bytes':prepare['rss_delta_bytes'],'rss_peak_bytes':prepare['rss_peak_bytes'],
        'initialization_wall_ns':sample['engine_initialization_resume']['wall_ns'],'warmup_wall_ns':sample['warmup_prepare']['wall_ns'],
        'sync_wall_ns':sample['explicit_sync']['wall_ns'],
        'allocation_peak_bytes':sample['allocation'].get('python_traced_peak_bytes','UNKNOWN') if isinstance(sample['allocation'],dict) else 'UNKNOWN',
        'deepcopy_calls':profile.get('deepcopy_top_level_calls','UNKNOWN'),'deepcopy_visits':profile.get('deepcopy_object_visits_including_memo_hits','UNKNOWN'),
        'budget_wall_ns':sum(r['wall_inclusive_ns'] for r in functions if r['function']=='_usage_reason' and r['file'].replace('\\','/').endswith('/controller_budget.py')) if functions else 'UNKNOWN',
        'remaining_profiled_wall_ns':prepare['wall_ns']-sum(r['wall_inclusive_ns'] for r in functions if r['function']=='_usage_reason' and r['file'].replace('\\','/').endswith('/controller_budget.py')) if functions else 'UNKNOWN'}

def summarize_paired(inputs,output):
    grouped={};pairs=[];seen=set();accepted_plan=None;accepted_bindings={}
    for path in map(Path,inputs):
        value=checked_pair(path)
        if value['status']!='PASS':raise ValueError('No speed deltas for incomplete/failed paired run')
        if accepted_plan is None:accepted_plan=value['plan_sha256']
        elif accepted_plan!=value['plan_sha256']:raise ValueError('Cannot combine different pair plans')
        if not value['samples']:raise ValueError('No paired samples')
        for row in value['samples']:
            expected_kinds={'baseline','profiled'}|({'allocation'} if value.get('allocation_separate') else set())
            if set(row['workers'])!=expected_kinds:raise ValueError('Missing or unexpected paired pass')
            if row['status']!='PASS':raise ValueError('Invalid pair')
            key=(row['point_id'],row['mode'],row['seed']);identity=(*key,row['repeat'])
            if identity in seen:raise ValueError('Duplicate paired sample identity')
            seen.add(identity);baseline={};branch_metadata={}
            for kind in [k for k in ('baseline','profiled','allocation') if k in row['workers']]:
                paths=row['workers'][kind]
                workers={label:checked_pair(p) for label,p in paths.items()}
                if any(w['point_id']!=row['point_id'] or w['kind']!=kind or w['sample']['mode']!=row['mode'] or w['controls']['seed']!=row['seed'] or w['binding']['label']!=label for label,w in workers.items()):raise ValueError('Worker pair identity mismatch')
                if workers['C0']['controls']!=workers['C1']['controls']:raise ValueError('Worker controls differ')
                for label,w in workers.items():
                    metadata={k:w[k] for k in ('controls','fixture_sha256','fixture_events_sha256','binding')}
                    if kind=='baseline':branch_metadata[label]=metadata
                    elif metadata!=branch_metadata[label]:raise ValueError('Within-branch fixture/runtime identity differs')
                    if label not in accepted_bindings:accepted_bindings[label]=w['binding']
                    elif accepted_bindings[label]!=w['binding']:raise ValueError('Runtime revision pairs differ across samples')
                compare_bindings(workers['C0']['binding'],workers['C1']['binding'])
                if any(w['status']!='PASS' for w in workers.values()) or workers['C0']['semantic']!=workers['C1']['semantic']:raise ValueError('Semantic parity failed at summary')
                for label,w in workers.items():
                    if kind=='baseline':baseline[label]=w['semantic']
                    elif baseline.get(label)!=w['semantic']:raise ValueError('Profile/allocation parity failed at summary')
                metrics={label:sample_metrics(w) for label,w in workers.items()}
                deltas={k:metrics['C1'][k]-v if isinstance(v,(int,float)) and isinstance(metrics['C1'][k],(int,float)) else 'UNKNOWN' for k,v in metrics['C0'].items()}
                paired={'identity':identity,'point_id':row['point_id'],'mode':row['mode'],'repeat':row['repeat'],'kind':kind,'execution_order':row['execution_order'],'metrics':metrics,'deltas_C1_minus_C0':deltas}
                pairs.append(paired);grouped.setdefault((*key,kind),[]).append(paired)
    rows=[]
    for (point,mode,seed,kind),samples in grouped.items():
        def med(values):return median(values) if values and all(isinstance(v,(float,int)) for v in values) else 'UNKNOWN'
        fields=samples[0]['metrics']['C0'];stats={label:{field:med([s['metrics'][label][field] for s in samples]) for field in fields} for label in ('C0','C1')}
        rows.append({'point_id':point,'mode':mode,'seed':seed,'kind':kind,'valid_pairs':len(samples),'branch_medians':stats,
            'paired_delta_medians_C1_minus_C0':{field:med([s['deltas_C1_minus_C0'][field] for s in samples]) for field in fields},
            'wall_p95_ns':{label:sorted(s['metrics'][label]['wall_ns'] for s in samples)[__import__('math').ceil(.95*len(samples))-1] if len(samples)>=20 else 'UNKNOWN' for label in ('C0','C1')},
            'lifecycle_scope':'steady prepare after non-admitting warmup; constructor separate' if mode=='steady' else 'restart; constructor/sync separate'})
    for row in rows:
        base=next((r for r in rows if r['point_id']==row['point_id'] and r['mode']==row['mode'] and r['kind']=='baseline'),None)
        row['profiler_overhead_ratio']={label:row['branch_medians'][label]['wall_ns']/base['branch_medians'][label]['wall_ns'] for label in ('C0','C1')} if row['kind']=='profiled' and base else 'UNKNOWN'
    root=fresh(output);value={'version':VERSION,'status':'PASS','points':rows,'pairs':pairs,'interpretation':'Synthetic fixture only; no live savings or COLIEE quality claim; budget inclusive times from separate profile pass'}
    write_json(root/'PAIRED_SUMMARY.json',value);seal(root);return value
