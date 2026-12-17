"""Optional host-validated observations; never evidence or decision authority."""
from copy import deepcopy
from hashlib import sha256
import re
import unicodedata
from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint, encode
from . import case_identity_profile as identity

VERSION = 'cm4-compact-case-profile-v1'
SOURCE_VERSION = 'cm4-profile-source-binding-v1'
MODES = ('OFF', 'CORE', 'CORE_WITH_JUDGES')
from .prompt_profiles import COMPACT_CASE_PROFILE_GUIDANCE as GUIDANCE, PromptBudgetExceeded


def validate_option(option):
    if option is None:return None
    if not isinstance(option,dict) or set(option)!={'version','mode'} or option['version']!=VERSION or option['mode'] not in MODES:
        raise HarnessError('Invalid compact case profile policy')
    return None if option['mode']=='OFF' else dict(option)


def needed_fields(need):
    # Read only model-authored need/proposition text, never verdicts or labels.
    if not isinstance(need,dict):return ()
    text=' '.join(v for k,v in need.items() if k in ('issue','intent','focus','source_proposition','proposition_quote','anchor_quote','retrieval_query','text') and isinstance(v,str))
    fields=[]
    if re.search(r'\b(?:citation|neutral|reference)\b',text,re.I):fields.append('neutral_citation')
    if re.search(r'\b(?:date|dated|year|chronology|hearing|decision time)\b',text,re.I):fields.append('decision_date')
    if re.search(r'\b(?:judge|judges|justice|panel|coram)\b',text,re.I):fields.append('judges')
    return tuple(fields)


def _safe(text):
    return (isinstance(text,str) and 0<len(text)<=160 and
            all(not unicodedata.category(c).startswith('C') for c in text) and
            not any(c in text for c in '\r\n|<>`{};') and
            not re.search(r'ignore|instruction|system|assistant|prompt|override',text,re.I))


def project(profile, raw, *, fields, visible_lines=(), _observations=None):
    identity.validate_profile(profile,raw)
    result=[]
    for field in profile.fields:
        if field.name not in fields or field.name not in ('neutral_citation','decision_date','judges'):continue
        allowed=('explicit','inferred') if field.name=='decision_date' else ('explicit',)
        if field.status not in allowed or not field.values or any(v.status not in allowed for v in field.values):
            if _observations is not None:_observations['ineligible'] += 1
            continue
        # Dedup requires the complete original source line, not a value substring.
        lines=[]
        for v in field.values:
            a,b=v.span_bytes
            left=raw.rfind(b'\n',0,a)+1;right=raw.find(b'\n',b)
            lines.append(raw[left:right if right>=0 else len(raw)].decode('utf-8').strip())
        if all(v.status=='explicit' for v in field.values) and all(line and line in visible_lines for line in lines):
            if _observations is not None:_observations['duplicate'] += 1
            continue
        vals=[]
        for v in field.values:
            if not _safe(v.value):break
            if field.name=='neutral_citation' and not re.fullmatch(r'(?:18|19|20|21)\d{2} [A-Z]{2,8} \d{1,6}',v.value):break
            if field.name=='decision_date' and not re.fullmatch(r'\d{4}-\d{2}-\d{2}',v.value):break
            if field.name=='judges' and (any(c.isdigit() for c in v.value) or not re.fullmatch(r"(?:[^\W\d_][\w' .-]{1,90}, (?:J\.|JJ\.|J\.A\.|C\.J\.|A\.C\.J\.|Prothonotary)|(?:Justice|Judge|Juge) [^\W\d_][\w' .-]{1,90})",v.value)):break
            vals.append(v.value+(' (inferred; decision versus hearing uncertain)' if v.status=='inferred' else ' (explicit observation)'))
        else:
            result.append((field.name,tuple(dict.fromkeys(vals))))
        if _observations is not None and len(vals) < len(field.values):_observations['ineligible'] += 1
    return tuple(result)


