"""Versioned historical evidence adapters; no runtime authorization."""
from hashlib import sha256
from copy import deepcopy
import json
import re
from contextvars import ContextVar
from contextlib import contextmanager

_session = ContextVar("cm4_ledger_session", default=None)

def resolve_code_pin(config,path):
    """Resolve a key independently in both historical code tables."""
    check(isinstance(config,dict),"Invalid cm23 config")
    binding=config.get("run_binding",{})
    check(isinstance(binding,dict),"Invalid run_binding")
    plan=binding.get("local_plan",{})
    check(isinstance(plan,dict),"Invalid local_plan")
    manifest=plan.get("manifest",{})
    check(isinstance(manifest,dict),"Invalid plan manifest")
    found=[]
    for source,table in (("config.cm23.code",config.get("code",{})),("config.cm23.run_binding.local_plan.manifest.code",manifest.get("code",{}))):
        check(isinstance(table,dict),"Invalid code pin table: "+source)
        if path in table:
            value=table[path]
            check(isinstance(value,str) and re.fullmatch("[0-9a-f]{64}",value) is not None,"Invalid code pin: "+source+"/"+path)
            found.append((source,value))
    check(bool(found),"Missing code pin: "+path)
    check(len({v for _,v in found})==1,"Conflicting code pins: "+path)
    result={"path":path,"sha256":found[0][1],"sources":[source for source,_ in found]}
    session=_session.get()
    if session is not None:session.pins[fingerprint(result)]=result
    return result


def peak_rss_bytes():
    """Process lifetime peak working set, not a per-scope allocation estimate."""
    try:
        import os
        if os.name=='nt':
            import ctypes
            from ctypes import wintypes
            class Counters(ctypes.Structure):
                _fields_=[('cb',wintypes.DWORD),('PageFaultCount',wintypes.DWORD),('PeakWorkingSetSize',ctypes.c_size_t),('WorkingSetSize',ctypes.c_size_t),('QuotaPeakPagedPoolUsage',ctypes.c_size_t),('QuotaPagedPoolUsage',ctypes.c_size_t),('QuotaPeakNonPagedPoolUsage',ctypes.c_size_t),('QuotaNonPagedPoolUsage',ctypes.c_size_t),('PagefileUsage',ctypes.c_size_t),('PeakPagefileUsage',ctypes.c_size_t)]
            counters=Counters();counters.cb=ctypes.sizeof(counters)
            kernel=ctypes.WinDLL('kernel32');kernel.GetCurrentProcess.restype=wintypes.HANDLE
            psapi=ctypes.WinDLL('psapi');psapi.GetProcessMemoryInfo.argtypes=[wintypes.HANDLE,ctypes.POINTER(Counters),wintypes.DWORD]
            if not psapi.GetProcessMemoryInfo(kernel.GetCurrentProcess(),ctypes.byref(counters),counters.cb):return None
            return counters.PeakWorkingSetSize
        import resource,sys
        value=resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
        return value if sys.platform=='darwin' else value*1024
    except (ImportError,AttributeError,OSError):return None

