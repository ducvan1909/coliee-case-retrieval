"""Run only the sealed finite G1 smoke; --dry-run does no RPC or GPU load."""
import argparse,json,os
from pathlib import Path
from pipeline_v2.configuration import load_configuration
from pipeline_v2.experiments.cm4_modal_runtime.bundle import read_json,digest,write_once

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main(argv=None):
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--dry-run',action='store_true')
    args=parser.parse_args(argv)
    ready=read_json(OUT/'READY.json')
    if ready.get('status')!='LOCAL_READY_FOR_AG_G1':raise RuntimeError('G1 local acceptance incomplete')
    for name,pin in ready['artifact_pins'].items():
        if digest(ROOT/name)!=pin:raise RuntimeError('G1 frozen source/artifact changed: '+name)
    plan=read_json(OUT/'G1_PLAN.json')
    cfg=load_configuration(ROOT,env_file=ROOT/'pipeline_v2/.env')
    actual=cfg.snapshot();expected=read_json(OUT/'TARGET_BINDING.json')['configuration']
    for row in (actual,expected):row['target'].pop('function_ids')
    if actual!=expected:raise RuntimeError('Local config differs from sealed deployment; do not retarget G1')
    child=cfg.environment(os.environ)
    if child.get('MODAL_PROFILE')!=plan['profile']:raise RuntimeError('Select the frozen SDK profile')
    # Modal config is imported by the transport: set auth first, never echo credentials.
    for key in ('MODAL_TOKEN_ID','MODAL_TOKEN_SECRET'):
        if key not in child:os.environ.pop(key,None)
    for key in ('MODAL_PROFILE','MODAL_ENVIRONMENT'):
        os.environ[key]=child[key]
    from pipeline_v2.experiments.cm4_modal_runtime import controller_smoke
    controller_smoke.validate_plan(plan,ROOT)
    directory=ROOT/'cache/cm4-g1-executions'/plan['run_id']
    print(json.dumps({'run_id':plan['run_id'],'profile':plan['profile'],
        'mode':'DRY_RUN'if args.dry_run else'G1_ONLY',
        'max_runtime_calls':1,'max_generation_calls':plan['max_generation_calls'],
        'input_token_cap':sum(p['expected_input_tokens']for p in plan['probes']),
        'output_token_cap':sum(p['max_output_tokens']for p in plan['probes']),
        'journal':str(directory),'deploy_calls':0,'E1_E2_authorized':False}),flush=True)
    if args.dry_run:return
    try:
        result=controller_smoke.run(plan,directory,root=ROOT)
        if result['status']!='PASS_G1_PROTOCOL':raise RuntimeError('G1 protocol incomplete; preserve journal')
        # The query schema deliberately has no decoder length/pattern constraints.
        # Test the original one-character bug at the host boundary without another call.
        from pipeline_v2.experiments.context_manager_v2.source_gate import validate_query_budget
        raw=read_json(directory/'effects/retrieval-query/raw.json')
        query=json.loads(raw['text'])['retrieval_query']
        validate_query_budget(query)
        if len(query.split())<2:raise RuntimeError('G1 query is not multiword; no automatic retry')
        escaped=read_json(directory/'effects/json-string-escaping/raw.json')
        if json.loads(escaped['text'])!={'retrieval_query':'Décary: "notice"\nA fair opportunity to answer.'}:
            raise RuntimeError('G1 Unicode/quote/newline string did not survive JSON; no retry')
        accepted={**result,'query_host_postcheck':'PASS_MULTIWORD_AND_EMBEDDING_BUDGET',
            'json_string_postcheck':'PASS_UNICODE_QUOTES_NEWLINE',
            'runtime_source_attested':True,'E1_E2_authorized':False,'case_decisions_committed':0}
        path=directory/'G1_ACCEPTED.json'
        if path.exists():
            if read_json(path)!=accepted:raise RuntimeError('Prior G1 acceptance differs')
        else:write_once(path,accepted)
        # Read terminal call metadata only; missing telemetry never authorizes another generation.
        import modal
        def graph_row(value):
            return {'call_id':value.function_call_id,'input_id':value.input_id,'task_id':value.task_id,
                'status':getattr(value.status,'name',str(value.status)),
                'children':[graph_row(child)for child in value.children]}
        graphs=[]
        for submission in sorted((directory/'effects').glob('*/submission.json')):
            saved=read_json(submission)
            try:
                graph=modal.FunctionCall.from_id(saved['call_id']).get_call_graph()
                graphs.append({'effect':submission.parent.name,'call_id':saved['call_id'],
                    'graph':[graph_row(value)for value in graph]})
            except Exception as exc:
                graphs.append({'effect':submission.parent.name,'call_id':saved['call_id'],
                    'metadata_error_type':type(exc).__name__,'resend_authorized':False})
        index=len(list(directory.glob('call-graphs-*.json')))+1
        write_once(directory/f'call-graphs-{index:04d}.json',{'calls':graphs,
            'model_calls_for_metadata':0,'task_ids_best_effort':True})
        print(json.dumps(accepted),flush=True)
    except BaseException as exc:
        diagnostic=(directory if(directory/'admission.json').exists()else
            ROOT/'cache/cm4-g1-preflight-errors'/plan['run_id'])
        diagnostic.mkdir(parents=True,exist_ok=True)
        index=len(list(diagnostic.glob('AG-error-*.json')))+1
        write_once(diagnostic/f'AG-error-{index:04d}.json',{'error_type':type(exc).__name__,
            'message':str(exc),'resend_authorized':False,'E1_E2_authorized':False})
        raise


if __name__=='__main__':main()