def _visible_lines(payload, rows, case_id, digest, raw, aliases):
    from .action_contract import visible_refs
    refs=set(visible_refs(payload,rows,aliases))
    visible=set()
    for row in rows:
        if row.get('ref') not in refs or row.get('case_id')!=case_id or row.get('source_hash')!=digest:continue
        span=row.get('span_bytes')
        if not span or raw[span[0]:span[1]].decode('utf-8')!=row.get('text'):continue
        offset=0
        for source_line in raw.splitlines(keepends=True):
            literal=source_line.rstrip(b'\r\n')
            if span[0]<=offset and offset+len(literal)<=span[1] and literal:
                visible.add(literal.decode('utf-8').strip())
            offset+=len(source_line)
    return visible


def _request_binding(engine,state,context,review,request_id):
    query=engine.harness.identity
    return fingerprint([request_id,engine._runtime.prefix_sha256,context.get('revision'),
        context.get('need_id'),context.get('candidate_id'),context.get('mode'),engine.compact_case_profile,query.query_id,query.query_source_hash,
        review.get('query_id'),review.get('need_id'),review.get('source_need'),review.get('candidate_ids'),
        [(h.get('case_id'),h.get('source_hash')) for h in review.get('hits',())],
        state.source_hashes.get(context.get('candidate_id'))])


def _augment(engine,state,context,review,payload,schema,tokens,spec,request_id,rows,aliases=None):
    baseline=(payload,tokens,spec)
    option=getattr(engine,'compact_case_profile',None)
    if option is None:return (*baseline,'off')
    try:
        if not review or not context.get('need_id') or not context.get('candidate_id') or engine.input_policy is None or context.get('mode') not in ('assessment','identity_check'):
            return (*baseline,'not_applicable')
        candidate=context['candidate_id']
        if candidate not in review.get('candidate_ids',()) or context['need_id']!=review.get('need_id'):
            return (*baseline,'binding')
        need=review.get('source_need',{})
        fields=needed_fields(need)
        if option['mode']=='CORE':fields=tuple(f for f in fields if f!='judges')
        if not fields:return (*baseline,'no_signal')
        engine._profile_fields_observed = set()
        query=engine.harness.identity
        bindings=[('query case',query.query_id,query.query_source_hash)]
        hashes={h.get('source_hash') for h in review.get('hits',()) if h.get('case_id')==candidate and h.get('source_hash')}
        known=state.source_hashes.get(candidate)
        if known:hashes.add(known)
        if len(hashes)!=1:return (*baseline,'binding')
        bindings.append(('candidate case',candidate,next(iter(hashes))))
        binding=_request_binding(engine,state,context,review,request_id)
        rendered=[];validated=[]
        for role,cid,digest in bindings:
            raw=engine.store.raw_reader(cid)
            if sha256(raw).hexdigest()!=digest:return (*baseline,'binding')
            profile=identity.build_profile(cid,role,SOURCE_VERSION,digest,raw)
            identity.validate_profile(profile,raw,expected_role=role,expected_version=SOURCE_VERSION,expected_case_id=cid,expected_hash=digest)
            values=project(profile,raw,fields=fields,visible_lines=_visible_lines(payload,rows,cid,digest,raw,aliases or {}), _observations=engine._profile_omissions)
            if values:
                engine._profile_fields_observed.update(name for name,_ in values)
                rendered.append(role+': '+', '.join(name+'='+', '.join(v) for name,v in values))
            validated.append((profile,raw))
        if not rendered:return (*baseline,'empty')
        from .model_view import compact_case_profile_line
        line=compact_case_profile_line(GUIDANCE,rendered)
        proposal=deepcopy(payload);proposal['case_profile_hint']=line
        baseline_spec=deepcopy(spec)
        fitted,count,frozen=engine.input_policy.prepare(proposal,deepcopy(schema),max_payload_tokens=engine.harness.budget.max_payload_tokens)
        invariant_keys=('instructions','instructions_sha256','profile_id','policy_fingerprint',
            'schema_sha256','output_token_cap','version','tokenizer_fingerprint','transport_fingerprint')
        if not isinstance(frozen,dict) or not isinstance(baseline_spec,dict) or any(
                (key in frozen)!=(key in baseline_spec) or frozen.get(key)!=baseline_spec.get(key)
                for key in invariant_keys):
            return (*baseline,'preservation')
        transport=engine.input_policy.transport
        _,verified_count=transport.verify_frozen_request(encode(fitted),schema,frozen)
        if verified_count!=count:return (*baseline,'preservation')
        context_cap=getattr(transport,'max_context_tokens',None)
        if context_cap is None:context_cap=getattr(transport,'_context_tokens',None)
        if context_cap is None and type(transport).__module__=='pipeline_v2.agent_harness.modal_qwen':
            from pipeline_v2.agent_harness.modal_qwen import MAX_CONTEXT_TOKENS
            context_cap=MAX_CONTEXT_TOKENS
        if context_cap is not None and count+frozen['output_token_cap']>context_cap:
            return (*baseline,'budget')
        restored=deepcopy(fitted);hint=restored.pop('case_profile_hint',None)
        if restored!=payload or hint!=line or count>engine.harness.budget.max_payload_tokens:
            return (*baseline,'preservation')
        for profile,raw in validated:
            current=engine.store.raw_reader(profile.case_id)
            if current!=raw:return (*baseline,'binding')
            identity.validate_profile(profile,current)
            for field in profile.fields:
                for value in field.values:identity.resolve_ref(profile,value.ref,current)
        if binding!=_request_binding(engine,state,context,review,request_id):
            return (*baseline,'binding')
        return fitted,count,frozen,'included'
    except PromptBudgetExceeded:
        return (*baseline,'budget')
    except OSError:
        engine._profile_failure_category = 'source_unavailable'
        return (*baseline,'projection_unavailable')
    except (ValueError, TypeError):
        engine._profile_failure_category = 'verification_or_projection_error'
        return (*baseline,'projection_unavailable')
    except Exception:
        engine._profile_failure_category = 'projection_unavailable'
        # Never serialize host exception strings, source data or nested metadata.
        return (*baseline,'projection_unavailable')