class LedgerSession:
    """One-ledger bounded cache, private to a single inspection context."""
    def __init__(self,enabled=True):
        self.enabled=enabled;self.cached=None;self.pins={}
        self.metrics={"ledger_reads":0,"ledger_read_bytes":0,"ledger_parses":0,"ledger_parse_bytes":0,"ledger_cache_hits":0,"cache_enabled":enabled,"max_cached_ledgers":1}
    def ledger(self,root,files,ref,selection=None):
        path=r31.bound(root,ref["path"],files)
        check(set(ref)=={"path","sha256"},"Invalid provenance artifact reference")
        check(files[ref["path"]]==ref["sha256"],"Ledger inventory digest differs")
        stat=path.stat();signature=(stat.st_size,stat.st_mtime_ns,stat.st_ctime_ns)
        key=(str(root.resolve()),str(path.resolve()),ref["sha256"])
        if self.enabled and self.cached is not None and self.cached[0]==key:
            check(signature==self.cached[1],"Ledger changed after first read")
            self.metrics["ledger_cache_hits"]+=1
            return self.cached[2],self.select(self.cached[3],selection)
        raw=artifact(root,files,ref);rows=events(raw)
        check(signature==(path.stat().st_size,path.stat().st_mtime_ns,path.stat().st_ctime_ns),"Ledger changed while reading")
        self.metrics["ledger_reads"]+=1;self.metrics["ledger_read_bytes"]+=len(raw)
        self.metrics["ledger_parses"]+=1;self.metrics["ledger_parse_bytes"]+=len(raw)
        if self.enabled:self.cached=(key,signature,raw,rows)
        return raw,self.select(rows,selection)


    @staticmethod
    def select(rows,selection):
        if selection=='header':return deepcopy(rows[:1])
        if isinstance(selection,dict):
            action_id=selection['search_query_id']
            starts=[e for e in rows if e.get('kind')=='action_started' and e.get('action_id')==action_id]
            requests={e.get('request_id') for e in starts}
            selected=[e for e in rows if e is rows[0] or e.get('action_id')==action_id or e.get('request_id') in requests]
            return deepcopy(selected)
        return deepcopy(rows)

@contextmanager
def ledger_session(enabled=True):
    session=LedgerSession(enabled);token=_session.set(session)
    try:yield session
    finally:_session.reset(token)

def ledger(root,files,ref,selection=None):
    session=_session.get()
    return (session or LedgerSession(False)).ledger(root,files,ref,selection)
from pipeline_v2.agent_harness.contracts import fingerprint
class _LazyArchive:
    def __getattr__(self, name):
        if name == 'no_duplicate_keys':
            def no_duplicate_keys(pairs):
                result = {}
                for key,value in pairs:
                    if key in result:raise ValueError('Duplicate JSON key: '+key)
                    result[key]=value
                return result
            return no_duplicate_keys
        from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r31_shortlist import core
        return getattr(core,name)
r31=_LazyArchive()

def check(ok,reason):
    if not ok:raise ValueError(reason)

def invalid_constant(value):
    raise ValueError('Nonfinite provenance JSON constant forbidden')

def artifact(root,files,ref):
    check(set(ref)=={'path','sha256'},'Invalid provenance artifact reference')
    path=r31.bound(root,ref['path'],files);raw=path.read_bytes()
    check(sha256(raw).hexdigest()==ref['sha256'],'Provenance artifact digest differs')
    return raw

def events(raw):
    rows=[json.loads(line,object_pairs_hook=r31.no_duplicate_keys,parse_constant=invalid_constant) for line in raw.decode('utf-8').splitlines() if line.strip()]
    check(rows and rows[0]['kind']=='run_created','Full original ledger required')
    check(all(type(row.get('seq')) is int for row in rows) and all(a['seq']<b['seq'] for a,b in zip(rows,rows[1:])),'Invalid original event sequence')
    return rows

