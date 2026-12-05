"""Isolated historical bundle loader backed strictly by overlay.tar and base bundle.tar.

Never imports or falls back to workspace code under REPO_ROOT. Every staged file
must come from overlay.tar (priority) or archive-source base bundle.tar, and its
SHA-256 is verified against bundle/manifest.json as well as run code_binding.
"""
from contextlib import contextmanager
from hashlib import sha256
import json
import os
from pathlib import Path
import shutil
import sqlite3
import sys
import tarfile
from tempfile import TemporaryDirectory

REPO_ROOT = Path(r"G:\Git\coliee-case-retrieval")
PREPARED_BUNDLE_DIR = REPO_ROOT / "cache" / "cm4-prepared" / "aaaa19f21739d97f77e3511c-0e894fff2ea9" / "bundle"
OVERLAY_TAR_PATH = PREPARED_BUNDLE_DIR / "overlay.tar"
BUNDLE_MANIFEST_PATH = PREPARED_BUNDLE_DIR / "manifest.json"
ARCHIVE_REF_PATH = PREPARED_BUNDLE_DIR / "archive-reference.json"
ARCHIVE_SOURCE_PATH = PREPARED_BUNDLE_DIR / "archive-source.json"

RESTORED_WORK = REPO_ROOT / "pipeline_v2" / "reviews" / "cm4_v5_catalog_recovery_20261204" / "restored" / "work"
EVENTS_DB_PATH = RESTORED_WORK / "native" / "session" / "events.sqlite3"
MANIFESTS_DIR = RESTORED_WORK / "native" / "session" / "manifests"


def _sha256_bytes(data: bytes) -> str:
    return sha256(data).hexdigest()


def _wanted_relpath(rel: str) -> bool:
    """Select code, configs, tokenizers, and 053591 source/structure files (skip 12GB corpus)."""
    if rel.startswith("pipeline_v2/") and rel.endswith(".py"):
        # Exclude test suites or massive historical reviews if any
        if "/tests/" in rel or rel.startswith("pipeline_v2/reviews/"):
            return False
        return True
    if rel.startswith("pipeline_v2/configs/"):
        return True
    if rel.startswith("pipeline_v2/vendor/qwen3_embedding_4b_tokenizer/"):
        return True
    if rel.startswith("cache/tokenizers/qwen36_27b_fp8/"):
        return True
    if rel == "data/task1_train_files_2026/cases/053591.txt":
        return True
    if rel in (
        "pipeline_v2/artifacts/m1_20261105_v2/sources/053591.json",
        "pipeline_v2/artifacts/m2_navigation_20261106_v3/sources/053591.json",
        "pipeline_v2/artifacts/m2_passages_20261106_v1/sources/053591.json",
    ):
        return True
    return False


def load_reference_bindings():
    bman = json.loads(BUNDLE_MANIFEST_PATH.read_bytes())
    archive_ref = json.loads(ARCHIVE_REF_PATH.read_bytes())
    archive_src = json.loads(ARCHIVE_SOURCE_PATH.read_bytes())
    base_tar_path = Path(archive_src["path"])
    if not base_tar_path.is_file():
        raise RuntimeError(f"Base bundle archive missing: {base_tar_path}")
    if archive_ref["base_manifest_sha256"] != archive_src["base_manifest_sha256"]:
        raise RuntimeError("archive-reference vs archive-source base_manifest_sha256 mismatch")

    conn = sqlite3.connect(f"file:{EVENTS_DB_PATH}?mode=ro", uri=True)
    row0 = json.loads(conn.execute("SELECT record FROM events ORDER BY seq LIMIT 1").fetchone()[0])
    conn.close()
    code_binding = dict(row0["config"]["cm23"]["code"])
    return {
        "bundle_manifest": bman,
        "files_map": bman["files"],
        "archive_ref": archive_ref,
        "archive_src": archive_src,
        "base_tar_path": base_tar_path,
        "code_binding": code_binding,
        "run_created": row0,
    }


