"""Reject stale or misbound audit matrices without modifying retained native evidence."""
import copy,importlib.util,json,time
from pathlib import Path
b=Path(__file__).parent;spec=importlib.util.spec_from_file_location('native_audit',b/'audit_native_lifecycle.py');module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
m=json.loads((b/'native_lifecycle/CONTINUED_MATRIX.json').read_text());root=Path(m['fixture_root']);rows=[]
for case in ('root','code','missing_row','row_head','conclusion_label'):
 v=copy.deepcopy(m)
 if case=='root':v['fixture_root']=str(root.with_name('r36b1-wrong-group'))
 if case=='code':v['code_pins']['native_worker.py']='0'*64
 if case=='missing_row':v['candidate_rows'].pop()
 if case=='row_head':v['candidate_rows'][0]['proof']['native_head']='0'*64
 if case=='conclusion_label':next(r for r in v['candidate_rows'] if r['status']=='CONCLUDED')['citation_relation']='incorrect-fixture-label'
 start=time.perf_counter()
 try:module.audit(root,v);raise AssertionError('Tampered matrix accepted: '+case)
 except ValueError as exc:rows.append(dict(case=case,status='PASS',rejection=str(exc),wall_seconds=time.perf_counter()-start))
(b/'AUDIT_NEGATIVE_TESTS.json').write_text(json.dumps(dict(status='PASS',read_only=True,checks=rows),indent=2)+'\n',encoding='utf8');print(json.dumps(rows,indent=2))
