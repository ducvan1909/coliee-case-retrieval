"""Q2.2 host-only development benchmark and offline extraction.

No AG reference set, gold, inference, campaign or runtime payload is read.
JSON output is private host metadata, not a model DTO.
"""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
from pathlib import Path
import sys
from time import perf_counter, process_time
import tracemalloc
from unittest.mock import patch

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0,str(ROOT))
from pipeline_v2.experiments.context_manager_v2 import case_identity_profile as identity
from pipeline_v2.experiments.context_manager_v2.whole_case_source_index import build_index


def encode(value):
    return json.dumps(value,ensure_ascii=False,sort_keys=True,separators=(',',':')).encode('utf-8')


def fixtures():
    return [
        ('910001.txt','query case','en-labelled',
         'Federal Court\r\nCase name: River v. Canada\r\nDecision date: May 4, 2020\r\n'
         'Judges: Martin J.; Lee J.\r\nNeutral citation: 2020 FC 123\r\n'
         'Reporter citation: [2020] 2 F.C.R. 99\r\n[1]\r\n'
         'The officer decided on December 1, 2018. Counsel cited Old v. State, 2001 SCC 7.\r\n'),
        ('910002.txt','candidate case','fr-labelled',
         'Cour fédérale\r\nIntitulé: Rivière c. Canada\r\nDate du jugement: 4 mai 2020\r\n'
         'Juges: Martin et Leclerc\r\nRéférence neutre: 2020 CF 123\r\n[1]\r\n'
         'Le demandeur cite une décision ancienne du 2 juin 2001.\r\n'),
        ('910003.txt','query case','bilingual',
         'Federal Court\r\nCour fédérale\r\nDecision date: May 4, 2020\r\n'
         'Date du jugement: 4 mai 2020\r\nCase name: River v. Canada\r\n'
         'Intitulé: Rivière c. Canada\r\n[1]\r\nMotifs et reasons.\r\n'),
        ('910004.txt','candidate case','conflicting-dates',
         'Federal Court\r\nDecision date: May 4, 2020\r\n'
         'Decision date: May 5, 2020\r\nJudges: Martin J.\r\nJudges: Lee J.\r\n'
         '[1]\r\nNo conflict is resolved automatically.\r\n'),
        ('910005.txt','query case','field-suppression',
         'Federal Court\r\nCase name: <FRAGMENT_SUPPRESSED>\r\n'
         'Decision date: <DATE_SUPPRESSED>\r\n[1]\r\n'
         'Counsel quoted a decision dated January 1, 1999.\r\n'),
        ('910006.txt','candidate case','hearing-administrative-only',
         'Federal Court\r\nHearing date: January 2, 2020\r\n'
         'Administrative decision date: December 1, 2018\r\n[1]\r\n'
         'The application challenges the officer decision.\r\n'),
        ('910007.txt','query case','quoted-header-trap',
         'Federal Court\r\n“\r\nDecision date: May 4, 2001\r\n'
         'Court: Supreme Court of Canada\r\nCase name: Third v. State\r\n”\r\n'
         '[1]\r\nThe parties dispute the effect of this quotation.\r\n'
         'Footnote\r\n1. An earlier authority decided in 1999.\r\nSigned: Martin\r\n'),
        ('910008.txt','candidate case','empty',''),
        ('910009.txt','query case','appealed-source-header',
         'Federal Court\r\nOn appeal from the Federal Court of Appeal\r\n'
         'Date of judgment: June 2, 2007\r\n[1]\r\nReasons in the current case.\r\n'),
        ('910010.txt','candidate case','unlabelled-date-punctuation',
         'Federal Court\r\nNovember 10, 2010.\r\n[1]\r\nBody reasoning.\r\n'),
        ('910011.txt','query case','statute-style-trap',
         'Federal Court\r\n'
         'Immigration Act, R.S.C. 1985, c. I-2 <FRAGMENT_SUPPRESSED>\r\n[1]\r\nBody.\r\n'),
    ]


def measured(function):
    tracemalloc.start(); cpu,wall=process_time(),perf_counter()
    result=function()
    cpu_ms,wall_ms=(process_time()-cpu)*1000,(perf_counter()-wall)*1000
    retained,peak=tracemalloc.get_traced_memory();tracemalloc.stop()
    return result,dict(cpu_ms=cpu_ms,wall_ms=wall_ms,retained_python_bytes=retained,peak_python_bytes=peak)


def known_sources(main_root):
    with (ROOT/'pipeline_v2/reviews/cm4_quality_q1/ROUTING.csv').open(encoding='utf-8') as stream:
        routing=list(csv.DictReader(stream))
    result=[]
    for case_id,role in [('024310.txt','query case'),('053591.txt','query case'),
                         ('030760.txt','candidate case'),('086229.txt','candidate case')]:
        if role=='query case':
            row=next(r for r in routing if r['cohort']=='E1_'+case_id[:-4] and r['mode']=='assessment')
        else:
            row=next(r for r in routing if r['candidate_case']==case_id and r['mode']=='assessment')
        manifest_path=Path(row['source_manifest']); path=main_root/'data/task1_train_files_2026/cases'/case_id
        if not path.exists() or not manifest_path.exists():
            result.append(dict(case_id=case_id,source_role=role,missing=True,path=str(path)));continue
        manifest=json.loads(manifest_path.read_bytes())
        binding=manifest['context']['passage_session']['review_evidence']['binding']
        expected=binding['query_source_hash' if role=='query case' else 'candidate_source_hash']
        raw=path.read_bytes()
        if sha256(raw).hexdigest()!=expected:raise ValueError('Known historical source hash mismatch')
        result.append(dict(case_id=case_id,source_role=role,label='known-historical',raw=raw,
            expected_hash=expected,source_version='historical-content-v1:'+expected,
            provenance=dict(source_path=str(path),manifest_path=str(manifest_path),
                manifest_sha256=sha256(manifest_path.read_bytes()).hexdigest(),request_id=row['request_id'])))
    return result


