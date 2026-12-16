"""Read-only region access experiment; never an alternative Case Profile extractor.

Selection takes only a verified whole-source index. Annotation scoring is a
separate, later operation. No value is promoted into a profile by this script.
"""
from hashlib import sha256
from pathlib import Path
import re
import sys
from time import perf_counter, process_time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.context_manager_v2.whole_case_source_index import build_index
from pipeline_v2.experiments.context_manager_v2 import case_identity_profile as identity

EXPECTED_EXTRACTOR_SHA256 = '67716af5260140ab17b4782c000fe115b902e0fb60c1a7159fa1797540da4b24'
# Audit mirror of frozen Q2.2 scope stop, not a value extraction policy.
HEADER_STOP = re.compile(r'(?im)^\s*(?:Footnotes?|Notes de bas de page|Summary|Sommaire|Statutes Noticed|Lois citées|Reasons|Motifs|Background|Facts|The applicant|Le demandeur|Counsel|(?:On )?Appeal from|En appel de|Appel de|The court (?:follows|cites|relies)|Decision under review|Décision attaquée|Quoted decision|Cited decision|Party submissions|\[\d+\])\b')
POLICIES = ('header','header_first','header_body','header_ending','header_footnote','combined')


def extractor_digest():
    return sha256(Path(identity.__file__).read_bytes()).hexdigest()


def union_spans(spans):
    result=[]
    for start,end in sorted(tuple(s) for s in spans):
        if start>=end:continue
        if result and start<=result[-1][1]:result[-1][1]=max(result[-1][1],end)
        else:result.append([start,end])
    return result


def contains(spans, target):
    return any(a<=target[0] and target[1]<=b for a,b in union_spans(spans))


def checked_header_span(index):
    first=min((s.span_bytes[0] for s in index.signals if s.kind=='paragraph'),default=len(index.raw_bytes))
    header=index.slice(0,first).decode('utf-8')
    stop=HEADER_STOP.search(header)
    return [0,len(header[:stop.start()].encode('utf-8')) if stop else first]


def select_policy(index, name):
    """Mechanical selection for one policy, without annotation or extraction."""
    if name not in POLICIES:raise ValueError('Unknown region policy')
    header=checked_header_span(index)
    paragraphs=sorted((s for s in index.signals if s.kind=='paragraph'),key=lambda s:s.span_bytes)
    ending_cues=[s for s in index.signals if s.kind in ('judgment','signature','footer')]
    footnote_cues=[s for s in index.signals if s.kind=='footnote']
    additions=[];fallback='none'
    if name in ('header_first','combined'):
        if paragraphs:additions.append(paragraphs[0].span_bytes)
        else:
            nonwhite=next((p for p in index.partition if p.kind!='whitespace'),None)
            if nonwhite:additions.append(nonwhite.span_bytes)
            fallback='first_nonwhitespace_partition_not_semantic_paragraph'
    if name=='header_body':additions.extend(s.span_bytes for s in paragraphs)
    if name in ('header_ending','combined'):
        for signal in ending_cues:
            additions.append(signal.span_bytes)
            additions.extend(s.span_bytes for s in index.neighborhood(*signal.span_bytes,before=0,after=1))
    if name in ('header_footnote','combined'):
        additions.extend(s.span_bytes for s in footnote_cues)
    spans=union_spans([header,*additions])
    # Validate boundaries without charging full byte-copy cost to selection.
    for start,end in spans:index.lookup(start,end,kinds=())
    baseline_bytes=header[1]-header[0]
    return dict(spans=spans,unique_bytes=sum(b-a for a,b in spans),
        added_bytes=sum(b-a for a,b in spans)-baseline_bytes,
        first_paragraph_fallback=fallback,missing_paragraph_marker=not bool(paragraphs),
        missing_ending_cue=not bool(ending_cues),missing_footnote_cue=not bool(footnote_cues))


def select_regions(index):
    """Compatible pure selection output; no timing noise in these records."""
    return {name:select_policy(index,name) for name in POLICIES}


def timed(call):
    cpu,wall=process_time(),perf_counter(); result=call()
    return result,dict(cpu_ms=(process_time()-cpu)*1000,wall_ms=(perf_counter()-wall)*1000)


