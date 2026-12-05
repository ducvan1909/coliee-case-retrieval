"""AG-only read-only terminal proof and pinned V1gen272 download, no resume."""
import argparse
from dataclasses import replace
import json
from pathlib import Path
import shutil

from pipeline_v2.experiments.cm4_modal_runtime.bundle import safe_relative,write_once
from pipeline_v2.reviews.cm4_account_submission_unknown_20261130 import export_checkpoint as exporter
from pipeline_v2.reviews.cm4_account_submission_unknown_20261130.quickcollect import flatten_graph
from pipeline_v2.reviews.cm4_checkpoint_failure_diagnostics_20261130.seed_export import load_inventory,seed

ROOT=Path(__file__).resolve().parents[3]
DIRECTORY=Path(__file__).resolve().parent
OUTPUT=ROOT/'cache/g272'
OLD_PARTIAL=ROOT/'cache/cm4-gen272-evidence-20261130/checkpoint'
SOURCE=replace(exporter.SOURCE,run_id='cpu-pre-effect-20261130-01',cpu_call_id='fc-01M8NZKJ9X62A5AVXFSWJPQEBH',
    generation=272,generation_sha256='9038e29d47d93866b277ad6ba9ae31b1b9c460b7612d9cb2ab606791e05f7b11',
    bundle_sha256='c80a9a091efc3d15d0c695c95db091343a3827feb5fa0e627d9fc95201dcf6f6',files=7046,bytes=2010031338)


def terminal_proof(graph):
    rows=flatten_graph(graph)
    if (not rows or len([r for r in rows if r['parent_input_id']is None])!=1
            or rows[0]['function_call_id']!=SOURCE.cpu_call_id
            or rows[0]['input_id']!='in-01M8NZKJBB1RTYZ8GZR4KMVTK5'
            or any(r['status']not in ('SUCCESS','FAILURE','TERMINATED')for r in rows)):
        raise ValueError('Source terminal proof unavailable or differs; preserve grants, do not resend')
    return rows


def path_preflight(output=None):
    """Validate the whole inventory against Win32 limits before local writes/RPC."""
    output=OUTPUT if output is None else Path(output)
    _,meta,_=load_inventory(DIRECTORY/'source-metadata','selected',SOURCE.generation_sha256)
    max_file=max_directory=0
    def units(path):return len(str(path).encode('utf-16-le'))//2
    root=output.resolve()
    for name in meta['files']:
        # Seed/export independently enforce containment and symlink checks.
        # This preflight only needs lexical lengths, avoiding thousands of IOs.
        target=root/'restored'/safe_relative(name)
        size=units(target);max_file=max(max_file,size)
        if size>=260:raise ValueError('Export file path exceeds Win32 MAX_PATH; use the prescribed short output root')
        for parent in target.parents:
            size=units(parent);max_directory=max(max_directory,size)
            if size>=248:raise ValueError('Export directory path exceeds Win32 creation limit; use the prescribed short output root')
            if parent==root:break
    return {'files':len(meta['files']),'max_file_path_units':max_file,
        'max_directory_path_units':max_directory,'output':str(root)}


def prefill():
    # All reusable bytes are verified before copying; no hardlinks/sourcewrites.
    path_preflight()
    if shutil.disk_usage(ROOT).free < SOURCE.bytes + 128*1024*1024:
        raise ValueError('Insufficient free space for full export plus margin; preserve existing evidence')
    candidates=[(OLD_PARTIAL,'restored',SOURCE.generation_sha256)]if OLD_PARTIAL.exists()else[]
    candidates.extend([
        (ROOT/'cache/cm4-account-unknown-gen88-20261130','restored',exporter.SOURCE.generation_sha256),
        (ROOT/'cache/cm4-account-source-gen300-20261130','restored',
            'b7db2c39817b0a20aed6b31fe720ac5af50b445061e600a2957cd0901dd52014')])
    return seed(OUTPUT,DIRECTORY/'source-metadata',candidates,
        target_sha=SOURCE.generation_sha256,generation=SOURCE.generation)


def export():
    path_preflight()
    profile=exporter.require_source_profile()
    import modal
    exporter.require_source_identity(profile,modal.Workspace.from_context().hydrate().name,
        modal.environments.Environment.from_name('main').hydrate().name)
    rows=terminal_proof(modal.FunctionCall.from_id(SOURCE.cpu_call_id).get_call_graph())
    proof=OUTPUT/'terminal.json';value={'status':'SOURCE_CALL_TERMINAL_NO_RESEND','source_call_id':SOURCE.cpu_call_id,
        'rows':rows,'source_generation_sha256':SOURCE.generation_sha256,'owner_grants_mutated':False,'new_model_calls':0}
    if proof.exists():
        old=json.loads(proof.read_bytes())
        if old!=value:raise ValueError('Terminal proof changed; preserve old evidence')
    else:write_once(proof,value)
    return exporter.export_checkpoint(OUTPUT,modal.Volume.from_name(exporter.VOLUME,environment_name='main'),
        resume=True,source=SOURCE,reported_last_request={'request_id':'b1e586d976e5e40ab5be7fbe5143e3b4d8ddf0a64985eb57dd8cfa51fe556885',
            'call_id':'fc-01M8PABZ8C69DVHGG58JRVC8BJ','state':'AG-reported returned/dispatched; pending source DB audit',
            'provider_usage':None,'resend_authorized':False,'actual_generation_format':'V1_full_snapshot_not_delta'})


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('command',choices=['prefill','export'])
    args=parser.parse_args();print(json.dumps(globals()[args.command](),ensure_ascii=False,indent=2))
