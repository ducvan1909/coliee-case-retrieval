"""Offline mechanism checks only. Never submit, retry or recover the historical run."""
import argparse
from hashlib import sha256
import json
from pathlib import Path
import socket
import subprocess
import sys
import sqlite3
from tempfile import TemporaryDirectory
from types import SimpleNamespace

ROOT=Path(__file__).resolve().parents[3]
OUT=Path(__file__).resolve().parent
ACTUAL=ROOT/'pipeline_v2/reviews/cm4_citation_p3_actual_20261128'
RUN=ROOT/'cache/p3c3'


def read(path): return json.loads(Path(path).read_bytes())
def digest(raw): return sha256(raw).hexdigest()


def native_prefix_reply(failed,spec,synthetic_error):
    """Bootstrap only real native reply/receipt/finalization against a copied historical prefix."""
    from pipeline_v2.agent_harness.ledger import Ledger
    from pipeline_v2.agent_harness.contracts import RunIdentity,Budget
    from pipeline_v2.experiments.context_manager_v2.engine import Engine,IntegratedHarness
    from pipeline_v2.experiments.context_manager_v2.runtime_snapshot import RuntimeSnapshot
    from pipeline_v2.full_search.source_tools import SourceToolsSession
    original=Path(spec['job_dir'])/'session/events.sqlite3'
    with sqlite3.connect(original.resolve().as_uri()+'?mode=ro',uri=True) as db:
        prefix=db.execute('SELECT seq,record FROM events WHERE seq<=? ORDER BY seq',
                          (failed['admission']['seq'],)).fetchall()
    db.close()
    with TemporaryDirectory(prefix='p3t-',dir=ROOT/'cache') as tmp:
        directory=Path(tmp);session=directory/'session';session.mkdir()
        with sqlite3.connect(session/'events.sqlite3') as db:
            db.execute('CREATE TABLE events(seq INTEGER PRIMARY KEY,record BLOB NOT NULL)')
            db.executemany('INSERT INTO events(seq,record) VALUES (?,?)',prefix)
        db.close()
        manifest_path=session/failed['admission']['cm_manifest_path'];manifest_path.parent.mkdir(parents=True)
        manifest_path.write_bytes((Path(spec['job_dir'])/'session'/failed['admission']['cm_manifest_path']).read_bytes())
        config=json.loads(prefix[0][1])['config'];engine=Engine.__new__(Engine)
        harness=IntegratedHarness.__new__(IntegratedHarness);engine.harness=harness;harness.engine=engine
        harness.ledger=Ledger(session);harness.identity=RunIdentity(**config['identity'])
        harness.baseline=config['baseline'];harness.budget=Budget(**config['budget'])
        harness.transport=SimpleNamespace(take_reply_diagnostic=lambda *args:None)
        engine.directory=session;engine._decision_contract='citation_v1';engine.survey_first=True
        engine.gate_enabled=True;engine.execution_mode='live';engine.survey_completion_policy='model_controlled_v1'
        engine.dual_search=object();engine._reply_metadata={}
        engine._runtime=RuntimeSnapshot(harness.ledger)
        harness._committed_event=engine._runtime.committed;harness._invalidate_runtime=engine._runtime.invalidate
        sources=SourceToolsSession(ROOT)
        try:
            _,navigation,_=sources._case(spec['query_id'])
            harness.query_paragraphs=tuple(r for r in navigation['navigation'] if r['unit_kind']=='paragraph')
            before=engine.state().usage();old_actions=before['actions']
            engine.reply(failed['admission']['request_id'],status='error',telemetry=synthetic_error,
                transport_metadata=failed['receipt']['transport_metadata'],error=str(synthetic_error))
            state=engine.state();after=state.usage();events=engine.events();tail=events[len(prefix):]
            assert after['actions']==old_actions and state.pending_action is None and state.active_action is None
            assert [e['kind'] for e in tail]==['request_result','run_stopped']
            assert state.final['stop_reason']=='failure' and after['reported_input_tokens']-before['reported_input_tokens']==6717
            assert after['reported_output_tokens']-before['reported_output_tokens']==1024
            return {'status':'PASS_NATIVE_REPLY_RECEIPT_PREFIX_REPLAY','copied_prefix_events':len(prefix),
                'actual_Engine_reply':True,'new_event_kinds':[e['kind'] for e in tail],
                'actions_before':old_actions,'actions_after':after['actions'],
                'failure_input_tokens_charged':after['reported_input_tokens']-before['reported_input_tokens'],
                'failure_output_tokens_charged':after['reported_output_tokens']-before['reported_output_tokens'],
                'failure_provider_latency_ms_charged':after['reported_provider_latency_ms']-before['reported_provider_latency_ms'],
                'stop_reason':state.final['stop_reason'],'pending_action':None,'active_action':None,
                'scope':'Real frozen Engine.reply/IntegratedHarness receipt+failure against TEMP ledger prefix; '
                        'constructor/provider loop/survey/retrieval/generation not replayed.'}
        finally:sources.close()


