"""Streaming observational detector. No runtime imports or model intervention."""
from dataclasses import dataclass
import json

def stable(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),ensure_ascii=True)

@dataclass(frozen=True)
class Observation:
    session_id: str
    need_id: str
    candidate_case_id: str
    ordinal: int
    action: str
    target: str
    visible: str
    permissions: tuple
    grants: tuple
    new_bytes: int
    proven_bytes: int
    canonical_progress: bool
    missing_proof: int
    unproven_displays: tuple = ()
    identity_concern: str = ''
    eligible_unread_options: int = 0
    grants_observed: bool = False
    evidence_timing: str = 'payload before current action; canonical delta after current action'

def adapt(row):
    """Explicit temporal allowlist. Never reads next_action, terminal state or labels."""
    action=row.get('action',{})
    args=action.get('args',{})
    options=row.get('reading_options',[])
    target=args.get('target_ref') or args.get('passage_ref') or args.get('ref')
    aliases={v.get('wire_ref'):v.get('canonical_ref') for v in options}
    target=aliases.get(target) or target or action.get('action','UNKNOWN')
    permissions=tuple(sorted({stable([p.get('schema_path'),v]) for p in row.get('cite_permissions',[]) for v in p.get('canonical_values',[])}))
    grants=[]
    for name,change in row.get('passage_progress_delta',{}).items():
        after=change.get('after')
        if name=='review_evidence' and isinstance(after,dict):
            for role,refs in after.get('roles',{}).items():
                for ref in refs: grants.append(stable([role,ref]))
        if 'grant' in name: grants.append(stable([name,after]))
    visible=row.get('visible_proven_intervals',{})
    proven=sum(b-a for spans in visible.values() for a,b in spans)
    return Observation(row['session_id'],row.get('need_id','UNKNOWN'),row.get('candidate_case_id','UNKNOWN'),row['ordinal'],action.get('action','UNKNOWN'),str(target),stable(visible),permissions,tuple(sorted(grants)),row.get('new_visible_proven_bytes',0),proven,bool(row.get('canonical_progress')),row.get('missing_proof_records',0),tuple(sorted(d.get('representation_sha256','UNKNOWN') for d in row.get('unproven_display_records',[]))),str(args.get('missing_reason') or args.get('focus') or ''),sum(v.get('read_mode')=='new_content' for v in options),'review_evidence' in row.get('passage_progress_delta',{}))

class Detector:
    def __init__(self,threshold=3):
        if threshold<2: raise ValueError('threshold must be at least two')
        self.threshold=threshold; self.states={};self.sessions={}
    def update(self,obs):
        key=(obs.session_id,obs.need_id,obs.candidate_case_id)
        previous=self.sessions.get(obs.session_id)
        if previous and obs.ordinal<=previous[0]: raise ValueError('non-increasing ordinal in session')
        if previous and previous[1]!=key: self.states[previous[1]]['streak']=0
        self.sessions[obs.session_id]=(obs.ordinal,key)
        state=self.states.setdefault(key,dict(streak=0,contexts=set(),permissions=set(),grants=set(),last_ordinal=0,active_permissions=set(),active_grants=set(),last_visible=None,reacquired=set(),unproven=set()))
        if obs.ordinal<=state['last_ordinal']: raise ValueError('non-increasing ordinal in scope')
        state['last_ordinal']=obs.ordinal
        context=(obs.target,obs.visible)
        reasons=[]
        if context not in state['contexts']: reasons.append('NEW_TARGET_OR_CONTEXT_COMBINATION')
        if set(obs.permissions)-state['active_permissions']: reasons.append('NEW_CITE_AUTHORITY')
        if set(obs.grants)-state['active_grants']: reasons.append('NEW_GRANT')
        if state['last_visible'] is not None and state['last_visible']!=obs.visible and context in state['contexts'] and context not in state['reacquired']:
            reasons.append('FIRST_CONTEXT_REACQUISITION');state['reacquired'].add(context)
        if set(obs.unproven_displays)-state['unproven']: reasons.append('NEW_UNPROVEN_DISPLAY_UNKNOWN')
        if obs.new_bytes: reasons.append('NEW_SOURCE_PERMISSION_DISPLAY_COVERAGE')
        if obs.canonical_progress: reasons.append('CANONICAL_PROGRESS')
        is_read=obs.action.startswith(('read_','revisit_'))
        if not is_read: reasons.append('NON_READ_ACTION')
        if not obs.proven_bytes: reasons.append('UNKNOWN_EXACT_PROOF')
        state['active_permissions']=set(obs.permissions)
        if obs.grants_observed: state['active_grants']=set(obs.grants)
        state['last_visible']=obs.visible;state['unproven'].update(obs.unproven_displays)
        state['contexts'].add(context);state['permissions'].update(obs.permissions);state['grants'].update(obs.grants)
        state['streak']=0 if reasons else state['streak']+1
        warning=state['streak']>=self.threshold
        return dict(session_id=obs.session_id,need_id=obs.need_id,candidate_case_id=obs.candidate_case_id,ordinal=obs.ordinal,warning=warning,streak=state['streak'],reason_codes=['REPEATED_READ_WITHOUT_MEASURED_PROGRESS'] if warning else reasons or ['BELOW_THRESHOLD'],target=obs.target,evidence_scope='exact-byte lower bound and offered authority; semantic utility UNKNOWN',missing_proof_records=obs.missing_proof,assessment='UNKNOWN_SEMANTIC_UTILITY',eligible_unread_options=obs.eligible_unread_options,identity_concern=obs.identity_concern,source_guidance='ALTERNATE_READ_OPTIONS_EXIST_HOST_METADATA' if obs.eligible_unread_options else 'IDENTITY_CONCERN_EXPRESSED' if obs.identity_concern else 'UNKNOWN',boundary=obs.evidence_timing)

class ActionBaseline:
    def __init__(self,threshold=3): self.threshold=threshold;self.states={}
    def update(self,obs):
        previous,count=self.states.get(obs.session_id,(None,0))
        count=count+1 if previous==obs.action else 1
        self.states[obs.session_id]=(obs.action,count)
        return dict(session_id=obs.session_id,ordinal=obs.ordinal,warning=count>=self.threshold,streak=count)
