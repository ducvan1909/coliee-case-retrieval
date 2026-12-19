"""Staged metadata resolution and verified-grant read intents, host only."""
from copy import deepcopy
from hashlib import sha256
import re
from pipeline_v2.experiments.cm4_q31_review.contracts import strict, span, SIGNALS, VERSION as Q31_VERSION
from pipeline_v2.experiments.cm4_q31_review.quality import analyze_quality
from pipeline_v2.experiments.cm4_q311_history.adapter import validate_episode, derive_signals, IDS
from pipeline_v2.experiments.context_manager_v2.whole_case_source_index import build_index
from .resolver import resolve_target
from .features import visible_features,classify

VERSION='cm4-q312-review-v1'
NEUTRAL=re.compile(r'\b(?:19|20)\d{2}\s+(?:SCC|FCA|FC|ONCA|ONSC|BCCA|BCSC|ABCA|ABQB|SKCA|MBCA|QCCA|NSCA|NBCA|PECA|NLCA)\s+\d+\b',re.I)

def _neutral(text):return {re.sub(r'\s+',' ',m[0]).upper() for m in NEUTRAL.finditer(text)}

def _header_neutral(text):
    # Require a labelled header declaration; a bare authority inside a quoted
    # passage at source byte zero is insufficient to establish this case.
    result=set();prefix=''
    for line in text[:500].splitlines():
        label=re.match(r'^\s*(?:neutral citation|citation|r[e\u00e9]f[e\u00e9]rence neutre)\s*:\s*(.*?)\s*$',line,re.I)
        unsafe=re.search(r'["\u201c\u201d]|\b(?:quot(?:e|ed|ing)|citing|citant)\b|^\s*\[\d+\]',prefix,re.I|re.M)
        if label and not unsafe and NEUTRAL.fullmatch(label[1]):result.update(_neutral(label[1]))
        prefix+=line+'\n'
    return result
STATUSES=('NO_PERMISSION','UNEXPORTED','OTHER_TYPE','VERIFIED')


def _assessment_proof(item,episode):
    if 'proof' not in item:return
    proof=item['proof']
    if item['status']=='VERIFIED':
        strict(proof,('kind','payload_sha256'),('kind','payload_sha256'))
        if proof['kind']!='FROZEN_SCHEMA_ENUM_AND_CURRENT_READING_WINDOW':raise ValueError('Unknown assessment proof kind')
    elif item['status']=='UNEXPORTED':
        strict(proof,('reasons',),('reasons',))
        if not isinstance(proof['reasons'],list):raise ValueError('Invalid assessment reasons')
        for reason in proof['reasons']:
            strict(reason,('tool','reason','target_ref'),('tool','reason'))
            if reason['tool'] not in ('read_query_citation_context','read_passage_attribution','read_candidate_identity') or reason['reason'] not in ('TARGET_ENUM_UNEXPORTED','MISSING_BOUND_SOURCE_OR_WINDOW'):
                raise ValueError('Unknown assessment reason')
            if 'target_ref' in reason and (not isinstance(reason['target_ref'],str) or not reason['target_ref']):raise ValueError('Invalid assessment target')
    elif item['status']=='OTHER_TYPE':
        strict(proof,('tool','paragraph_route','focus_route','reason','payload_sha256'),('tool','paragraph_route','focus_route','reason','payload_sha256'))
        if proof['tool']!='read_case_passages' or type(proof['paragraph_route']) is not bool or type(proof['focus_route']) is not bool or proof['reason']!='LITERAL_NAVIGATION_OR_DYNAMIC_FOCUS_IS_NOT_A_BYTE_WINDOW_GRANT':raise ValueError('Invalid alternate capability proof')
    else:
        strict(proof,('scope','reason','payload_sha256'),('scope','reason','payload_sha256'))
        if proof['scope']!='EXPORTED_CAPABILITIES_ONLY' or proof['reason']!='NO_SUPPORTED_OFFER_IN_FROZEN_SCHEMA':raise ValueError('Invalid absent capability proof')
    if 'payload_sha256' in proof and proof['payload_sha256']!=episode['provenance']['payload_sha256']:raise ValueError('Assessment payload mismatch')


