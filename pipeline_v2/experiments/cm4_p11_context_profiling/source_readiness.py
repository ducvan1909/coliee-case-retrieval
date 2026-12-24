"""P1.1a.1 metadata-only source readiness; never instantiate or import runtime."""
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
import ast
import csv
import json
import re

from .isolation import offline_guard
from .readiness_io import (Reader, SourceError, canonical, fingerprint, contained, parse_json,
                           HEX40, HEX64, git_metadata_revision, deny_credentials)

VERSION = 'cm4-p11-source-readiness-v1'
AVAILABLE = 'AVAILABLE'
DERIVABLE = 'DERIVABLE_WITH_PROVENANCE'
MISSING = 'MISSING'
INCOMPATIBLE = 'INCOMPATIBLE'
STATUSES = (AVAILABLE, DERIVABLE, MISSING, INCOMPATIBLE)
GOOD = (AVAILABLE, DERIVABLE)
RUNTIME_FILES = {
    'runner': 'pipeline_v2/experiments/cm4_local_runtime/runner.py',
    'engine': 'pipeline_v2/experiments/context_manager_v2/engine.py',
    'live': 'pipeline_v2/experiments/context_manager_v2/live.py',
    'tools': 'pipeline_v2/experiments/context_manager_v2/query_options.py',
    'selector': 'pipeline_v2/agent_harness/selection.py',
    'budget': 'pipeline_v2/experiments/cm4_modal_runtime/controller_budget.py',
    'cache': 'pipeline_v2/experiments/cm4_modal_runtime/cache_bridge.py',
    'transport': 'pipeline_v2/agent_harness/openrouter_qwen.py',
}

def failure_status(exc):
    return MISSING if str(exc).startswith('Missing') or 'unavailable' in str(exc) else INCOMPATIBLE

def field(name, status, *, group='mandatory', required=True, evidence=(), derivation=None, reason=None, details=None):
    return {'field':name, 'group':group, 'required':required, 'status':status,
            'evidence':list(evidence), 'derivation':derivation, 'blocker':reason if required and status not in GOOD else None,
            'reason':reason, 'details':details or {}}

def add_problem(rows,name,exc,**kwargs):
    rows.append(field(name,failure_status(exc),reason=str(exc),**kwargs))

def _object(value,label):
    if not isinstance(value,dict):raise SourceError('Invalid object schema: '+label)
    return value

def _hash(value):return isinstance(value,str) and HEX64.fullmatch(value) is not None


def valid_identity(value):
    fields=('run_id','query_id','query_source_hash','candidate_fingerprint','index_fingerprint','profile_fingerprint','model_fingerprint','prompt_fingerprint','tools_fingerprint','tokenizer_fingerprint')
    return isinstance(value,dict) and all(isinstance(value.get(key),str) and bool(value[key].strip()) for key in fields) and _hash(value.get('query_source_hash'))

def valid_budget(value):
    if not isinstance(value,dict):return False
    optional=('max_requests','max_actions','max_input_tokens','max_total_tokens')
    if not all(key in value and (value[key] is None or type(value[key])is int and value[key]>=0) for key in optional):return False
    return all(type(value.get(key))is int and value[key]>=1 for key in ('max_payload_tokens','max_output_tokens')) and type(value.get('max_retries'))is int and value['max_retries']>=0

def valid_adaptive(value):
    if not isinstance(value,dict) or value.get('channel') not in ('case_bm25','passage_bm25','lexical_both','hybrid'):return False
    if not all(type(value.get(key))is int and value[key]>=1 for key in ('search_limit','read_limit')):return False
    if not all(type(value.get(key))is int and value[key]>=0 for key in ('max_reviews','audit_untriggered')):return False
    if 'no_progress_actions' not in value or not (value['no_progress_actions']is None or type(value['no_progress_actions'])is int and value['no_progress_actions']>=1):return False
    return value['channel']!='hybrid' or value['search_limit']<=50

def flatten_samples(document):
    """Retain every leaf row, duplicates, original key and list index unchanged."""
    if not isinstance(document,dict) or not isinstance(document.get('samples'),dict):
        raise SourceError('AG sample list requires object samples/case/mode/rows')
    rows=[]
    def escape(text):return str(text).replace('~','~0').replace('/','~1')
    for case,modes in document['samples'].items():
        if not isinstance(modes,dict):
            rows.append({'case_key':case,'mode_key':None,'sample_index':None,'sample_pointer':'/samples/'+escape(case),'original':modes})
            continue
        for mode,samples in modes.items():
            values=samples if isinstance(samples,list) else [samples]
            for index,value in enumerate(values):
                rows.append({'case_key':case,'mode_key':mode,'sample_index':index if isinstance(samples,list) else None,
                    'sample_pointer':'/samples/'+escape(case)+'/'+escape(mode)+('/'+str(index) if isinstance(samples,list) else ''),
                    'original':value})
    return rows

def compile_spans(trace):
    spans=[];active=None;turn=0
    for line,row in trace:
        if row.get('event')=='stage_started' and row.get('stage')=='compile_context':
            turn+=1
            if active is not None:raise SourceError('Overlapping compile_context stages are ambiguous')
            active={'turn':turn,'start_line':line,'rows':[(line,row)]}
        elif active is not None:
            active['rows'].append((line,row))
            if row.get('event') in ('stage_finished','stage_error') and row.get('stage')=='compile_context':
                active['end_line']=line;active['outcome']=row['event'];spans.append(active);active=None
    if active is not None:
        active['end_line']=None;active['outcome']='unfinished';spans.append(active)
    return spans

def structural_prefix_state(events):
    """Lifecycle evidence only, explicitly not native reducer/state parity."""
    requests={};pending=None;active=None;in_flight=None;terminal=False;context=None;unknown=[];last_receipt=None;supported_recovery=[]
    known={'run_created','request_admitted','request_result','request_reconciled','action_started','action_result','source_drift','run_stopped'}
    recovery={'host_terminal_reopened','response_schema_retry_authorized','request_aborted_before_provider',
              'controller_generation_abandoned','survey_packet_context_repaired','frozen_survey_queries_replayed'}
    for event in events:
        kind=event.get('kind')
        if kind=='request_admitted':
            if in_flight or pending or active:raise SourceError('Unclean overlapping admission before cutoff')
            if event.get('request_id') in requests:raise SourceError('Duplicate request admission before cutoff')
            in_flight=event.get('request_id');requests[in_flight]=event
        elif kind in ('request_result','request_reconciled'):
            if event.get('request_id') not in requests or (kind=='request_result' and event.get('request_id')!=in_flight):raise SourceError('Receipt has no matching active prefix admission')
            in_flight=None;last_receipt=event
            if event.get('status')=='success':pending=event.get('request_id')
        elif kind=='action_started':
            if pending!=event.get('request_id'):raise SourceError('Action start lacks matching received request')
            pending=None;active=event.get('action_id')
        elif kind=='action_result':
            if active!=event.get('action_id'):raise SourceError('Action result lacks matching active action')
            active=None
            if event.get('final') is not None:terminal=True
        elif kind in ('source_drift','run_stopped'):
            terminal=True
        elif kind in recovery:
            proof=event.get('authorization') or event.get('proof') or event.get('recovery') or event.get('abort')
            count=proof.get('source_event_count') if isinstance(proof,dict) else None
            target=proof.get('next_request_id',proof.get('authorized_request_id')) if isinstance(proof,dict) else None
            checksum=proof.get('source_prefix_sha256',proof.get('prefix_sha256')) if isinstance(proof,dict) else None
            valid=kind in ('host_terminal_reopened','response_schema_retry_authorized') and type(count)is int and 0<count<event['seq'] and checksum==fingerprint(events[:count]) and isinstance(target,str) and HEX64.fullmatch(target) and event.get('request_id') in requests
            if valid:
                supported_recovery.append({'seq':event['seq'],'kind':kind,'native_validation_pending':True})
                if kind=='host_terminal_reopened':terminal=False
            else:unknown.append({'seq':event['seq'],'kind':kind})
        elif kind not in known:unknown.append({'seq':event['seq'],'kind':kind})
        if isinstance(event.get('cm_context'),dict):context=event['cm_context']
        if context is not None:
            for key in ('cm_auto_query_view','cm_auto_candidate_view'):
                if isinstance(event.get(key),dict):context={**context,**event[key]}
    if in_flight or pending or active:raise SourceError('Prefix has in-flight request, pending action or active action')
    return {'terminal':terminal,'context':context,'unknown_recovery_events':unknown,'last_receipt':last_receipt,
            'supported_recovery_proofs':supported_recovery,'request_count':len(requests),'in_flight':False,'pending_action':False,'active_action':False}

