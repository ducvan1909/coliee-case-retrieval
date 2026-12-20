"""Clean offline subprocess: inspect actual snapshot modules, never construct assets."""
import ast
import hashlib
import importlib
import inspect
import json
from pathlib import Path
import sys


def main():
    payload=json.load(sys.stdin)
    root=Path(payload['root']).resolve(strict=True)
    # This is a fresh -I child, with no runtime imported. Never reuse this process.
    sys.path.insert(0,str(root))
    def offline(event,args):
        if event in ('socket.connect','socket.connect_ex','socket.getaddrinfo','socket.bind','subprocess.Popen','os.system'):
            raise RuntimeError('Offline probe forbids '+event)
    sys.addaudithook(offline)
    evidence=[]
    errors=[]
    signatures={}
    modules={}
    for module,names in payload['api'].items():
        try:
            imported=importlib.import_module(module)
            modules[module]=imported
            for name in names:
                symbol=getattr(imported,name)
                signatures[module+':'+name]=str(inspect.signature(symbol))
                if inspect.isclass(symbol):
                    for method,value in vars(symbol).items():
                        if inspect.isfunction(value):
                            signatures[module+':'+name+'.'+method]=str(inspect.signature(value))
        except Exception as exc:
            errors.append(dict(module=module,error=type(exc).__name__+': '+str(exc)))
    requirements=payload['requirements']
    guards=[]
    for requirement in requirements:
        row=dict(requirement=requirement,status='UNVERIFIED')
        try:
            module=importlib.import_module(requirement['module'])
            symbol=module
            for name in requirement['symbol'].split('.'):
                symbol=getattr(symbol,name)
            source=inspect.getsource(symbol)
            params=inspect.signature(symbol).parameters
            row['signature']=str(inspect.signature(symbol))
            row['source_sha256']=hashlib.sha256(source.encode()).hexdigest()
            row['file']=str(Path(inspect.getsourcefile(symbol)).resolve())
            # These checks evidence a binding only, never prove behavior by substrings.
            row['missing_parameters']=[p for p in requirement.get('parameters',[]) if p not in params]
            row['missing_markers']=[m for m in requirement.get('markers',[]) if m not in source]
            row['status']='MISSING' if row['missing_parameters'] or row['missing_markers'] else 'BINDING_FOUND'
            if requirement.get('verified_source_sha256')==row['source_sha256'] and row['status']=='BINDING_FOUND':
                row['status']='REVIEWED_BINDING'
        except Exception as exc:
            row['status']='MISSING'
            row['error']=type(exc).__name__+': '+str(exc)
        guards.append(row)
    behavior = post_fit_probe(root)
    for name,module in sorted(sys.modules.copy().items()):
        filename=getattr(module,'__file__',None)
        if not filename:
            continue
        path=Path(filename).resolve()
        if path.is_relative_to(root):
            relative=path.relative_to(root).as_posix()
            data=path.read_bytes()
            digest=hashlib.sha256(data).hexdigest()
            expected=payload['code'].get(relative)
            evidence.append(dict(module=name,path=str(path),relative_path=relative,sha256=digest,
                                 runtime_source_sha256=payload['source_hashes'].get(relative),
                                 runtime_source_match=payload['source_hashes'].get(relative)==digest,
                                 pin_status='OUTSIDE_PINS' if expected is None else 'MATCH' if expected==digest else 'MISMATCH'))
        elif name=='pipeline_v2' or name.startswith('pipeline_v2.'):
            errors.append(dict(module=name,error='Runtime module imported outside snapshot',path=str(path)))
    # AST inventory includes lazy tokenizer/recovery/profile source that imports do not reach.
    inventory=[]
    for path in sorted(root.rglob('*.py')):
        if any(word in path.name for word in ('token','recovery','profile')):
            data=path.read_bytes()
            tree=ast.parse(data,filename=str(path))
            inventory.append(dict(path=path.relative_to(root).as_posix(),sha256=hashlib.sha256(data).hexdigest(),
                                  definitions=[n.name for n in tree.body if isinstance(n,(ast.FunctionDef,ast.ClassDef))]))
    unknown=[row['relative_path'] for row in evidence if row['pin_status']=='OUTSIDE_PINS']
    mismatch=any(row['pin_status']=='MISMATCH' or not row['runtime_source_match'] for row in evidence)
    # No caller-provided assertion can turn AST/string evidence into behavioral PASS.
    status='BLOCKED_IMPORT' if errors or mismatch else 'BLOCKED_SOURCE_COVERAGE' if unknown else 'BLOCKED_SUPPORTED_GUARD'
    if behavior.get('status') == 'FAIL':
        status='BLOCKED_MISSING_MANDATORY_GUARD'
    print(json.dumps(dict(status=status,behavioral_probes=[behavior],unverified_mandatory_guards=['MATCHED_RECEIPT_BINDING','NO_RESEND_UNKNOWN','SOURCE_PERMIT'],remaining_guard_status='NOT_EXECUTED_AFTER_DECISIVE_GATE_FAILURE' if behavior.get('status')=='FAIL' else 'UNVERIFIED',signatures=signatures,imports=evidence,import_errors=errors,
                          imports_outside_pins=unknown,guard_bindings=guards,source_inventory=inventory,
                          guard_limitation='Reviewed bindings and mock behavioral guard probes required before PASS. Only synthetic Engine constructed; no asset-backed transport/retrieval constructors executed.')))


