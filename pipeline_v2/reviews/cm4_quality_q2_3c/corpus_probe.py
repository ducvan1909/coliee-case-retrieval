"""Read-only, hash-pinned rerun of four historical corpus tests; no copies/edits."""
import argparse
from contextlib import redirect_stdout
from hashlib import sha256
import importlib
from io import StringIO
import json
from pathlib import Path
import subprocess
import sys
import types
import unittest
from unittest.mock import patch

HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];sys.path.insert(0,str(ROOT))
BASE='5bcc30c8adf4070f0f5e7729fdef32bb1af0dbb8'
PINS={
 '011064.txt':('acc4dab89c16fb76a87fedcb4e62d2581a38f408bb96857ad1b025cfdeea5887',23173),
 '070847.txt':('879def1bfa580dd62724a986d9594614b8d0b2709c05b16f923ad2654088af52',31228),
 '021095.txt':('a2d761afdaad90294cd8cc595dee8c3d2229902c8b0b0570beea04b6be2da3bf',48635),
}
METHODS=('test_aqua_gem_body_quote_is_not_offered_as_candidate_identity',
 'test_prothonotary_opening_is_offered_for_identity_check',
 'test_permit_only_dispatches_the_real_multiline_source_and_scoped_citation',
 'test_real_heading_cannot_search_and_negative_covers_only_the_selected_item')


def baseline_modules():
    package='pipeline_v2.experiments.context_manager_v2';parent=importlib.import_module(package);hashes={}
    for name in ('prompt_profiles','model_view','case_profile_projection','engine'):
        path='pipeline_v2/experiments/context_manager_v2/'+name+'.py'
        raw=subprocess.check_output(['git','show',BASE+':'+path],cwd=ROOT)
        module=types.ModuleType(package+'.'+name);module.__file__=str(ROOT/path);module.__package__=package
        sys.modules[module.__name__]=module;setattr(parent,name,module)
        exec(compile(raw,str(ROOT/path),'exec'),module.__dict__);hashes[path]=sha256(raw).hexdigest()
    return hashes


def run(main_root, baseline=False):
    hashes=baseline_modules() if baseline else {}
    manifest=main_root/'pipeline_v2/artifacts/m3_full_train_20261108_v1/manifest.json'
    manifest_sha=sha256(manifest.read_bytes()).hexdigest()
    assert manifest_sha=='7bdf2bb5dda4b324147f5332f4c4a0ed95b15a953b2d3c40fe9f184ca74d45b0'
    paths={};proof=[]
    for cid,(digest,size) in PINS.items():
        path=main_root/'data/task1_train_files_2026/cases'/cid;raw=path.read_bytes()
        assert len(raw)==size and sha256(raw).hexdigest()==digest
        relative='data/task1_train_files_2026/cases/'+cid
        paths[relative]=path;paths[(ROOT/relative).as_posix()]=path
        proof.append(dict(case_id=cid,source_path=str(path),source_sha256=digest,bytes=size,match=True))
    from pipeline_v2.experiments.context_manager_v2.tests.test_passage_review import PassageReviewTests
    exists,read=Path.exists,Path.read_bytes
    def mapped_exists(path):
        target=paths.get(path.as_posix());return exists(target) if target is not None else exists(path)
    def mapped_read(path):
        target=paths.get(path.as_posix());return read(target) if target is not None else read(path)
    results=[]
    with patch.object(Path,'exists',mapped_exists),patch.object(Path,'read_bytes',mapped_read):
        for method in METHODS:
            stream=StringIO()
            with redirect_stdout(stream):
                result=unittest.TextTestRunner(stream=stream,verbosity=0).run(unittest.TestSuite([PassageReviewTests(method)]))
            results.append(dict(test=method,run=result.testsRun,passed=result.wasSuccessful(),skipped=len(result.skipped),
                failures=len(result.failures),errors=len(result.errors),
                error_tail=[trace.strip().splitlines()[-1] for _,trace in result.errors+result.failures]))
    return dict(base=BASE,variant='BASE' if baseline else 'CURRENT',base_module_sha256=hashes,
        inventory_manifest=str(manifest),manifest_sha256=manifest_sha,source_proof=proof,tests=results,
        source_copies=0,test_modifications=0,provider_calls=0)


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--main-root',required=True,type=Path)
    ap.add_argument('--worker',choices=('BASE','CURRENT'));args=ap.parse_args()
    if args.worker:
        print(json.dumps(run(args.main_root,args.worker=='BASE')));return
    rows=[]
    for mode in ('BASE','CURRENT'):
        raw=subprocess.check_output([sys.executable,'-B',str(Path(__file__).resolve()),'--main-root',str(args.main_root),'--worker',mode],cwd=ROOT)
        rows.append(json.loads(raw))
    result=dict(probes=rows,same_results=rows[0]['tests']==rows[1]['tests'],
        note='Historical failures remain visible; three passes do not turn the fourth historical error into PASS.')
    (HERE/'CORPUS_TESTS.json').write_text(json.dumps(result,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(same_results=result['same_results'],tests=rows[1]['tests'])))


if __name__=='__main__':main()