def runtime_contracts(reader, revision):
    contracts={}
    for role,relative in RUNTIME_FILES.items():
        try:
            tree=ast.parse(reader.data('runtime',relative))
            names={node.name for node in ast.walk(tree) if isinstance(node,(ast.FunctionDef,ast.AsyncFunctionDef,ast.ClassDef))}
            calls=[]
            for node in ast.walk(tree):
                if isinstance(node,ast.Call):
                    name=node.func.id if isinstance(node.func,ast.Name) else node.func.attr if isinstance(node.func,ast.Attribute) else None
                    if name:calls.append(name)
            contracts[role]={'names':names,'calls':calls,'evidence':reader.evidence('runtime',relative,revision=revision)}
        except (SourceError,SyntaxError) as exc:
            contracts[role]={'error':str(exc) if isinstance(exc,SourceError) else 'Runtime source AST syntax is invalid'}
    return contracts

def check_pins(reader, pinmap, name, revision, evidence, *, inherited=False):
    if not isinstance(pinmap,dict) or not pinmap:
        return field(name,MISSING,group='source_epoch',reason='No source pins for this explicit epoch/domain',evidence=evidence)
    failures=[];checked=[]
    for relative,record in pinmap.items():
        expected=record.get('sha256') if isinstance(record,dict) else record
        try:
            if not isinstance(relative,str) or not relative.startswith('pipeline_v2/') or not relative.endswith('.py') or not _hash(expected):
                raise SourceError('Invalid source-pin domain/path/hash')
            actual=sha256(reader.data('runtime',relative)).hexdigest()
            checked.append({'path':relative,'expected_sha256':expected,'actual_sha256':actual})
            if actual!=expected:failures.append({'path':relative,'reason':'Runtime checkout differs from epoch pin'})
        except SourceError as exc:failures.append({'path':relative,'reason':str(exc)})
    status=DERIVABLE if inherited else AVAILABLE
    if failures:status=INCOMPATIBLE
    return field(name,status,group='source_epoch',evidence=evidence,
        derivation='SHA256(runtime-checkout/path) compared within this epoch; pin domains are never merged',
        reason='Epoch pins do not match isolated checkout' if failures else None,
        details={'revision':revision,'pin_count':len(pinmap),'checked':checked,'failures':failures,'inherited_epoch':inherited})