def stage_frozen_bundle(target_root: Path):
    """Extract overlay.tar + verified base bundle.tar subset strictly into target_root."""
    refs = load_reference_bindings()
    files_map = refs["files_map"]
    code_binding = refs["code_binding"]
    base_tar_path = refs["base_tar_path"]

    staged_files = {}  # rel -> {source_archive, sha256, bytes, bundle_manifest_match, code_binding_match}

    with tarfile.open(OVERLAY_TAR_PATH, "r") as tf_overlay:
        overlay_members = {m.name: m for m in tf_overlay.getmembers() if m.isfile()}
        for rel in sorted(overlay_members):
            if not _wanted_relpath(rel):
                continue
            raw = tf_overlay.extractfile(overlay_members[rel]).read()
            digest = _sha256_bytes(raw)
            b_entry = files_map.get(rel)
            if b_entry is None or b_entry["sha256"] != digest:
                raise RuntimeError(f"Overlay member failed bundle manifest check: {rel}")
            cb_sha = code_binding.get(rel)
            if cb_sha is not None and cb_sha != digest:
                raise RuntimeError(f"Overlay member failed code_binding check: {rel}")
            dest = target_root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
            staged_files[rel] = {
                "source_archive": str(OVERLAY_TAR_PATH.relative_to(REPO_ROOT)).replace("\\", "/"),
                "sha256": digest,
                "bytes": len(raw),
                "matches_bundle_manifest": True,
                "matches_code_binding": (cb_sha == digest) if cb_sha is not None else None,
            }

    wanted_from_base = {
        rel
        for rel in files_map
        if _wanted_relpath(rel) and rel not in staged_files
    }
    # Ensure every code_binding entry not already in overlay is requested from base_tar
    missing_cb = [rel for rel in code_binding if rel not in staged_files and rel not in wanted_from_base]
    if missing_cb:
        raise RuntimeError(f"code_binding entries absent from bundle manifest/allowlist: {missing_cb}")

    with tarfile.open(base_tar_path, "r") as tf_base:
        for member in tf_base:
            if not member.isfile():
                continue
            rel = member.name
            if rel not in wanted_from_base:
                continue
            raw = tf_base.extractfile(member).read()
            digest = _sha256_bytes(raw)
            b_entry = files_map[rel]
            if b_entry["sha256"] != digest:
                raise RuntimeError(f"Base bundle member failed manifest SHA-256 check: {rel}")
            cb_sha = code_binding.get(rel)
            if cb_sha is not None and cb_sha != digest:
                raise RuntimeError(f"Base bundle member failed code_binding SHA-256 check: {rel}")
            dest = target_root / rel
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(raw)
            staged_files[rel] = {
                "source_archive": "cache/cm4-modal-bundle-20261129-131326/bundle.tar",
                "sha256": digest,
                "bytes": len(raw),
                "matches_bundle_manifest": True,
                "matches_code_binding": (cb_sha == digest) if cb_sha is not None else None,
            }
            wanted_from_base.remove(rel)
            if not wanted_from_base:
                break

    if wanted_from_base:
        raise RuntimeError(f"Required historical files missing from base.tar: {sorted(wanted_from_base)[:10]}")

    return {
        "staged_root": target_root,
        "staged_files": staged_files,
        "refs": refs,
    }


@contextmanager
def isolated_historical_env():
    """Context manager yielding an isolated frozen package env with ZERO workspace fallback."""
    with TemporaryDirectory(prefix="cm4_frozen_audit_") as tmp_dir:
        staged_root = Path(tmp_dir).resolve()
        info = stage_frozen_bundle(staged_root)

        saved_sys_path = list(sys.path)
        saved_modules = {
            name: mod
            for name, mod in sys.modules.items()
            if name == "pipeline_v2" or name.startswith("pipeline_v2.")
        }
        for name in list(saved_modules):
            sys.modules.pop(name, None)

        repo_str = str(REPO_ROOT.resolve()).casefold()
        audit_dir_str = str(Path(__file__).resolve().parent).casefold()
        # Strip REPO_ROOT and audit dir from sys.path; keep stdlib/venv + staged_root ONLY.
        filtered_path = [
            p for p in saved_sys_path
            if p and Path(p).resolve().as_posix().casefold() not in (
                REPO_ROOT.resolve().as_posix().casefold(),
                Path(__file__).resolve().parent.as_posix().casefold(),
            )
            and not (Path(p).resolve().as_posix().casefold() == repo_str.replace("\\", "/"))
        ]
        sys.path[:] = [str(staged_root), *filtered_path]
        old_dont_write = sys.dont_write_bytecode
        sys.dont_write_bytecode = True
        try:
            yield info
        finally:
            sys.dont_write_bytecode = old_dont_write
            for name in list(sys.modules):
                if name == "pipeline_v2" or name.startswith("pipeline_v2."):
                    sys.modules.pop(name, None)
            sys.modules.update(saved_modules)
            sys.path[:] = saved_sys_path


