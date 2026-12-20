"""Synthetic native assembly test; static pool validation is a separate boundary."""
from pathlib import Path
import json,shutil,sys
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[3]))
from pipeline_v2.experiments.cm4_r32_multiworker import controller
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pilot import native
from pipeline_v2.experiments.cm4_r32_multiworker.vendor.cm4_r32_pool import core as pool,state,compat
source=Path(sys.argv[1]);out=Path(sys.argv[2]);out.mkdir(exist_ok=False)
m=controller.read(source/"MANIFEST.json")
assert m.get("profile")=="TEST_NATIVE" and m.get("fixture_only") is True, "Synthetic fixture only"
adapter=out/"adapter.json";adapter.write_text(json.dumps({"capture_inventory":{"root":str(source)},"original_inventory":{"root":str(source)}}))
selector=out/"selector.json";selector.write_text("{}")
def staging(_adapter,_selectors,destination,_policy):
    destination.mkdir();sessions=[]
    for item in m["sessions"]:
        d=destination/"sessions"/item["session_id"];shutil.copytree(source/"sessions"/item["session_id"],d,ignore=shutil.ignore_patterns("native","transport","unassigned-guard","HTTP_FIXTURE.jsonl"))
        mapping=json.loads((d/"mapping.json").read_bytes());mapping["continuation_lineage"]={"local_plan":json.loads((d/"PLAN.json").read_bytes())};(d/"mapping.json").write_text(json.dumps(mapping))
        plan=json.loads((d/"PLAN.json").read_bytes());assets=Path(m["runtime_views"][item["runtime"]]["assets_root"]);sourcefiles={}
        (d/"sources").mkdir(exist_ok=True)
        for path in plan["manifest"]["files"]:
            name=Path(path).name;shutil.copyfile(assets/path,d/"sources"/name);sourcefiles[name]=name
        (d/"sources.json").write_text(json.dumps(sourcefiles))
        sessions.append(item)
    (destination/"MANIFEST.json").write_text(json.dumps({"sessions":sessions,"adapter_sha256":native.core.digest(adapter),"selector_sha256":native.core.digest(selector),"prefix_accounting":m["prefix_accounting"]}))
with patch.object(native.core,"setup",staging):
    result=native.prepare(adapter,selector,out/"prepared",m["policy"],m["assets_root"],runtime_views=m["runtime_views"],fixture=True,runner_binding=controller.runner_binding())
assert len(result["sessions"])==10 and not result["attempts"]
assert len(result["prefix_accounting"])==5
assert all(s["requests"]==0 for s in result["sessions"])
result={"status":"PASS","profile":"SYNTHETIC_PREPARE_NATIVE_ASSEMBLY","sessions":len(result["sessions"]),"prefixes":len(result["prefix_accounting"]),"new_attempts":0,"actual_pool_state_compat_imports":True,"limitation":"core.setup static adapter validation replaced by preverified synthetic staging; not an end-to-end real adapter acceptance"}
(out/"RESULT.json").write_text(json.dumps(result,indent=2));print(json.dumps(result))