class SourceCase:
    def __init__(self,reader,run_relative,case,revision,contracts,run_document):
        self.reader=reader;self.relative=run_relative+'/cases/'+str(case);self.revision=revision;self.contracts=contracts;self.run=run_document
        self.plan_rel=self.relative+'/PLAN.json';self.trace_rel=self.relative+'/work/native/trace.jsonl'
        self.ledger_rel=self.relative+'/work/native/session/events.sqlite3'
        self.plan=_object(reader.json('source',self.plan_rel),'PLAN')
        reader.verify_sidecar('source',self.plan_rel)
        self.events=reader.ledger(self.ledger_rel)
        self.trace=reader.jsonl('source',self.trace_rel)
        self.spans=compile_spans(self.trace)
        self.header=_object(self.events[0].get('config'),'run header config')
    def ev(self,relative,pointer='',seq=None):return self.reader.evidence('source',relative,pointer,seq,self.revision)
    def pe(self,pointer=''):return self.ev(self.plan_rel,pointer)
    def le(self,seq=None,pointer=''):return self.ev(self.ledger_rel,pointer,seq)

    def resolve(self,sample,diagnostic=False):
        fields=[]
        original=_object(sample['original'],'sample row')
        query_id=self.header.get('identity',{}).get('query_id')
        expected_case=str(sample['case_key']).split('-',1)[-1]+'.txt'
        if self.plan.get('query_id')!=query_id or expected_case!=query_id:
            raise SourceError('Query case key, PLAN and ledger identity disagree')
        fields.append(field('query_case_identity',AVAILABLE,evidence=[self.pe('/query_id'),self.le(1,'/config/identity/query_id')],details={'query_case_id':query_id}))
        prefix=original.get('req_prefix');full=original.get('request_id')
        if full is not None and (not isinstance(full,str) or not HEX64.fullmatch(full)):raise SourceError('Diagnostic request ID must be full lowercase SHA-256')
        if full is None and (not isinstance(prefix,str) or not re.fullmatch('[0-9a-f]{1,64}',prefix)):raise SourceError('Invalid sample req_prefix')
        if full is not None and prefix is not None and (not isinstance(prefix,str) or not full.startswith(prefix)):
            raise SourceError('Full request ID disagrees with req_prefix')
        matches=[event for event in self.events if event.get('kind')=='request_admitted' and isinstance(event.get('request_id'),str)
                 and (event['request_id']==full if full is not None else event['request_id'].startswith(prefix))]
        if any(not HEX64.fullmatch(event['request_id']) for event in matches):raise SourceError('Admission request ID is not full SHA-256')
        if len(matches)!=len({event['request_id'] for event in matches}):raise SourceError('Duplicate admissions share a full request ID')
        turn=original.get('turn')
        candidate_spans=self.spans if diagnostic else [span for span in self.spans if type(turn)is int and span['turn']==turn]
        joint=[]
        for span in candidate_spans:
            links={row.get('request_id') for _,row in span['rows'] if row.get('event')=='compile_cache' or (row.get('event')=='timing_breakdown' and row.get('scope')=='compile_context')}
            links.discard(None)
            if len(links)>1:raise SourceError('Compile span has conflicting request links')
            for admission in matches:
                if admission['request_id'] in links:joint.append((admission,span))
        if len(joint)!=1:raise SourceError('No unique joint request prefix/full ID + compile turn/span admission proof')
        admission,span=joint[0];request_id=admission['request_id'];cutoff=admission['seq']-1
        if cutoff<1:raise SourceError('Admission has no preceding run header')
        pre=self.events[:cutoff];prefix_hash=fingerprint(pre)
        if span['outcome']!='stage_finished':raise SourceError('Compile span is unfinished or failed')
        fields.append(field('trace_compile_request_link',DERIVABLE,evidence=[self.ev(self.trace_rel,'/line/'+str(span['start_line'])),self.le(admission['seq'])],
            derivation='Select by full request_id inside compile span; turn is ordinal of compile stage_started in this same trace, not a join across streams',
            details={'compile_turn':span['turn'],'start_line':span['start_line'],'end_line':span['end_line'],'request_id':request_id}))
        fields.append(field('pre_admission_cutoff',DERIVABLE,evidence=[self.le(admission['seq'])],derivation='cutoff_seq=request_admitted.seq-1; SHA256(canonical(events with seq<=cutoff_seq))',
            details={'admission_seq':admission['seq'],'cutoff_seq':cutoff,'prefix_sha256':prefix_hash,'ledger_source_revision_kind':'event_prefix_sha256','git_revision':self.revision}))
        manifest_rel=self.relative+'/work/native/session/'+str(admission.get('cm_manifest_path',''))
        manifest=_object(self.reader.json('source',manifest_rel),'request manifest')
        self.reader.verify_sidecar('source',manifest_rel)
        payload=parse_json(admission.get('payload',''))
        checks={'request_id':manifest.get('request_id')==request_id,
                'manifest_sha256':fingerprint(manifest)==admission.get('cm_manifest_sha256'),
                'prefix_source_revision':manifest.get('source_revision')==prefix_hash,
                'payload_sha256':sha256(admission.get('payload','').encode('utf8')).hexdigest()==manifest.get('payload_sha256'),
                'schema_sha256':isinstance(manifest.get('schema'),dict) and bool(manifest['schema']) and fingerprint(manifest['schema'])==manifest.get('schema_sha256'),
                'excerpts_sha256':isinstance(manifest.get('excerpts'),list) and fingerprint(manifest['excerpts'])==manifest.get('excerpts_sha256'),
                'admission_excerpts':manifest.get('excerpts')==admission.get('excerpts')}
        if not all(checks.values()):raise SourceError('Manifest/admission/prefix integrity mismatch: '+','.join(k for k,v in checks.items() if not v))
        fields.append(field('expected_output_manifest',AVAILABLE,group='output_reference',evidence=[self.ev(manifest_rel),self.le(admission['seq'])],
            derivation='Original next admission/manifest/payload used only as future output comparison, never preturn seed',details={'checks':checks}))
        # A guard is preturn evidence only if both seq and canonical prefix digest match.
        guards=[(line,row) for line,row in self.trace if line<span['start_line'] and row.get('event') in ('progress_guard','progress_guard_checkpoint')
                and row.get('ledger_seq')==cutoff and row.get('ledger_prefix_sha256')==prefix_hash]
        if len(guards)>1:
            signatures={fingerprint({k:row.get(k) for k in ('context','warning','cycles','no_progress','survey_integrity','survey_diagnostic','stop')}) for _,row in guards}
            if len(signatures)>1:raise SourceError('Conflicting guard observations at the same cutoff')
        guard=guards[-1] if guards else None
        if not guard or not isinstance(guard[1].get('context'),dict) or not isinstance(guard[1]['context'].get('mode'),str):
            raise SourceError('Missing cutoff-linked preturn guard mode; postprepare mode is output reference only')
        actual_mode=guard[1]['context']['mode']
        if not diagnostic and sample['mode_key']!=actual_mode:raise SourceError('Sample mode disagrees with cutoff-linked preturn mode')
        fields.append(field('sample_mode',AVAILABLE,evidence=[self.ev(self.trace_rel,'/line/'+str(guard[0]))],details={'mode':actual_mode}))
        post_mode=payload.get('m6',{}).get('cm_context',{}).get('mode') if isinstance(payload,dict) else None
        compiled_modes={row['mode'] for _,row in span['rows'] if isinstance(row.get('mode'),str)}
        if compiled_modes and compiled_modes!={post_mode}:raise SourceError('Timing output mode disagrees with captured payload')
        if post_mode is not None and post_mode!=actual_mode:
            proposal=admission.get('cm_auto_query_view') or admission.get('cm_auto_candidate_view') or {}
            if proposal.get('mode')!=post_mode or manifest.get('context',{}).get('mode')!=post_mode:
                raise SourceError('Pre/post mode transition has no bound automatic-view evidence')
        fields.append(field('expected_output_mode',AVAILABLE,group='output_reference',evidence=[self.le(admission['seq']),self.ev(manifest_rel,'/context/mode')],
            derivation='Postprepare mode kept separate from cutoff-linked preturn mode; transitions require admitted automatic-view proof',
            details={'preturn_mode':actual_mode,'postprepare_mode':post_mode,'transition':post_mode!=actual_mode}))
        return fields,{'admission':admission,'manifest':manifest,'manifest_rel':manifest_rel,'payload':payload,'pre':pre,'prefix_sha256':prefix_hash,
                       'cutoff':cutoff,'request_id':request_id,'span':span,'guard':guard,'query_case_id':query_id,'mode':actual_mode}
    def inspect_fields(self,bound):
        rows=[];plan=self.plan;header=self.header;admission=bound['admission'];manifest=bound['manifest'];pre=bound['pre'];cutoff=bound['cutoff'];prefix_hash=bound['prefix_sha256']
        plan_manifest=_object(plan.get('manifest'),'PLAN.manifest');settings=_object(plan.get('settings'),'PLAN.settings')
        options=_object(plan.get('options'),'PLAN.options');identity=_object(header.get('identity'),'header identity')
        history=plan.get('history_source') or {}
        rows.append(check_pins(self.reader,self.run.get('source_pins'),'pins.run_source',self.revision,[self.ev(self.relative.split('/cases/')[0]+'/RUN.json','/source_pins')]))
        rows.append(check_pins(self.reader,plan_manifest.get('code'),'pins.plan_epoch',self.revision,[self.pe('/manifest/code')]))
        header_pins=header.get('cm23',{}).get('code')
        same_epoch=isinstance(header_pins,dict) and bool(header_pins) and all(plan_manifest.get('code',{}).get(name)==pin for name,pin in header_pins.items())
        if same_epoch:
            rows.append(check_pins(self.reader,header_pins,'pins.header_epoch',self.revision,[self.le(1,'/config/cm23/code')]))
        else:
            candidates=[history.get(key) for key in ('original_case_code','reviewed_code') if isinstance(history,dict)]
            linked=isinstance(header_pins,dict) and bool(header_pins) and any(isinstance(value,dict) and all(value.get(name)==pin for name,pin in header_pins.items()) for value in candidates)
            rows.append(field('pins.header_epoch_lineage',DERIVABLE if linked else MISSING,group='source_epoch',
                evidence=[self.le(1,'/config/cm23/code'),self.pe('/history_source')],
                derivation='Compare inherited header pin domain to explicit original/reviewed code binding; never merge with current epoch',
                reason=None if linked else 'Inherited header epoch has no matching explicit lineage binding',
                details={'header_pin_count':len(header_pins) if isinstance(header_pins,dict) else 0,'differs_from_current_plan':True}))
        for label,key in (('identity','identity'),('budget','budget')):
            value=header.get(key)
            ok=valid_identity(value) if key=='identity' else valid_budget(value)
            if key=='budget':ok=ok and settings.get('budget')==value
            rows.append(field('constructor.'+label,AVAILABLE if ok else INCOMPATIBLE,evidence=[self.le(1,'/config/'+key),self.pe('/settings/'+key)],
                reason=None if ok else 'Constructor/header/PLAN metadata missing or inconsistent'))
        adaptive=header.get('m6',{}).get('config')
        rows.append(field('constructor.adaptive_config',AVAILABLE if valid_adaptive(adaptive) and adaptive==settings.get('adaptive_config') else INCOMPATIBLE,
            evidence=[self.le(1,'/config/m6/config'),self.pe('/settings/adaptive_config')],reason=None if valid_adaptive(adaptive) and adaptive==settings.get('adaptive_config') else 'Adaptive config schema/type/range differs from supported pinned contract'))
        initial=self.events[0].get('initial_result');whole=self.events[0].get('full_query')
        typed_ok=isinstance(initial,dict) and isinstance(initial.get('excerpts'),list) and isinstance(whole,dict)
        if typed_ok:
            for record in [whole,*initial['excerpts']]:
                typed_ok=typed_ok and isinstance(record,dict) and all(k in record for k in ('case_id','source_hash','span_bytes','text','text_sha256','ref'))
                if not typed_ok:break
                text=record['text'].encode('utf8');span=record['span_bytes']
                typed_ok=bool(isinstance(span,(list,tuple)) and len(span)==2 and all(type(v)is int for v in span) and span[1]-span[0]==len(text)
                    and sha256(text).hexdigest()==record['text_sha256'] and fingerprint([record['case_id'],record['source_hash'],span,record['text_sha256']])==record['ref'])
        rows.append(field('constructor.typed_initial_source',DERIVABLE if typed_ok else INCOMPATIBLE,evidence=[self.le(1)],
            derivation='Header initial_result/full_query retain exact bytes/hash/span/ref; dataclass codec removes derived ref only',reason=None if typed_ok else 'Invalid typed initial source evidence'))
        policy_conflicts=[key for key,value in options.items() if key in header.get('cm23',{}) and header['cm23'][key]!=value]
        for name in ('catalog_profile','instruction_profile','survey_completion_policy','source_query_contract'):
            if not isinstance(options.get(name),str) or not options[name].strip():policy_conflicts.append(name+' missing/invalid')
        for name in ('action_contract_enabled','grammar_compat_enabled'):
            if name in options and type(options[name])is not bool:policy_conflicts.append(name+' invalid boolean')
        rows.append(field('constructor.policy_options',INCOMPATIBLE if policy_conflicts else DERIVABLE if options and header.get('cm23') else MISSING,
            evidence=[self.pe('/options'),self.le(1,'/config/cm23')],derivation='Historical options plus pinned runner constructor mapping; defaults require this epoch code',
            reason='PLAN options contradict header policy: '+','.join(policy_conflicts) if policy_conflicts else None if options and header.get('cm23') else 'Missing historical policy or header binding'))
        try:
            state=structural_prefix_state(pre)
            unknown=state['unknown_recovery_events']
            rows.append(field('preturn.lifecycle_evidence',DERIVABLE if not unknown and not state['terminal'] else MISSING,
                evidence=[self.le(cutoff)],derivation='Structural lifecycle scan of prefix only; not native reducer or semantic state parity',
                reason='Terminal/recovery/unsupported event requires branch-specific prefix proof' if unknown or state['terminal'] else None,
                details={k:v for k,v in state.items() if k not in ('context','last_receipt')}))
            context=state['context']
            if context is None and len(pre)==1:
                runtime_context='pipeline_v2/experiments/context_manager_v2/runtime_snapshot.py'
                tree=ast.parse(self.reader.data('runtime',runtime_context))
                function=next((n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='default_context'),None)
                literal=next((n.value for n in function.body if isinstance(n,ast.Return)),None) if function else None
                try:context=ast.literal_eval(literal)
                except (ValueError,TypeError):context=None
            context_consistent=isinstance(context,dict) and context.get('mode')==bound['mode']
            rows.append(field('preturn.context',DERIVABLE if context_consistent else INCOMPATIBLE if isinstance(context,dict) else MISSING,evidence=[self.le(cutoff)],
                derivation='Last cm_context plus committed cm_auto views strictly before admission; initial literal from pinned default_context AST only',
                reason=None if context_consistent else 'Preturn context mode disagrees with cutoff guard' if isinstance(context,dict) else 'No reconstructible preturn context metadata',
                details={'context_sha256':fingerprint(context) if context is not None else None,'mode':context.get('mode') if isinstance(context,dict) else None}))
        except (SourceError,SyntaxError) as exc:
            context=None;state={};add_problem(rows,'preturn.lifecycle_evidence',exc)
        # Native constructor/hook semantics are reported independently from adapter support.
        for role,symbol,call in (('tools','MapFirstQueryTools','MapFirstQueryTools'),('selector','select_supported_cases',None),
                                 ('budget','install_controller_budget','install_controller_budget'),('cache','install','CloudCacheManager'),
                                 ('transport','OpenRouterQwenTransport',None)):
            contract=self.contracts.get(role,{})
            runner=self.contracts.get('runner',{})
            ok=symbol in contract.get('names',set()) and (call is None or call in runner.get('calls',[]))
            rows.append(field('native_contract.'+role,DERIVABLE if ok else MISSING,evidence=[contract['evidence']] if 'evidence' in contract else [],
                derivation='Pinned runtime AST identifies native class/symbol and runner installation call; no code imported or executed',
                reason=None if ok else 'Missing pinned native constructor/hook symbol or runner call'))
        profile=plan.get('effective_controller',{});assets=profile.get('assets',{});tokenizer_dir=settings.get('tokenizer_dir')
        for name in ('tokenizer.json','chat_template.jinja'):
            try:
                if not isinstance(tokenizer_dir,str) or not isinstance(assets,dict) or not _hash(assets.get(name)):raise SourceError('Missing tokenizer asset metadata')
                relative=tokenizer_dir+'/'+name
                declared=plan_manifest.get('files',{}).get(relative,{})
                if declared.get('sha256')!=assets[name]:raise SourceError('Tokenizer manifest/model asset pin mismatch')
                if sha256(self.reader.data('source',relative)).hexdigest()!=assets[name]:raise SourceError('Tokenizer bytes differ from declared pins')
                rows.append(field('tokenizer.'+name,AVAILABLE,evidence=[self.pe('/effective_controller/assets/'+name),self.reader.evidence('source',relative)]))
            except SourceError as exc:add_problem(rows,'tokenizer.'+name,exc)
        frozen=manifest.get('cm_prompt_spec',{})
        binding_ok=all(_hash(identity.get(key)) for key in ('tokenizer_fingerprint','prompt_fingerprint')) and isinstance(frozen,dict) and frozen.get('tokenizer_fingerprint')==identity.get('tokenizer_fingerprint') and manifest.get('counter_binding')==header.get('cm23',{}).get('counter_binding')==fingerprint([identity.get('tokenizer_fingerprint'),identity.get('prompt_fingerprint')])
        rows.append(field('tokenizer.prompt_bindings',AVAILABLE if binding_ok else MISSING,evidence=[self.le(1,'/config/identity')],
            reason=None if binding_ok else 'Historical tokenizer/prompt binding absent; do not infer dependency versions from digest'))
        spec=manifest.get('cm_prompt_spec',{})
        api_backend=profile.get('transport',{}).get('backend') if isinstance(profile,dict) else None
        openrouter_ok=api_backend=='openrouter' and isinstance(spec,dict) and spec.get('version')=='openrouter-frozen-prompt-v1' and _hash(spec.get('transport_fingerprint')) and spec.get('transport_fingerprint')==fingerprint(profile['transport'])
        frozen_checks={
            'version_api_binding':openrouter_ok,
            'payload':spec.get('payload_sha256')==manifest.get('payload_sha256'),
            'schema':spec.get('schema_sha256')==manifest.get('schema_sha256'),
            'tokenizer':spec.get('tokenizer_fingerprint')==identity.get('tokenizer_fingerprint'),
            'input_tokens':spec.get('input_tokens')==admission.get('admitted_input_tokens'),
            'output_cap':spec.get('output_token_cap')==admission.get('output_token_cap')==header.get('budget',{}).get('max_output_tokens'),
            'policy':spec.get('policy_fingerprint')==header.get('cm23',{}).get('input_policy') and _hash(spec.get('policy_fingerprint')),
        }
        instructions=spec.get('instructions')
        frozen_checks['instructions']=isinstance(instructions,str) and bool(instructions) and sha256(instructions.encode('utf8')).hexdigest()==spec.get('instructions_sha256')
        frozen_checks['rendered_prompt']=isinstance(instructions,str) and sha256((instructions+'\n\nM4 payload (JSON):\n'+admission['payload']).encode('utf8')).hexdigest()==spec.get('rendered_prompt_sha256')
        rows.append(field('transport.openrouter_frozen_metadata',AVAILABLE if all(frozen_checks.values()) else INCOMPATIBLE,
            evidence=[self.pe('/effective_controller/transport'),self.ev(bound['manifest_rel'],'/cm_prompt_spec'),self.le(1)],
            derivation='Cross-bind exact public API fingerprint, frozen prompt/body/schema/tokenizer/policy/count/cap and literal instructions hashes without tokenization',
            reason=None if all(frozen_checks.values()) else 'OpenRouter/frozen contract cross-binding mismatch: '+','.join(key for key,value in frozen_checks.items() if not value),
            details={'checks':frozen_checks}))
        # Only selected raw sources and navigation/tokenizer closure are read, never the entire corpus.
        records=[]
        for event in pre:
            for result in (event.get('initial_result'),event.get('result')):
                if isinstance(result,dict):records.extend(r for r in result.get('excerpts',[]) if isinstance(r,dict))
            records.extend(r for r in event.get('excerpts',[]) if isinstance(r,dict))
        sources={}
        for record in records:
            case_id=record.get('case_id');checksum=record.get('source_hash')
            if not isinstance(case_id,str):continue
            if case_id in sources and sources[case_id]!=checksum:raise SourceError('Conflicting prefix source hashes for the same case')
            sources[case_id]=checksum
        if identity.get('query_id') in sources and sources[identity['query_id']]!=identity.get('query_source_hash'):raise SourceError('Header query source hash conflicts with prefix records')
        sources[identity.get('query_id')]=identity.get('query_source_hash')
        for event in pre:
            result=event.get('result') or event.get('initial_result') or {}
            if not isinstance(result,dict):continue
            linked=[]
            for case_id in result.get('candidates',[]):linked.append((case_id,None))
            def hits(value):
                if isinstance(value,dict):
                    if isinstance(value.get('case_id'),str):
                        linked.append((value['case_id'],value.get('source_hash') or (value.get('open_ref') or {}).get('source_hash')))
                    for key,child in value.items():
                        if isinstance(child,(list,dict)):hits(child)
                elif isinstance(value,list):
                    for child in value:hits(child)
            hits(result.get('observation',{}).get('hits',[]))
            for case_id,expected in linked:
                if not isinstance(case_id,str):raise SourceError('Invalid prefix candidate case ID')
                if expected is None:expected=plan_manifest.get('files',{}).get('data/task1_train_files_2026/cases/'+case_id,{}).get('sha256')
                if case_id in sources and sources[case_id]!=expected:raise SourceError('Conflicting prefix candidate source hashes')
                sources[case_id]=expected
        raw_by_case={}
        for case_id,expected in sources.items():
            try:
                if not isinstance(case_id,str) or Path(case_id).name!=case_id or not _hash(expected):raise SourceError('Invalid raw source identity/hash')
                relative='data/task1_train_files_2026/cases/'+case_id
                pin=plan_manifest.get('files',{}).get(relative,{})
                if pin.get('sha256')!=expected:raise SourceError('Raw source lacks matching declared PLAN inventory pin')
                raw=self.reader.data('source',relative)
                if sha256(raw).hexdigest()!=expected:raise SourceError('Raw source hash mismatch')
                raw_by_case[case_id]=raw
                for record in records:
                    if record.get('case_id')!=case_id:continue
                    span=record.get('span_bytes')
                    if not isinstance(span,list) or len(span)!=2 or not all(type(v)is int for v in span) or not 0<=span[0]<span[1]<=len(raw):raise SourceError('Raw source excerpt span outside source')
                    if fingerprint([case_id,expected,span,record.get('text_sha256')])!=record.get('ref'):raise SourceError('Raw source excerpt ref binding mismatch')
                    text=record.get('text')
                    if not isinstance(text,str) or text.encode('utf8')!=raw[span[0]:span[1]] or sha256(raw[span[0]:span[1]]).hexdigest()!=record.get('text_sha256'):raise SourceError('Raw source excerpt text/bytes/hash mismatch')
                rows.append(field('raw_source.'+case_id,AVAILABLE,evidence=[self.reader.evidence('source',relative),self.le(cutoff)],
                    derivation='Needed case IDs from prefix evidence only; compare raw bytes and excerpt offsets/hashes; no future candidate selection'))
            except SourceError as exc:add_problem(rows,'raw_source.'+str(case_id),exc)
        self.navigation_fields(rows,plan_manifest,sources,raw_by_case)
        self.invocation_fields(bound,rows,context,state)
        self.cache_fields(bound,rows,context)
        for name,reason in (
            ('openrouter_renderer','Current P1.1a local_qwen adapter is Modal ProfiledQwenTransport, not OpenRouter frozen renderer'),
            ('native_mapfirst_tools','Current RecordedObject proxy cannot preserve native class-sensitive MapFirst/RunState/callable semantics'),
            ('selector_budget_cache_hooks','Current recorded adapter cannot install allowlisted selector/budget/cache-visible-permit hooks'),
            ('invocation_continuation','Current replay interface does not restore progress_warning or executable continuation authorization')):
            rows.append(field('adapter.'+name,INCOMPATIBLE,group='adapter_capability',required=False,reason=reason))
        rows.append(field('timing.original_process_residency',MISSING,group='transient_timing',required=False,
            reason='UNKNOWN: original process/OS cache and in-process warm cache residency unavailable; controlled replay may declare its own cache condition',details={'value':'UNKNOWN','blocks_source_data':False}))
        return rows

    def navigation_fields(self,rows,inventory,sources,raw_by_case):
        evidence=[]
        try:
            full_run=inventory.get('retrieval',{}).get('full_run')
            if not isinstance(full_run,str):raise SourceError('Missing declared full retrieval manifest locator for selected navigation closure')
            full_name=full_run+'/manifest.json'
            declared=inventory.get('files',{}).get(full_name,{})
            full_raw=self.reader.data('source',full_name)
            if sha256(full_raw).hexdigest()!=declared.get('sha256'):raise SourceError('Full retrieval manifest inventory pin mismatch')
            full=_object(parse_json(full_raw),'full retrieval manifest')
            profile=_object(full.get('profile'),'retrieval profile')
            def bundle(value):
                if not isinstance(value,str) or not value.startswith('pipeline_v2/artifacts/'):raise SourceError('Navigation bundle is outside declared artifact domain')
                self.reader.path('source',value)
                return value
            def seal(base,expected):
                name=bundle(base)+'/seal.json';body=self.reader.data('source',name)
                if not _hash(expected) or sha256(body).hexdigest()!=expected:raise SourceError('Navigation/source bundle seal hash mismatch')
                value=_object(parse_json(body),'artifact seal')
                _object(value.get('files'),'seal.files');evidence.append(self.reader.evidence('source',name));return value
            def artifact(base,sealed,name):
                relative=bundle(base)+'/'+name
                pin=sealed['files'].get(name)
                if not isinstance(pin,dict) or not _hash(pin.get('sha256')):raise SourceError('Missing sealed navigation artifact: '+name)
                body=self.reader.data('source',relative)
                length=pin.get('byte_length',pin.get('bytes'))
                if sha256(body).hexdigest()!=pin['sha256'] or type(length)is not int or length!=len(body):raise SourceError('Sealed navigation artifact bytes/hash mismatch')
                evidence.append(self.reader.evidence('source',relative));return _object(parse_json(body),name),pin['sha256']
            passages_base=bundle(profile.get('passages_bundle'))
            passages_seal=seal(passages_base,profile.get('accepted_m2_seal_sha256'))
            passages_manifest,_=artifact(passages_base,passages_seal,'manifest.json')
            nav_binding=_object(passages_manifest.get('navigation'),'accepted navigation binding')
            navigation_base=bundle(nav_binding.get('bundle'));navigation_seal=seal(navigation_base,nav_binding.get('seal_sha256'))
            navigation_manifest,manifest_hash=artifact(navigation_base,navigation_seal,'manifest.json')
            registry,registry_hash=artifact(navigation_base,navigation_seal,'source_registry.json')
            if manifest_hash!=nav_binding.get('manifest_sha256') or registry_hash!=nav_binding.get('registry_sha256'):raise SourceError('Accepted navigation manifest/registry binding mismatch')
            registry_rows=registry.get('sources')
            if not isinstance(registry_rows,list) or any(not isinstance(item,dict) for item in registry_rows):raise SourceError('Invalid navigation source registry rows')
            ids=[item.get('case_id') for item in registry_rows]
            if len(ids)!=len(set(ids)):raise SourceError('Duplicate navigation registry case')
            for case_id,source_hash in sources.items():
                matching=[item for item in registry_rows if item.get('case_id')==case_id]
                if len(matching)!=1:raise SourceError('Missing unique navigation registry row for needed case: '+case_id)
                row=matching[0];expected_name='sources/'+case_id.removesuffix('.txt')+'.json'
                if row.get('navigation_ref')!=expected_name:raise SourceError('Navigation registry path/case binding mismatch')
                navigation,nav_hash=artifact(navigation_base,navigation_seal,expected_name)
                if navigation.get('case_id')!=case_id or navigation.get('source_hash')!=source_hash or row.get('navigation_sha256')!=nav_hash:raise SourceError('Navigation case/source hash/registry binding mismatch')
                units=navigation.get('navigation')
                if not isinstance(units,list) or not units or case_id not in raw_by_case:raise SourceError('Missing per-case navigation units or pinned raw bytes')
                raw=raw_by_case[case_id]
                for unit in units:
                    span=unit.get('span_bytes') if isinstance(unit,dict) else None
                    if not isinstance(span,list) or len(span)!=2 or not all(type(value)is int for value in span) or not 0<=span[0]<span[1]<=len(raw):raise SourceError('Navigation span outside pinned source')
                    try:raw[span[0]:span[1]].decode('utf8')
                    except UnicodeError:raise SourceError('Navigation span splits UTF-8 source') from None
            rows.append(field('tools.navigation_assets',DERIVABLE,evidence=[self.pe('/manifest/retrieval'),*evidence],
                derivation='Selected native full-manifest -> passages seal/manifest -> accepted navigation seal/manifest/registry -> needed source navigation records; verify case/source hash/registry links and UTF-8 spans only, no index/native tools loaded',
                details={'selected_case_count':len(sources),'scope':'selected navigation metadata closure; no native tool parity or full index certification'}))
        except (SourceError,TypeError,ValueError) as exc:
            rows.append(field('tools.navigation_assets',failure_status(exc) if isinstance(exc,SourceError) else INCOMPATIBLE,evidence=evidence,
                reason=str(exc) if isinstance(exc,SourceError) else 'Unsupported navigation metadata shape',
                details={'scope':'selected navigation metadata closure unavailable; arbitrary manifest filenames are not closure proof'}))

    def invocation_fields(self,bound,rows,context,state):
        guard=bound['guard'];cutoff=bound['cutoff']
        if not guard:
            rows.append(field('invocation.progress_warning',MISSING,reason='No guard bound to this exact preturn seq and prefix digest; None cannot be assumed'))
        else:
            line,value=guard
            required=('warning','cycles','no_progress','stop')
            ok=all(k in value for k in required) and type(value['warning'])is bool and type(value['stop'])is bool and all(type(value[k])is int and value[k]>=0 for k in ('cycles','no_progress'))
            warning={key:value[key] for key in ('cycles','no_progress')} if ok and value['warning'] else None
            if warning is not None and value.get('survey_integrity') and value['no_progress']>=2:
                spans=value.get('survey_diagnostic',{}).get('new_source_read_spans',[])
                if spans:warning['survey_recovery_span']=spans[0]
            observed=bound['payload'].get('last_action_feedback',{}).get('progress_warning') if isinstance(bound['payload'],dict) else None
            if observed!=warning:ok=False
            rows.append(field('invocation.progress_warning',DERIVABLE if ok else INCOMPATIBLE,evidence=[self.ev(self.trace_rel,'/line/'+str(line)),self.le(cutoff)],
                derivation='Pinned live.py warning rule from cutoff-linked guard; captured feedback is reference comparison only',
                reason=None if ok else 'Malformed guard/warning or non-null invocation disagrees with captured output feedback',
                details={'is_null':warning is None,'warning_sha256':fingerprint(warning),'cutoff_seq':cutoff}))
        history=self.plan.get('history_source') or {}
        if not history:
            rows.append(field('invocation.continuation',DERIVABLE,evidence=[self.pe('/history_source'),self.le(cutoff)],
                derivation='No historical continuation source declared for this source epoch; prefix lifecycle must independently be clean',details={'applies':False}))
        elif (state.get('last_receipt') or {}).get('status') in (None,'success') and not state.get('unknown_recovery_events'):
            rows.append(field('invocation.continuation',DERIVABLE,evidence=[self.pe('/history_source'),self.le(cutoff)],
                derivation='Lineage persists but this clean later request has no prior error/pause/recovery authorization gate; no new authorization fabricated',details={'applies':False,'lineage_present':True}))
        else:
            # Never treat a future authorization/result as permission at the cutoff.
            candidates=[]
            for event in bound['pre']:
                if event.get('kind') in ('host_terminal_reopened','response_schema_retry_authorized','request_aborted_before_provider','controller_generation_abandoned'):
                    proof=event.get('authorization') or event.get('proof') or event.get('recovery') or event.get('abort')
                    if isinstance(proof,dict):candidates.append((event,proof))
            valid=[]
            for event,proof in candidates:
                target=proof.get('next_request_id',proof.get('authorized_request_id'))
                digest=proof.get('source_prefix_sha256',proof.get('prefix_sha256'))
                count=proof.get('source_event_count',event['seq']-1)
                if target==bound['request_id'] and type(count)is int and 0<count<event['seq'] and digest==fingerprint(bound['pre'][:count]):valid.append(event)
            rows.append(field('invocation.continuation',DERIVABLE if len(valid)==1 else MISSING,
                evidence=[self.pe('/history_source'),*[self.le(event['seq']) for event in valid]],
                derivation='Exact target full request authorization with proof hash of a prefix strictly before authorization; native validators remain adapter work',
                reason=None if len(valid)==1 else 'Continuation source declared but exact request/prefix-bound authorization proof unavailable or ambiguous',details={'applies':True,'matching_proofs':len(valid)}))
        deterministic=self.header.get('cm23',{}).get('deterministic_candidate_paging',False)
        rows.append(field('invocation.operator_stop',MISSING if deterministic else DERIVABLE,
            evidence=[self.le(1,'/config/cm23/deterministic_candidate_paging')],
            derivation='STOP may affect automatic candidate proposal only when deterministic paging is enabled',
            reason='No cutoff-bound operator STOP snapshot; present-day file state cannot prove historical absence' if deterministic else None))

    def cache_fields(self,bound,rows,context):
        snapshots=[(line,row) for line,row in self.trace if line<bound['span']['start_line'] and row.get('event')=='cache_visibility_snapshot'
            and row.get('ledger_seq')==bound['cutoff'] and row.get('ledger_prefix_sha256')==bound['prefix_sha256']]
        # This optional direct-observation schema must be present in original source;
        # checker never creates it from final cache files or timestamps.
        if not snapshots and isinstance(context,dict) and not any(isinstance(gate,dict) and gate.get('status')=='approved' for gate in context.get('source_gate',{}).values()):
            rows.append(field('cache.semantic_visibility',DERIVABLE,group='cache_semantics',evidence=[self.le(bound['cutoff'])],
                derivation='Pinned CacheRegistry.ready requires an approved source permit; prefix context has no approved source need, so semantic ready set is empty independent of file presence',
                details={'ready_count':0,'no_future_cache_inference':True}))
            return
        if len(snapshots)!=1:
            rows.append(field('cache.semantic_visibility',MISSING,group='cache_semantics',
                reason='No unique complete prefix-bound cache visibility observation; final wave/result presence cannot prove preturn permission'))
            return
        line,snapshot=snapshots[0]
        if snapshot.get('entries')==[]:
            rows.append(field('cache.semantic_visibility',MISSING,group='cache_semantics',reason='Empty snapshot self-assertion cannot prove cache absence when approved permits may exist'))
            return
        if snapshot.get('scope')!='prepare_permissions' or snapshot.get('complete')is not True or not isinstance(snapshot.get('entries'),list):
            rows.append(field('cache.semantic_visibility',INCOMPATIBLE,group='cache_semantics',reason='Cache snapshot is incomplete or has unsupported decision/permission scope'))
            return
        failures=[];evidence=[self.ev(self.trace_rel,'/line/'+str(line))]
        for item in snapshot['entries']:
            try:
                if not isinstance(item,dict) or type(item.get('visible_from_seq'))is not int or not 1<=item['visible_from_seq']<=bound['cutoff']:
                    raise SourceError('Future/unbound cache visibility seq')
                event=bound['pre'][item['visible_from_seq']-1]
                if item.get('acceptance_event_sha256')!=fingerprint(event):raise SourceError('Cache visibility acceptance event hash mismatch')
                if item.get('query_case')!=bound['query_case_id'] or not isinstance(item.get('permission'),dict):raise SourceError('Cache permission/query case binding missing')
                name=item.get('path');expected=item.get('sha256')
                if not _hash(expected) or sha256(self.reader.data('source',name)).hexdigest()!=expected:raise SourceError('Cache artifact hash mismatch')
                value=_object(self.reader.json('source',name),'cache artifact')
                if value.get('binding')!=item.get('binding') or value.get('plan_sha256')!=item.get('plan_sha256'):raise SourceError('Cache plan/binding mismatch')
                if not _hash(item.get('plan_sha256')):raise SourceError('Cache plan digest missing')
                closure=(context or {}).get('survey',{}).get('completion')
                if not closure or item['permission'].get('closure_id')!=closure:raise SourceError('Cache permission closure differs from preturn context')
                need=item['permission'].get('source_need_ref');survey=(context or {}).get('survey',{})
                gate=(context or {}).get('source_gate',{}).get(need)
                closures=[value for value in survey.get('closures',[]) if value.get('closure_id')==closure]
                permit=closures[0].get('permits',{}).get(need) if len(closures)==1 else None
                if not isinstance(gate,dict) or gate.get('status')!='approved' or need in survey.get('consumed',{}) or not isinstance(permit,dict) or permit.get('decision_fingerprint')!=item['permission'].get('decision_fingerprint'):
                    raise SourceError('Cache canonical source permit/decision binding is unproved')
                acceptance=event.get('cache_acceptance')
                if not isinstance(acceptance,dict) or acceptance.get('sha256')!=expected or acceptance.get('plan_sha256')!=item['plan_sha256'] or acceptance.get('binding')!=item['binding']:
                    raise SourceError('Cache acceptance event does not bind this exact artifact/plan/permission')
                evidence.append(self.reader.evidence('source',name,seq=item['visible_from_seq'],revision=self.revision))
            except SourceError as exc:failures.append(str(exc))
        rows.append(field('cache.semantic_visibility',DERIVABLE if not failures else INCOMPATIBLE,group='cache_semantics',evidence=evidence,
            derivation='Complete direct cache visibility observation at exact ledger cutoff; each listed file/hash/binding/permission tied to prefix acceptance event; no future files inferred',
            reason='; '.join(failures) if failures else None,details={'entry_count':len(snapshot['entries']),'failures':failures}))

