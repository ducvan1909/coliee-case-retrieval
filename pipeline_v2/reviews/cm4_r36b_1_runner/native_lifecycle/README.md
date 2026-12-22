# Native evidence lineage

LIFECYCLE_MATRIX.json is the original interrupted driver checkpoint. It retains the original 30-round allowance and a STARTED command from orchestration interruption. Its command did not admit a seventh request: the continuation checked all six existing attempts were COMMITTED and no worker process remained.

CONTINUED_MATRIX.json is the final canonical matrix after continuation through the public CLI on the same retained fixture. It preserves the original command history, annotates the interrupted command, and records the bounded validation allowance of three rounds total. Every request is new and registry-bound; no original request is replayed. Original command output files are unchanged. The allowance tests native open/conclude/next-candidate transitions and does not imply workflow terminal.

continue_primary.py is the exact one-time continuation harness, bound to this evidence root and six committed starting attempts. It is not a general resume command and should not be rerun. Reproduce from a fresh root using the public lifecycle_probe CLI; use only public resume for reconciliation of an interrupted existing fixture after inspecting durable state.
