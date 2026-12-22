"""Causal observation-only cycle detector; no runtime imports."""
from dataclasses import dataclass
import json

def stable(value): return json.dumps(value,sort_keys=True,separators=(',',':'))
def union(spans):
    result=[]
    for lo,hi in sorted(spans):
        if not 0<=lo<=hi: raise ValueError('invalid span')
        if result and lo<=result[-1][1]:result[-1][1]=max(hi,result[-1][1])
        else:result.append([lo,hi])
    return result

@dataclass(frozen=True)
class Observation:
    session_id:str
    need_id:str
    candidate_case_id:str
    ordinal:int
    action:str
    target:str
    visible:str
    subjects:tuple
    menu:tuple=()
    new_content_bytes:int=0
    new_display_bytes:int=0
    canonical_progress:bool=False
    proven_bytes:int=0
    missing_proof:int=0
    grant_event_id:str=''
    grant_proof:str='UNKNOWN'
    rights_proof:str='UNKNOWN'
    necessary_reacquisition:bool=False
    channels_complete:bool=False

def adapt(row):
    # Explicit temporal allowlist; no future fields or final session labels.
    visible={};subjects=set()
    for key,spans in row.get('visible_proven_intervals',{}).items():
        case,source,_rights=json.loads(key)
        identity=stable([case,source]);subjects.add(identity)
        visible.setdefault(identity,[]).extend(spans)
    visible={k:union(v) for k,v in visible.items()}
    action=row.get('action',{});args=action.get('args',{})
    ref=args.get('target_ref') or args.get('passage_ref') or args.get('ref')
    binding=next((v for v in row.get('reading_options',[]) if ref and ref in (v.get('canonical_ref'),v.get('wire_ref'))),None)
    matching_sources=[json.loads(v)[1] for v in subjects if json.loads(v)[0]==(binding or {}).get('case_id')]
    target=stable([binding.get('case_id'),matching_sources[0] if len(matching_sources)==1 else 'UNKNOWN_SOURCE_HASH',binding.get('span_bytes')]) if binding and binding.get('span_bytes') else ('UNBOUND:'+str(ref) if ref else action.get('action','UNKNOWN'))
    menu=tuple(sorted(stable([p.get('schema_path'),v]) for p in row.get('cite_permissions',[]) for v in p.get('canonical_values',[])))
    return Observation(row['session_id'],row.get('need_id','UNKNOWN'),row.get('candidate_case_id','UNKNOWN'),row['ordinal'],action.get('action','UNKNOWN'),target,stable(visible),tuple(sorted(subjects)),menu,row.get('content_new_bytes_ignoring_rights',0),row.get('new_visible_proven_bytes',0),bool(row.get('canonical_progress')),sum(b-a for spans in visible.values() for a,b in spans),row.get('missing_proof_records',0))

class Detector:
    def __init__(self,max_period=3,repetitions=2):
        if max_period<1 or repetitions<2:raise ValueError('invalid cycle configuration')
        self.max_period=max_period;self.repetitions=repetitions;self.states={};self.sessions={}
    def update(self,obs):
        key=(obs.session_id,obs.need_id,obs.candidate_case_id,obs.subjects)
        previous=self.sessions.get(obs.session_id)
        if previous and obs.ordinal<=previous[0]:raise ValueError('non-increasing ordinal')
        if previous and previous[1]!=key:self.states[previous[1]]['history']=[];self.states[previous[1]]['proof_history']=[]
        self.sessions[obs.session_id]=(obs.ordinal,key)
        state=self.states.setdefault(key,dict(history=[],proof_history=[],menus=set(),last_menu=None,contexts=set(),last_visible=None,grants=set()))
        menu=stable(obs.menu);menu_changed=menu!=state['last_menu'];menu_returned=menu in state['menus'] and menu!=state['last_menu']
        reappeared=obs.visible in state['contexts'] and state['last_visible'] not in (None,obs.visible)
        new_grant=bool(obs.grant_event_id and obs.grant_proof=='VERIFIED' and obs.grant_event_id not in state['grants'])
        reasons=[]
        if obs.new_content_bytes:reasons.append('NEW_SOURCE_CONTENT')
        if obs.new_display_bytes:reasons.append('NEW_DISPLAY_COVERAGE')
        if obs.canonical_progress:reasons.append('CANONICAL_PROGRESS')
        if new_grant:reasons.append('VERIFIED_DURABLE_GRANT_EVENT')
        if obs.necessary_reacquisition:reasons.append('NECESSARY_REACQUISITION')
        if not obs.action.startswith(('read_','revisit_')):reasons.append('NON_READ_ACTION')
        if not obs.proven_bytes:reasons.append('UNKNOWN_EXACT_PROOF')
        state['menus'].add(menu);state['last_menu']=menu
        state['contexts'].add(obs.visible);state['last_visible']=obs.visible
        if new_grant:state['grants'].add(obs.grant_event_id)
        if reasons:state['history']=[];state['proof_history']=[]
        else:
            state['history'].append((obs.target,obs.visible))
            state['proof_history'].append(obs.rights_proof=='VERIFIED_UNCHANGED' and obs.channels_complete and not obs.missing_proof)
        state['history']=state['history'][-self.max_period*self.repetitions:]
        state['proof_history']=state['proof_history'][-self.max_period*self.repetitions:]
        period=None;history=state['history']
        for size in range(1,self.max_period+1):
            if len(history)>=size*self.repetitions and all(history[-size:]==history[-size*(i+1):-size*i] for i in range(1,self.repetitions)):
                period=size;break
        warning=period is not None
        proven=warning and all(state['proof_history'][-period*self.repetitions:])
        return dict(session_id=obs.session_id,need_id=obs.need_id,candidate_case_id=obs.candidate_case_id,ordinal=obs.ordinal,warning=warning,classification='PROVEN_MEASURED_STASIS' if proven else 'SUSPECTED_CYCLE' if warning else 'NO_CYCLE_OBSERVED',period=period,reasons=reasons or (['RECURRENT_CANONICAL_STATE'] if warning else ['INSUFFICIENT_REPETITIONS']),new_content_bytes=obs.new_content_bytes,new_display_bytes=obs.new_display_bytes,evidence_reappeared=reappeared,menu_returned=menu_returned,menu_changed_only=menu_changed and not reasons,durable_grant='VERIFIED_NEW_EVENT' if new_grant else 'UNKNOWN',rights_proof=obs.rights_proof,semantic_utility='UNKNOWN',target=obs.target,boundary='after action t outcome, before t+1; payload evidence is pre-action t')