def audit_source(case_id, source_role, source_version, expected_hash, raw):
    if extractor_digest()!=EXPECTED_EXTRACTOR_SHA256:raise ValueError('Frozen Q2.2 extractor changed')
    index,index_cost=timed(lambda:build_index(case_id,source_version,expected_hash,raw))
    profile,profile_cost=timed(lambda:identity.build_profile(case_id,source_role,source_version,expected_hash,raw,index=index))
    def measured_selections():
        selections={}
        for name in POLICIES:
            selected,cost=timed(lambda name=name:select_policy(index,name))
            selected['selector_cost']=cost
            _,slice_cost=timed(lambda selected=selected:tuple(index.slice(a,b) for a,b in selected['spans']))
            selected['slice_cost']=slice_cost
            selections[name]=selected
        return selections
    selections,selection_cost=timed(measured_selections)
    if extractor_digest()!=EXPECTED_EXTRACTOR_SHA256:raise ValueError('Frozen Q2.2 extractor changed')
    return dict(case_id=case_id,source_role=source_role,source_version=source_version,
        source_hash=expected_hash,source_bytes=len(raw),extractor_sha256=extractor_digest(),
        index_cost=index_cost,baseline_profile_cost=profile_cost,region_selection_cost=selection_cost,
        selections=selections,baseline_fields=profile.to_dict()['fields'],
        index_signals=[dict(kind=s.kind,span_bytes=list(s.span_bytes)) for s in index.signals],
        interpretation='access_only_not_new_extracted_values')


def score_expectations(result, expected):
    """Evaluate already-fixed access against fixture truth; no new extractor.

    A full expected span must be covered. An overlap alone is not a hit.
    Subjects are fixture labels, not CPU-inferred attribution or verdicts.
    """
    rows=[]
    for observation in expected:
        span=observation['span_bytes']; field=observation['field']
        if not (len(span)==2 and all(type(v) is int for v in span) and 0<=span[0]<span[1]<=result['source_bytes']):
            raise ValueError('Invalid fixture reference span')
        baseline_field=next((f for f in result['baseline_fields'] if f['name']==field),None)
        baseline_values=baseline_field['values'] if baseline_field else []
        extracted=any(contains([v['span_bytes']],span) for v in baseline_values)
        expected_value=observation.get('expected_value',observation.get('value'))
        value_match=(any(contains([v['span_bytes']],span) and v['value']==expected_value
            for v in baseline_values) if expected_value is not None else None)
        kinds=sorted({s['kind'] for s in result['index_signals'] if contains([s['span_bytes']],span)})
        own=observation['subject'] in ('own','own_current')
        ambiguous=observation['subject']=='ambiguous'
        wrong_subject=extracted and not own and not ambiguous
        region=observation.get('region','')
        recognition={'header':{'header'},'first_paragraph':{'paragraph'},'body':{'paragraph'},
            'signature':{'signature'},'judgment':{'judgment'},'ending':{'judgment','signature','footer'},
            'footnote':{'footnote'},'parties':{'header','paragraph'}}
        recognized=bool(set(kinds)&recognition.get(region,set(kinds)))
        in_header=contains(result['selections']['header']['spans'],span)
        disposition=('baseline_wrong_subject' if wrong_subject else
                     'baseline_ambiguous_subject_extracted' if extracted and ambiguous else
                     'indexed_not_examined' if recognized and not in_header else
                     'not_recognized_by_index_signals' if not recognized else
                     'foreign_in_checked_scope_not_extracted' if not own else 'examined_header')
        for policy,selection in result['selections'].items():
            reachable=contains(selection['spans'],span)
            rows.append(dict(observation_id=observation.get('id',''),field=field,
                subject=observation['subject'],region=observation.get('region',''),policy=policy,
                span_bytes=list(span),reachable=reachable,newly_reachable=reachable and not in_header,
                baseline_extracted=extracted,baseline_correct_subject=extracted and own,
                baseline_wrong_subject=wrong_subject,baseline_ambiguous_subject=extracted and ambiguous,
                baseline_value_match=value_match,
                index_covering_kinds=kinds,region_recognized=recognized,baseline_disposition=disposition,
                unique_bytes=selection['unique_bytes'],added_bytes=selection['added_bytes']))
    return rows
