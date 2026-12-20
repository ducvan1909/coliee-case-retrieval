"""Label-free lineage of immutable Q3.1.2 outputs, without new detection."""
from copy import deepcopy
from hashlib import sha256
import json
from collections import Counter
from pipeline_v2.experiments.cm4_q31_review.quality import analyze_quality
from pipeline_v2.experiments.cm4_q31_review.contracts import VERSION as Q31_VERSION
from pipeline_v2.experiments.cm4_q31_review.contracts import strict,span
from pipeline_v2.experiments.cm4_q311_history.adapter import validate_episode,IDS
from pipeline_v2.experiments.cm4_q312_review.adapter import VERSION as Q312_VERSION,_grants,_assessment_proof

VERSION='cm4-q313-review-v1'

def digest(value):
    return sha256(json.dumps(value,sort_keys=True,ensure_ascii=False,separators=(',',':'),allow_nan=False).encode('utf-8')).hexdigest()

def _source(evidence,ref):
    matches=[r for r in evidence if r['ref']==ref]
    if len(matches)!=1:raise ValueError('Unbound visible reference')
    return matches[0]

def _unseen(target,covered):
    pieces=[list(target)]
    for lo,hi in covered:
        pieces=[[a,b] for x,y in pieces for a,b in ((x,min(y,lo)),(max(x,hi),y)) if a<b]
    return pieces

def _reject_labels(value):
    if isinstance(value,dict):
        for key,item in value.items():
            if key.lower().startswith(('future','gold','verdict_')) or key.lower() in ('label','labels','reviewer','annotations','evaluation') or (key=='verdict' and item!='NOT_PRODUCED'):raise ValueError('Evaluation or future data is not an analysis input')
            _reject_labels(item)
    elif isinstance(value,list):
        for item in value:_reject_labels(item)

def _episode(value,result):
    _reject_labels(value);_reject_labels(result)
    additions=('extra_grants','grant_assessments','targets')
    validate_episode({k:v for k,v in value.items() if k not in additions})
    for item in value.get('grant_assessments',[]):_assessment_proof(item,value)
    allowed=('version','mode',*IDS,'request_id','cutoff_seq','lexical_cues','visible_features','grant_assessments','grant_taxonomy_scope','stages','advisory','coverage','semantic_identity','historical_tp_effect','runtime_authority')
    strict(result,allowed,allowed)
    if result['version']!=Q312_VERSION or result['mode']!='ADVISORY_ONLY' or result['runtime_authority'] is not False:raise ValueError('Not frozen Q312 advisory')
    if any(result[k]!=value[k] for k in (*IDS,'request_id','cutoff_seq')):raise ValueError('Q312 episode/cutoff mismatch')
    grants=value['grants']+_grants(value,value.get('extra_grants',[]))
    analyze_quality(dict(version=Q31_VERSION,**{k:value[k] for k in IDS},evidence=[],permissions=[{k:g[k] for k in ('id','role','case_id','source_hash','actions','span_bytes','episode_id','need_id','provenance')} for g in grants]))
    afields=('version','analysis','classification',*IDS,'warnings','suggested_reads','expected_new_spans','redundant_read_proposals','verdict','historical_tp_risk','runtime_authority','raw_warning_count')
    strict(result['advisory'],afields,afields)
    if result['advisory']['verdict']!='NOT_PRODUCED' or result['advisory']['runtime_authority'] is not False:raise ValueError('Q312 verdict/authority mutation')
    for warning in result['advisory']['warnings']:
        fields=('ref','role','subject','status','signal','case_id','source_hash','span_bytes','reason','action','target_span','reason_refs')
        strict(warning,fields,fields)
        for reason in warning['reason_refs']:strict(reason,('ref','signal','reason','action'),('ref','signal','reason','action'))
    for suggestion in result['advisory']['suggested_reads']:
        fields=('evidence_ref','role','case_id','subject','status','reason','permission_id','action','expected_new_span')
        strict(suggestion,fields,fields)
    return grants

