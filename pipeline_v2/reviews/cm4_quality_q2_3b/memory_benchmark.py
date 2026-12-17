"""One fresh process/transport per mode; separate native RAM from long matrix lifetime."""
import argparse
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory
import tracemalloc
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];sys.path.insert(0,str(ROOT))
from pipeline_v2.reviews.cm4_quality_q2_3b.benchmark import ram
from pipeline_v2.reviews.cm4_quality_q2_3b.engine_fixture import make_engine,open_review
from pipeline_v2.reviews.cm4_quality_q2_3b.fixture_transport import transport,provider_body
from pipeline_v2.experiments.context_manager_v2.prompt_profiles import InputPolicy


def main():
    ap=argparse.ArgumentParser(description=__doc__);ap.add_argument('--main-root',type=Path,required=True)
    ap.add_argument('--worker',choices=('OFF','CORE','CORE_WITH_JUDGES'));args=ap.parse_args()
    if args.worker:
        with TemporaryDirectory(prefix='q23b-isolated-ram-') as directory:
            start,_=ram();engine,tools,_=make_engine(directory,mode=args.worker);open_review(engine,tools)
            local=transport(directory,args.main_root)
            engine.input_policy=InputPolicy(local,instruction_profile='phase_instructions_v1',decision_contract='citation_v1',citation_prompt_version='citation_v2')
            engine.prepare(admit=False)
            before,_=ram();tracemalloc.start();prepared=engine.prepare(admit=False)
            peak=tracemalloc.get_traced_memory()[1];tracemalloc.stop();provider_body(prepared,local)
            after,maximum=ram()
            print(json.dumps(dict(mode=args.worker,process_start_bytes=start,working_set_after_setup=before,
                working_set_after_prepare_serialize=after,process_lifetime_peak_bytes=maximum,prepare_python_peak_bytes=peak,
                scope='Fresh child process, one Engine and one local tokenizer/transport; separate memory pass',provider_requests=0)))
        return
    rows=[]
    for mode in ('OFF','CORE','CORE_WITH_JUDGES'):
        raw=subprocess.check_output([sys.executable,'-B',str(Path(__file__).resolve()),'--main-root',str(args.main_root),'--worker',mode],cwd=ROOT)
        rows.append(json.loads(raw))
    (HERE/'MEMORY_ISOLATED.json').write_text(json.dumps(rows,indent=2)+'\n',encoding='utf-8');print(json.dumps(rows))


if __name__=='__main__':main()