def load(root,files,path,scope,*,selected=False):
    proof=json.loads(r31.bound(root,path,files).read_text(encoding='utf-8'),object_pairs_hook=r31.no_duplicate_keys,parse_constant=invalid_constant)
    check(proof.get('schema')=='cm4-b2-history-provenance-v1' and proof['scope']==scope,'Provenance scope/version differs')
    check(proof.get('format') in ('dual-search-branch-action-null-v1','compute-cache-null-v1'),'Unrecognized historical null format')
    common={'schema','format','scope','ledger','producer','campaign_manifest','mapping','source_run','source_case_plan'}
    extra={'branch_journal'} if proof['format']=='dual-search-branch-action-null-v1' else {'wave_plan','cache_result','code_producers','hybrids'}
    check(set(proof)==common|extra,'Unsupported provenance fields')
    raw,rows=ledger(root,files,proof['ledger'],scope if selected else None)
    producer=artifact(root,files,proof['producer'])
    config=rows[0]['config'].get('cm23') or {}
    pin=resolve_code_pin(config,'pipeline_v2/experiments/context_manager_v2/dual_search.py')
    check(pin['sha256']==sha256(producer).hexdigest(),'Producer source is not bound to ledger code pin')
    check(b"observation.get('cm4_branch_action_id')" in producer and b'cm4-dual-prepared-v1' in producer,'Unrecognized historical producer bytes')
    manifest=json.loads(artifact(root,files,proof['campaign_manifest']),object_pairs_hook=r31.no_duplicate_keys,parse_constant=invalid_constant)
    mapping=proof['mapping'];identity=rows[0]['config']['identity']
    required={'campaign_id','query_case_id','ledger_run_id','per_case_id','query_source_hash','ledger_sha256','continuation_lineage'}
    check(set(mapping)==required,'Mapping fields differ')
    check(mapping in manifest['cases'] and manifest['campaign_id']==scope['run_id'],'Campaign source mapping differs or ambiguous')
    check(sum(x.get('query_case_id')==scope['query_case_id'] and x.get('campaign_id')==scope['run_id'] for x in manifest['cases'])==1,'Ambiguous campaign mapping')
    check(mapping['campaign_id']==scope['run_id'] and mapping['query_case_id']==scope['query_case_id'],'Mapping campaign/query differs')
    check(identity['run_id']==mapping['ledger_run_id']==mapping['per_case_id'] and identity['query_id']==scope['query_case_id'] and identity['query_source_hash']==mapping['query_source_hash'],'Ledger identity/source mapping differs')
    check(mapping['ledger_sha256']==sha256(raw).hexdigest(),'Mapping ledger digest differs')
    binding=(rows[0]['config'].get('cm23') or {}).get('run_binding') or {}
    check(binding==mapping['continuation_lineage'],'Continuation lineage differs')
    source_plan=json.loads(artifact(root,files,proof['source_case_plan']),object_pairs_hook=r31.no_duplicate_keys,parse_constant=invalid_constant)
    run=json.loads(artifact(root,files,proof['source_run']),object_pairs_hook=r31.no_duplicate_keys,parse_constant=invalid_constant)
    check(run.get('version')=='cm4-local-train-run-v1','Unrecognized campaign RUN source')
    check(source_plan==binding.get('local_plan') and source_plan['query_id']==scope['query_case_id'] and source_plan['source_sha256']==mapping['query_source_hash'],'Original per-case PLAN differs')
    case_rows=[row for row in run['cases'] if row.get('query_id')==scope['query_case_id'] and row.get('source_sha256')==mapping['query_source_hash']]
    check(len(case_rows)==1 and manifest.get('source_run_name')==run['name'] and manifest.get('case_run_relative')==case_rows[0]['run_relative'],'Original RUN case mapping differs')
    check(manifest.get('source_case_record')==case_rows[0],'Original RUN case record differs')
    from pipeline_v2.experiments.cm4_local_runtime.train_run import _check_plan_identity
    _check_plan_identity(source_plan,run,case_rows[0])
    return proof,rows,mapping

def search_link(rows,scope):
    starts=[e for e in rows if e.get('kind')=='action_started' and e.get('action',{}).get('action')=='search_corpus' and e.get('action_id')==scope['search_query_id']]
    check(len(starts)==1,'Parent search action missing or ambiguous');start=starts[0];request=start['request_id']
    check(start['action_id']==fingerprint([request,'action']),'Parent action/request binding differs')
    need=start['action']['args']['_m6_need'];check(need['source_need_id']==scope['need_id'] and need['a_sources'][0]['case_id']==scope['query_case_id'],'Parent search need/query differs')
    args=start['action']['args']
    check(args.get('text')==need.get('source_query_text') and isinstance(args.get('text'),str) and sha256(args['text'].encode('utf-8')).hexdigest()==need.get('source_query_sha256'),'Parent canonical query differs')
    check(args.get('channel')=='hybrid' and type(args.get('limit')) is int and 1<=args['limit']<=50,'Parent search channel/limit differs')
    admitted=[e for e in rows if e.get('kind')=='request_admitted' and e.get('request_id')==request]
    received=[e for e in rows if e.get('kind') in ('request_result','request_reconciled') and e.get('request_id')==request]
    returned=[e for e in rows if e.get('kind')=='action_result' and e.get('action_id')==start['action_id']]
    check(len(admitted)==len(received)==len(returned)==1,'Parent lifecycle missing or ambiguous')
    check(admitted[0]['seq']<received[0]['seq']<start['seq']<returned[0]['seq'],'Parent lifecycle order differs')
    check(received[0].get('status')=='success' and received[0].get('received_response') is True and returned[0].get('status')=='success','Parent lifecycle not successful')
    return start,admitted[0],returned[0]

