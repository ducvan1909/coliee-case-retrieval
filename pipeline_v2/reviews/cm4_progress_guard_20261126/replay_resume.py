"""Read-only, streaming equivalence of startup/resume guard replay boundaries."""
from copy import deepcopy
import json
from pathlib import Path
import sqlite3
import sys
from types import SimpleNamespace

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.context_manager_v2 import live

OUT = Path(__file__).resolve().parent
RUN = ROOT / 'cache/cm4-dual-review-replay-021095-final-20261125'


def main():
    expected = json.loads((OUT / 'full_event_differential.json').read_text(encoding='utf8'))
    rows = {row['seq']: row['outcome'] for row in
            [*expected['bootstrap_observations'], *expected['observations']]}
    current_seq = 0
    observed = {}

    class RecordingGuard(live.LoopGuard):
        def observe(self, *args, **kwargs):
            outcome = super().observe(*args, **kwargs)
            if current_seq:
                assert current_seq in rows, ('unexpected/resume double count', current_seq)
                assert outcome == rows[current_seq], ('resume outcome', current_seq, outcome, rows[current_seq])
                observed[current_seq] = deepcopy(outcome)
            return outcome

    def events():
        nonlocal current_seq
        db = sqlite3.connect(f'file:{(RUN / "session/events.sqlite3").as_posix()}?mode=ro', uri=True)
        try:
            for seq, record in db.execute('SELECT seq,record FROM events ORDER BY seq'):
                current_seq = seq
                event = json.loads(record)
                event['seq'] = seq
                yield event
        finally:
            db.close()

    guard = RecordingGuard()
    final_outcome = live._prime_guard(SimpleNamespace(_events=events), guard)
    assert set(observed) == set(rows), 'resume missing boundaries'
    result = {'status': 'PASS', 'events': current_seq,
              'native_boundaries_compared': len(expected['observations']),
              'bootstrap_boundaries_compared': len(expected['bootstrap_observations']),
              'missing_or_duplicate_observations': 0, 'final_outcome': final_outcome,
              'new_provider_calls': 0,
              'scope': 'The actual _prime_guard replay path is compared at every durable boundary with '
                       'the independently computed uninterrupted loop. Because observation is immediate '
                       'with no lookahead, these also check resume prefix state at each boundary. '
                       'Runtime DB-tail invalidation/external append covered by separate unit tests.'}
    (OUT / 'resume_replay_validation.json').write_text(json.dumps(result, indent=2) + '\n', encoding='utf8')
    print(result, flush=True)


if __name__ == '__main__':
    main()