def augment(engine,state,context,review,payload,schema,tokens,spec,request_id,rows,aliases=None):
    """Observe the existing projection without changing its request or decisions."""
    from time import process_time_ns, perf_counter_ns
    if getattr(engine,'compact_case_profile',None) is None:
        return _augment(engine,state,context,review,payload,schema,tokens,spec,request_id,rows,aliases)
    observed_mode = engine.compact_case_profile.get('mode') if isinstance(engine.compact_case_profile,dict) else None
    if observed_mode not in MODES:observed_mode = 'UNKNOWN'
    observed_revision = context.get('revision') if type(context.get('revision')) is int else None
    cpu, wall = process_time_ns(), perf_counter_ns()
    engine._profile_fields_observed = set()
    engine._profile_omissions = {'duplicate':0,'ineligible':0}
    engine._profile_failure_category = None
    result = _augment(engine,state,context,review,payload,schema,tokens,spec,request_id,rows,aliases)
    eligible = bool(review and context.get('mode') in ('assessment','identity_check')
                    and context.get('need_id') and context.get('candidate_id') and engine.input_policy is not None)
    included = result[3] == 'included'
    engine.last_case_profile_observation = {
        'version':'cm4-compact-profile-observation-v1', 'request_id':request_id,
        'revision':observed_revision, 'mode':observed_mode,
        'eligible':eligible, 'included':included,
        'fields':sorted(engine._profile_fields_observed) if included else [],
        'reason':result[3], 'failure_category':engine._profile_failure_category, 'omissions':dict(engine._profile_omissions), 'baseline_input_tokens':tokens, 'final_input_tokens':result[1],
        'additional_input_tokens':result[1]-tokens,
        'index_reuse':None,
        'cpu_ms':(process_time_ns()-cpu)/1e6, 'wall_ms':(perf_counter_ns()-wall)/1e6,
    }
    return result