def _grants(episode, extra):
    output=[]
    for grant in extra:
        keys=('id','role','case_id','source_hash','actions','span_bytes','episode_id','need_id','provenance','valid_from_seq','valid_through_seq','evidence_ref','origin_proof')
        strict(grant,keys,keys)
        proof=grant['origin_proof']
        strict(proof,('kind','tool','target_ref','payload_sha256'),('kind','tool','target_ref','payload_sha256'))
        if (proof['kind']!='FROZEN_TOOL_SCHEMA_ENUM' or proof['tool'] not in ('read_passage_attribution','read_candidate_identity','read_query_citation_context')
                or proof['payload_sha256']!=episode['provenance']['payload_sha256'] or not isinstance(proof['target_ref'],str) or not proof['target_ref']
                or grant['provenance']!='LOG_OBSERVED' or grant['episode_id']!=episode['episode_id'] or grant['need_id']!=episode['need_id']
                or type(grant['valid_from_seq']) is not int or type(grant['valid_through_seq']) is not int
                or not 0<grant['valid_from_seq']<=episode['cutoff_seq']<=grant['valid_through_seq']):
            raise ValueError('Unverified extra grant')
        evidence=next((row for row in episode['evidence'] if row['ref']==grant['evidence_ref']),None)
        if evidence is None or any(evidence[k]!=grant[k] for k in ('role','case_id','source_hash')):
            raise ValueError('Grant evidence/source mismatch')
        if (proof['tool']=='read_query_citation_context') != (grant['role']=='query_case'):
            raise ValueError('Grant tool/role mismatch')
        output.append(grant)
    return output