def analyze_export(export,outputs,bindings,delivery_proofs=None):
    strict(export,('version','episodes'),('version','episodes'))
    strict(bindings,('input_sha256','q312_output_sha256','delivery_sha256'),('input_sha256','q312_output_sha256'))
    if export['version']!=Q312_VERSION or not isinstance(export['episodes'],list) or not isinstance(outputs,list):raise ValueError('Invalid frozen input')
    expected={'input_sha256':digest(export),'q312_output_sha256':digest(outputs)}
    if delivery_proofs is not None:expected['delivery_sha256']=digest(delivery_proofs)
    if bindings!=expected:raise ValueError('Frozen input hash mismatch')
    if delivery_proofs is not None and not isinstance(delivery_proofs,list):raise ValueError('Delivery proofs must be an array')
    delivery_proofs=delivery_proofs or []
    known_episodes={v['episode_id'] for v in export['episodes']}
    if any(p.get('episode_id') not in known_episodes for p in delivery_proofs):raise ValueError('Unknown delivery episode')
    episodes=export['episodes']
    if len(episodes)!=len(outputs) or len({e['episode_id'] for e in episodes})!=len(episodes):raise ValueError('Episode inventory mismatch')
    cue_rows=[];episode_rows=[];suggestions=[]
    for value,result in zip(episodes,outputs):
        grants=_episode(value,result);start=len(cue_rows)
        deliveries=[]
        for entry in delivery_proofs:
            if entry['episode_id']!=value['episode_id']:continue
            fields=('episode_id','request_id','need_id','role','case_id','source_hash','grant_id','span_bytes','cutoff_seq','proof')
            strict(entry,fields,fields)
            proof=entry['proof'];keys=('kind','target_ref','tool','payload_sha256','currently_visible','previously_delivered')
            strict(proof,keys,keys)
            grant=next((g for g in grants if g['id']==entry['grant_id']),None)
            if grant is None or any(entry[k]!=value[k] for k in ('request_id','need_id','cutoff_seq')) or any(entry[k]!=grant[k] for k in ('role','case_id','source_hash','span_bytes')) or proof['kind']!='FROZEN_READING_OPTION_FLAGS' or type(proof['currently_visible']) is not bool or type(proof['previously_delivered']) is not bool or proof['payload_sha256']!=value['provenance']['payload_sha256'] or any(proof[k]!=grant.get('origin_proof',{}).get(k) for k in ('tool','target_ref')):raise ValueError('Unbound delivery proof')
            seen_spans=[r['span_bytes'] for r in value['evidence'] if all(r[k]==entry[k] for k in ('role','case_id','source_hash'))]
            if proof['currently_visible'] and _unseen(entry['span_bytes'],seen_spans):raise ValueError('Visible flag contradicts frozen evidence')
            deliveries.append(entry)
        def prior(source,target):
            matching=[p for p in deliveries if all(p[k]==source[k] for k in ('role','case_id','source_hash')) and p['span_bytes'][0]<=target[0] and target[1]<=p['span_bytes'][1]]
            return 'KNOWN_REVISIT' if any(p['proof']['previously_delivered'] for p in matching) else 'PARTIAL_OR_NEW_UNKNOWN' if matching else 'UNKNOWN_PRIOR_DELIVERY'
        evidence=value['evidence'];covered=lambda source:[r['span_bytes'] for r in evidence if all(r[k]==source[k] for k in ('role','case_id','source_hash'))]
        for number,stage in enumerate(result['stages']):
            strict(stage,('cue','resolution','grant','permitted_target_spans','unpermitted_content_returned','classification'),('cue','resolution','grant','permitted_target_spans','unpermitted_content_returned'))
            strict(stage['resolution'],('status','spans','reason','content_returned'),('status','spans','reason','content_returned'))
            if stage['resolution']['content_returned'] is not False or stage['unpermitted_content_returned'] is not False:raise ValueError('Source text may not be added by diagnostic')
            if 'classification' in stage:strict(stage['classification'],('disposition','reason','feature_provenance','semantic_conflict','reject_citation'),('disposition','reason','feature_provenance','semantic_conflict','reject_citation'))
            cue=stage['cue']
            strict(cue,('ref','role','case_id','source_hash','subject_case_id','paragraphs','signal','origin','cue_ref','bridge_refs','neutral_citation','status','subject','target_span','meaning','target_origin'),('ref','signal'))
            source=_source(evidence,cue['ref'])
            for k in ('role','case_id','source_hash'):
                if k in cue and cue[k]!=source[k]:raise ValueError('Cue source mismatch')
            if 'cue_ref' in cue:_source(evidence,cue['cue_ref'])
            for ref in cue.get('bridge_refs',[]):_source(evidence,ref)
            for feature in stage.get('classification',{}).get('feature_provenance',[]):
                fsource=_source(evidence,feature['ref'])
                if any(feature[k]!=fsource[k] for k in ('role','case_id','source_hash')) or not span(feature['span_bytes']) or not fsource['span_bytes'][0]<=feature['span_bytes'][0]<feature['span_bytes'][1]<=fsource['span_bytes'][1]:raise ValueError('Feature outside visible evidence')
            explicit=cue.get('subject_case_id')==source['case_id']
            resolution=stage['resolution'];context=resolution['status']=='ACTIVE_CONTEXT_OFFER'
            located=resolution['status']=='LOCATED_METADATA_ONLY'
            targets=resolution['spans']
            if not isinstance(targets,list) or any(not span(s) for s in targets):raise ValueError('Invalid locator spans')
            matching=[g for g in grants if all(g[k]==source[k] for k in ('role','case_id','source_hash')) and g['episode_id']==value['episode_id'] and g['need_id']==value['need_id'] and 'read_source' in g['actions']]
            permitted=[]
            for target in targets:
                permitted.extend([target] if any(g['span_bytes'][0]<=target[0] and target[1]<=g['span_bytes'][1] for g in matching) else [])
            if stage['permitted_target_spans']!=permitted:raise ValueError('Unproved target permission')
            permission='VERIFIED_CONTEXT_ONLY' if permitted else 'NO_PERMISSION' if targets else 'UNKNOWN_TARGET'
            new=[p for t in permitted for p in _unseen(t,covered(source))]
            fully_visible=bool(targets) and all(not _unseen(t,covered(source)) for t in targets)
            stop='AMBIGUOUS_SUBJECT' if not explicit else 'UNLOCATED' if not located else 'ALREADY_VISIBLE' if fully_visible else 'NO_PERMISSION' if not permitted else 'NO_PERMISSION_FOR_PINPOINT_TOOL'
            delivery_status='KNOWN_REVISIT' if permitted and all(prior(source,t)=='KNOWN_REVISIT' for t in permitted) else 'PARTIAL_OR_NEW_UNKNOWN' if permitted and any(prior(source,t)=='PARTIAL_OR_NEW_UNKNOWN' for t in permitted) else 'UNKNOWN_PRIOR_DELIVERY'
            # Prior delivery is reported independently; it cannot override an
            # earlier subject, locator, visibility, or tool-contract stop.
            cue_rows.append(dict(cue_id=value['episode_id']+':stage:'+str(number),episode_id=value['episode_id'],request_id=value['request_id'],role=source['role'],case_id=source['case_id'],source_hash=source['source_hash'],
                cue_ref=cue.get('cue_ref',cue['ref']),target_source_ref=source['ref'],signal=cue['signal'],origin=cue.get('origin','UNKNOWN'),
                layers=dict(information='VISIBLE',subject='EXPLICIT_SOURCE_LOCATOR' if explicit else 'AMBIGUOUS',citation_pinpoint='EXPLICIT_PARAGRAPH_REFERENCE' if 'paragraphs' in cue else 'CONTEXT_CUE_ONLY',
                    locator=resolution['status'],locator_reason=resolution['reason'],permission=permission,permission_tools=sorted({g.get('origin_proof',{}).get('tool','UNKNOWN') for g in matching}),
                    unseen_bytes=sum(b-a for a,b in new),prior_delivery=delivery_status,visibility='ALREADY_VISIBLE' if permitted and not new else 'PARTIAL_OR_UNSEEN'),
                first_stop=stop,target_spans=deepcopy(targets),new_spans=new,context_offer=context,paragraph_or_focus_permission='NOT_PROVEN',semantic_usefulness='UNKNOWN'))
        for number,suggestion in enumerate(result['advisory']['suggested_reads']):
            source=_source(evidence,suggestion['evidence_ref'])
            if any(suggestion[k]!=source[k] for k in ('role','case_id')):raise ValueError('Suggestion source mismatch')
            target=suggestion['expected_new_span']
            grant=next((g for g in grants if g['id']==suggestion['permission_id']),None)
            if not span(target) or grant is None or any(grant[k]!=source[k] for k in ('role','case_id','source_hash')) or not grant['span_bytes'][0]<=target[0]<target[1]<=grant['span_bytes'][1] or _unseen(target,covered(source))!=[target]:raise ValueError('Invalid or already visible suggestion')
            suggestions.append(dict(suggestion_id=value['episode_id']+':suggestion:'+str(number),episode_id=value['episode_id'],role=source['role'],case_id=source['case_id'],source_hash=source['source_hash'],evidence_ref=source['ref'],span_bytes=list(target),permission_id=grant['id'],tool=grant.get('origin_proof',{}).get('tool','UNKNOWN'),purpose='CONTEXT_ONLY_NOT_PARAGRAPH_AUTHORITY',prior_delivery=prior(source,target),usefulness='UNASSESSED'))
        if len(cue_rows)==start:cue_rows.append(dict(cue_id=value['episode_id']+':no_signal',episode_id=value['episode_id'],first_stop='NO_SIGNAL',layers=dict(information='NO_SIGNAL',subject='UNKNOWN',citation_pinpoint='UNKNOWN',locator='UNKNOWN',permission='UNKNOWN',unseen_bytes=0,prior_delivery='UNKNOWN')))
        episode_rows.append(dict(episode_id=value['episode_id'],request_id=value['request_id'],cutoff_seq=value['cutoff_seq'],cue_rows=len(cue_rows)-start,first_stops=dict(Counter(r['first_stop'] for r in cue_rows[start:])),source_hashes=sorted({r['source_hash'] for r in evidence}),visible_refs=[r['ref'] for r in evidence],source_bindings=[dict(role=r['role'],case_id=r['case_id'],source_hash=r['source_hash']) for r in evidence]))
    return dict(version=VERSION,mode='ADVISORY_ONLY',classification='DIAGNOSTIC_LABEL_FREE',bindings=deepcopy(bindings),episodes=episode_rows,cue_rows=cue_rows,suggestion_rows=suggestions,summary=dict(episodes=len(episodes),cues=len(cue_rows),suggestions=len(suggestions),first_stops=dict(Counter(r['first_stop'] for r in cue_rows))),runtime_authority=False)