def child(native_prefix=False):
    job=next((RUN/'jobs').glob('*/spec.json'));spec=read(job)
    snapshot=Path(spec['snapshot_root']).resolve()
    sys.dont_write_bytecode=True;sys.path.insert(0,str(snapshot))
    def forbidden(*a,**k): raise AssertionError('Network/provider forbidden in offline reproduction')
    socket.socket.connect=forbidden;socket.create_connection=forbidden
    from jsonschema import Draft202012Validator
    from pipeline_v2.agent_harness.modal_qwen import ModalQwenTransport
    from pipeline_v2.agent_harness.contracts import TransportError,fingerprint
    from pipeline_v2.agent_harness.schema import parse_model_response
    failed=read(ACTUAL/'failed_request.json');admission=failed['admission'];receipt=failed['receipt']
    manifest=failed['manifest'];schema=manifest['schema'];prompt=admission['cm_prompt_spec']
    actual_manifest=job.parent/'native/session'/admission['cm_manifest_path']
    assert read(actual_manifest)==manifest
    assert digest(actual_manifest.read_bytes())==admission['cm_manifest_sha256']==fingerprint(manifest)
    body=admission['payload'].encode('utf-8')
    assert digest(body)==manifest['payload_sha256']==prompt['payload_sha256']
    assert fingerprint(schema)==manifest['schema_sha256']==prompt['schema_sha256']
    assert admission['admitted_input_tokens']==receipt['input_tokens']==6717
    assert admission['output_token_cap']==prompt['output_token_cap']==receipt['output_tokens']==1024
    transport=ModalQwenTransport(ROOT/spec['settings']['tokenizer_dir'],remote_factory=forbidden,wait_seconds=None)
    rendered,count=transport.verify_frozen_request(body,schema,prompt)
    assert count==6717
    meta=receipt['transport_metadata']
    branch=next(b for b in schema['anyOf'] if b['properties']['action']['const']=='return_to_candidates')
    control={'action':'return_to_candidates','args':{'reason':'Offline transport/schema control; not a legal finding.'}}
    Draft202012Validator(schema).validate(control)
    good=json.dumps(control,ensure_ascii=True)
    bad=good[:-2]
    scenarios=[('length_incomplete_1','length','{',1024),
        ('length_incomplete_40','length',bad[:40],1024),
        ('length_incomplete_long','length','{"action":"'+('x'*4000),1024),
        ('length_complete_schema_valid','length',good,1024),
        ('stop_complete_schema_valid','stop',good,None),('stop_incomplete','stop',bad,None),
        ('stop_invalid_schema','stop','{"action":"invented_action","args":{}}',None),
        ('length_exceeds_output_cap','length',bad,1025)]
    results=[];actual_like_error=None
    for name,finish,text,output in scenarios:
        text_tokens=len(transport._tokenizer.encode(text,add_special_tokens=False).ids)
        reported=text_tokens if output is None else output
        synthetic={'model':meta['model'],'revision':meta['revision'],'vllm_version':meta['vllm_version'],
            'gpu':meta['gpu'],'finish_reason':finish,'input_tokens':6717,'output_tokens':reported,
            'latency_seconds':meta['latency_ms']/1000,'startup_seconds':meta.get('startup_seconds'),
            'text':text}
        local_receipt={};error=None;reply=None;schema_ok=False;parse_error=None
        body_schema_ok=False;body_error=None
        try:Draft202012Validator(schema).validate(parse_model_response(text));body_schema_ok=True
        except Exception as exc:body_error=type(exc).__name__
        try: reply=transport._model_reply(synthetic,6717,1024,local_receipt)
        except TransportError as exc:error=exc
        if reply is not None:
            try: parsed=parse_model_response(reply.action);Draft202012Validator(schema).validate(parsed);schema_ok=True
            except Exception as exc:parse_error=type(exc).__name__
        if name=='length_complete_schema_valid': assert body_schema_ok
        if name.startswith('length_') and reported<=1024:
            assert error is not None and str(error)=='modal_incomplete_generation' and reply is None
            assert error.input_tokens==6717 and error.output_tokens==reported
            assert abs(error.latency_ms-meta['latency_ms'])<0.001 and local_receipt['finish_reason']=='length'
            if name=='length_incomplete_1':actual_like_error=error
        elif name=='length_exceeds_output_cap':
            assert error is not None and str(error)=='modal_invalid_output_usage'
        elif name=='stop_complete_schema_valid': assert error is None and schema_ok
        else: assert error is None and not schema_ok
        results.append({'name':name,'text_origin':'SYNTHETIC; actual incomplete generated text unavailable',
            'synthetic_text_sha256':digest(text.encode()),'synthetic_text_characters':len(text),
            'synthetic_text_tokens_local':text_tokens,'reported_output_tokens':reported,
            'telemetry_origin':'Actual failure metadata reused as an artificial branch input; stop output tokens counted locally',
            'finish_reason':finish,'transport_error':str(error) if error else None,
            'synthetic_body_schema_valid':body_schema_ok,'synthetic_body_check_error':body_error,
            'schema_validation_performed_after_transport':reply is not None,'transport_receipt':local_receipt,
            'transport_returned_action':reply is not None,'schema_valid':schema_ok,'parse_or_schema_error':parse_error,
            'input_tokens_retained':getattr(error,'input_tokens',None) if error else reply.input_tokens,
            'output_tokens_retained':getattr(error,'output_tokens',None) if error else reply.output_tokens,
            'latency_ms_retained':getattr(error,'latency_ms',None) if error else reply.latency_ms,
            'dispatch_performed':False})
    native={'status':'not_run_scope_limited','reason':'Optional prefix bootstrap was not completed within the scoped time budget; transport/schema checks are independent.',
            'limits':'No native Engine integration PASS claimed. Historical no-action behavior is checked separately from original ledger.'}
    if native_prefix:
        try:
            native=native_prefix_reply(failed,spec,actual_like_error)
        except Exception as exc:
            native={'status':'not_run_scope_limited','reason':type(exc).__name__+': '+str(exc),
                    'limits':'Native fixture bootstrap incomplete; no native integration PASS claimed.'}
    result={'status':'PASS_OFFLINE_TRANSPORT_SCHEMA_MECHANISM','new_provider_calls':0,'network_forbidden':True,
        'frozen':{'request_id':admission['request_id'],'manifest_sha256':digest(actual_manifest.read_bytes()),
            'payload_sha256':digest(body),'schema_sha256':fingerprint(schema),
            'rendered_prompt_sha256':prompt['rendered_prompt_sha256'],'input_tokens_counted':count,'output_cap':1024,
            'tokenizer_fingerprint':transport.tokenizer_fingerprint,'frozen_model_reply_implementation':
            digest((snapshot/'pipeline_v2/agent_harness/modal_qwen.py').read_bytes())},
        'actual_raw_incomplete_output_available':failed['raw_incomplete_output_available'],
        'cases':results,'native_prefix_replay':native,
        'limits':'No model generation, decoder/XGrammar replay or semantic-quality claim. Synthetic text token counts '
                 'are separate from reused provider output telemetry; no assertion that synthetic text generated 1024 tokens.'}
    print('OFFLINE_RESULT='+json.dumps(result,ensure_ascii=True))


def main():
    parser=argparse.ArgumentParser();parser.add_argument('--child',action='store_true');parser.add_argument('--native-prefix',action='store_true');args=parser.parse_args()
    if args.child: child(args.native_prefix);return
    completed=subprocess.run([sys.executable,'-I','-B','-X','utf8',str(Path(__file__).resolve()),'--child',*(['--native-prefix'] if args.native_prefix else [])],
        stdout=subprocess.PIPE,stderr=subprocess.PIPE)
    (OUT/'reproduction.stdout.log').write_bytes(completed.stdout)
    (OUT/'reproduction.stderr.log').write_bytes(completed.stderr)
    lines=[line.split(b'=',1)[1] for line in completed.stdout.split(b'\n') if line.startswith(b'OFFLINE_RESULT=')]
    if completed.returncode or len(lines)!=1:
        raise RuntimeError('Offline reproduction failed; see reproduce.stderr.log')
    result=json.loads(lines[0].decode('ascii'));(OUT/'reproduction.json').write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print(json.dumps({'status':result['status'],'cases':len(result['cases']),
        'new_provider_calls':0,'result':str(OUT/'reproduction.json')},ensure_ascii=True))


if __name__=='__main__': main()