def null_branches(packet,root,files):
    proof,rows,mapping=load(root,files,packet['provenance_path'],packet['scope'],selected=True)
    start,admission,returned=search_link(rows,packet['scope'])
    check(returned['result']['observation']==packet['baseline_observation'],'Original observation export differs')
    need=packet['baseline_observation']['m6_source_need'];check(need['a_sources'][0]['source_hash']==mapping['query_source_hash'],'Mapped source hash differs from need');check(start['action']['args']['_m6_need']==need,'Original parent need differs')
    if proof['format']=='compute-cache-null-v1':return cache_branches(proof,packet,root,files,start)
    records=json.loads(artifact(root,files,proof['branch_journal']),object_pairs_hook=r31.no_duplicate_keys,parse_constant=invalid_constant)
    check(isinstance(records,list),'Branch journal export must be an array')
    derived={}
    for name,text in need['retrieval_branches'].items():
        saved=packet['baseline_observation']['dual_retrieval']['branches'][name]
        check('action_id' in saved,'Missing branch action_id is not historical null')
        action=fingerprint([start['action_id'],'cm4-hybrid-branch',text]);operation=fingerprint([action,text,packet['scope']['query_case_id'],start['action']['args']['limit']])
        match=lambda row: ('action_id' in row and row['action_id']==action) and row.get('operation')==operation and row.get('query_case')==packet['scope']['query_case_id'] and row.get('query_sha256')==sha256(text.encode()).hexdigest() and row.get('limit')==start['action']['args']['limit']
        a=[row for row in records if row.get('kind')=='search_admitted' and match(row)]
        b=[row for row in records if row.get('kind')=='search_returned' and match(row)]
        check(len(a)==len(b)==1 and records.index(a[0])<records.index(b[0]) and b[0].get('status')=='success' and b[0].get('m3_request_id')==saved['request_id'],'Independent branch request provenance differs')
        check(saved['query_sha256']==sha256(text.encode()).hexdigest() and saved['source_span_bytes']==need['a_anchor']['span_bytes'],'Historical branch text/span differs')
        check(saved['action_id'] is None or saved['action_id']==action,'Observed branch action_id differs')
        derived[name]={'classification':'DERIVED' if saved['action_id'] is None else 'OBSERVED','derived_action_id':action,'observed_action_id':saved['action_id']}
    return derived

def boundary(root,files,path,scope):
    proof,rows,mapping=load(root,files,path,scope);start,admission,returned=search_link(rows,scope)
    searches=[e for e in rows if e.get('kind')=='action_started' and e.get('action',{}).get('action')=='search_corpus']
    check(searches[0]['action_id']==start['action_id'],'Selected search is not first')
    prefix=[e for e in rows if e['seq']<admission['seq']]
    closes={e['action_id'] for e in prefix if e.get('kind')=='action_started' and e.get('action',{}).get('action')=='complete_source_survey'}
    check(any(e.get('kind')=='action_result' and e.get('action_id') in closes and e.get('status')=='success' for e in prefix),'Survey completion is not committed before search request')
    ledger_raw,_=ledger(root,files,proof['ledger']);lines=ledger_raw.splitlines(keepends=True);kept=[]
    for line in lines:
        if not line.strip():kept.append(line);continue
        event=json.loads(line.decode('utf-8'),object_pairs_hook=r31.no_duplicate_keys,parse_constant=invalid_constant)
        if event['seq']>=admission['seq']:break
        kept.append(line)
    raw=b''.join(kept)
    return raw,mapping,{'source_ledger_sha256':sha256(ledger_raw).hexdigest(),'prefix_sha256':sha256(raw).hexdigest(),'event_prefix_binding':fingerprint(prefix),'serialization':'ORIGINAL_JSONL_BYTES_PREFIX','classification':'EVENT_LINKED_BEFORE_REQUEST_ADMITTED','request_id':admission['request_id'],'request_admitted_seq':admission['seq'],'search_action_id':start['action_id'],'prefix_last_seq':prefix[-1]['seq']}


