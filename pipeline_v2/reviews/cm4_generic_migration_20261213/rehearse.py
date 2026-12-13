"""Offline, unfenced rehearsal against the existing event-27 source artifacts.

This target deliberately has no MIGRATION_READY and must never run inference.
The source's existing operational fence is preserved byte for byte.
"""
from contextlib import ExitStack
from pathlib import Path
from time import perf_counter
import argparse
import json

from pipeline_v2.experiments.cm4_local_runtime import migration as m, train_run, runner, windows_io
from pipeline_v2.experiments.cm4_local_runtime.schema_prepare_transaction import PreparationJournal, journaled_writes
from pipeline_v2.experiments.cm4_modal_runtime.compute import storage
from .measurement import measure


def _rehearse(root, name, mode):
    source = root / 'cache/cm4-runs/selected10-contextfix-v3-20261212'
    target = train_run.run_path(root, name)
    fence = source / m.FENCE
    fence_bytes = fence.read_bytes(), fence.with_name(fence.name + '.sha256').read_bytes()
    times = {}
    started = perf_counter()
    with windows_io.extended_path_io(), runner.writer_lock(source), ExitStack() as locks:
        parent = train_run.read_run(source)
        for row in parent['cases']:
            case = source / row['run_relative']
            locks.enter_context(runner.writer_lock(case))
            if (case / 'work/native/session/events.sqlite3').exists():
                locks.enter_context(m._ledger_writer_lock(case))
            for suffix in ('-wal', '-journal'):
                sidecar = case / ('work/native/session/events.sqlite3' + suffix)
                if sidecar.exists() and sidecar.stat().st_size:
                    raise ValueError('Fixture ledger base is not settled: ' + str(sidecar))
            if (case / 'work/helper-rpc').exists():
                from pipeline_v2.experiments.cm4_modal_runtime.compute.journal import RPCJournal
                locks.enter_context(RPCJournal(case / 'work/helper-rpc', {
                    'embedding': {'max_requests': None}, 'reranker': {'max_requests': None}}, allow_unlimited=True).lock())
        classified = m.classify(root, source, parent)
        times['classify_seconds'] = perf_counter() - started
        entry, bindings, inputs, code = train_run._runtime_inputs(root, parent['config_path'], parent['helper_bindings'])
        policy = m.read_policy(root)
        m.compatible_code(parent['source_pins'], code, policy)
        legacy = storage.read(root / 'cache/cm4-runs/selected10-evidencefix-20261213/RUN.json')['source_context_recovery']
        inventory = legacy['source_files']
        start = perf_counter()
        proof = m.build_descriptor(root, source, parent, classified, policy, code,
                                   storage_mode=mode, inventory=inventory)
        proof['target_directory'] = str(target)
        times['descriptor_seconds'] = perf_counter() - start
        transaction = root / 'cache/cm4-prepare-transactions' / target.name
        with runner.writer_lock(transaction), runner.writer_lock(target) as lease:
            journal = PreparationJournal(transaction, source, target, proof)
            try:
                journal.recover()
                start = perf_counter()
                with measure(journal) as materialization, journaled_writes(journal):
                    value = m._materialize(root, source, target, parent, proof, journal,
                                           entry, bindings, inputs, code, publish=False, lease=lease)
                times['materialize_and_reopen_seconds'] = perf_counter() - start
                copied = journal.db.execute('SELECT COUNT(*),COALESCE(SUM(size),0) FROM copies').fetchone()
                blobs = journal.db.execute('SELECT COALESCE(SUM(LENGTH(raw)),0) FROM writes').fetchone()[0]
            finally:
                journal.close()
        if fence_bytes != (fence.read_bytes(), fence.with_name(fence.name + '.sha256').read_bytes()):
            raise AssertionError('Operational source fence changed')
        if (target / 'MIGRATION_READY.json').exists():
            raise AssertionError('Offline fixture unexpectedly executable')
        value.update(storage_mode=mode, timings=times, copied_files=copied[0], copied_payload_bytes=copied[1],
                     materialization_measurement=materialization,
                     journal_sealed_payload_bytes=blobs,
                     target_bytes=sum(p.stat().st_size for p in target.rglob('*') if p.is_file()),
                     journal_bytes=sum(p.stat().st_size for p in transaction.rglob('*') if p.is_file()),
                     source_fence_unchanged=True)
        return value


def rehearse(root, name, mode):
    with measure() as entire:
        started = perf_counter()
        value = _rehearse(root, name, mode)
        value['elapsed_seconds'] = perf_counter() - started
    value['entire_run_measurement'] = entire
    storage.write(train_run.run_path(root, name) / 'OFFLINE_FIXTURE_REPORT.json', value)
    return value


if __name__ == '__main__':
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--name', required=True)
    parser.add_argument('--storage-mode', choices=('copy', 'reference'), required=True)
    args = parser.parse_args()
    value = rehearse(Path.cwd(), args.name, args.storage_mode)
    compact = {key: item for key, item in value.items() if key not in (
        'baseline', 'materialization_measurement', 'entire_run_measurement')}
    compact['process_io_delta'] = value['entire_run_measurement']['process_io_delta']
    print(json.dumps(compact,
                     ensure_ascii=False, indent=2))
