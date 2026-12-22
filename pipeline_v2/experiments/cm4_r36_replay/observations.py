"""Synthesize observations through the locked original B2 pool contract, read-only."""
from pathlib import Path
import hashlib,json
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pool import core,compat
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_controlled_rerank.contracts import logical_id

def read_bound(root,files,name):
 path=(Path(root)/name).resolve()
 if not path.is_relative_to(Path(root).resolve()) or name not in files:raise ValueError('Artifact outside locked inventory')
 raw=path.read_bytes()
 if hashlib.sha256(raw).hexdigest()!=files[name]:raise ValueError('Artifact digest mismatch: '+name)
 return json.loads(raw)

def synthesize_observation(assets_root,scope,variant):
 root=Path(assets_root);manifest=root/'cache/ag_r32a1_20261219/adapter_manifest.json'
 if hashlib.sha256(manifest.read_bytes()).hexdigest()!='b4ff09521af9dc5c17a29f3abd3620b1eb7459cb4a8e75f5cff41583e5fb592e':raise ValueError('Adapter manifest differs')
 adapter=json.loads(manifest.read_bytes());original_path=Path(adapter['original_manifest']['path'])
 if hashlib.sha256(original_path.read_bytes()).hexdigest()!=adapter['original_manifest']['sha256']:raise ValueError('Original manifest differs')
 original=json.loads(original_path.read_bytes());original_root=Path(original['source_root']);bundle=read_bound(original_root,original['files'],original['bundle'])
 candidates=[arm for arm in bundle['arms'] if all(arm.get(k)==scope[k] for k in ('run_id','query_case_id','search_query_id','need_id')) and arm['variant']==variant]
 if len(candidates)!=1:raise ValueError('Missing or ambiguous B2 scope/variant')
 arm=candidates[0];identity=logical_id(arm,bundle['scorer']);selected=[r for r in original['selections'] if r['logical_id']==identity]
 if len(selected)!=1:raise ValueError('Missing or ambiguous receipt logical ID')
 receipt=read_bound(original_root,original['files'],selected[0]['receipt'])
 source_id=receipt.get('logical_id');source_arms={logical_id(a,bundle['scorer']):a for a in bundle['arms']}
 if source_id not in source_arms:raise ValueError('Receipt source logical identity missing')
 core.r31.validate_receipt(receipt,source_arms[source_id],source_id,selected[0]['attempt_id'],bundle)
 if core.r31.signature(arm,bundle)!=core.r31.signature(source_arms[source_id],bundle):raise ValueError('Receipt alias signature differs')
 if source_id!=identity:
  source_selection=next((x for x in original['selections'] if x['logical_id']==source_id),None)
  if selected[0].get('alias_of')!=source_id or not source_selection or source_selection.get('alias_of') or any(selected[0][k]!=source_selection[k] for k in ('receipt','origin','attempt_id')):raise ValueError('Receipt alias provenance differs')
 elif selected[0].get('alias_of'):raise ValueError('Unexpected receipt alias')
 captures=[row for row in adapter['captures'] if row['scope']==scope]
 if len(captures)!=1:raise ValueError('Missing or ambiguous packet scope')
 capture_root=Path(adapter['capture_inventory']['root']);files=adapter['capture_inventory']['files'];packet=read_bound(capture_root,files,captures[0]['packet'])
 with compat.ledger_session(enabled=True):result=core.synthesize(packet,arm,receipt['scores'],capture_root,files)
 observation=result.observation
 if not isinstance(observation,dict):raise ValueError('Unexpected synthesis result contract')
 return observation,dict(classification=core.CLASSIFICATION,logical_id=identity,receipt_sha256=original['files'][selected[0]['receipt']],packet_sha256=files[captures[0]['packet']],observation_sha256=hashlib.sha256(json.dumps(observation,sort_keys=True).encode()).hexdigest(),variant=variant,scope=scope)