def git_object_proof(reader):
    """Fixed read-only Git plumbing, no lazy fetch, hooks, shell or runtime imports."""
    import os
    import subprocess
    revision=git_metadata_revision(reader)
    environment=os.environ.copy()
    environment.update(GIT_NO_LAZY_FETCH='1',GIT_TERMINAL_PROMPT='0',GCM_INTERACTIVE='Never',GIT_OPTIONAL_LOCKS='0',GIT_CONFIG_NOSYSTEM='1',GIT_CONFIG_GLOBAL=os.devnull,GIT_ALLOW_PROTOCOL='')
    base=['git','--no-optional-locks','-c','core.fsmonitor=false','-C',str(reader.roots['runtime'])]
    def run(arguments):
        try:result=subprocess.run(base+arguments,env=environment,stdin=subprocess.DEVNULL,stdout=subprocess.PIPE,stderr=subprocess.PIPE,timeout=30,check=False)
        except subprocess.SubprocessError:raise SourceError('Runtime Git object proof unavailable; fixed plumbing failed or timed out') from None
        if result.returncode:raise SourceError('Runtime Git object proof unavailable; no fetch attempted')
        return result.stdout.decode('utf8')
    if run(['cat-file','-t',revision]).strip()!='commit':raise SourceError('Runtime HEAD does not identify a commit object')
    blobs={}
    for line in run(['ls-tree','-r','--full-tree',revision,'--','pipeline_v2']).splitlines():
        metadata,name=line.split('\t',1);mode,kind,checksum=metadata.split()
        if kind=='blob':blobs[name]=checksum
    if not blobs:raise SourceError('Runtime Git commit has no pipeline_v2 object tree')
    return revision,blobs