def cache_branches(proof,packet,root,files,start):
    from pipeline_v2.experiments.cm4_modal_runtime.compute.core import action_binding
    plan=json.loads(artifact(root,files,proof['wave_plan']),object_pairs_hook=r31.no_duplicate_keys,parse_constant=invalid_constant)
    cached=json.loads(artifact(root,files,proof['cache_result']),object_pairs_hook=r31.no_duplicate_keys,parse_constant=invalid_constant)
    check(plan['version']=='cm4-gpu-wave-v1' and plan['query_case']==packet['scope']['query_case_id'],'Wave plan identity differs')
    need=start['action']['args']['_m6_need']
    check(plan['source_hash']==need['a_sources'][0]['source_hash'],'Wave source hash differs')
    items=[item for item in plan['items'] if item['source_need_ref']==need['source_gate_ref']]
    check(len(items)==1,'Wave item missing or ambiguous');item=items[0]
    check(item['binding']['action']==action_binding(start['action']) and item['item_id']==fingerprint(item['binding']),'Wave action/item binding differs')
    check(cached['item_id']==item['item_id'] and cached['plan_sha256']==fingerprint(plan) and cached['binding']==item['binding'],'Hidden cache binding differs')
    observation=deepcopy(cached['observation']);observation['m6_source_need']=deepcopy(need)
    check(observation==packet['baseline_observation'],'Hidden cache observation differs after native need replacement')
    pins=plan['bindings']['code']
    _,ledger_rows=ledger(root,files,proof['ledger'],'header');config=ledger_rows[0]['config'].get('cm23') or {}
    for name,ref in proof['code_producers'].items():
        pin=resolve_code_pin(config,name)
        check(pins.get(name)==pin['sha256']==sha256(artifact(root,files,ref)).hexdigest(),'Compute producer code pin differs from wave or ledger')
    required={'pipeline_v2/experiments/cm4_modal_runtime/cloud_wave.py','pipeline_v2/experiments/cm4_modal_runtime/compute/cache.py','pipeline_v2/experiments/cm4_modal_runtime/compute/core.py'}
    check(required<=set(proof['code_producers']),'Compute cache producer pin missing')
    result={}
    check(set(proof['hybrids'])==set(need['retrieval_branches']),'Hybrid branch coverage differs')
    for name,text in need['retrieval_branches'].items():
        branch=proof['hybrids'][name]
        raw=artifact(root,files,branch['result']);hybrid=json.loads(raw,object_pairs_hook=r31.no_duplicate_keys,parse_constant=invalid_constant)
        seal=json.loads(artifact(root,files,branch['binding']),object_pairs_hook=r31.no_duplicate_keys,parse_constant=invalid_constant)
        identity={'policy':plan['retrieval_policy'],'plan_sha256':fingerprint(plan),'parent_item_id':item['item_id'],'branch_name':name,'query':text,'stage':'hybrid.json','parent_binding':item['binding']}
        check(seal=={'identity':identity,'content_sha256':sha256(raw).hexdigest()},'Hybrid stage seal differs')
        saved=observation['dual_retrieval']['branches'][name]
        check('action_id' in saved and saved['action_id'] is None,'Compute historical branch must preserve present null')
        check(hybrid.get('request_id')==saved['request_id'] and hybrid.get('query_case')==plan['query_case'] and hybrid.get('query_sha256')==sha256(text.encode()).hexdigest(),'Hybrid independent request binding differs')
        check(item['binding']['branch_inputs'][name]['query']==text and saved['query_sha256']==sha256(text.encode()).hexdigest() and saved['source_span_bytes']==need['a_anchor']['span_bytes'],'Wave branch text/span differs')
        result[name]={'classification':'DERIVED','derived_action_id':fingerprint([start['action_id'],'cm4-hybrid-branch',text]),'observed_action_id':None}
    return result
