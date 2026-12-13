"""Append-only run storage and replayable state."""

from contextlib import contextmanager
from datetime import datetime, timezone
import json
from pathlib import Path
import sqlite3
from hashlib import sha256

from pipeline_v2.runtime_timing import measure, timed
from pipeline_v2.checkpoint_tracking import mutation,database_written

from .contracts import HarnessError, encode, fingerprint


PRE_EFFECT_ABORT_VERSION = 'cm4-pre-provider-abort-v1'
PRE_EFFECT_ABORT_SOURCE = {
    'request_id': '31a15d6dcb71916526cfaa2d92d57d56b249218a60a8dd10f692a39b40ec89b5',
    'source_checkpoint_sha256': '44a54765d5b1e7f94362667a0a7fa7f43ecb51ae270f8def3d9e63e8bd77c444',
    'source_bundle_sha256': 'f1288b9994cdaf82415c1bd7fa005ad3659e3c09ab763f6efdc96844b963c68a',
    'source_db_sha256': '3715a3745a4314bc8aaf3d9277fe3861f6ccd5fd6b46f3eb2e9f35b3ef677676',
    'source_admission_sha256': 'fdf3a6437e560e1b66f206f8e9cab99b7ce7f113824090191fd0d70aba9094af',
    'source_event_count': 1696, 'original_receipt_seq': 1695, 'terminal_seq': 1696,
    'admitted_input_tokens': 2325, 'output_token_cap': 1024,
}


def pre_effect_abort_id(abort, request_id):
    return fingerprint([abort.get('version'), abort.get('source_checkpoint_sha256'), request_id,
                        abort.get('attestation_proof_sha256'), abort.get('evidence_proof_sha256')])


class Ledger:
    def __init__(self, run_dir):
        self.path = Path(run_dir)

    @contextmanager
    def writer(self):
        self.path.mkdir(parents=True, exist_ok=True)
        # The OS releases this lock when the process exits. Event commits use a
        # separate database so an admission can survive loss of the writer.
        with self._connect("writer.sqlite3", timeout=0) as lock:
            try:
                with measure('ledger_writer_lock'):
                    lock.execute("BEGIN EXCLUSIVE")
            except sqlite3.OperationalError as exc:
                raise HarnessError("Another writer owns this run") from exc
            with self._connect("events.sqlite3") as db:
                db.execute("PRAGMA synchronous = FULL")
                db.executescript("""
                    CREATE TABLE IF NOT EXISTS events(
                        seq INTEGER PRIMARY KEY, record BLOB NOT NULL
                    );
                    CREATE TRIGGER IF NOT EXISTS events_no_update BEFORE UPDATE ON events
                        BEGIN SELECT RAISE(ABORT, 'M4 events are append-only'); END;
                    CREATE TRIGGER IF NOT EXISTS events_no_delete BEFORE DELETE ON events
                        BEGIN SELECT RAISE(ABORT, 'M4 events are append-only'); END;
                """)
                yield db

    @contextmanager
    def _connect(self, name, **kwargs):
        db = sqlite3.connect(self.path / name, **kwargs)
        try:
            yield db
        finally:
            db.close()

    @timed('ledger_read')
    def read(self, db=None):
        if db is not None:
            return self._read(db)
        path = self.path / "events.sqlite3"
        if not path.is_file():
            return []
        uri = path.resolve().as_uri() + "?mode=ro"
        reader = sqlite3.connect(uri, uri=True)
        try:
            exists = reader.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='events'"
            ).fetchone()
            return self._read(reader) if exists else []
        finally:
            reader.close()

    @staticmethod
    def _read(db):
        return [{"seq": seq, **json.loads(record)}
                for seq, record in db.execute("SELECT seq, record FROM events ORDER BY seq")]

    def latest_seq(self, db=None):
        """Small head probe; full audit reads retain their existing semantics."""
        if db is not None:
            return db.execute("SELECT COALESCE(MAX(seq), 0) FROM events").fetchone()[0]
        path = self.path / 'events.sqlite3'
        if not path.exists():
            return 0
        with self._connect('events.sqlite3') as reader:
            exists = reader.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name='events'").fetchone()
            return self.latest_seq(reader) if exists else 0

    @timed('ledger_tail_read')
    def read_after(self, seq, db=None, through_seq=None):
        """Read only a durable suffix, optionally within a captured head."""
        if type(seq) is not int or seq < 0:
            raise HarnessError('Invalid ledger cursor')
        if db is None:
            path = self.path / 'events.sqlite3'
            if not path.exists():
                return []
            with self._connect('events.sqlite3') as reader:
                return self.read_after(seq, reader, through_seq)
        end = self.latest_seq(db) if through_seq is None else through_seq
        if type(end) is not int or end < seq:
            raise HarnessError('Ledger head moved backwards')
        return [{"seq": number, **json.loads(record)} for number, record in db.execute(
            'SELECT seq, record FROM events WHERE seq > ? AND seq <= ? ORDER BY seq', (seq, end))]

    @staticmethod
    @timed('ledger_append')
    @mutation
    def append(db, kind, **fields):
        event = {"kind": kind, "at_utc": datetime.now(timezone.utc).isoformat(), **fields}
        body = encode(event)
        with db:
            seq = db.execute("INSERT INTO events(record) VALUES (?)", (body,)).lastrowid
        database_written(db)
        return {"seq": seq, **json.loads(body)}


