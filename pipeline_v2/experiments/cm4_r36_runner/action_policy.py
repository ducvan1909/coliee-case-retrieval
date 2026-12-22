"""Explicit synthetic action policy; never grants evidence or defines lifecycle state."""
from copy import deepcopy

class PolicyBlocked(ValueError):pass

def require(ok,why):
 if not ok:raise PolicyBlocked(why)

def legacy_choose(prepared,history):
 """Scripted protocol exercise; labels are synthetic, never quality findings."""
 schema=prepared['manifest']['schema'];branches=schema.get('anyOf',[])
 names={b['properties']['action']['const'] for b in branches}
 priorities=['conclude_search_query','conclude_candidate','request_identity_check','read_candidate_identity','read_query_citation_context','open_candidate_passages','continue_raw_evidence','show_context_page','return_to_candidates']
 # Exercise the identity preparation before accepting an available direct conclusion.
 if 'request_identity_check' in names and 'request_identity_check' not in history:priorities.remove('request_identity_check');priorities.insert(0,'request_identity_check')
 for read in ('read_candidate_identity','read_query_citation_context'):
  if read in names and read not in history:priorities.remove(read);priorities.insert(0,read)
 name=next((n for n in priorities if n in names),None);require(name,'No supported native Review fixture action')
 row=next(b for b in branches if b['properties']['action']['const']==name)
 def value(spec,key):
  if 'const' in spec:return spec['const']
  if 'enum' in spec:
   preferences={'citation_relation':'unresolved','target_status':'unbound','decision':'not_select','disposition':'insufficient_identity'}
   return preferences.get(key) if preferences.get(key) in spec['enum'] else spec['enum'][0]
  kind=spec.get('type')
  if kind=='array':return [value(spec['items'],key) for _ in range(spec.get('minItems',0))]
  if kind=='boolean':return False
  if kind=='integer':return max(spec.get('minimum',0),1)
  if kind=='object':return {k:value(v,k) for k,v in spec.get('properties',{}).items() if k in spec.get('required',[])}
  return 'Offline synthetic fixture: evidence is insufficient; no quality conclusion.'[:spec.get('maxLength',240)]
 args={k:value(v,k) for k,v in row['properties']['args'].get('properties',{}).items() if k in row['properties']['args'].get('required',[])}
 for k,v in row['properties']['args'].get('properties',{}).items():
  if k=='ready':args[k]=True
  if k=='missing_reason':args[k]='Offline fixture does not establish semantic citation identity.'
 return {'action':name,'args':args}


def choose(prepared, history):
 """Conservative unresolved workflow using only offered schema/payload evidence.
 history is reconstructed from committed native actions, never a reset step counter.
 """
 m=prepared['payload'].get('m6',{});branches=prepared['manifest']['schema'].get('anyOf',[])
 names={b['properties']['action']['const'] for b in branches}
 progress=m.get('candidate_progress',{});active=m.get('cm_context',{}).get('candidate_id')
 if 'conclude_search_query' in names:return _for(prepared,'conclude_search_query')
 if active and progress.get('conclusion_status')=='final':
  require('return_to_candidates' in names,'Native completed candidate has no legal return action');return _for(prepared,'return_to_candidates')
 if active and 'conclude_candidate' in names:return _for(prepared,'conclude_candidate')
 if not active:
  cards=m.get('cm_page',{}).get('candidates',[])
  for card in cards:
   if not card.get('review_complete') and card.get('candidate_ref') and 'open_candidate_passages' in names:return _for(prepared,'open_candidate_passages',candidate_ref=card['candidate_ref'])
  page=m.get('candidate_navigation',{}).get('next_unseen_page')
  if page and 'show_context_page' in names:return _for(prepared,'show_context_page',page_ref=page)
  raise PolicyBlocked('No displayed pending candidate or unseen page is offered; preserve pending native state')
 used={(a.get('action'),a.get('args',{}).get('target_ref') or a.get('args',{}).get('context_ref')) for a in history}
 for name in ('read_query_citation_context','read_candidate_identity','read_passage_attribution','continue_raw_evidence'):
  if name not in names:continue
  for branch in branches:
   if branch['properties']['action']['const']!=name:continue
   fields=branch['properties']['args'].get('properties',{})
   for key in ('target_ref','context_ref'):
    for ref in fields.get(key,{}).get('enum',[]):
     if (name,ref) not in used:return _for(prepared,name,**{key:ref})
 if 'request_identity_check' in names:return _for(prepared,'request_identity_check')
 raise PolicyBlocked('No unused legal evidence read or unresolved conclusion offered; leave candidate pending')

def _for(prepared,name,**overrides):
 branch=next(b for b in prepared['manifest']['schema']['anyOf'] if b['properties']['action']['const']==name)
 narrowed=deepcopy(prepared);narrowed['manifest']['schema']['anyOf']=[branch]
 action=legacy_choose(narrowed,[]);action['args'].update(overrides)
 # Only the explicit unresolved branch is allowed in historical source fixtures.
 if name=='conclude_candidate' and 'citation_relation' in action['args']:
  require(action['args']['citation_relation']=='unresolved','Historical mock policy refuses semantic citation verdict')
 return action
