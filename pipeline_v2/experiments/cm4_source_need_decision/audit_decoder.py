"""Pinned CPU XGrammar accepts/rejects native source survey schemas, zero RPC."""
from importlib.metadata import version
import json
from pathlib import Path
import sys

from jsonschema import Draft202012Validator
from pipeline_v2.agent_harness.contracts import fingerprint
from .experiment import ROOT,require


def examples(schema):
    """Decoder-only protocol fixtures; never appended to production prompts."""
    def value(s):
        if 'const'in s:return s['const']
        if 'enum'in s:return s['enum'][0]
        if 'anyOf'in s:return value(s['anyOf'][0])
        kind=s.get('type')
        if kind=='object':return {k:value(s['properties'][k])for k in s.get('required',[])}
        if kind=='array':return [value(s['items'])for _ in range(s.get('minItems',0))]
        if kind=='boolean':return True
        if kind in('number','integer'):return s.get('minimum',1)
        return 'Protocol validation source text.'
    selected=[]
    for branch in schema['anyOf']:
        if branch['properties']['action'].get('const')not in('assess_source_need','assess_source_needs'):continue
        result=value(branch)
        selected.append(result)
        invalid=dict(result,extra_forbidden=True)
        selected.append(invalid)
    return selected


def audit(plan):
    sys.path.insert(0,str(ROOT/'cache/cm4-decoder-cpu-0.1.33/site'))
    import xgrammar as xg
    require(version('xgrammar')=='0.1.33','pinned real CPU decoder required')
    rows=[];compiled={}
    compiler=xg.GrammarCompiler(xg.TokenizerInfo([]),cache_enabled=True)
    for probe in plan['execution']['probes']:
        schema=probe['schema'];validator=Draft202012Validator(schema)
        key=fingerprint(schema)
        if key not in compiled:
            grammar=xg.Grammar.from_json_schema(json.dumps(schema,sort_keys=True),any_whitespace=False,separators=(',',':'))
            compiled[key]=compiler.compile_grammar(grammar)
            print(json.dumps({'phase':'native_decoder_compile','unique_schemas':len(compiled),'probe':probe['id']}),flush=True)
        grammar=compiled[key]
        valid=0
        for i,result in enumerate(examples(schema)):
            host=validator.is_valid(result)
            matcher=xg.GrammarMatcher(grammar,terminate_without_stop_token=True)
            decoder=matcher.accept_string(json.dumps(result,sort_keys=True,separators=(',',':'),ensure_ascii=False))and matcher.is_terminated()
            valid+=host
            rows.append({'id':probe['id'],'case':i,'host':host,'decoder':decoder,'schema_sha256':fingerprint(schema)})
        require(valid>0,'native decoder audit lacks positive host-valid cases')
    require(all(r['host']==r['decoder']for r in rows),'native decoder/host disagreement')
    return {'status':'LOCAL_NATIVE_DECODER_BOUNDARIES_PASS','plan_sha256':fingerprint(plan),'cases':len(rows),
            'mismatches':0,'unique_schemas':len(compiled),'provider_calls':0,'xgrammar_version':version('xgrammar'),'rows':rows,
            'semantic_quality':'NOT_ASSESSED','scope':'native schemas; compact sorted UTF8 JSON cases, not all serializations'}
