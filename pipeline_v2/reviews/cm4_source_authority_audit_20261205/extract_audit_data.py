"""Read-only forensic extractor for all 29 survey turns and 21 approved search needs in 053591.txt."""
import copy
import hashlib
import json
import os
import sqlite3
import sys

REPO_ROOT = r"G:\Git\coliee-case-retrieval"
sys.path.insert(0, REPO_ROOT)

RESTORED_WORK = os.path.join(
    REPO_ROOT,
    "pipeline_v2",
    "reviews",
    "cm4_v5_catalog_recovery_20261204",
    "restored",
    "work",
)
DB_PATH = os.path.join(RESTORED_WORK, "native", "session", "events.sqlite3")
OUT_DIR = os.path.join(
    REPO_ROOT,
    "pipeline_v2",
    "reviews",
    "cm4_source_authority_audit_20261205",
)
SOURCE_CONTRACT_PATH = os.path.join(
    REPO_ROOT,
    "pipeline_v2",
    "reviews",
    "cm4_v5_catalog_recovery_20261204",
    "source-contract.json",
)
REPLAY_TR_PATH = os.path.join(
    REPO_ROOT,
    "cache",
    "cm4-prepared",
    "0d9d2632e0d5f468ac7b5e23-51e845e0fbdb",
    "execution",
    "terminal-review.json",
)


def load_events():
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    rows = conn.execute("SELECT seq, record FROM events ORDER BY seq").fetchall()
    conn.close()
    return [(seq, json.loads(rec)) for seq, rec in rows]


def load_effects():
    by_rid = {}
    eff_root = os.path.join(RESTORED_WORK, "effects")
    for dirname in sorted(os.listdir(eff_root)):
        edir = os.path.join(eff_root, dirname)
        with open(os.path.join(edir, "attempt.json"), "r", encoding="utf-8") as f:
            att = json.load(f)
        rid = att["controller_request_binding"]["request_id"]
        by_rid[rid] = {
            "effect_dir": dirname,
            "attempt_path": os.path.join(edir, "attempt.json"),
            "attempt": att,
        }
    return by_rid


def expand_tool_specs(rendered_payload):
    m6 = rendered_payload.get("m6", {})
    lib = m6.get("tool_field_specs", {})

    def exp(val):
        if isinstance(val, dict):
            if set(val) == {"spec_ref"}:
                return exp(lib[val["spec_ref"]])
            return {k: exp(v) for k, v in val.items()}
        if isinstance(val, list):
            return [exp(x) for x in val]
        return val

    tools = []
    for t in rendered_payload.get("available_tools", []):
        tc = copy.deepcopy(t)
        if "parameters" in tc and lib:
            tc["parameters"] = exp(tc["parameters"])
        tools.append(tc)
    return tools


def resolve_choices(node, choices_map):
    if isinstance(node, dict):
        if "choices_from" in node and isinstance(node["choices_from"], str):
            key = node["choices_from"].split(".")[-1]
            return {**node, "resolved_enum": choices_map.get(key, [])}
        return {k: resolve_choices(v, choices_map) for k, v in node.items()}
    if isinstance(node, list):
        return [resolve_choices(x, choices_map) for x in node]
    return node


def resolve_alias(val, aliases, handles):
    canon = aliases.get(val, val)
    return {"wire": val, "canonical": canon, "handle": handles.get(canon)}


def extract_assess_options(tool):
    """Extract selectable proposition_refs, a_supports.span_refs, and decision branches from expanded tool."""
    items_node = tool["parameters"]["properties"]["items"]["items"]
    branches = items_node.get("anyOf", [])
    summary = []
    for b in branches:
        props = b.get("properties", {})
        dec = props.get("decision", {}).get("enum")
        p_refs = props.get("paragraph_ref", {}).get("enum")
        prop_refs = props.get("proposition_ref", {}).get("enum")
        has_quote = "proposition_quote" in props
        sup_refs = None
        if "a_supports" in props:
            sup_refs = props["a_supports"]["items"]["properties"]["span_ref"]["enum"]
        summary.append({
            "decision": dec,
            "paragraph_ref": p_refs,
            "selector": "proposition_ref" if prop_refs is not None else ("proposition_quote" if has_quote else "none"),
            "proposition_ref_enum": prop_refs,
            "a_supports_span_ref_enum": sup_refs,
            "required": b.get("required"),
        })
    return summary