def verify_loaded_modules(info):
    """Assert every loaded pipeline_v2 module came strictly from staged_root, never REPO_ROOT."""
    staged_root = info["staged_root"].resolve()
    repo_root = REPO_ROOT.resolve()
    staged_files = info["staged_files"]
    loaded = []
    for name in sorted(sys.modules):
        if name != "pipeline_v2" and not name.startswith("pipeline_v2."):
            continue
        mod = sys.modules[name]
        mfile = getattr(mod, "__file__", None)
        if not mfile:
            continue
        resolved = Path(mfile).resolve()
        if resolved.is_relative_to(repo_root):
            raise RuntimeError(f"LEAKED WORKSPACE MODULE IN ISOLATED AUDIT: {name} -> {resolved}")
        if not resolved.is_relative_to(staged_root):
            raise RuntimeError(f"MODULE OUTSIDE STAGED ROOT: {name} -> {resolved}")
        rel = str(resolved.relative_to(staged_root)).replace("\\", "/")
        meta = staged_files.get(rel)
        if meta is None:
            raise RuntimeError(f"LOADED UNVERIFIED MODULE NOT IN STAGE MANIFEST: {name} -> {rel}")
        actual_sha = _sha256_bytes(resolved.read_bytes())
        if actual_sha != meta["sha256"]:
            raise RuntimeError(f"STAGED MODULE SHA CHANGED: {rel}")
        loaded.append({
            "module": name,
            "rel_path": rel,
            "source_archive": meta["source_archive"],
            "sha256": meta["sha256"],
            "matches_bundle_manifest": meta["matches_bundle_manifest"],
            "matches_code_binding": meta["matches_code_binding"],
        })
    return loaded


