"""OFAT controlled benchmark matrix and fixture orchestration; no historical inputs."""
from copy import deepcopy
from hashlib import sha256
from pathlib import Path
from tempfile import TemporaryDirectory
from time import perf_counter_ns
import csv
import json
import re
from .controlled_fixture import DEFAULT_CONTROLS,FIXED_POLICY,EVIDENCE_BYTES,UnsupportedPoint,construct_controlled,build_history
from .replay import write_json,digest,fingerprint,git,runtime_files,setup_counter,inspect
from .fixture import synthetic_tokenizer
from .isolation import offline_guard

VERSION='cm4-p12-controlled-v1'

def seal(root):
    root=Path(root)
    write_json(root/'CHECKSUMS.json',{str(path.relative_to(root)).replace('\\','/'):digest(path) for path in sorted(root.rglob('*')) if path.is_file() and path.name!='CHECKSUMS.json'})


def checked(path,groups=None,points=None):
    path=Path(path)
    value=json.loads(path.read_bytes())
    selected=[point['point_id'] for point in value.get('points',[]) if (not groups or point['group'] in groups) and (not points or point['point_id'] in points)]
    checks=json.loads((path.parent/'CHECKSUMS.json').read_bytes())
    for name,expected in checks.items():
        if (groups or points) and '/' in name and name.split('/')[0] not in selected:continue
        target=(path.parent/name).resolve()
        if not target.is_relative_to(path.parent.resolve()):raise ValueError('Checksum path escapes root')
        if not target.is_file() or digest(target)!=expected:raise ValueError('Checksum mismatch: '+name)
    if path.name not in checks:raise ValueError('Manifest not covered by checksums')
    value=json.loads(path.read_bytes())
    from jsonschema import Draft202012Validator, ValidationError
    try:Draft202012Validator(json.loads((Path(__file__).parent/'controlled.schema.json').read_bytes())).validate(value)
    except ValidationError as exc:raise ValueError('Controlled schema invalid: '+exc.message) from exc
    return value


