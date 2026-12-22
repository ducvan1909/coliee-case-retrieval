"""Historical-input/mock prototype benchmark. No historical outcome is predicted."""
import argparse
from collections import Counter
from copy import deepcopy
import csv
from hashlib import sha256
from importlib.metadata import version
import json
from pathlib import Path
import re
import statistics
import subprocess
import sys
from time import perf_counter,process_time
import tracemalloc
from tokenizers import Tokenizer

HERE=Path(__file__).resolve().parent
ROOT=HERE.parents[2]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.cm4_q43_targeted_read.core import VERSION,execute,object_hash
from pipeline_v2.experiments.cm4_q43_targeted_read.tests.test_targeted_read import fixture
from pipeline_v2.reviews.cm4_quality_q3_1_1.measure import process_memory
from pipeline_v2.agent_harness.contracts import fingerprint


def dump(path,value):
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text(json.dumps(value,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')


def encode(value):return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode()


def remaining(target,covered):
    parts=[list(target)]
    for lo,hi in covered:parts=[[a,b] for x,y in parts for a,b in ((x,min(y,lo)),(max(x,hi),y)) if a<b]
    return parts


def csvread(path):
    with path.open(encoding='utf-8-sig',newline='') as file:return list(csv.DictReader(file))


def csvwrite(path,rows):
    with path.open('w',encoding='utf-8',newline='') as file:
        writer=csv.DictWriter(file,fieldnames=list(dict.fromkeys(k for r in rows for k in r)));writer.writeheader();writer.writerows(rows)


class PilotInputs:
    def __init__(self,root):
        self.root=root.resolve();self.hashes={}
        locked_raw=subprocess.check_output(['git','show','0d1d5b4:pipeline_v2/reviews/cm4_r32b3b_pilot_evaluation_20261221/LOCKED_OUTPUTS.json'],cwd=ROOT)
        assert sha256(locked_raw).hexdigest()=='878bc044b7eb1e62d4bad3be04308128f40ea60e6b28c53dabc1056a7f527004'
        self.locked=json.loads(locked_raw);manifest_raw=self.read(self.root/'MANIFEST.json')
        assert sha256(manifest_raw).hexdigest()==self.locked['manifest_sha256']
        self.manifest=json.loads(manifest_raw);self.sessions={s['session_id']:s for s in self.manifest['sessions']}

    def read(self,path):
        path=path.resolve()
        if not path.is_relative_to(self.root):raise ValueError('Foreign pilot path')
        raw=path.read_bytes();actual=sha256(raw).hexdigest()
        if str(path) in self.hashes and self.hashes[str(path)]!=actual:raise ValueError('Input changed')
        self.hashes[str(path)]=actual;return raw

    def request(self,session,attempt_id,kind):
        sid=session['session_id'];directory=self.root/'sessions'/sid;sealed=self.sessions[sid]
        mapped_raw=self.read(directory/'sources.json');assert sha256(mapped_raw).hexdigest()==sealed['files']['sources.json']
        mapped=json.loads(mapped_raw);base=self.root/'attempts'/attempt_id
        prepared=json.loads(self.read(base/'prepared.json'));admission=json.loads(self.read(base/'admission.json'))
        manifest=prepared['manifest'];payload=prepared['payload'];context=admission['cm_context']
        assert fingerprint(manifest)==admission['cm_manifest_sha256']
        assert sha256(encode(payload)).hexdigest()==manifest['payload_sha256']
        assert payload==json.loads(admission['payload']) and manifest['request_id']==admission['request_id']
        assert fingerprint(manifest['excerpts'])==manifest['excerpts_sha256']
        assert fingerprint(manifest['schema'])==manifest['schema_sha256']
        scope=dict(query_case_id=session['scope']['query_case_id'],need_id=context['need_id'],
            search_query_id=admission['cm_search_query_id'],candidate_case_id=context['candidate_id'],
            variant=session['variant'],session_id=sid,cutoff_seq=admission['seq'])
        assert scope['need_id']==session['scope']['need_id'] and scope['search_query_id']==session['scope']['search_query_id']
        sources={};files=[]
        for case in (scope['query_case_id'],scope['candidate_case_id']):
            source_path=directory/'sources'/mapped[case];raw=self.read(source_path)
            assert sha256(raw).hexdigest()==sealed['files']['sources/'+mapped[case]]
            sources[case]=raw;files.append(dict(case_id=case,path=str(source_path.relative_to(self.root)),sha256=sha256(raw).hexdigest()))
        canonical={r['ref']:r for r in manifest['excerpts']};aliases=manifest['wire_aliases'];old=[]
        for row in payload['excerpts']:
            original=canonical[aliases.get(row['ref'],row['ref'])]
            assert all(row[k]==original[k] for k in ('case_id','span_bytes','text'))
            raw=sources[row['case_id']];assert sha256(raw).hexdigest()==original['source_hash']
            assert raw[slice(*row['span_bytes'])]==row['text'].encode('utf-8')
            old.append(dict(ref=row['ref'],text=row['text'],role='query_case' if row['case_id']==scope['query_case_id'] else 'candidate_case',
                case_id=row['case_id'],source_hash=original['source_hash'],span_bytes=row['span_bytes']))
        source=dict(case_id=scope['query_case_id'],source_hash=sha256(sources[scope['query_case_id']]).hexdigest(),role='query_case')
        gate=context['source_gate_searches'][scope['need_id']]['paragraph']
        assert gate['case_id']==source['case_id'] and gate['source_hash']==source['source_hash']
        # A frozen gate can expose a partial excerpt plus its explicit parent
        # paragraph. Use that declared container only for supplementary context,
        # never as a new semantic citation target or a read permission.
        container=gate.get('paragraph_span_bytes',gate['span_bytes'])
        expression=r'\[see footnote\s+\d+\]' if kind=='footnote' else r'\[\d{4}\]\s*FCJ\s*No\s*\d+'
        choices={}
        for row in old:
            if row['role']!='query_case':continue
            for match in re.finditer(expression,row['text'],re.I):
                lo=row['span_bytes'][0]+len(row['text'][:match.start()].encode('utf-8'));hi=lo+len(match[0].encode('utf-8'))
                if container[0]<=lo<hi<=container[1]:choices.setdefault((lo,hi),[]).append((row['ref'],match[0]))
        if len(choices)!=1:raise ValueError('Historical marker is missing or ambiguous in frozen need paragraph')
        (lo,hi),anchors=next(iter(choices.items()));ref,text=anchors[0]
        tools={t['name']:t for t in payload['available_tools']};tool=tools.get('read_query_citation_context',{})
        offered=tool.get('parameters',{}).get('properties',{}).get('target_ref',{}).get('enum',[])
        grants=[];proofs=[]
        for target in offered:
            option=payload['m6']['reading_options'].get(target,{})
            if option.get('case_id')!=source['case_id'] or not isinstance(option.get('span_bytes'),list):continue
            grant=dict(id='frozen-offer:'+target,scope=deepcopy(scope),source=deepcopy(source),span_bytes=option['span_bytes'],
                tool='read_query_citation_context',target_ref=target,valid_from_seq=scope['cutoff_seq'],valid_through_seq=scope['cutoff_seq'])
            grants.append(grant);proofs.append(dict(grant_id=grant['id'],tool=grant['tool'],target_ref=target,
                span_bytes=option['span_bytes'],payload_sha256=manifest['payload_sha256'],
                classification='ACTUAL_FROZEN_TOOL_ENUM_INTERSECT_CURRENT_READING_OPTION',requested_span_not_authority=option.get('requested_span'),
                previously_delivered=option.get('previously_delivered'),currently_visible=option.get('currently_visible'),read_mode=option.get('read_mode')))
        request=dict(version=VERSION,scope=scope,source=source,need=dict(anchor_refs=list(dict.fromkeys(r for r,_ in anchors)),association='EXPLICIT'),
            marker=dict(kind=kind,span_bytes=[lo,hi],text=text,ref=ref),grants=grants,old_evidence=old,
            mock=dict(max_utf8_bytes=sum(len(r['text'].encode()) for r in old)+4096,drop_target=False,emit_receipt=True))
        expected=None
        if kind=='footnote':
            literal=b'<FRAGMENT_SUPPRESSED>  C.P.R.(3d) 225 at p. 229 [C.P.R.] (T.D.).'
            at=sources[source['case_id']].find(literal);assert at>=0
            expected=[at,at+len(literal)]
        metadata=dict(classification='HISTORICAL_INPUT_ISOLATED_MOCK_NOT_HISTORICAL_CONTINUATION',
            native_request_id=admission['request_id'],attempt_id=attempt_id,scope=scope,
            gate_anchor=gate,grant_proofs=proofs,original_payload_sha256=manifest['payload_sha256'],
            marker_association='FROZEN_DECLARED_PARAGRAPH_CONTAINER_ONLY_NOT_SEMANTIC_CITATION_BINDING',
            tokenizer_fingerprint=admission['cm_prompt_spec']['tokenizer_fingerprint'],
            expected_target=expected,expectation='MANUALLY_DECLARED_LITERAL_BENCHMARK_TARGET_NOT_GOLD')
        return request,sources,metadata,dict(root=str(self.root),files=files)

    def unchanged(self):return all(sha256(Path(path).read_bytes()).hexdigest()==value for path,value in self.hashes.items())


def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--pilot-root',type=Path,required=True)
    p.add_argument('--tokenizer-dir',type=Path,required=True);p.add_argument('--output',type=Path,default=HERE/'local/benchmark');args=p.parse_args()
    if not args.output.resolve().is_relative_to(HERE.resolve()) or args.output.exists():raise ValueError('Fresh output in report scope required')
    args.output.mkdir(parents=True);pilot=PilotInputs(args.pilot_root)
    first=pilot.manifest['sessions'][0];sid=first['session_id'];plan_raw=pilot.read(pilot.root/'sessions'/sid/'PLAN.json')
    assert sha256(plan_raw).hexdigest()==first['files']['PLAN.json'];profile=json.loads(plan_raw)['effective_controller']
    assets={name:sha256((args.tokenizer_dir/name).read_bytes()).hexdigest() for name in profile['assets']}
    assert assets==profile['assets'];tokenizer=Tokenizer.from_str((args.tokenizer_dir/'tokenizer.json').read_text(encoding='utf-8'));tokenizer.no_padding();tokenizer.no_truncation()
    tokenizer_fingerprint=fingerprint(dict(model=profile['model'],revision=profile['revision'],assets=assets,
        tokenizers=version('tokenizers'),jinja2=version('jinja2'),add_special_tokens=False,enable_thinking=False))
    count=lambda dto:len(tokenizer.encode(encode(dto).decode(),add_special_tokens=False).ids)
    q41=ROOT/'pipeline_v2/reviews/cm4_q41_citation_audit';decision_rows=csvread(q41/'DECISION_ROWS.csv')
    focus=[('024310.txt','064454.txt','footnote'),('024310.txt','092108.txt','footnote'),
        ('028250.txt','003821.txt','citation_introduction'),('028250.txt','004608.txt','citation_introduction'),('028250.txt','063754.txt','citation_introduction')]
    cases=[];matrix=[]
    for query,candidate,kind in focus:
        for variant in ('BASELINE','CONTEXT'):
            session=next(s for s in pilot.locked['sessions'] if s['scope']['query_case_id']==query and s['variant']==variant)
            name=query[:6]+'-'+candidate[:6]+'-'+variant
            state='OUTSIDE_SHORTLIST' if candidate not in session['shortlist'] else 'PENDING_NO_DECISION_SNAPSHOT' if candidate not in session['conclusions'] else 'CANONICAL_DECISION_SNAPSHOT'
            matrix.append(dict(case=name,query_case_id=query,candidate_case_id=candidate,variant=variant,state=state,verdict_changed=False))
            if state!='CANONICAL_DECISION_SNAPSHOT':continue
            row=next(r for r in decision_rows if r['session_id']==session['session_id'] and r['candidate_case_id']==candidate)
            attempt=json.loads(row['attempt_ids']);assert len(attempt)==1
            request,sources,meta,inventory=pilot.request(session,attempt[0],kind)
            assert meta['tokenizer_fingerprint']==tokenizer_fingerprint
            cases.append((name,request,sources,meta,inventory))
    # Independent synthetic controls; expected spans/behaviour never enter execute.
    base,sources=fixture();cases.append(('fixture-positive',base,sources,dict(classification='FIXTURE',expected_target=None),None))
    for name,change in [('no-permission','no_grants'),('drop-after-fit','drop'),('budget-short','budget')]:
        request,source=fixture()
        if change=='no_grants':request['grants']=[]
        if change=='drop':request['mock']['drop_target']=True
        if change=='budget':request['mock']['max_utf8_bytes']=1
        cases.append(('fixture-'+name,request,source,dict(classification='FIXTURE',expected_target=None),None))
    for name,text in [('duplicate','[1]\nSee [see footnote 1].\nFootnote\n1. First.\nFootnote\n1. Second.\n'),
        ('heading-only','[1]\nSee [see footnote 1].\nFootnote 1\n'),
        ('quoted-other-target','[1]\nSee [see footnote 1].\n“Quoted case:\nFootnote 1: Other note.\n”\n'),
        ('own-note-with-quote','[1]\nSee [see footnote 1].\nFootnote\n1. This note quotes “legal reasoning”.\n'),
        ('utf8','[1]\nÉlève [see footnote 1].\nFootnote\n1. Décision québécoise.\n')]:
        request,source=fixture(text);cases.append(('fixture-'+name,request,source,dict(classification='FIXTURE',expected_target=None,known_legitimate_abstention=name=='own-note-with-quote'),None))
    for name,kind,text,marker in [
        ('wrapped-introduction','citation_introduction','[27]\nJustice Smith of this Court explained in\n <FRAGMENT_SUPPRESSED> [2009] FCJ No 12:\nRule follows.','[2009] FCJ No 12'),
        ('antecedent','antecedent','[1]\nJustice Smith wrote:\nThe legal rule follows.','The legal rule follows.'),
        ('quoted-marker','footnote','[1]\nOther court said “Rule [see footnote 1]”.\nFootnote\n1. Own unrelated note.\n','[see footnote 1]')]:
        request,source=fixture(text,kind,marker);cases.append(('fixture-'+name,request,source,dict(classification='FIXTURE',expected_target=None),None))
    request,source=fixture();request['need']['association']='INFERRED'
    cases.append(('fixture-inferred-need',request,source,dict(classification='FIXTURE',expected_target=None),None))
    request,source=fixture('[1]\nJustice Other cites Case Two.','citation_introduction','Case Two');raw=source['001001.txt']
    request['source']=dict(case_id='001002.txt',role='candidate_case',source_hash=sha256(raw).hexdigest())
    request['old_evidence']=[{**request['old_evidence'][0],**request['source']}]
    request['grants'][0]['source']=deepcopy(request['source']);request['grants'][0]['tool']='read_passage_attribution'
    cases.append(('fixture-indirect-citation-context',deepcopy(request),{'001002.txt':raw},dict(classification='FIXTURE',expected_target=None),None))
    request['scope']['candidate_case_id']='001003.txt';request['source']['case_id']='001003.txt';request['old_evidence'][0]['case_id']='001003.txt'
    cases.append(('fixture-same-quote-other-case-no-right-transfer',request,{'001003.txt':raw},dict(classification='FIXTURE',expected_target=None),None))
    rows=[];timings=[]
    for name,request,sources,meta,inventory in cases:
        directory=args.output/name;directory.mkdir()
        dump(directory/'REQUEST.json',request)
        if inventory is None:
            inventory=dict(root=str(directory.resolve()),files=[])
            for case,raw in sources.items():
                (directory/case).write_bytes(raw);inventory['files'].append(dict(case_id=case,path=case,sha256=sha256(raw).hexdigest()))
        dump(directory/'SOURCES.json',inventory);dump(directory/'PROVENANCE.json',meta)
        samples=[]
        for _ in range(5):
            cpu,wall=process_time(),perf_counter();result=execute(request,sources)
            samples.append(dict(wall_seconds=perf_counter()-wall,cpu_seconds=process_time()-cpu))
        tracemalloc.start();execute(request,sources);_,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
        dump(directory/'RESULT.json',result)
        before=dict(excerpts=[{k:r[k] for k in ('ref','text')} for r in request['old_evidence']])
        after=result['model_payload'];old_texts={r['ref']:r['text'] for r in before['excerpts']}
        after_texts={r['ref']:r['text'] for r in after['excerpts']}
        lost=[ref for ref,text in old_texts.items() if after_texts.get(ref)!=text];assert not lost
        full_window=result['host_target']['actual_delivery_span'] if result['host_target'] else None
        targets=result['locator']['targets'];new_to_visible=[]
        covered=[r['span_bytes'] for r in request['old_evidence'] if r['case_id']==request['source']['case_id']]
        if result['stages']['SIMULATED_DELIVERED']:
            new_to_visible=remaining(full_window,covered)
        selected_proof=next((r for r in meta.get('grant_proofs',[]) if result.get('host_target') and r['grant_id']==result['host_target']['grant_id']),None)
        expected=meta.get('expected_target')
        correct=None if expected is None else result['locator']['status']=='FOUND' and any(a<=expected[0] and expected[1]<=b for a,b in targets)
        additional_bytes=sum(b-a for a,b in new_to_visible)
        target_bytes=sum(b-a for a,b in targets) if result['locator']['status']=='FOUND' else 0
        total_window_bytes=full_window[1]-full_window[0] if full_window else 0
        row=dict(case=name,classification=meta['classification'],query_case_id=request['scope']['query_case_id'],
            candidate_case_id=request['scope']['candidate_case_id'],variant=request['scope']['variant'],
            locator=result['locator']['status'],reason=result['locator']['reason'],authorized=result['stages']['AUTHORIZED'],
            fit=result['stages']['FITTED'],simulated_delivered=result['stages']['SIMULATED_DELIVERED'],cite=result['stages']['CITABLE'],
            targets=json.dumps(targets),actual_window=json.dumps(full_window),literal_target_check=correct,
            target_bytes=target_bytes,window_bytes=total_window_bytes,window_beyond_target_bytes=max(0,total_window_bytes-target_bytes),
            new_to_current_payload_bytes=additional_bytes,old_refs_lost=len(lost),
            previously_delivered_host_flag=selected_proof.get('previously_delivered') if selected_proof else None,
            evidence_novelty='KNOWN_REVISIT_BY_FROZEN_HOST_FLAG' if selected_proof and selected_proof.get('previously_delivered') is True else 'UNKNOWN_OR_PARTIAL;NOT_CURRENTLY_VISIBLE_IS_NOT_NEVER_READ',
            dto_tokens_before=count(before),dto_tokens_before_fit=count(dict(excerpts=before['excerpts']+([{'ref':'targeted_context','text':sources[request['source']['case_id']][slice(*full_window)].decode()}] if full_window else []))),
            dto_tokens_after_fit=count(after),delta_tokens_after_fit=count(after)-count(before),
            pinned_tokenizer=True,token_scope='SERIALIZED_EXCERPTS_DTO_NOT_FULL_PROVIDER_BODY',actual_runtime_fit='UNKNOWN',
            model_identity_decision_effect='UNKNOWN_NO_INFERENCE',known_legitimate_abstention=meta.get('known_legitimate_abstention',False))
        rows.append(row);timings.append(dict(case=name,samples=samples,median_wall_seconds=statistics.median(r['wall_seconds'] for r in samples),
            median_cpu_seconds=statistics.median(r['cpu_seconds'] for r in samples),peak_traced_python_bytes=peak))
    assert pilot.unchanged()
    rss,peak=process_memory();csvwrite(args.output/'BENCHMARK.csv',rows);csvwrite(args.output/'HISTORICAL_MATRIX.csv',matrix)
    dump(args.output/'TIMINGS.json',dict(cases=timings,process_rss_after_bytes=rss,process_peak_rss_bytes=peak,
        scope='5_API_REPEATS_INCLUDING_SOURCE_INDEX;SEPARATE_TRACEMALLOC_PASS;NO_NETWORK'))
    dump(args.output/'INPUT_HASHES.json',pilot.hashes)
    dump(args.output/'TOKENIZER.json',dict(tokenizer_fingerprint=tokenizer_fingerprint,assets=assets,model=profile['model'],revision=profile['revision'],
        tokenizers_version=version('tokenizers'),jinja2_version=version('jinja2'),
        scope='PINNED_TOKENIZER_ON_SERIALIZED_MODEL_DTO_ONLY',full_provider_body_tokens='UNKNOWN',runtime_fitter='UNKNOWN'))
    dump(args.output/'SUMMARY.json',dict(cases=len(rows),historical_input_mocks=sum(r['classification'].startswith('HISTORICAL') for r in rows),
        matrix_rows=len(matrix),locator_counts=dict(Counter(r['locator'] for r in rows)),all_old_refs_preserved=True,
        all_historical_literal_footnote_targets_found=all(r['literal_target_check'] is True for r in rows if r['literal_target_check'] is not None),
        known_recall_limit='OWN_FOOTNOTE_CONTAINING_QUOTE_MAY_ABSTAIN',source_unchanged=True,
        actual_runtime_fitter='UNKNOWN',pinned_tokenizer_available=True,provider_calls=0,new_model_decisions=0))
    accuracy=[]
    absent={'fixture-heading-only'}
    ambiguous={'fixture-duplicate','fixture-quoted-other-target','fixture-quoted-marker','fixture-inferred-need'}
    for row in rows:
        name=row['case'];expected='AMBIGUOUS_OR_UNPROVEN' if name in ambiguous else 'NO_BODY' if name in absent else 'TARGET_EXISTS'
        outcome='UNKNOWN_AS_REQUIRED' if expected!='TARGET_EXISTS' and row['locator']=='UNKNOWN' else 'FOUND_TARGET' if row['locator']=='FOUND' else 'MISSED_LEGITIMATE_TARGET'
        accuracy.append(dict(case=name,reference=expected,outcome=outcome,
            exact_historical_literal_check=row['literal_target_check'],semantic_identity='NOT_ANNOTATED_NOT_PREDICTED'))
    csvwrite(args.output/'LOCATOR_REFERENCE.csv',accuracy)
    dump(args.output/'ACCURACY_SUMMARY.json',dict(outcomes=dict(Counter(r['outcome'] for r in accuracy)),
        wrong_target_confirmed=sum(r['exact_historical_literal_check'] is False for r in accuracy),
        scope='DECLARED_FIXTURE_AND_TWO_LITERAL_HISTORICAL_TARGETS;NOT_COLIEE_ACCURACY'))
    print(json.dumps(dict(cases=len(rows),rows=rows[:2],source_unchanged=True)))


if __name__=='__main__':main()