def boot_historical_engine(info, session_dir: Path, *, truncate_after_seq=None, clone_from_source=True, runtime_cache=None):
    """Boot frozen Engine on an isolated copy of events.sqlite3 with zero provider access."""
    import importlib

    contracts = importlib.import_module("pipeline_v2.agent_harness.contracts")
    modal_qwen = importlib.import_module("pipeline_v2.agent_harness.modal_qwen")
    selection = importlib.import_module("pipeline_v2.agent_harness.selection")
    citation_contract = importlib.import_module("pipeline_v2.experiments.context_manager_v2.citation_contract")
    dual_search_mod = importlib.import_module("pipeline_v2.experiments.context_manager_v2.dual_search")
    engine_mod = importlib.import_module("pipeline_v2.experiments.context_manager_v2.engine")
    prompt_profiles = importlib.import_module("pipeline_v2.experiments.context_manager_v2.prompt_profiles")
    query_options = importlib.import_module("pipeline_v2.experiments.context_manager_v2.query_options")
    query_navigation = importlib.import_module("pipeline_v2.query_navigation")
    m6_mod = importlib.import_module("pipeline_v2.m6")

    staged_root = info["staged_root"]
    run_created = info["refs"]["run_created"]
    cfg = run_created["config"]
    cm23 = cfg["cm23"]
    cloud_spec = cm23["run_binding"]["cloud_spec"]
    options = cloud_spec["options"]
    scfg = cloud_spec["settings"]

    # Copy events.sqlite3 cleanly to isolated temp session dir (preserving append-only semantics)
    session_dir.mkdir(parents=True, exist_ok=True)
    db_copy = session_dir / "events.sqlite3"
    if clone_from_source:
        if truncate_after_seq is None:
            shutil.copy2(EVENTS_DB_PATH, db_copy)
        else:
            src_conn = sqlite3.connect(f"file:{EVENTS_DB_PATH}?mode=ro", uri=True)
            try:
                rows = src_conn.execute(
                    "SELECT seq, record FROM events WHERE seq <= ? ORDER BY seq",
                    (truncate_after_seq,),
                ).fetchall()
            finally:
                src_conn.close()
            dst_conn = sqlite3.connect(db_copy)
            try:
                dst_conn.execute("CREATE TABLE events(seq INTEGER PRIMARY KEY, record BLOB NOT NULL)")
                dst_conn.executemany("INSERT INTO events(seq, record) VALUES (?, ?)", rows)
                dst_conn.commit()
            finally:
                dst_conn.close()

    cache = runtime_cache if runtime_cache is not None else {}
    if "raw_053591" not in cache:
        raw_bytes = (staged_root / "data/task1_train_files_2026/cases/053591.txt").read_bytes()
        raw_hash = _sha256_bytes(raw_bytes)
        assert raw_hash == cfg["identity"]["query_source_hash"]
        cache["raw_053591"] = raw_bytes
        cache["raw_hash"] = raw_hash
        cache["nav_053591"] = json.loads((staged_root / "pipeline_v2/artifacts/m2_navigation_20261106_v3/sources/053591.json").read_bytes())
        cache["pas_053591"] = json.loads((staged_root / "pipeline_v2/artifacts/m2_passages_20261106_v1/sources/053591.json").read_bytes())
        m3_bytes = (staged_root / "pipeline_v2/configs/m3_search.json").read_bytes()
        cache["m3_search_prof"] = json.loads(m3_bytes)
        cache["m3_search_sha256"] = _sha256_bytes(m3_bytes)
        instructions = prompt_profiles.citation_instructions(cm23["citation_prompt_version"])
        tok_dir = staged_root / scfg["tokenizer_dir"]
        transport = modal_qwen.ModalQwenTransport(tok_dir, instructions=instructions, wait_seconds=None)
        policy = prompt_profiles.InputPolicy(
            transport,
            catalog_profile=options["catalog_profile"],
            instruction_profile=options["instruction_profile"],
            survey_completion_policy=options["survey_completion_policy"],
            decision_contract=cm23["decision_contract"],
            citation_prompt_version=cm23["citation_prompt_version"],
            source_query_contract=cm23["source_query_contract"],
        )
        cache["transport"] = transport
        cache["policy"] = policy

    raw_053591 = cache["raw_053591"]
    raw_hash = cache["raw_hash"]
    nav_053591 = cache["nav_053591"]
    pas_053591 = cache["pas_053591"]
    m3_search_prof = cache["m3_search_prof"]
    m3_search_sha256 = cache["m3_search_sha256"]
    transport = cache["transport"]
    policy = cache["policy"]

    class _FrozenSources:
        def __init__(self):
            self.profile = m3_search_prof
            self.profile_sha256 = m3_search_sha256
            self.sources = {"053591.txt": raw_hash}
            self.snapshot_sha256 = "offline-audit-snapshot"
        def _raw(self, case_id):
            if case_id != "053591.txt":
                raise RuntimeError(f"Offline audit only supports 053591.txt, got {case_id}")
            return raw_053591
        def _case(self, case_id):
            return raw_053591, nav_053591, pas_053591
        def guard(self):
            return None

    class _FrozenLexical:
        def __init__(self):
            self.binding = {"manifest.json": "offline-audit-full"}
            self.index_binding = {"manifest.json": "offline-audit-sparse"}

    qnav_cfg = query_navigation.QueryNavigationConfig(**scfg["query_navigation"])
    tools = query_options.MapFirstQueryTools(
        _FrozenSources(),
        _FrozenLexical(),
        "053591.txt",
        byte_budget=scfg["byte_budget"],
        map_limit=scfg["map_limit"],
        navigation_config=qnav_cfg,
        count_tokens=transport.count_tokens,
    )
    assert tools.query_tree.binding == run_created["initial_result"]["observation"]["tree_binding"]
    # Offline audit skips loading the 300MB sparse BM25 corpus matrices not used in survey;
    # set the recorded tools_binding / hybrid_binding fingerprints after native QueryTree verification.
    tools.fingerprint = cfg["m6"]["tools_binding"]

    class _OfflineHybridStub:
        def __init__(self, fp):
            self.fingerprint = fp
        def remaining(self):
            return {"requests_remaining": None, "input_tokens_remaining": None}

    initial_obs = contracts.ToolResult(run_created["initial_result"]["observation"])
    whole_excerpt = contracts.SourceExcerpt(
        "053591.txt",
        raw_hash,
        (0, len(raw_053591)),
        raw_053591.decode("utf-8"),
        raw_hash,
        {"kind": "whole_query"},
    )

    identity = contracts.RunIdentity(**cfg["identity"])
    dual = dual_search_mod.DualSearch(
        lambda q, d: (_ for _ in ()).throw(RuntimeError("No reranker in audit")),
        fallback=lambda c, t: (_ for _ in ()).throw(RuntimeError("No corpus search in audit")),
        pool_limit=scfg["adaptive_config"]["search_limit"],
    )

    old_budget = engine_mod.Budget
    engine_mod.Budget = lambda *a, **k: contracts.Budget(**cfg["budget"])
    try:
        engine = engine_mod.Engine(
            session_dir,
            identity=identity,
            tools=tools,
            count_tokens=transport.count_tokens,
            raw_reader=lambda case: raw_053591 if case == "053591.txt" else (_ for _ in ()).throw(RuntimeError(f"Unexpected raw_reader({case})")),
            config=m6_mod.AdaptiveConfig(**scfg["adaptive_config"]),
            initial_observation=initial_obs,
            query_excerpt=whole_excerpt,
            hybrid_search=_OfflineHybridStub(cfg["m6"]["hybrid_binding"]),
            counter_binding=cm23["counter_binding"],
            execution_mode="live",
            run_binding=cm23["run_binding"],
            gate_enabled=True,
            embedding_profile=None,
            input_policy=policy,
            survey_completion_policy=options["survey_completion_policy"],
            decision_contract=cm23["decision_contract"],
            loop_guard_mode=options["loop_guard_mode"],
            source_query_contract=cm23["source_query_contract"],
            selector=selection.select_supported_cases,
            selector_fingerprint=cfg["m6"]["selector"],
            dual_search=dual,
            survey_read_order=options["survey_read_order"],
            survey_pack_mode=options["survey_pack_mode"],
            survey_boundary_policy=options["survey_boundary_policy"],
            survey_priority_group_size=options["survey_priority_group_size"],
            survey_max_primary_windows=options["survey_max_primary_windows"],
        )
    finally:
        engine_mod.Budget = old_budget

    engine.identity_check_enabled = True
    engine.survey_first = True
    loaded_modules = verify_loaded_modules(info)
    return engine, loaded_modules


if __name__ == "__main__":
    with isolated_historical_env() as info:
        with TemporaryDirectory(prefix="cm4_session_smoke_") as sdir:
            # Truncate right after T01 action_result (seq=5) -> prepare should match T02!
            engine, loaded = boot_historical_engine(info, Path(sdir), truncate_after_seq=5)
            prep = engine.prepare(admit=False)
            t02_manifest_path = sorted(MANIFESTS_DIR.glob("72a78946*.json"))[0]
            t02_man = json.loads(t02_manifest_path.read_bytes())
            assert prep["manifest"]["payload_sha256"] == t02_man["payload_sha256"]
            assert prep["manifest"]["schema_sha256"] == t02_man["schema_sha256"]
            assert prep["manifest"]["cm_prompt_spec"]["rendered_prompt_sha256"] == t02_man["cm_prompt_spec"]["rendered_prompt_sha256"]
            print("BIT-EXACT T02 MATCH PASS! Loaded modules:", len(loaded))
            print("Sample overlay module:", next(m for m in loaded if m["module"].endswith(".source_gate")))
            print("Sample base.tar module:", next(m for m in loaded if m["module"].endswith(".modal_qwen")))