def matrix(output,seed=1729,repeats=5):
    output=Path(output)
    if output.exists():raise ValueError('Fresh matrix output required')
    if type(seed)is not int or type(repeats)is not int or repeats<1:raise ValueError('Integer seed and positive repeats required')
    base={**DEFAULT_CONTROLS,'seed':seed};points=[]
    def add(group,label,changes):
        controls={**base,**changes};points.append({'point_id':group+'-'+str(label),'group':group,'varied_controls':list(changes),'controls':controls})
    add('reference','review',{})
    for family in ('stable_state','growing_state'):
        for level in (50,100,250,500,1000,2000):add('events-'+family,level,{'history_family':family,'event_target':level})
    for count in (1,5,10,30,50):add('candidates',count,{'candidate_count':count})
    for name,size in EVIDENCE_BYTES.items():add('evidence',name,{'evidence':name,'source_bytes':size,'lead_bytes':min(1800,size//10)})
    for target in (.25,.5,.75,.95):add('fullness',str(int(target*100)),{'fullness_target':target})
    for lifecycle in ('cold','resume','sync','steady'):add('lifecycle',lifecycle,{'lifecycle':lifecycle})
    for phase in ('survey','retrieval'):add('phase',phase,{'phase':phase,'event_target':1 if phase=='survey' else 9,'lifecycle':'cold' if phase=='survey' else 'steady'})
    value={'version':VERSION,'seed':seed,'repeats':repeats,'fixed_policy':FIXED_POLICY,'reference_controls':base,'points':points,
        'design':'OFAT groups; never full Cartesian; actual co-variation reported; only valid normal-transition points measured',
        'estimated_prepare_calls':{'per_point_per_repeat_primary':2,'per_point_per_repeat_allocation':1,'steady_warmups_per_pass':1,
        'all_points_primary_upper_bound':len(points)*repeats*2,'all_points_with_allocation_upper_bound':len(points)*repeats*3,
        'steady_warmups_primary_upper_bound':len(points)*repeats*2,'steady_warmups_with_allocation_upper_bound':len(points)*repeats*3,
        'validation_prepares_per_supported_point':1,
        'fixture_construction_and_tuning':'additional normal action prepares and validation previews; actual counts reported, no savings estimate'}}
    output.mkdir(parents=True);write_json(output/'MATRIX.json',value);seal(output);return value

def metrics(engine,prepared):
    state=engine._state();context=engine.context();manifest=(prepared or {}).get('manifest',{});rows=manifest.get('excerpts',[])
    active={'mode':context.get('mode'),'candidate_id':context.get('candidate_id'),'need_id':context.get('need_id'),
        'candidate_case_ids':sorted(state.candidates),'evidence':[{key:row.get(key) for key in ('case_id','source_hash','span_bytes','ref','text_sha256')} for row in rows],
        'schema_sha256':manifest.get('schema_sha256')}
    return {'event_count':len(engine._events()),'candidate_case_count':len(state.candidates),'phase':'review' if context.get('mode')=='assessment' else 'retrieval' if context.get('mode')=='results' else context.get('survey',{}).get('phase','query'),
        'context_mode':context.get('mode'),'evidence_bytes':sum(len(row.get('text','').encode()) for row in rows),'evidence_spans':len(rows),
        'catalog_records':len(state.catalog),'catalog_span_bytes':sum(row['span_bytes'][1]-row['span_bytes'][0] for row in state.catalog.values()),'catalog_serialized_bytes':len(json.dumps(state.catalog,ensure_ascii=False).encode()),
        'context_serialized_bytes':len(json.dumps(context,ensure_ascii=False).encode()),'query_count':len(engine._runtime.queries),
        'decision_count':sum(len(value) for value in context.get('candidate_conclusions',{}).values()),
        'payload_serialized_bytes':len(json.dumps(prepared['payload'],ensure_ascii=False).encode()) if prepared and 'payload' in prepared else 'UNKNOWN',
        'tokens_pre_fit':'UNKNOWN','tokens_pre_fit_definition':'No single pre-fit token count exists across nested planners; intermediate observed calls are separate',
        'tokens_post_fit':(prepared or {}).get('input_tokens','UNKNOWN'),'input_cap':FIXED_POLICY['input_cap'],
        'context_fullness_ratio':prepared['input_tokens']/FIXED_POLICY['input_cap'] if prepared and type(prepared.get('input_tokens')) is int else 'UNKNOWN',
        'active_projection_sha256':fingerprint(active),'active_projection_excludes':['requests','receipts','usage','prefix_sha256','event timestamps','revision counters','feedback action IDs'],
        'status':(prepared or {}).get('status','UNKNOWN')}

def _construct_attempt(output,controls):
    output.mkdir(parents=True)
    counter_config=synthetic_tokenizer(output)
    with TemporaryDirectory(prefix='p12-build-') as temp:
        root=Path(temp)
        for name in ('tokenizer.json','chat_template.jinja'):
            path=root/'tokenizer'/name;path.parent.mkdir(parents=True,exist_ok=True);path.write_bytes((output/'tokenizer'/name).read_bytes())
        with offline_guard(root):
            counter=setup_counter({'counter':counter_config},root)
            engine=construct_controlled(controls,root/'session',counter)
            count={'prepare_calls':0}
            original_prepare=engine.prepare
            def observed_prepare(*args,**kwargs):
                count['prepare_calls']+=1
                return original_prepare(*args,**kwargs)
            engine.prepare=observed_prepare
            failure=None;history=[];prepared=None
            try:
                history=build_history(engine,controls)
                prepared=engine.prepare(admit=False)
                if engine._state().in_flight or engine._state().active_action or engine._state().pending_action:
                    raise UnsupportedPoint('Fixture cutoff is not clean')
            except (UnsupportedPoint,ValueError,KeyError) as exc:
                failure=exc
            actual=metrics(engine,prepared)
            actual['fixture_setup_prepare_calls']=count['prepare_calls']
            actual['synthetic_reply_usage']=dict(engine._state().usage())
            actual['setup_token_observations']=list(counter.observations)
            actual['setup_native_token_observations']=list(counter.native_observations)
            engine.prepare=original_prepare
            events=engine.events()
            # Retain original hash-bound manifests for cross-checkout semantic verification.
            manifests={p.name:p.read_bytes() for p in (root/'session'/'manifests').glob('*.json')}
            counter.restore()
    for name,body in manifests.items():
        (output/'manifests').mkdir(exist_ok=True)
        (output/'manifests'/name).write_bytes(body)
    write_json(output/'events.json',events)
    if failure is not None:
        raise UnsupportedPoint(str(failure),{'actual':actual,'partial_events':str(output/'events.json'),
            'history_recipe':history,'errors':[{'type':type(failure).__name__,'message':str(failure)}],'retries':0}) from failure
    root=Path(__file__).resolve().parents[3]
    spec={'version':'cm4-p11-replay-v1','adapter':'fixture','purpose':'synthetic_fixture','source_revision':git('rev-parse','HEAD'),
        'runtime_files':{name:digest(root/name) for name in runtime_files()},'events':'events.json',
        'artifacts':{name:digest(output/name) for name in ['events.json','tokenizer/tokenizer.json','tokenizer/chat_template.jinja',*[str(p.relative_to(output)).replace('\\','/') for p in sorted((output/'manifests').glob('*.json'))]]},
        'counter':counter_config,'fixture':{'scenario':'controlled','controlled':controls},
        'boundaries':[{'prefix':len(events),'prefix_sha256':fingerprint(events),'position':'immediately_before_prepare','proof':{'kind':'fixture_checkpoint'},'phase':actual['phase'],'mode':actual['context_mode']}]}
    write_json(output/'replay.json',spec)
    return actual,history

def build_matrix(matrix_path,output,groups=None,points=None):
    matrix_path=Path(matrix_path);document=checked(matrix_path);output=Path(output)
    if output.exists():raise ValueError('Fresh fixture matrix output required')
    if document.get('version')!=VERSION:raise ValueError('Unsupported matrix version')
    from jsonschema import Draft202012Validator
    schema=json.loads((Path(__file__).parent/'controlled.schema.json').read_bytes())
    Draft202012Validator(schema).validate(document)
    if document['fixed_policy']!=FIXED_POLICY:raise ValueError('Fixed policy mismatch')
    if any(point['controls']['seed']!=document['seed'] for point in document['points']):raise ValueError('Seed mismatch')
    if len({point['point_id'] for point in document['points']})!=len(document['points']):raise ValueError('Duplicate point IDs')
    if any(not re.fullmatch('[A-Za-z0-9_-]+',point['point_id']) for point in document['points']):raise ValueError('Unsafe point ID')
    selected=[point for point in document['points'] if (not groups or point['group']in groups) and (not points or point['point_id']in points)]
    if not selected:raise ValueError('No selected points')
    output.mkdir(parents=True);results=[]
    for point in selected:
        attempts=[]
        row={**point,'status':'UNSUPPORTED','reason':None,'actual':None,'spec':None};started=perf_counter_ns()
        try:
            controls=deepcopy(point['controls'])
            if controls['lifecycle']=='cold' and controls['phase']!='survey':raise UnsupportedPoint('Cold requires initial header-only boundary; cold Review/Retrieval is not fabricated')
            if not 1<=controls['candidate_count']<=50:raise UnsupportedPoint('Candidate count outside fixed native policy')
            # Fixed-cap fullness search changes only generated evidence/lead shape,
            # outside measurements. Never shrink the input cap to hit a ratio.
            sizes=[controls['lead_bytes']] if controls['fullness_target']is None else [100,400,900,1800,3000]
            chosen=None
            for index,size in enumerate(sizes):
                candidate={**controls,'lead_bytes':size,'source_bytes':max(controls['source_bytes'],size*4)}
                actual,history=_construct_attempt(output/point['point_id']/('attempt-'+str(index)),candidate)
                attempts.append({'controls':candidate,'actual':actual})
                distance=abs(actual['context_fullness_ratio']-(controls['fullness_target']or actual['context_fullness_ratio']))
                if chosen is None or distance<chosen[0]:chosen=(distance,index,candidate,actual,history)
                if controls['fullness_target']is None or distance<=.05:break
            distance,index,controls,actual,history=chosen
            row.update(controls=controls,actual=actual,history_recipe=history,tuning_attempts=attempts,
                spec=point['point_id']+'/attempt-'+str(index)+'/replay.json',
                status='SUPPORTED' if actual['status']=='ready' and (controls['fullness_target']is None or distance<=.05) else 'UNSUPPORTED',
                reason=None if actual['status']=='ready' and (controls['fullness_target']is None or distance<=.05) else 'Requested fullness not reachable within bounded fixed-cap evidence controls or prepare unfit')
            row['co_varying_actuals']=['catalog_records','context_serialized_bytes','query_count','decision_count','payload_serialized_bytes','evidence_bytes','tokens_post_fit']
        except (UnsupportedPoint,ValueError,KeyError) as exc:
            row['reason']=str(exc)
            row.update(getattr(exc,'partial',{}))
            row['tuning_attempts']=attempts
            row['errors']=[*row.get('errors',[]),{'type':type(exc).__name__,'message':str(exc)}]
            row['retries']=0
        row['fixture_build_wall_ns']=perf_counter_ns()-started;results.append(row)
    value={'version':VERSION,'matrix_sha256':digest(matrix_path),'matrix':document,'points':results,
        'components':{'Engine.prepare':'actual','DualSearch':'actual with deterministic mock hybrid/reranker','InputPolicy':'actual','tokenizer':'actual local tokenizers library with pinned synthetic WordLevel vocabulary',
        'controller_budget_hook':'actual install_controller_budget(provider_usage=True)','cache_visibility_hook':'not installed; no historical cloud cache','raw_backend':'deterministic synthetic source bytes'},
        'seed_identity':'controls/source bytes/active projection reproducible; native event timestamps/latencies and their artifact hashes remain observed volatile values',
        'usage':{'provider_requests':0,'helper_requests':0,'provider_cost':0}}
    write_json(output/'FIXTURES.json',value);seal(output);return value

def validate_matrix(fixtures,groups=None,points=None):
    path=Path(fixtures);results=[]
    try:value=checked(path,groups,points)
    except (ValueError,OSError) as exc:return {'version':VERSION,'points':[],'status':'INVALID','reason':str(exc)}
    for point in value['points']:
        if (groups and point['group'] not in groups) or (points and point['point_id'] not in points):continue
        row={'point_id':point['point_id'],'status':point['status'],'reason':point['reason']}
        if point.get('spec'):
            spec_path=(path.parent/point['spec']).resolve()
            if not spec_path.is_relative_to(path.parent.resolve()):raise ValueError('Fixture spec escapes declared root')
            result,spec,events=inspect(spec_path)
            row['inspection']=result['status'];row['actual_event_count']=len(events)
            if result['status']!='READY' or len(events)!=point['actual']['event_count']:row.update(status='INVALID',reason='Revision/hash/boundary or actual event count mismatch')
            elif point['status']=='SUPPORTED':
                from .measurement import run_sample
                observed=run_sample(spec_path,spec,events,len(events),'resume',admit=False)['controlled_observed']
                mismatches=[key for key in ('phase','context_mode','candidate_case_count','evidence_bytes','evidence_spans','tokens_post_fit','active_projection_sha256','catalog_records','catalog_span_bytes','catalog_serialized_bytes','context_serialized_bytes','query_count','decision_count','payload_serialized_bytes') if observed[key]!=point['actual'][key]]
                if spec.get('fixture',{}).get('controlled')!=point['controls']:mismatches.append('controls')
                if point['controls']['phase']=='review' and observed['event_count']<point['controls']['event_target']:mismatches.append('event_target')
                if point['controls']['history_family']=='growing_state' and point['controls']['event_target']>13 and not any(step['catalog_after']>step['catalog_before'] for step in point.get('history_recipe',[])):mismatches.append('no_catalog_growth')
                if mismatches:row.update(status='INVALID',reason='Recomputed fixture metrics differ: '+','.join(mismatches))
        results.append(row)
    return {'version':VERSION,'points':results,'status':'INVALID' if any(row['status']=='INVALID' for row in results) else 'VALID_WITH_UNSUPPORTED' if any(row['status']=='UNSUPPORTED' for row in results) else 'VALID'}

def run_matrix(fixtures,output,groups=None,points=None,repeats=None,allocation=False):
    from .measurement import profile_spec
    path=Path(fixtures);value=checked(path,groups,points);output=Path(output)
    if output.exists():raise ValueError('Fresh run matrix output required')
    validation=validate_matrix(path,groups,points)
    if validation['status']=='INVALID':raise ValueError('Fixture matrix validation failed')
    if any(not re.fullmatch('[A-Za-z0-9_-]+',point['point_id']) for point in value['points']):raise ValueError('Unsafe point ID')
    output.mkdir(parents=True);results=[]
    for point in value['points']:
        if (groups and point['group']not in groups)or(points and point['point_id']not in points):continue
        row={'point_id':point['point_id'],'group':point['group'],'controls':point['controls'],'actual':point['actual'],'status':point['status'],'reason':point['reason']}
        if point['status']=='SUPPORTED':
            report=profile_spec(path.parent/point['spec'],output/point['point_id'],repeats=repeats or value['matrix']['repeats'],modes=(point['controls']['lifecycle'],),admit=True,allocation=allocation)
            row.update(status=report['status'],report=point['point_id']+'/report.json',comparability={'runtime_files':json.loads((path.parent/point['spec']).read_bytes())['runtime_files'],'source_revision':report['inspection']['source_revision'],'seed':point['controls']['seed'],'fixed_policy':value['matrix']['fixed_policy'],'controls':point['controls'],'spec_sha256':digest(path.parent/point['spec']),'prefix':point['actual']['event_count'],'admit':True,'lifecycle':point['controls']['lifecycle']})
        results.append(row)
    if not results:raise ValueError('No selected fixture points')
    report={'version':VERSION,'fixtures_sha256':digest(path),'points':results,'allocation_separate':allocation,'usage':{'provider_requests':0,'helper_requests':0,'provider_cost':0}}
    write_json(output/'RUNS.json',report);seal(output);return report

def summarize_matrix(inputs,output):
    from statistics import median
    output=Path(output)
    if output.exists():raise ValueError('Fresh controlled summary output required')
    rows=[]
    for path in map(Path,inputs):
        value=checked(path)
        for point in value['points']:
            row={'point_id':point['point_id'],'group':point['group'],'status':point['status'],'reason':point.get('reason'),'actual':point.get('actual'),'controls':point['controls'],'comparability':point.get('comparability'),'comparability_sha256':fingerprint(point.get('comparability'))}
            if point.get('report'):
                report_path=(path.parent/point['report']).resolve()
                if not report_path.is_relative_to(path.parent.resolve()):raise ValueError('Report path escapes root')
                report=json.loads(report_path.read_bytes())
                samples=[sample for sample in report['samples'] if report['status']=='PASS' and sample['parity']['status']=='PASS' and sample['baseline']['status']=='ready' and sample['profiled']['status']=='ready' and sample.get('allocation_parity',True) and all(sample['baseline']['cleanup'].values()) and all(sample['profiled']['cleanup'].values()) and (not sample.get('allocation_pass') or (sample['allocation_pass']['status']=='ready' and all(sample['allocation_pass']['cleanup'].values())))]
                durations=[sample['baseline']['prepare']['wall_ns'] for sample in samples]
                row.update(valid_samples=len(samples),baseline_wall_median_ns=median(durations) if durations else 'UNKNOWN',
                    baseline_wall_total_ns=sum(durations),baseline_wall_p95_ns=sorted(durations)[__import__('math').ceil(.95*len(durations))-1] if len(durations)>=20 else 'UNKNOWN',
                    parity_failures=sum(sample['parity']['status']!='PASS' for sample in report['samples']))
            rows.append(row)
    output.mkdir(parents=True);value={'version':VERSION,'points':rows,'interpretation':'Controlled synthetic fixed-policy OFAT only; inspect actual co-variation; no live timing/savings extrapolation'}
    write_json(output/'SUMMARY.json',value)
    with (output/'SUMMARY.csv').open('w',newline='',encoding='utf8') as stream:
        columns=['point_id','group','status','reason','valid_samples','baseline_wall_median_ns','baseline_wall_total_ns','baseline_wall_p95_ns','parity_failures','comparability_sha256','controls_json','actual_json']
        writer=csv.DictWriter(stream,columns);writer.writeheader()
        for row in rows:writer.writerow({**{key:row.get(key) for key in columns if key not in ('controls_json','actual_json')},'controls_json':json.dumps(row['controls']),'actual_json':json.dumps(row['actual'])})
    seal(output)
    return value
