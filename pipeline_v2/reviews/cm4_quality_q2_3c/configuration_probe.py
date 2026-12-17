"""Real CLI/parser + strict entry config probes on synthetic roots; no prepare."""
from contextlib import redirect_stdout,redirect_stderr
from copy import deepcopy
import csv
from io import StringIO
import json
from pathlib import Path
import sys
from tempfile import TemporaryDirectory
from unittest.mock import patch
HERE=Path(__file__).resolve().parent;ROOT=HERE.parents[2];sys.path.insert(0,str(ROOT))
from pipeline_v2 import run as cli
from pipeline_v2.experiments.cm4_local_runtime import plan,train_run
from pipeline_v2.experiments.context_manager_v2.case_profile_projection import VERSION


def writecsv(path,rows):
    with path.open('w',encoding='utf-8',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(rows[0]),lineterminator='\n');w.writeheader();w.writerows(rows)


def entry_for(mode='MISSING'):
    value=json.loads((ROOT/plan.RECOVERY_ENTRY).read_text(encoding='utf-8'))
    if mode!='MISSING':value['compact_case_profile']={'version':VERSION,'mode':mode}
    return value


def main():
    cases=[('missing',entry_for(),True),('off',entry_for('OFF'),True),('core',entry_for('CORE'),True),('judges',entry_for('CORE_WITH_JUDGES'),True)]
    for name,option in (
        ('null',None),('string','CORE'),('list',['CORE']),('bad_mode',{'version':VERSION,'mode':'ON'}),
        ('bad_version',{'version':'future','mode':'CORE'}),('boolean_mode',{'version':VERSION,'mode':True}),
        ('extra_key',{'version':VERSION,'mode':'CORE','private':'MUST_NOT_ACTIVATE'}),('missing_version',{'mode':'CORE'})):
        value=entry_for();value['compact_case_profile']=option;cases.append((name,value,False))
    survey=json.loads((ROOT/plan.INTEGRITY_ENTRY).read_text(encoding='utf-8'))
    survey['compact_case_profile']={'version':VERSION,'mode':'CORE'};cases.append(('unsupported_survey_only',survey,False))
    rows=[]
    for name,value,expected in cases:
        with TemporaryDirectory(prefix='q23c-config-only-') as directory:
            root=Path(directory);(root/'entry.json').write_text(json.dumps(value),encoding='utf-8')
            try:
                with patch.dict('os.environ',{'COMPACT_CASE_PROFILE_MODE':'CORE_WITH_JUDGES'},clear=False):
                    loaded=plan._entry(root,'entry.json')
                accepted=True;option=plan.profile_option(loaded);error=None
            except Exception as exc:
                accepted=False;option=None;error=type(exc).__name__
            assert accepted==expected,(name,accepted,error)
            rows.append(dict(case=name,expected_accepted=expected,actual_accepted=accepted,
                effective_mode=option['mode'] if option else 'OFF' if accepted else 'N/A',
                effective_version=option['version'] if option else VERSION if accepted else 'N/A',
                canonical_option_key=accepted and 'compact_case_profile' in loaded,error_class=error or '',
                helper_calls=0,campaign_prepares=0))
    cli_rows=[]
    for mode in ('MISSING','OFF','CORE','CORE_WITH_JUDGES'):
        with TemporaryDirectory(prefix='q23c-parser-only-') as directory:
            root=Path(directory);(root/'entry.json').write_text(json.dumps(entry_for(mode)),encoding='utf-8')
            seen=[]
            def no_operation(received_root,**kwargs):
                assert Path(received_root)==root and kwargs['config']=='entry.json'
                loaded=plan._entry(root,kwargs['config']);seen.append(plan.profile_option(loaded))
                return {'status':'SYNTHETIC_PARSER_VALIDATION','provider_calls':0}
            with patch.object(train_run,'train',side_effect=no_operation),redirect_stdout(StringIO()):
                result=cli.main(['train','--root',str(root),'--config','entry.json','--query','123456.txt','--name','fixture-only','--dry-run'])
            assert result==0 and len(seen)==1
            cli_rows.append(dict(requested=mode,effective=seen[0]['mode'] if seen[0] else 'OFF',parser_dispatches=1,
                actual_train_operation_called=False,campaign_prepares=0,classification='REAL_PARSER_AND_ENTRY_SCHEMA_MOCKED_OPERATION'))
    writecsv(HERE/'CONFIG_COMPATIBILITY.csv',rows)
    (HERE/'CLI_PROBES.json').write_text(json.dumps(cli_rows,indent=2)+'\n',encoding='utf-8')
    print(json.dumps(dict(config_cases=len(rows),cli_cases=len(cli_rows),all_expected=True,campaign_prepares=0)))


if __name__=='__main__':main()