def main():
    events = load_events()
    effects = load_effects()

    fq = events[0][1]["full_query"]
    raw_bytes = fq["text"].encode("utf-8")
    source_sha = hashlib.sha256(raw_bytes).hexdigest()
    assert source_sha == fq["source_hash"]

    with open(SOURCE_CONTRACT_PATH, "r", encoding="utf-8") as f:
        sc = json.load(f)
    with open(REPLAY_TR_PATH, "r", encoding="utf-8") as f:
        replay_tr = json.load(f)

    print("source-contract materialized_items count:", sc.get("materialized_items"))

    # Build turn timeline
    turns = []
    by_rid = {}
    act_to_rid = {}
    for seq, ev in events:
        k = ev["kind"]
        if k == "request_admitted":
            rid = ev["request_id"]
            t = {"turn": len(turns) + 1, "request_id": rid, "seq_admit": seq, "admit": ev}
            turns.append(t)
            by_rid[rid] = t
        elif k == "request_result":
            by_rid[ev["request_id"]]["seq_result"] = seq
            by_rid[ev["request_id"]]["result"] = ev
        elif k == "action_started":
            rid = ev["request_id"]
            by_rid[rid]["seq_act_start"] = seq
            by_rid[rid]["act_start"] = ev
            by_rid[rid]["action_id"] = ev["action_id"]
            act_to_rid[ev["action_id"]] = rid
        elif k == "action_result":
            rid = act_to_rid[ev["action_id"]]
            by_rid[rid]["seq_act_result"] = seq
            by_rid[rid]["act_result"] = ev

    prev_sg = {}
    gate_creation = {}
    for t in turns:
        rid = t["request_id"]
        eff = effects[rid]
        mpath = os.path.join(RESTORED_WORK, "native", "session", "manifests", f"{rid}.json")
        with open(mpath, "r", encoding="utf-8") as f:
            man = json.load(f)
        rpath = os.path.join(RESTORED_WORK, "native", "raw_requests", rid, "text.txt")
        with open(rpath, "r", encoding="utf-8") as f:
            raw_reply_txt = f.read()

        args0 = eff["attempt"]["payload"]["args"][0]
        instr = t["admit"]["cm_prompt_spec"]["instructions"]
        prefix = instr + "\n\nM4 payload (JSON):\n"
        rendered_payload = json.loads(args0[len(prefix):])
        rendered_schema = eff["attempt"]["payload"]["args"][1]

        t["manifest"] = man
        t["manifest_path"] = mpath
        t["effect_dir"] = eff["effect_dir"]
        t["attempt_path"] = eff["attempt_path"]
        t["raw_reply_path"] = rpath
        t["raw_reply_text"] = raw_reply_txt
        t["rendered_payload"] = rendered_payload
        t["rendered_schema"] = rendered_schema

        cur_sg = t["act_result"]["cm_context"].get("source_gate", {})
        for k in cur_sg:
            if k not in prev_sg:
                gate_creation[k] = t["turn"]
        prev_sg = cur_sg

    final_sg = turns[-1]["act_result"]["cm_context"]["source_gate"]
    approved = [(k, v) for k, v in final_sg.items() if v["status"] == "approved"]
    approved.sort(key=lambda kv: (kv[1]["proposition"]["span_bytes"][0], kv[1]["proposition"]["span_bytes"][1]))

    print("\n=== ALL 29 TURNS HIGH-LEVEL SUMMARY ===")
    for t in turns:
        rp = t["rendered_payload"]
        m6 = rp.get("m6", {})
        sr = m6.get("survey_read", {})
        raw_obj = json.loads(t["raw_reply_text"])
        act_name = raw_obj.get("action")
        tools_avail = [x["name"] for x in rp.get("available_tools", [])]
        ex_spans = [ex["span_bytes"] for ex in rp.get("excerpts", [])]
        print(
            f"T{t['turn']:02d} req={t['request_id'][:10]} act={t['action_id'][:10]} "
            f"excerpts={ex_spans} sr_pend={sr.get('pending_spans')} tools={tools_avail} -> {act_name}"
        )

    print("\n=== DETAILED TURN DUMP FOR ASSESSMENT TURNS OF 21 NEEDS + T06/T10/T13 ===")
    relevant_turns = sorted({gate_creation[gref] for gref, _ in approved} | {6, 10, 13})
    for tnum in relevant_turns:
        t = turns[tnum - 1]
        rp = t["rendered_payload"]
        man = t["manifest"]
        aliases = man.get("wire_aliases", {})
        handles = man.get("handles", {})
        m6 = rp.get("m6", {})
        choices_map = m6.get("survey_tool_choices", {})
        tools = expand_tool_specs(rp)
        tools_resolved = [resolve_choices(tool, choices_map) for tool in tools]

        print(f"\n{'='*78}")
        print(f"TURN T{tnum:02d} | req={t['request_id']} | act={t['action_id']} | seq={t['seq_admit']}..{t['seq_act_result']}")
        print(f"Paths: effect={t['effect_dir']} | manifest=manifests/{t['request_id']}.json | raw=raw_requests/{t['request_id']}/text.txt")
        print(f"Prompt SHA256={man['cm_prompt_spec']['rendered_prompt_sha256']} | input_tokens={man['cm_prompt_spec']['input_tokens']}")
        print(f"survey_read={json.dumps(m6.get('survey_read'))}")
        print(f"admit.cm_context.survey_context_spans={t['admit'].get('cm_context', {}).get('survey_context_spans')}")
        print(f"admit.cm_context.survey_packet_windows={t['admit'].get('cm_context', {}).get('survey_packet_windows')}")
        print("EXCERPTS IN RENDERED PAYLOAD:")
        for ex in rp.get("excerpts", []):
            canon_ref = aliases.get(ex["ref"], ex["ref"])
            print(f"  wire_ref={ex['ref']} (canon={canon_ref[:14]}...) span={ex['span_bytes']}")
            print(f"  text={ex['text']!r}")
        print("a_paragraphs:", json.dumps(m6.get("a_paragraphs"), ensure_ascii=False))
        print("source_gate_segments:")
        for sref, srow in (m6.get("source_gate_segments") or {}).items():
            sb = srow.get("span_bytes")
            exact_txt = raw_bytes[sb[0]:sb[1]].decode("utf-8") if sb else ""
            print(
                f"  {sref}: span={sb} sel={srow.get('proposition_selectable', True)} "
                f"neg={srow.get('negative_only', False)} cue={srow.get('citation_cue', False)} "
                f"text={exact_txt!r}"
            )

        # Print reading/navigation/assessment tool options
        for tool in tools_resolved:
            tname = tool["name"]
            if tname == "assess_source_needs":
                opts = extract_assess_options(tool)
                # Group compactly by decision + selector
                print("Tool assess_source_needs branches:")
                for o in opts:
                    print(
                        f"  dec={o['decision']} sel={o['selector']} para={o['paragraph_ref']} "
                        f"prop_enums={o['proposition_ref_enum']} sup_enums={o['a_supports_span_ref_enum']}"
                    )
            elif tname == "assess_source_need":
                # Check if a_supports exists
                brs = tool["parameters"].get("anyOf", [tool["parameters"]])
                print(f"Tool assess_source_need branches={len(brs)} (same segments/supports as batch)")
            elif tname in ("read_survey_region", "reopen_source_region", "skip_source_region", "skip_before_survey_region"):
                props = tool["parameters"]["properties"]
                rnode = props.get("region_ref", {})
                vals = rnode.get("resolved_enum") or rnode.get("enum") or []
                resolved = [resolve_alias(v, aliases, handles) for v in vals]
                print(f"Tool {tname} choices ({len(resolved)}):")
                for r in resolved:
                    h = r["handle"] or {}
                    print(f"  {r['wire']} -> {r['canonical']} para={h.get('paragraph_handle')} span={h.get('span_bytes')}")
            elif tname == "show_survey_page":
                pnode = tool["parameters"]["properties"]["page_ref"]
                vals = pnode.get("resolved_enum") or pnode.get("enum") or []
                resolved = [resolve_alias(v, aliases, handles) for v in vals]
                print(f"Tool show_survey_page choices: {resolved}")
            elif tname in ("select_source_group_root", "group_source_needs", "revise_source_need", "show_source_need_details"):
                print(f"Tool {tname}: {json.dumps(tool['parameters'], ensure_ascii=False)}")
            else:
                print(f"Tool {tname}: {json.dumps(tool['parameters'], ensure_ascii=False)}")

        # Print survey_browser hidden & map & read_continuations
        sb = m6.get("survey_browser", {})
        for sec in ("map", "hidden", "read_continuations"):
            if sec in sb:
                print(f"survey_browser.{sec}:", json.dumps(sb[sec], ensure_ascii=False))

        print("RAW MODEL REPLY (wire):", t["raw_reply_text"])
        for idx, ass in enumerate(t["act_result"]["cm_context"]["source_gate"].values()):
            pass
        # Print restored items created in this turn
        created_here = [
            (k, final_sg[k])
            for k, turn_created in gate_creation.items()
            if turn_created == tnum
        ]
        print(f"HOST STORED GATE RECORDS CREATED IN T{tnum:02d} ({len(created_here)}):")
        for k, v in created_here:
            print(
                f"  {k}: status={v['status']} dec={v['decision']} para={v['paragraph_handle']} "
                f"prop_span={(v.get('proposition') or {}).get('span_bytes')} "
                f"attr={v['attribution']} ctx_comp={v['context_complete']} suf={v['sufficient_for_search']} "
                f"a_supports={v.get('a_supports')} requested_args={v.get('requested_args')}"
            )


if __name__ == "__main__":
    main()
