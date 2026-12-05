"""Read-only sealed-package checks plus current source pins; no provider calls."""
from hashlib import sha256
import json
from pathlib import Path
import socket
from unittest.mock import patch

from pipeline_v2.experiments.cm4_modal_runtime.handoff_prepare import inspect_package
from pipeline_v2.experiments.cm4_modal_runtime.source_closure import source_closure

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def digest(path):return sha256(path.read_bytes()).hexdigest()


def main():
    with patch.object(socket.socket,'connect',side_effect=AssertionError('No network')),patch.object(
            socket.socket,'connect_ex',side_effect=AssertionError('No network')):
        old=json.loads((ROOT/'pipeline_v2/reviews/cm4_provider_pins_20261203/protected-execution-before.json').read_bytes())
        changed=[name for name,pin in old.items()if not(ROOT/name).is_file()or digest(ROOT/name)!=pin]
        assert not changed,changed
        campaign=json.loads((ROOT/'cache/cm4-completion/f8882edef50de77ef682867e.json').read_bytes())
        packages=[]
        for row in campaign['packages']:
            package=ROOT/row['package']
            plan=inspect_package(package,root=ROOT,require_worktree=False)
            assert digest(package/'plan.json')==row['plan_sha256']
            assert plan['bundle_id']==row['bundle_id']
            rejected=False
            try:inspect_package(package,root=ROOT,require_worktree=True)
            except ValueError as exc:
                assert 'Working code/config changed' in str(exc),str(exc)
                rejected=True
            assert rejected,'Old package cannot authorize execution of changed code'
            packages.append({'path':row['package'],'plan_sha256':row['plan_sha256'],
                             'sealed_collect_inspection':'PASS','changed_worktree_execution':'REJECTED'})
        closure=source_closure(ROOT)
        helper='pipeline_v2/experiments/context_manager_v2/input_compaction.py'
        assert helper in closure,'New compaction helper missing from active closure'
        pins={name:digest(ROOT/name)for name in sorted(closure)}
        result={'status':'PASS','provider_requests':0,'old_execution_receipts_preserved':len(old),
                'changed_receipts':changed,'old_packages':packages,'active_source_count':len(pins),
                'active_source_sha256':pins,'old_run_grants_reset':False}
        (OUT/'integrity.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
        print(json.dumps({k:v for k,v in result.items()if k!='active_source_sha256'},indent=2))


if __name__=='__main__':main()