def post_fit_probe(root):
    """Synthetic native Engine admission/receipt; only token counting is mocked."""
    from copy import deepcopy
    from tempfile import TemporaryDirectory
    from types import SimpleNamespace
    from unittest.mock import patch
    row=dict(guard='POST_FIT_LITERAL_DELIVERY',mode='SIMULATED_NATIVE_ENGINE',status='UNVERIFIED')
    try:
        from pipeline_v2.agent_harness.contracts import ModelReply
        from pipeline_v2.experiments.context_manager_v2.tests.test_passage_review import PassageReviewTests
        from pipeline_v2.experiments.context_manager_v2 import source_gate
        from pipeline_v2.experiments.context_manager_v2.cli import choose
        counter=SimpleNamespace(backend=SimpleNamespace(encode=lambda *a,**k:SimpleNamespace(ids=[1,151643])))
        with TemporaryDirectory(prefix='cm4-guard-fixture-') as directory, patch.object(source_gate,'_embedding_tokenizer',return_value=counter):
            helper=PassageReviewTests()
            engine,_=helper.make_engine(directory)
            helper.start(engine)
            helper.survey_then_open(engine,'B_A')
            before=deepcopy(engine.state().delivered)
            def fit(payload,schema,max_payload_tokens):
                fitted=deepcopy(payload)
                fitted['excerpts']=[]
                return fitted,10,{'input_tokens':10}
            engine.input_policy=SimpleNamespace(prepare=fit,fingerprint='compat-fixture-drop',transport=None,
                catalog_profile=None,instruction_profile=None,_registry_bytes=b'')
            prepared=engine.prepare()
            row['canonical_excerpt_count']=len(prepared['manifest']['excerpts'])
            row['wire_excerpt_count']=len(prepared['payload']['excerpts'])
            action=choose(prepared,'return_to_candidates',reason='Fixture omitted all excerpts at final fitting.')
            engine.reply(prepared['request_id'],action,telemetry=ModelReply(action,10,2,1),
                         transport_metadata={'request_id':prepared['request_id'],'submission_attempted':True})
            engine.execute_pending()
            state=engine.state()
            after=state.delivered
            row['receipt_status']=state.last_receipt['status']
            row['receipt_telemetry_error']=state.last_receipt.get('telemetry_error')
            row['new_delivered_refs']=sorted(after-before)
            row['new_delivered_count']=len(after-before)
            row['delivered_before']=sorted(before)
            row['delivered_after']=sorted(after)
            row['status']='FAIL' if row['receipt_status']=='success' and not row['receipt_telemetry_error'] and row['canonical_excerpt_count'] and not row['wire_excerpt_count'] and after!=before else 'UNVERIFIED'
            row['limitation']='Mock tokenizer returns [1, EOS]; only the tokenizer leaf and final InputPolicy fitter are replaced.'
    except Exception as exc:
        row['error']=type(exc).__name__+': '+str(exc)
    return row


if __name__=='__main__':
    main()