def check_source(*,source_root,runtime_checkout,output,samples=None,request_id=None,source_run=None,case=None):
    """Read source metadata only. It emits no bundle, READY or parity certificate."""
    source_root=Path(source_root).resolve();runtime_checkout=Path(runtime_checkout).resolve();output=Path(output).resolve()
    if (samples is None)==(request_id is None):raise SourceError('Choose AG --samples OR a single --request-id diagnostic')
    if source_root==runtime_checkout:raise SourceError('Use an independent runtime checkout')
    if output.exists():raise SourceError('Fresh output directory required; output already exists')
    for root in (source_root,runtime_checkout):
        if output==root or output.is_relative_to(root) or root.is_relative_to(output):raise SourceError('Output must be outside source/runtime input trees')
    deny_credentials(output)
    reader=Reader(source_root,runtime_checkout,samples)
    errors=[];revision=None;git_blobs={}
    # These two fixed read-only Git calls run before the process-denying scope.
    try:revision,git_blobs=git_object_proof(reader)
    except (SourceError,OSError,ValueError) as exc:errors.append({'field':'runtime_revision_object','status':MISSING,'reason':str(exc) if isinstance(exc,SourceError) else type(exc).__name__})
    with offline_guard(output):
        if samples is not None:
            original_doc=parse_json(reader.absolute(Path(samples).resolve(),'selection:SAMPLE_LIST.json'))
            rows=flatten_samples(original_doc)
            declared_run=original_doc.get('source_run')
            if source_run is not None and source_run!=declared_run:raise SourceError('Sample list source_run cannot be silently overridden')
            run_relative=declared_run
            selection={'kind':'locked_ag_sample_list','path':str(Path(samples).resolve()),'sha256':reader.files[str(Path(samples).resolve())]['sha256'],'canonical_sha256':fingerprint(original_doc),'original':original_doc}
        else:
            if not isinstance(request_id,str) or not HEX64.fullmatch(request_id) or not source_run or not case:raise SourceError('Diagnostic requires full --request-id, --source-run and --case')
            run_relative=source_run
            rows=[{'case_key':case,'mode_key':None,'sample_index':None,'sample_pointer':'/diagnostic','original':{'request_id':request_id}}]
            selection={'kind':'single_full_request_diagnostic','request_id':request_id,'case_key':case,'source_run':source_run,'original':None}
        if not isinstance(run_relative,str):raise SourceError('Missing source_run in locked sample list')
        run_path=run_relative+'/RUN.json'
        try:
            run_doc=_object(reader.json('source',run_path),'RUN')
            reader.verify_sidecar('source',run_path)
        except SourceError as exc:
            run_doc={};errors.append({'field':'source_run_metadata','status':failure_status(exc),'reason':str(exc)})
        contracts=runtime_contracts(reader,revision)
        cases={};results=[]
        for index,row in enumerate(rows):
            result={**row,'row_index':index,'fields':[],'resolved':None,'source_data_sufficient':False,'adapter_supported':False,
                    'parity_certified':False,'operational_ready':False}
            try:
                if not isinstance(row['case_key'],str) or not re.fullmatch('[0-9]+-[0-9]+',row['case_key']):raise SourceError('Invalid query case key in sample selection')
                key=row['case_key']
                if key not in cases:
                    try:cases[key]=SourceCase(reader,run_relative,key,revision,contracts,run_doc)
                    except (SourceError,KeyError,TypeError,ValueError) as exc:cases[key]=exc
                source_case=cases[key]
                if isinstance(source_case,Exception):raise source_case
                fields,bound=source_case.resolve(row,diagnostic=request_id is not None)
                result['fields'].extend(fields)
                result['resolved']={key:bound[key] for key in ('request_id','cutoff','prefix_sha256','query_case_id','mode')}
                result['resolved']['admission_seq']=bound['admission']['seq']
                result['fields'].extend(source_case.inspect_fields(bound))
                # Verify all same-epoch source pins against the actual Git object tree as well as working bytes.
                from hashlib import sha1
                pinmap=run_doc.get('source_pins',{})
                object_failures=[]
                for relative in pinmap:
                    try:
                        body=reader.data('runtime',relative)
                        blob=sha1(b'blob '+str(len(body)).encode()+b'\0'+body).hexdigest()
                        if git_blobs.get(relative)!=blob:object_failures.append(relative)
                    except SourceError:object_failures.append(relative)
                result['fields'].append(field('runtime_revision_object',DERIVABLE if revision and not object_failures else MISSING,group='source_epoch',
                    derivation='Observed HEAD resolves to local commit via fixed cat-file; per-pin working bytes match ls-tree blob IDs; no lazy fetch',
                    reason=None if revision and not object_failures else 'Local Git object or pinned working tree does not prove selected revision',
                    details={'git_revision':revision,'pinned_blob_mismatches':object_failures}))
                candidate=selection['original'].get('source_pins_revision') if isinstance(selection.get('original'),dict) else None
                if candidate is not None:
                    result['fields'].append(field('runtime_candidate_revision',AVAILABLE if candidate==revision else INCOMPATIBLE,group='source_epoch',
                        reason=None if candidate==revision else 'Isolated runtime revision differs from sample-list candidate; no automatic checkout',details={'candidate_git_revision':candidate,'observed_git_revision':revision}))
            except (SourceError,KeyError,TypeError,ValueError,AttributeError) as exc:
                result['fields'].append(field('sample_resolution',failure_status(exc) if isinstance(exc,SourceError) else INCOMPATIBLE,
                    reason=str(exc) if isinstance(exc,SourceError) else 'Corrupt metadata shape: '+type(exc).__name__))
            if errors:
                result['fields'].extend(field(error['field'],error['status'],reason=error['reason']) for error in errors)
            required=[item for item in result['fields'] if item['required']]
            result['source_data_sufficient']=bool(required) and all(item['status']in GOOD for item in required)
            result['source_blockers']=[item['field'] for item in required if item['status']not in GOOD]
            results.append(result)
        changed=reader.unchanged()
        if changed:
            for result in results:
                result['source_data_sufficient']=False
                result['source_blockers'].append('source_immutability')
                result['fields'].append(field('source_immutability',INCOMPATIBLE,reason='Input content/identity changed during checker',details={'changed_paths':changed}))
        counts=Counter(item['status'] for result in results for item in result['fields'])
        semantic_missing=sum(any(item['required'] and item['status']==MISSING for item in result['fields']) for result in results)
        semantic_incompatible=sum(any(item['required'] and item['status']==INCOMPATIBLE for item in result['fields']) for result in results)
        comparison_groups=[]
        grouped=defaultdict(list)
        for result in results:grouped[result['case_key'],result['mode_key']].append(result)
        for (case_key,mode_key),members in grouped.items():
            comparison_groups.append({'case_key':case_key,'mode_key':mode_key,'original_indices':[m['sample_index'] for m in members],
                'row_indices':[m['row_index'] for m in members],'source_sufficient_count':sum(m['source_data_sufficient'] for m in members),
                'all_original_positions_source_sufficient':bool(members) and all(m['source_data_sufficient'] for m in members),
                'distinct_resolved_boundaries':len({(m['resolved'] or {}).get('request_id') for m in members if m['resolved']}),
                'repeated_boundary':len([m for m in members if m['resolved']])!=len({((m['resolved'] or {}).get('request_id'),(m['resolved'] or {}).get('cutoff'),(m['resolved'] or {}).get('prefix_sha256')) for m in members if m['resolved']}),
                'first_middle_last_source_comparable':len(members)==3 and len({m['sample_index'] for m in members})==3 and len({((m['resolved'] or {}).get('request_id'),(m['resolved'] or {}).get('cutoff'),(m['resolved'] or {}).get('prefix_sha256')) for m in members if m['resolved']})==3 and all(m['source_data_sufficient'] for m in members)})
        report={'version':VERSION,'status':'CHECKED' if results and all(r['source_data_sufficient'] for r in results) else 'CHECKED_WITH_BLOCKERS',
            'scope':'metadata-only source readiness; no Engine, prepare, runtime import, replay bundle, historical profiling or operational certification',
            'selection':selection,'source_run':run_relative,'runtime_revision':revision,'samples':results,
            'source_unchanged':not changed,'read_inventory':[{k:v for k,v in record.items() if k!='identity'} for record in reader.files.values()],
            'summary':{'original_rows':len(rows),'reported_rows':len(results),'source_data_sufficient':sum(r['source_data_sufficient'] for r in results),
                'mandatory_missing_samples':semantic_missing,'mandatory_incompatible_samples':semantic_incompatible,
                'adapter_unsupported_samples':len(results),'field_status_counts':dict(counts),'comparability':comparison_groups},
            'parity_certified':False,'operational_ready':False,'profiling_authorized':False,
            'coverage':'Per-source code pin domains plus selected prefix raw/navigation/tokenizer/proof assets only; unselected corpus/index/cache files are not hashed or copied',
            'usage':{'provider_requests':0,'helper_requests':0,'provider_input_tokens':0,'provider_output_tokens':0,'provider_latency_ns':0,'provider_cost':0},'errors':errors}
        output.mkdir(parents=True,exist_ok=False)
        (output/'SOURCE_CHECK.json').write_bytes(canonical(report)+b'\n')
        sample_columns=['row_index','sample_pointer','case_key','mode_key','sample_index','request_id','cutoff_seq','prefix_sha256','source_data_sufficient','adapter_supported','source_blockers','original_json']
        with (output/'SAMPLES.csv').open('w',encoding='utf8',newline='') as stream:
            writer=csv.DictWriter(stream,sample_columns);writer.writeheader()
            for result in results:
                resolved=result['resolved'] or {}
                writer.writerow({**{key:result[key] for key in sample_columns if key in result},'request_id':resolved.get('request_id'),
                    'cutoff_seq':resolved.get('cutoff'),'prefix_sha256':resolved.get('prefix_sha256'),
                    'source_blockers':json.dumps(result['source_blockers']),'original_json':json.dumps(result['original'],ensure_ascii=False)})
        columns=['row_index','sample_pointer','field','group','required','status','blocker','reason','derivation','evidence_json','details_json']
        with (output/'FIELDS.csv').open('w',encoding='utf8',newline='') as stream:
            writer=csv.DictWriter(stream,columns);writer.writeheader()
            for result in results:
                for item in result['fields']:
                    writer.writerow({'row_index':result['row_index'],'sample_pointer':result['sample_pointer'],
                        **{key:item[key] for key in columns if key in item},'evidence_json':json.dumps(item['evidence'],ensure_ascii=False),
                        'details_json':json.dumps(item['details'],ensure_ascii=False)})
        checks={name:sha256((output/name).read_bytes()).hexdigest() for name in ('SOURCE_CHECK.json','SAMPLES.csv','FIELDS.csv')}
        (output/'CHECKSUMS.json').write_bytes(canonical(checks)+b'\n')
        return report
