"""SDK compatibility for the unchanged historical worker; no solver imports."""
import json
from pathlib import Path
import runpy
import sys


class KnownCall:
    """Expose an already persisted ID without hydrating a lazy Modal handle."""
    def __init__(self, original, call_id):
        self.original = original
        self.object_id = call_id

    def get(self, *args, **kwargs):
        return self.original.get(*args, **kwargs)

    def __getattr__(self, name):
        return getattr(self.original, name)


def main():
    import modal
    original = modal.FunctionCall.from_id

    def from_id(call_id, *args, **kwargs):
        return KnownCall(original(call_id, *args, **kwargs), call_id)

    # Only the SDK handle changes. The old worker validates and imports its own
    # exact bundle sources, spec, profile and ledger normally.
    modal.FunctionCall.from_id = staticmethod(from_id)
    try:
        spec_path = Path(sys.argv[sys.argv.index('--spec') + 1])
        root = Path(json.loads(spec_path.read_bytes())['data_root'])
        worker = root/'pipeline_v2/experiments/cm4_modal_runtime/worker.py'
        sys.argv[0] = str(worker)
        runpy.run_path(str(worker), run_name='__main__')
    finally:
        modal.FunctionCall.from_id = original


if __name__ == '__main__':
    main()