def benchmark(args):
    module_path=Path(identity.__file__); module_hash=sha256(module_path.read_bytes()).hexdigest()
    sources=[]
    for case_id,role,label,text in fixtures():
        raw=text.encode('utf-8');sources.append(dict(case_id=case_id,source_role=role,label=label,
            raw=raw,expected_hash=sha256(raw).hexdigest(),source_version='development-fixture-v1',provenance=dict(kind='fixture')))
    sources.extend(known_sources(args.main_root))
    rows,results,missing=[],[],[]
    for source in sources:
        if source.get('missing'):missing.append(source);continue
        arguments=(source['case_id'],source['source_role'],source['source_version'],source['expected_hash'],source['raw'])
        fresh,fresh_cost=measured(lambda:identity.build_profile(*arguments))
        index,index_cost=measured(lambda:build_index(source['case_id'],source['source_version'],source['expected_hash'],source['raw']))
        with patch.object(identity,'build_index',side_effect=AssertionError('Reused index must not rebuild')):
            reused,reused_cost=measured(lambda:identity.build_profile(*arguments,index=index))
        assert fresh.to_dict()==reused.to_dict()
        _,validation_cost=measured(lambda:identity.validate_profile(reused,source['raw'],
            expected_role=source['source_role'],expected_version=source['source_version'],
            expected_case_id=source['case_id'],expected_hash=source['expected_hash']))
        for field in reused.fields:
            for value in field.values:
                assert identity.resolve_ref(reused,value.ref,source['raw'])==value.raw_text
            rows.append(dict(case_id=source['case_id'],source_role=source['source_role'],label=source['label'],
                field=field.name,status=field.status,check_level=field.check_level,value_count=len(field.values),
                values=' | '.join(v.value for v in field.values)))
        results.append(dict(case_id=source['case_id'],source_role=source['source_role'],label=source['label'],
            source_bytes=len(source['raw']),source_hash=source['expected_hash'],source_version=source['source_version'],
            fresh_including_index=fresh_cost,index_build=index_cost,reused_index_profile=reused_cost,
            validation=validation_cost,index_json_bytes=len(encode(index.to_dict())),
            profile_json_bytes=len(encode(reused.to_dict())),profile_sha256=sha256(encode(reused.to_dict())).hexdigest(),
            fields=reused.to_dict()['fields'],provenance=source['provenance']))
    assert sha256(module_path.read_bytes()).hexdigest()==module_hash
    output=dict(profile_version=identity.PROFILE_VERSION,extractor_version=identity.EXTRACTOR_VERSION,
        extractor_source_sha256=module_hash,sources=results,missing=missing,remote_calls=0,
        note='Host-only development fixtures and previously known historical raw. No AG reference labels or independent precision. Fresh builds one index; reuse builds none. Timings include tracemalloc overhead.')
    args.output.mkdir(parents=True,exist_ok=True)
    (args.output/'BENCHMARK.json').write_text(json.dumps(output,ensure_ascii=False,indent=2),encoding='utf-8')
    with (args.output/'FIELDS.csv').open('w',encoding='utf-8',newline='') as stream:
        writer=csv.DictWriter(stream,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    print(json.dumps(dict(sources=len(results),missing=missing,field_statuses=dict(Counter(r['status'] for r in rows)),
        extractor_source_sha256=module_hash),ensure_ascii=False,indent=2))


def single(args):
    required=(args.case_id,args.source_role,args.source_version,args.expected_hash)
    if not all(required):raise ValueError('Single-source mode requires case-id/source-role/source-version/expected-hash')
    raw=args.source.read_bytes()
    profile=identity.build_profile(*required,raw)
    identity.validate_profile(profile,raw,expected_case_id=args.case_id,expected_role=args.source_role,
        expected_version=args.source_version,expected_hash=args.expected_hash)
    destination=args.output/'HOST_PROFILE.json';destination.parent.mkdir(parents=True,exist_ok=True)
    destination.write_text(json.dumps(profile.to_dict(),ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(host_profile=str(destination),profile_version=profile.profile_version,
        extractor_version=profile.extractor_version,source_hash=profile.source_hash)))


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--main-root',type=Path,default=Path('E:/Git/coliee-case-retrieval'))
    parser.add_argument('--output',type=Path,default=Path(__file__).parent)
    parser.add_argument('--source',type=Path)
    parser.add_argument('--case-id');parser.add_argument('--source-role',choices=('query case','candidate case'))
    parser.add_argument('--source-version');parser.add_argument('--expected-hash')
    args=parser.parse_args()
    single(args) if args.source else benchmark(args)