class RunState:
    @timed('ledger_state_replay')
    def __init__(self, events=()):
        self.config = None
        self.initial_result = None
        self.catalog = {}
        self.source_hashes = {}
        self.source_requests = []
        self.pending = []
        self.delivered = set()
        self.current = []
        self.current_records = {}
        self.observation = None
        self.full_query = None
        self.full_query_considered = False
        self.candidates = {}
        self.assessments = {}
        self.active_assessments = {}
        self.pending_assessments = {}
        self.assessment_outcomes = {
            "accepted": 0, "pending_evidence": 0, "passed_actions": 0,
            "pending_actions": 0, "rejected_actions": 0,
        }
        self.needs = {}
        self.tool_actions = set()
        self.requests = {}
        self.receipts = {}
        self.in_flight = None
        self.last_receipt = None
        self.pending_action = None
        self.active_action = None
        self.actions = 0
        self.tool_attempts = {}
        self.retries = 0
        self.final = None
        self.final_event = None
        self.action_request_ids = set()
        self.reconciliations = {}
        self.verified_pre_provider_aborts = {}
        self.abandoned_controller_generations = {}
        self.survey_packet_repairs = {}
        self.last_event_seq = 0
        self.response_schema_authorizations = {}
        self._response_recovery_suffix = None
        self._response_recovery_suffix_count = 0
        self._response_recovery_hash_enabled = False
        for event in events:
            self.apply(event)

    def add_result(self, result):
        self.observation = result["observation"]
        self.candidates.update(dict.fromkeys(result["candidates"]))
        self.source_requests.extend(result["source_requests"])
        self.source_hashes.update(result["source_hashes"])
        refs = []
        for record in result["excerpts"]:
            ref = record["ref"]
            self.catalog.setdefault(ref, record)
            refs.append(ref)
        self.queue(refs)

    def queue(self, refs):
        requested = set(refs)
        self.pending = [*refs, *(ref for ref in self.pending if ref not in requested)]

    def invalidate(self, refs, event):
        for assessment_id in refs:
            self.assessments[assessment_id]["invalidated_at"] = event["seq"]
            self.assessments[assessment_id]["invalidation_reason"] = event["reason"]
            row = self.assessments[assessment_id]
            pair = (row["source_need_id"], row["candidate_id"])
            if self.active_assessments.get(pair) == assessment_id:
                del self.active_assessments[pair]

    def apply(self, event):
        kind = event["kind"]
        if kind == "run_created":
            self.config = event["config"]
            binding = (self.config.get('cm23') or {}).get('run_binding') or {}
            history = (binding.get('local_plan') or {}).get('history_source') or {}
            self._response_recovery_hash_enabled = bool(history.get('response_schema_recovery') or history.get('inherited_recovery_authorities'))
            if self._response_recovery_hash_enabled:
                self._response_recovery_suffix = sha256(b'[')
            self.candidates.update(dict.fromkeys(self.config["baseline"]))
            identity = self.config["identity"]
            self.source_hashes[identity["query_id"]] = identity["query_source_hash"]
            self.full_query = event["full_query"]
            self.initial_result = event["initial_result"]
            self.add_result(self.initial_result)
        elif kind == "request_admitted":
            for authorization in self.response_schema_authorizations.values():
                if not authorization['consumed']:
                    authorization['consumed'] = True
                    authorization['consumed_request_id'] = event['request_id']
            request_id = event["request_id"]
            self.in_flight = event
            self.requests[request_id] = event
            self.retries += event["retry_of"] is not None
            self.current = []
            self.current_records = {}
        elif kind in ("request_result", "request_reconciled"):
            if kind == "request_reconciled":
                self._validate_reconciliation(event)
                self.reconciliations[event['recovery']['recovery_id']] = event
                self.final = None
                self.final_event = None
            self.in_flight = None
            self.last_receipt = event
            self.receipts[event["request_id"]] = event
            if event["received_response"]:
                request = self.requests[event["request_id"]]
                self.full_query_considered = True
                for consumed in request["consumed_refs"]:
                    self.pending.remove(consumed)
                for record in request["remaining_excerpts"]:
                    self.catalog.setdefault(record["ref"], record)
                self.queue([record["ref"] for record in request["remaining_excerpts"]])
                for record in request["excerpts"]:
                    self.catalog.setdefault(record["ref"], record)
                self.current = request["current_payload_source_refs"]
                self.current_records = {row["ref"]: row for row in request["excerpts"]}
                self.delivered.update(self.current)
            if event["status"] == "success":
                self.pending_action = event
        elif kind == 'request_aborted_before_provider':
            self._validate_pre_provider_abort(event)
            self.verified_pre_provider_aborts[event['request_id']] = event
            # This is neither a model receipt nor a successful action. Preserve
            # the original unknown receipt and all conservative charged usage.
            self.final = None
            self.final_event = None
        elif kind == 'controller_generation_abandoned':
            from pipeline_v2.experiments.cm4_modal_runtime.abandoned_generation import validate_event
            validate_event(self,event)
            self.abandoned_controller_generations[event['request_id']] = event
            self.final = None
            self.final_event = None
        elif kind == "action_started":
            self.action_request_ids.add(event['request_id'])
            self.pending_action = None
            self.active_action = event
            self.actions += 1
            if event["executes_tool"]:
                self.tool_actions.add(event["action_fingerprint"])
                self.tool_attempts[event["action_id"]] = None
        elif kind == "action_result":
            self.active_action = None
            if event["action_id"] in self.tool_attempts:
                self.tool_attempts[event["action_id"]] = event["local_elapsed_ms"]
            if event["result"] is not None:
                self.add_result(event["result"])
            self.queue(event["reload_refs"])
            self.invalidate(event["invalidated_assessments"], event)
            if (event["reason"] or "").startswith("assessment_state:"):
                self.assessment_outcomes["rejected_actions"] += 1
            pending_assessments = event.get("pending_assessments", ())
            if pending_assessments:
                self.assessment_outcomes["pending_actions"] += 1
            elif event["assessments"]:
                self.assessment_outcomes["passed_actions"] += 1
            contexts = {row["source_need_id"]: row["a_context_refs"]
                        for row in [*event["assessments"], *pending_assessments] if row["a_context_refs"]}
            for pair, row in list(self.pending_assessments.items()):
                if pair[0] in contexts and row["a_context_refs"] and row["a_context_refs"] != contexts[pair[0]]:
                    del self.pending_assessments[pair]
            self.needs.update(contexts)
            for row in pending_assessments:
                pair = row["source_need_id"], row["candidate_id"]
                self.pending_assessments[pair] = {**row, "recorded_at": event["seq"]}
                self.assessment_outcomes["pending_evidence"] += 1
            for row in event["assessments"]:
                assessment_id = row["assessment_id"]
                self.assessments[assessment_id] = {**row, "created_at": event["seq"]}
                pair = row["source_need_id"], row["candidate_id"]
                self.active_assessments[pair] = assessment_id
                self.pending_assessments.pop(pair, None)
                self.assessment_outcomes["accepted"] += 1
            if event["final"] is not None:
                self.final = event["final"]
        elif kind == "source_drift":
            self.invalidate(event["invalidated_assessments"], event)
            for pair in event.get("invalidated_pending", ()):
                self.pending_assessments.pop(tuple(pair), None)
            if event["action_id"] in self.tool_attempts:
                self.tool_attempts[event["action_id"]] = event["local_elapsed_ms"]
            self.active_action = None
            self.pending_action = None
            self.final = event["final"]
        elif kind == "run_stopped":
            self.final = event["final"]
            self.final_event = event
        elif kind in ('host_terminal_reopened', 'response_schema_retry_authorized'):
            from pipeline_v2.experiments.cm4_local_runtime.response_schema_recovery import validate_event
            try:
                proof = validate_event(self, event)
            except (ValueError, KeyError, TypeError) as exc:
                raise HarnessError('Invalid response schema recovery proof') from exc
            self.response_schema_authorizations[proof['authorization_id']] = {
                'event_sha256': fingerprint(event), 'request_id': proof['request_id'], 'consumed': False}
            if kind == 'host_terminal_reopened':
                self.final = None
                self.final_event = None
        elif kind == 'survey_packet_context_repaired':
            from pipeline_v2.experiments.cm4_modal_runtime.survey_b_resume import validate_repair_state
            validate_repair_state(self,event)
            self.survey_packet_repairs[event['repair']['repair_id']]=event
        elif kind == 'frozen_survey_queries_replayed':
            from pipeline_v2.experiments.cm4_modal_runtime.query_replay import validate_import_state
            validate_import_state(self,event)
        else:
            raise HarnessError(f"Unknown ledger event {kind}")
        self.last_event_seq = event.get('seq', self.last_event_seq)
        if kind != 'run_created' and self._response_recovery_hash_enabled:
            if self._response_recovery_suffix_count:
                self._response_recovery_suffix.update(b',')
            self._response_recovery_suffix.update(encode(event))
            self._response_recovery_suffix_count += 1

    def _validate_pre_provider_abort(self, event):
        """Replay one pinned pre-effect attestation, without inventing a reply.

        The producer verifies checkpoint, source mount and evidence files.
        Replay binds that proof reference to the exact original admission,
        unreceived unknown receipt and terminal head. It cannot make unrelated
        unknown requests safe, erase reserved usage or create model exposure.
        """
        abort = event.get('abort')
        request_id = event.get('request_id')
        if not isinstance(abort, dict):
            raise HarnessError('Invalid pre-provider abort proof')
        expected_keys = (set(PRE_EFFECT_ABORT_SOURCE)-{'request_id'}) | {
            'version', 'abort_id', 'attestation_proof_sha256', 'evidence_proof_sha256'}
        hashes = ('attestation_proof_sha256', 'evidence_proof_sha256')
        valid_hashes = all(isinstance(abort.get(key), str) and len(abort[key]) == 64
                           and all(c in '0123456789abcdef' for c in abort[key]) for key in hashes)
        pinned = all(abort.get(key) == value and type(abort.get(key)) is type(value)
                     for key, value in PRE_EFFECT_ABORT_SOURCE.items() if key != 'request_id')
        prior = self.receipts.get(request_id)
        admission = self.requests.get(request_id)
        stop = self.final_event
        if (set(event)-{'seq', 'kind', 'at_utc', 'request_id', 'abort'}
                or set(abort) != expected_keys or not valid_hashes or not pinned
                or request_id != PRE_EFFECT_ABORT_SOURCE['request_id']
                or abort.get('version') != PRE_EFFECT_ABORT_VERSION
                or abort.get('abort_id') != pre_effect_abort_id(abort, request_id)
                or request_id in self.verified_pre_provider_aborts
                or type(event.get('seq')) is not int or event['seq'] != 1697
                or self.last_event_seq != 1696
                or len(self.requests) != 426 or self.actions != 420
                or not prior or prior is not self.last_receipt
                or prior.get('seq') != 1695 or prior.get('status') != 'unknown'
                or prior.get('received_response') is not False or prior.get('action') is not None
                or (prior.get('transport_metadata') or {}).get('call_id') is not None
                or prior.get('input_tokens') is not None or prior.get('output_tokens') is not None
                or prior.get('provider_latency_ms') is not None
                or prior.get('error') != 'modal_submission_uncertain'
                or not admission or fingerprint(admission) != abort['source_admission_sha256']
                or admission.get('admitted_input_tokens') != 2325 or admission.get('output_token_cap') != 1024
                or not stop or stop.get('seq') != 1696 or self.final != stop.get('final')
                or not isinstance(self.final, dict) or self.final.get('stop_reason') != 'failure'
                or self.final.get('stop_detail') != 'transport_unknown'
                or request_id in self.action_request_ids
                or self.in_flight or self.pending_action or self.active_action):
            raise HarnessError('Invalid or duplicate pinned pre-provider abort')

    def _validate_reconciliation(self, event):
        """One explicit replacement for an unreceived, terminal unknown receipt.

        Artifact/prompt/action verification belongs to the recovery producer.
        Replay independently enforces the state transition and same-call binding.
        Original unknown/stop events remain in the append-only history.
        """
        recovery = event.get('recovery', {})
        request_id = event.get('request_id')
        prior = self.receipts.get(request_id)
        stop = self.final_event
        expected_id = fingerprint([recovery.get('source_checkpoint_sha256'), request_id,
                                   recovery.get('call_id'), recovery.get('raw_sha256')])
        hashes = ('source_checkpoint_sha256', 'source_prefix_sha256', 'raw_sha256',
                  'manifest_sha256', 'rendered_prompt_sha256')
        valid_hashes = all(isinstance(recovery.get(key), str) and len(recovery[key]) == 64
                           and all(c in '0123456789abcdef' for c in recovery[key]) for key in hashes)
        if (recovery.get('version') != 'cm4-request-reconciliation-v1'
                or not valid_hashes or recovery.get('recovery_id') != expected_id
                or expected_id in self.reconciliations
                or not prior or prior.get('status') != 'unknown' or prior.get('received_response')
                or prior.get('action') is not None or prior is not self.last_receipt
                or prior.get('seq') != recovery.get('supersedes_receipt_seq')
                or not stop or stop.get('seq') != recovery.get('reopens_stop_seq')
                or self.final != stop.get('final')
                or self.final.get('stop_reason') != 'failure'
                or self.final.get('stop_detail') != 'transport_unknown'
                or request_id in self.action_request_ids
                or self.in_flight or self.pending_action or self.active_action
                or recovery.get('call_id') != (prior.get('transport_metadata') or {}).get('call_id')
                or event.get('status') != 'success' or event.get('received_response') is not True
                or event.get('schema_validation') != 'passed' or event.get('error') is not None
                or event.get('telemetry_error') is not None
                or not isinstance(event.get('action'), dict)):
            raise HarnessError('Invalid or duplicate same-call request reconciliation')
        admission = self.requests.get(request_id, {})
        input_tokens, output_tokens = event.get('input_tokens'), event.get('output_tokens')
        if (type(input_tokens) is not int or input_tokens != admission.get('admitted_input_tokens')
                or type(output_tokens) is not int or not 1 <= output_tokens <= admission.get('output_token_cap', 0)):
            raise HarnessError('Reconciliation provider usage differs from original admission')

    def usage(self):
        receipts = list(self.receipts.values())
        admitted_input = sum(request["admitted_input_tokens"] for request in self.requests.values())
        reported_input = sum(receipt["input_tokens"] or 0 for receipt in receipts)
        reported_output = sum(receipt["output_tokens"] or 0 for receipt in receipts)
        transport_times = [row["transport_elapsed_ms"] for row in receipts if row["transport_elapsed_ms"] is not None]
        provider_times = [row["provider_latency_ms"] for row in receipts if row["provider_latency_ms"] is not None]
        tool_times = [elapsed for elapsed in self.tool_attempts.values() if elapsed is not None]
        charged_input = charged_output = 0
        for request_id, request in self.requests.items():
            receipt = self.receipts.get(request_id, {})
            output = receipt.get("output_tokens")
            charged_input += max(request["admitted_input_tokens"], receipt.get("input_tokens") or 0)
            charged_output += request["output_token_cap"] if output is None else output
        usage = {
            "requests": len(self.requests), "retries": self.retries,
            "actions": self.actions, "tool_calls": len(self.tool_attempts),
            "observed_transport_elapsed_ms": sum(transport_times),
            "reported_provider_latency_ms": sum(provider_times),
            "observed_tool_elapsed_ms": sum(tool_times),
            "unknown_transport_elapsed_requests": len(self.requests) - len(transport_times),
            "unknown_provider_latency_requests": len(self.requests) - len(provider_times),
            "unknown_tool_elapsed_calls": len(self.tool_attempts) - len(tool_times),
            "admitted_input_tokens": admitted_input,
            "reported_input_tokens": reported_input, "reported_output_tokens": reported_output,
            "unknown_input_token_requests": len(self.requests) - sum(
                receipt["input_tokens"] is not None for receipt in receipts),
            "unknown_output_token_requests": len(self.requests) - sum(
                receipt["output_tokens"] is not None for receipt in receipts),
            "charged_input_tokens": charged_input, "charged_output_tokens": charged_output,
            "unknown_receipts": sum(receipt["status"] == "unknown" for receipt in receipts),
            "repeated_source_refs": sum(
                len(self.requests[receipt["request_id"]]["current_payload_source_refs"])
                for receipt in receipts if receipt["received_response"]
            ) - len(self.delivered),
        }
        # Original unknown counters remain an honest historical observation.
        # Only a validated abort event supplies the separate unresolved view.
        # Preserve the legacy usage shape for all histories without this event.
        if not (self.verified_pre_provider_aborts or self.abandoned_controller_generations):
            return usage
        excluded=set(self.verified_pre_provider_aborts)|set(self.abandoned_controller_generations)
        unresolved = [request_id for request_id in self.requests
                      if request_id not in excluded]
        usage.update(
            verified_pre_provider_abort_requests=len(self.verified_pre_provider_aborts),
            unresolved_unknown_receipts=sum(self.receipts.get(key, {}).get('status') == 'unknown'
                                             for key in unresolved),
            unresolved_unknown_input_token_requests=sum(self.receipts.get(key, {}).get('input_tokens') is None
                                                         for key in unresolved),
            unresolved_unknown_output_token_requests=sum(self.receipts.get(key, {}).get('output_tokens') is None
                                                          for key in unresolved),
            unresolved_unknown_provider_latency_requests=sum(self.receipts.get(key, {}).get('provider_latency_ms') is None
                                                              for key in unresolved),
        )
        if self.abandoned_controller_generations:
            usage['abandoned_controller_generations']=len(self.abandoned_controller_generations)
        return usage

    def snapshot(self):
        result = {
            "config": self.config, "usage": self.usage(),
            "candidates": list(self.candidates), "source_needs": self.needs,
            "source_requests": self.source_requests, "source_catalog": self.catalog,
            "pending_source_refs": self.pending, "delivered_source_refs": sorted(self.delivered),
            "current_payload_source_refs": self.current,
            "assessments": list(self.assessments.values()),
            "active_assessment_ids": list(self.active_assessments.values()),
            "pending_request_id": self.in_flight["request_id"] if self.in_flight else None,
            "pending_action_id": self.active_action["action_id"] if self.active_action else None,
            "stop_reason": None, "prediction": None, "fallback": None,
            **(self.final or {}),
        }
        if self.config and "response_contract" in self.config:
            result.update(
                pending_assessments=list(self.pending_assessments.values()),
                candidate_states=self.candidate_states(),
                assessment_validation={
                    **self.assessment_outcomes,
                    "schema_passed_responses": sum(row.get("schema_validation") == "passed"
                                                   for row in self.receipts.values()),
                    "schema_rejected_responses": sum(row.get("schema_validation") == "rejected"
                                                     for row in self.receipts.values()),
                },
            )
        return result

    def candidate_states(self):
        from .selection import aggregate_assessments

        states = {}
        policy = self.config.get("m6", {})
        validate_support = policy.get("validated_support", False)
        model_support = policy.get("model_support", False)
        for candidate in self.candidates:
            accepted = [self.assessments[key] for pair, key in self.active_assessments.items()
                        if pair[1] == candidate and (not (validate_support or model_support)
                                                    or pair not in self.pending_assessments)]
            pending = [row for (_, current), row in self.pending_assessments.items() if current == candidate]
            relations = {row["case_relation"] for row in accepted}
            missing = {reason for row in pending for reason in row["missing_evidence"]}
            if not accepted and not pending:
                missing = {"a_context_refs", "b_passage_refs"}
            states[candidate] = {
                "status": "accepted" if accepted else "pending_evidence" if pending else "retrieval_only",
                "case_relation": next(iter(relations)) if len(relations) == 1 else "unknown",
                "missing_evidence": sorted(missing),
                "assessment_ids": [row["assessment_id"] for row in accepted],
            }
            if validate_support or model_support:
                relation, witness = aggregate_assessments(
                    accepted, pending, require_identity_witness=not model_support)
                states[candidate].update(case_relation=relation, selection_assessment_id=witness)
        return states