def lock_analysis(analysis):
    strict(analysis,('version','mode','classification','bindings','episodes','cue_rows','suggestion_rows','summary','runtime_authority','file_bindings'),('version','mode','classification','bindings','episodes','cue_rows','suggestion_rows','summary','runtime_authority'))
    _reject_labels(analysis)
    if analysis.get('mode')!='ADVISORY_ONLY' or analysis.get('runtime_authority') is not False:raise ValueError('Invalid diagnostic authority')
    if analysis.get('version')!=VERSION or analysis.get('classification')!='DIAGNOSTIC_LABEL_FREE':raise ValueError('Not label-free analysis')
    return dict(analysis=deepcopy(analysis),analysis_sha256=digest(analysis))

def evaluate_locked(locked,annotations):
    strict(locked,('analysis','analysis_sha256'),('analysis','analysis_sha256'))
    if lock_analysis(locked['analysis'])['analysis_sha256']!=locked['analysis_sha256']:raise ValueError('Corrupt analysis lock')
    strict(annotations,('analysis_sha256','reviewer','provenance','annotations','potential_targets'),('analysis_sha256','reviewer','provenance','annotations'))
    if annotations['analysis_sha256']!=locked['analysis_sha256'] or not all(isinstance(annotations[k],str) and annotations[k] for k in ('reviewer','provenance')) or not isinstance(annotations['annotations'],list):raise ValueError('Invalid independent evaluation binding')
    known={r['suggestion_id']:r for r in locked['analysis']['suggestion_rows']};seen=set();rows=[]
    for row in annotations['annotations']:
        strict(row,('suggestion_id','label','evidence_refs','reason'),('suggestion_id','label','evidence_refs','reason'))
        if row['suggestion_id'] not in known or row['suggestion_id'] in seen or row['label'] not in ('USEFUL','EXCESS','UNKNOWN') or not isinstance(row['reason'],str) or not row['reason'] or not isinstance(row['evidence_refs'],list) or not row['evidence_refs'] or any(not isinstance(r,str) or not r for r in row['evidence_refs']):raise ValueError('Invalid reviewer annotation')
        episode=next(e for e in locked['analysis']['episodes'] if e['episode_id']==known[row['suggestion_id']]['episode_id'])
        if not set(row['evidence_refs'])<=set(episode['visible_refs']):raise ValueError('Reviewer reference is not in frozen visible inventory')
        seen.add(row['suggestion_id']);rows.append(deepcopy(row))
    potential=[]
    for row in annotations.get('potential_targets',[]):
        strict(row,('episode_id','role','source_hash','span_bytes','evidence_refs','reason'),('episode_id','role','source_hash','span_bytes','evidence_refs','reason'))
        if row['episode_id'] not in {e['episode_id'] for e in locked['analysis']['episodes']} or row['role'] not in ('query_case','candidate_case') or not span(row['span_bytes']) or not isinstance(row['source_hash'],str) or len(row['source_hash'])!=64 or not row['evidence_refs'] or not row['reason']:raise ValueError('Invalid human potential target')
        bound=next(e for e in locked['analysis']['episodes'] if e['episode_id']==row['episode_id'])
        if not any(b['role']==row['role'] and b['source_hash']==row['source_hash'] for b in bound['source_bindings']):raise ValueError('Unbound human target source')
        if not isinstance(row['evidence_refs'],list) or any(not isinstance(r,str) or not r for r in row['evidence_refs']) or not isinstance(row['reason'],str):raise ValueError('Invalid human target provenance')
        potential.append(dict(row,origin='HUMAN_POTENTIAL_TARGET_NOT_AUTOMATIC'))
    return dict(version=VERSION,classification='SEPARATE_REVIEWER_EVALUATION',analysis_sha256=locked['analysis_sha256'],reviewer=annotations['reviewer'],provenance=annotations['provenance'],annotations=rows,human_potential_targets=potential,unassessed_suggestions=sorted(set(known)-seen),summary=dict(Counter(r['label'] for r in rows)),runtime_authority=False)
