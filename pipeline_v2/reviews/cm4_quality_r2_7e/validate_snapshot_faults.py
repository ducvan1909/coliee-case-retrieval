"""Additional snapshot/ownership fault checks on disposable synthetic clones."""
import argparse,hashlib,json,tempfile
from pathlib import Path
from unittest.mock import patch
import sys
ROOT=Path(__file__).resolve().parents[3];sys.path.insert(0,str(ROOT))
from make_fixture import clone_fixture,write
from pipeline_v2.experiments.cm4_controlled_rerank import continuation as c
from pipeline_v2.experiments.cm4_controlled_rerank.contracts import read
from pipeline_v2.experiments.cm4_controlled_rerank.legacy_snapshot import file_inventory
from pipeline_v2.experiments.cm4_controlled_rerank.transport import MockTransport,RealTransport
from pipeline_v2.agent_harness.contracts import fingerprint

def repin_mock_capture(root):
    """Fault injection only. Never imports/reseals an operational capture."""
    bundle=read(root/'parent/bundle.json')
    assert bundle['mode']=='mock' and bundle['scorer']['function_id']=='MOCK_ONLY_NO_REMOTE_FUNCTION'
    capture=read(root/'capture.json');capture['files']=file_inventory(root/'parent');capture['parent_digest']=fingerprint(capture['files'])
    write(root/'capture.json',capture)
    policy=read(root/'policy.json');policy['capture_sha256']=hashlib.sha256((root/'capture.json').read_bytes()).hexdigest();policy['bundle_sha256']=hashlib.sha256((root/'parent/bundle.json').read_bytes()).hexdigest()
    write(root/'policy.json',policy)

def main():
    p=argparse.ArgumentParser();p.add_argument('--source-mock',type=Path,required=True);p.add_argument('--output',type=Path,required=True);a=p.parse_args()
    if a.output.exists():raise FileExistsError('Fresh result required')
    original=file_inventory(a.source_mock/'parent');results={}
    with tempfile.TemporaryDirectory(prefix='r27e-fault-') as d,patch.object(MockTransport,'submit',side_effect=AssertionError('submit forbidden')),patch.object(RealTransport,'submit',side_effect=AssertionError('real forbidden')):
        root=Path(d)
        for case in ('missing_wal','missing_receipt','forged_receipt_reanchored_files','null_lineage_reanchored_bundle'):
            target=clone_fixture(a.source_mock,root/case)
            if case=='missing_wal':
                path=next((target/'parent').rglob('*-wal'));assert path.resolve().is_relative_to((target/'parent').resolve());path.unlink()
            elif case=='missing_receipt':
                path=next((target/'parent/measurement/attempts').glob('*/raw_receipt.json'));assert path.resolve().is_relative_to((target/'parent').resolve());path.unlink()
            elif case=='forged_receipt_reanchored_files':
                path=next((target/'parent/measurement/attempts').glob('*/raw_receipt.json'));raw=read(path);raw['scores'][0]=.123456789;write(path,raw);repin_mock_capture(target)
            else:
                path=target/'parent/bundle.json';bundle=read(path);bundle['arms'][0].pop('admission_sha256');write(path,bundle);repin_mock_capture(target)
            try:c.load_context(target/'config_unknown.json')
            except ValueError as error:results[case]={'result':'PASS_REJECTED','reason':str(error),'new_submissions':0}
            else:raise AssertionError(case+' accepted')
        target=clone_fixture(a.source_mock,root/'ownership');child=target/'child'
        before=file_inventory(target/'parent')
        c.initialize(target/'config_unsent.json',child)
        # Lexically different path resolves to the SAME registered child.
        c.initialize(target/'config_unsent.json',child/'..'/'child')
        try:c.initialize(target/'config_unsent.json',target/'second_child')
        except ValueError as error:results['second_child_and_path_alias']={'result':'PASS_SINGLE_CANONICAL_CHILD','reason':str(error),'new_submissions':0}
        else:raise AssertionError('Second child accepted')
        assert file_inventory(target/'parent')==before
    assert file_inventory(a.source_mock/'parent')==original
    write(a.output,dict(classification='EXECUTED_SYNTHETIC_FAULTS',results=results,parent_source_unchanged=True,provider_calls=0))
    print(json.dumps({'cases':len(results),'all_rejected_or_single_child':True,'provider_calls':0}))
if __name__=='__main__':main()