def analyze_episode(value,sources,_indices=None):
    additions=('extra_grants','grant_assessments','targets')
    episode={k:v for k,v in value.items() if k not in additions}
    validate_episode(episode)
    for row in episode['evidence']:
        raw=sources.get(row['case_id'])
        if raw is not None and (sha256(raw).hexdigest()!=row['source_hash'] or raw[slice(*row['span_bytes'])]!=row['text'].encode('utf-8')):
            raise ValueError('Visible evidence differs from bound source bytes')
    for name in additions:
        if not isinstance(value.get(name,[]),list):raise ValueError('Additional fields must be arrays')
    grants=episode['grants']+_grants(episode,value.get('extra_grants',[]))
    for grant in grants:
        raw=sources.get(grant['case_id'])
        if raw is not None:
            if sha256(raw).hexdigest()!=grant['source_hash'] or not span(grant['span_bytes']) or grant['span_bytes'][1]>len(raw):raise ValueError('Grant outside bound source')
            try:
                raw[:grant['span_bytes'][0]].decode('utf-8');raw[:grant['span_bytes'][1]].decode('utf-8')
            except UnicodeDecodeError as exc:raise ValueError('Grant must respect UTF-8 boundaries') from exc
    ids={key:episode[key] for key in IDS}
    projected=[{k:g[k] for k in ('id','role','case_id','source_hash','actions','span_bytes','episode_id','need_id','provenance')} for g in grants]
    analyze_quality(dict(version=Q31_VERSION,**ids,evidence=[],permissions=projected))
    assessments=[]
    for item in value.get('grant_assessments',[]):
        strict(item,('role','case_id','source_hash','status','grant_ids','proof'),('role','case_id','source_hash','status'))
        if item['role'] not in ('query_case','candidate_case') or item['case_id']!=episode[item['role']+'_id'] or item['status'] not in STATUSES:
            raise ValueError('Invalid grant taxonomy')
        known=[g for g in grants if all(g[k]==item[k] for k in ('role','case_id','source_hash'))]
        if 'grant_ids' in item and (not isinstance(item['grant_ids'],list) or any(not isinstance(g,str) for g in item['grant_ids'])):raise ValueError('Invalid grant IDs')
        if item['status']=='VERIFIED' and (not item.get('grant_ids') or not set(item['grant_ids'])<=set(g['id'] for g in known)):
            raise ValueError('Taxonomy alone cannot grant access')
        _assessment_proof(item,episode)
        assessments.append(deepcopy(item))
    cues=derive_signals(episode)
    features=visible_features(episode)
    for feature in features:
        if feature['kind'] in ('PRESENT_COURT_ADOPTION_CUE','OTHER_COURT_ADOPTION_CUE') and not any(c['ref']==feature['ref'] and c['signal']=='adopted_quote' for c in cues):
            cues.append(dict(ref=feature['ref'],signal='adopted_quote',status='unknown',subject='UNRESOLVED_SUBJECT',target_span=None,
                origin='AUTO_STRUCTURED_VISIBLE_CUE',meaning='CUE_ONLY_NOT_SEMANTIC_DETECTION'))
    targets=deepcopy(value.get('targets',[]))
    for target in targets:
        if target.get('origin','HUMAN_DECLARED')!='HUMAN_DECLARED':raise ValueError('Caller targets must be HUMAN_DECLARED')
        target['origin']='HUMAN_DECLARED'
        visible_refs={r['ref'] for r in episode['evidence']}
        if 'cue_ref' in target and (not isinstance(target['cue_ref'],str) or target['cue_ref'] not in visible_refs):raise ValueError('Unbound human cue ref')
        if 'neutral_citation' in target and (not isinstance(target['neutral_citation'],str) or not NEUTRAL.fullmatch(target['neutral_citation'])):raise ValueError('Invalid declared neutral citation')
        if 'bridge_refs' in target and (not isinstance(target['bridge_refs'],list) or any(not isinstance(ref,str) or ref not in visible_refs for ref in target['bridge_refs'])):raise ValueError('Unbound human bridge refs')
    for row in episode['evidence']:
        for match in re.finditer(r'\b(?:paragraphs?|paras?\.?|paragraphes?)\s+(\d+)(?:\s*[-\u2013]\s*(\d+))?',row['text'],re.I):
            low=int(match[1]);high=int(match[2] or low)
            context=row['text'][max(row['text'].rfind('\n',0,match.start())+1,match.start()-400):match.start()]
            self_subject=bool(re.search(r'\b(?:this (?:judgment|decision)|present (?:judgment|decision)|pr\u00e9sent jugement)\s*,?\s*(?:(?:at|see|cites?|cite les|au|\u00e0)\s+)?$',context,re.I))
            if _neutral(context) or re.search(r'\b[A-Z][\w-]+\s+v\.?\s+[A-Z][\w-]+|[\"\u201c\u201d]|\b(?:quot(?:e|ed|ing)|citing|that court|the earlier court|the trial court)\b',context,re.I):self_subject=False
            targets.append(dict(ref=row['ref'],role=row['role'],case_id=row['case_id'],source_hash=row['source_hash'],
                subject_case_id=row['case_id'] if self_subject else 'UNKNOWN',paragraphs=list(range(low,high+1)) if 0<=high-low<50 else [],
                signal='pinpoint_outside_excerpt',origin='AUTO_VISIBLE_PINPOINT_CUE'))
    # A literal neutral citation bridge locates an offered candidate source only;
    # it does not determine adoption, attribution, or a COLIEE verdict.
    for row in episode['evidence']:
        if row['role']!='query_case':continue
        for match in re.finditer(r'\b(?:paragraphs?|paras?\.?|paragraphes?)\s+(\d+)(?:\s*[-\u2013]\s*(\d+))?',row['text'],re.I):
            preceding=row['text'][max(0,match.start()-180):match.start()]
            preceding=re.split(r'[;\n!?]|\.(?:\s|$)',preceding)[-1]
            clause=preceding+match[0]
            citations=_neutral(clause)
            if len(citations)!=1:continue
            headers=[r for r in episode['evidence'] if r['role']=='candidate_case' and r['span_bytes'][0]==0
                     and citations==_header_neutral(r['text'])]
            if len(headers)!=1:continue
            header=headers[0];low=int(match[1]);high=int(match[2] or low)
            targets.append(dict(ref=header['ref'],role=header['role'],case_id=header['case_id'],source_hash=header['source_hash'],
                subject_case_id=header['case_id'],paragraphs=list(range(low,high+1)) if 0<=high-low<50 else [],
                signal='pinpoint_outside_excerpt',origin='AUTO_LITERAL_NEUTRAL_BRIDGE',cue_ref=row['ref'],bridge_refs=[row['ref'],header['ref']],
                neutral_citation=next(iter(citations))))
    stages=[];observations=[];indices={} if _indices is None else _indices
    for target in targets:
        fields=('ref','role','case_id','source_hash','subject_case_id','paragraphs','signal','origin','cue_ref','bridge_refs','neutral_citation')
        strict(target,fields,fields[:7])
        if target['signal'] not in SIGNALS:raise ValueError('Invalid target signal')
        source=next((r for r in episode['evidence'] if r['ref']==target['ref']),None)
        if source is None or any(source[k]!=target[k] for k in ('role','case_id','source_hash')):raise ValueError('Unbound target cue')
        raw=sources.get(target['case_id'])
        if target['subject_case_id']!=target['case_id']:
            resolution=dict(status='UNKNOWN',spans=[],reason='SUBJECT_UNKNOWN_OR_OTHER_CASE',content_returned=False)
        elif raw is None:
            resolution=dict(status='UNKNOWN',spans=[],reason='SOURCE_UNEXPORTED',content_returned=False)
        else:
            key=(target['case_id'],target['source_hash'])
            if key not in indices:indices[key]=build_index(key[0],'q312-source-v1',key[1],raw)
            resolution=resolve_target(indices[key],key[0],key[1],target['subject_case_id'],target['paragraphs'])
        matching=[g for g in grants if all(g[k]==target[k] for k in ('role','case_id','source_hash')) and 'read_source' in g['actions']]
        permitted=[]
        for interval in resolution['spans']:
            covering=[g for g in matching if g['span_bytes'][0]<=interval[0] and interval[1]<=g['span_bytes'][1]]
            if not covering:continue
            grant=min(covering,key=lambda g:g['span_bytes'][1]-g['span_bytes'][0]);permitted.append(interval)
            observations.append(dict(ref=source['ref'],role=source['role'],case_id=source['case_id'],source_hash=source['source_hash'],
                span_bytes=source['span_bytes'],subject='EXPLICIT_CURRENT_SOURCE_SUBJECT',status='unknown',signal=target['signal'],
                target_span=interval,covered_spans=[r['span_bytes'] for r in episode['evidence'] if all(r[k]==source[k] for k in ('role','case_id','source_hash'))],permission_id=grant['id']))
        stages.append(dict(cue=target,resolution=resolution,grant='VERIFIED' if permitted else 'UNKNOWN_NO_COVERING_GRANT',
            permitted_target_spans=permitted,unpermitted_content_returned=False))
    for cue in cues:
        source=next(r for r in episode['evidence'] if r['ref']==cue['ref'])
        disposition=classify(cue,features)
        offers=[g for g in grants if all(g[k]==source[k] for k in ('role','case_id','source_hash')) and g['evidence_ref']==source['ref'] and 'read_source' in g['actions']]
        attribution=cue['signal'] in ('nested_quote','adopted_quote','quoted_signing_judge')
        target=min(offers,key=lambda g:g['span_bytes'][1]-g['span_bytes'][0]) if offers and attribution else None
        observation=dict(ref=source['ref'],role=source['role'],case_id=source['case_id'],source_hash=source['source_hash'],span_bytes=source['span_bytes'],
            subject='UNRESOLVED_SUBJECT',status=cue['status'],signal=cue['signal'],target_span=list(target['span_bytes']) if target else None,
            covered_spans=[r['span_bytes'] for r in episode['evidence'] if all(r[k]==source[k] for k in ('role','case_id','source_hash'))])
        if target:observation['permission_id']=target['id']
        observations.append(observation)
        stages.append(dict(cue=cue,classification=disposition,resolution=dict(status='ACTIVE_CONTEXT_OFFER' if target else 'UNKNOWN',
            spans=[list(target['span_bytes'])] if target else [],reason='EXPLICIT_BOUNDED_CONTEXT_OFFER' if target else disposition['reason'],content_returned=False),
            grant='VERIFIED' if target else 'UNKNOWN_NO_RESOLVED_TARGET',permitted_target_spans=[list(target['span_bytes'])] if target else [],unpermitted_content_returned=False))
    advisory=analyze_quality(dict(version=Q31_VERSION,**ids,evidence=observations,permissions=projected))
    grouped={}
    for observation,warning in zip(observations,advisory['warnings']):
        key=(warning['role'],warning['case_id'],warning['source_hash'],tuple(observation.get('target_span') or []))
        if key not in grouped:
            grouped[key]=dict(warning,target_span=observation.get('target_span'),reason_refs=[])
        grouped[key]['reason_refs'].append({k:warning[k] for k in ('ref','signal','reason','action')})
    advisory['raw_warning_count']=len(advisory['warnings'])
    advisory['warnings']=list(grouped.values())
    return dict(version=VERSION,mode='ADVISORY_ONLY',**ids,request_id=episode['request_id'],cutoff_seq=episode['cutoff_seq'],
        lexical_cues=cues,visible_features=features,grant_assessments=assessments,grant_taxonomy_scope='EXPORTED_CAPABILITIES_ONLY_NOT_GLOBAL_RUNTIME_DENIAL',stages=stages,advisory=advisory,
        coverage=dict(cues=len(cues),targets=len(targets),human_declared_signals=sum(c['origin']=='HUMAN_DECLARED' for c in cues),human_declared_targets=sum(t['origin']=='HUMAN_DECLARED' for t in targets),located=sum(s['resolution']['status']=='LOCATED_METADATA_ONLY' for s in stages),
            verified_grant_stages=sum(s['grant']=='VERIFIED' for s in stages),suggested_reads=len(advisory['suggested_reads']),
            candidate_grants=sum(g['role']=='candidate_case' for g in grants),query_grants=sum(g['role']=='query_case' for g in grants)),
        semantic_identity='UNKNOWN',historical_tp_effect='UNKNOWN',runtime_authority=False)


def analyze_export(value,sources):
    strict(value,('version','episodes'),('version','episodes'))
    if value['version']!=VERSION or not isinstance(value['episodes'],list):raise ValueError('Invalid export')
    if len({r.get('episode_id') for r in value['episodes']})!=len(value['episodes']):raise ValueError('Duplicate episode')
    indices={}
    return [analyze_episode(row,sources,indices) for row in value['episodes']]
