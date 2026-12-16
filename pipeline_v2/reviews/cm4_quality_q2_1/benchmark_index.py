"""CPU-only Q2.1 benchmark. Each source is indexed exactly once per invocation.

Historical inputs are bound by original Q1 manifests. Annotations are loaded
only after all index outputs have been frozen to fingerprints. No corpus text
or whole serialized index is written; outputs stay in this report directory.
"""
import argparse
from collections import Counter
import csv
from hashlib import sha256
import json
import re
from pathlib import Path
import sys
from time import perf_counter, process_time
import tracemalloc

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipeline_v2.experiments.context_manager_v2.whole_case_source_index import build_index, VERSION


def encoded(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(',', ':')).encode('utf-8')


def synthetic():
    return ('Federal Court\r\n<DATE_SUPPRESSED>\r\n\r\n'
        '[1]\r\nThe Court stated: “A rule contains ‘a nested quotation’ and conditions.”\r\n'
        'See [2008] F.C.J. No. 564.\r\n\r\n'
        '[2]\r\nOther reasoning outside an earlier Survey batch.\r\n\r\n'
        'JUDGMENT\r\nSigned: Exemple\r\n\r\nFootnote\r\n1. A distant note.\r\n'
        '<FRAGMENT_SUPPRESSED>\r\n[End of document]\r\n').encode('utf-8')


def anchor(raw, text):
    value = text.encode('utf-8'); start = raw.index(value)
    return [start, start + len(value)]


def reference_for_synthetic(raw):
    # Independent literal reference, evaluated only after extractor outputs
    # have been frozen. No annotation is passed into build_index.
    result = []
    for kind, text in [
        ('suppression', '<DATE_SUPPRESSED>'), ('suppression', '<FRAGMENT_SUPPRESSED>'),
        ('attribution', 'stated'), ('citation_marker', '[2008] F.C.J. No. 564'),
        ('quotation', '“A rule contains ‘a nested quotation’ and conditions.”'),
        ('quotation', '‘a nested quotation’'), ('judgment', 'JUDGMENT'),
        ('signature', 'Signed: Exemple'), ('footnote', 'Footnote'),
        ('footnote', '1. A distant note.'), ('footer', '[End of document]')]:
        result.append(dict(kind=kind, span_bytes=anchor(raw, text)))
    result.append(dict(kind='header', span_bytes=[0, raw.index(b'[1]')]))
    for number, ending in ((1, b'[2]'), (2, b'JUDGMENT')):
        start = raw.index(f'[{number}]'.encode()); end = raw.index(ending, start+3)
        end = start + len(raw[start:end].rstrip())
        result.append(dict(kind='paragraph', span_bytes=[start, end]))
    return result


def challenge():
    return ('Cour fédérale\r\n<FRAGMENT_SUPPRESSED>\r\n'
        'Le juge a écrit : «Selon la Cour, “une règle” demeure incertaine.»\r\n'
        '(1994), 55 C.P.R.(3d) 225\r\nNotes\r\n1. Note isolée.\r\n'
        'Signé : Exemple\r\nFin du document').encode('utf-8')


def reference_for_challenge(raw):
    return [dict(kind=kind, span_bytes=anchor(raw,text)) for kind,text in [
        ('header','Cour fédérale'), ('suppression','<FRAGMENT_SUPPRESSED>'),
        ('attribution','a écrit'), ('attribution','Selon'),
        ('quotation','«Selon la Cour, “une règle” demeure incertaine.»'),
        ('quotation','“une règle”'), ('citation_marker','55 C.P.R.(3d) 225'),
        ('footnote','1. Note isolée.'), ('signature','Signé : Exemple'), ('footer','Fin du document')]]


def region_metrics(index, reference):
    rows = []
    for kind in sorted({r['kind'] for r in reference}):
        expected = [r['span_bytes'] for r in reference if r['kind']==kind]
        predictions = [s.span_bytes for s in index.signals if s.kind==kind]
        used, hits = set(), 0
        for a, b in expected:
            matches = []
            for j, (c, d) in enumerate(predictions):
                intersection = max(0, min(b,d)-max(a,c)); union = max(b,d)-min(a,c)
                if j not in used and intersection / union >= .5:
                    matches.append((intersection / union, j))
            if matches:
                _, j = max(matches); used.add(j); hits += 1
        rows.append(dict(kind=kind, reference=len(expected), predicted=len(predictions),
            hit=hits, missing=len(expected)-hits, extra=len(predictions)-hits,
            precision=hits/len(predictions) if predictions else None, recall=hits/len(expected)))
    return rows


def main(args):
    extractor = ROOT / 'pipeline_v2/experiments/context_manager_v2/whole_case_source_index.py'
    extractor_sha256 = sha256(extractor.read_bytes()).hexdigest()
    sources, missing = [], []
    routing = ROOT / 'pipeline_v2/reviews/cm4_quality_q1/ROUTING.csv'
    with routing.open(encoding='utf-8') as stream:
        historical = list(csv.DictReader(stream))
    for case_id in ('024310.txt', '053591.txt'):
        row = next(r for r in historical if r['cohort']=='E1_'+case_id[:-4] and r['mode']=='assessment')
        manifest_path = Path(row['source_manifest'])
        source_path = args.main_root / 'data/task1_train_files_2026/cases' / case_id
        if not source_path.exists() or not manifest_path.exists():
            missing.append(dict(case_id=case_id, source=str(source_path), manifest=str(manifest_path))); continue
        manifest = json.loads(manifest_path.read_bytes())
        expected = manifest['context']['passage_session']['review_evidence']['binding']['query_source_hash']
        sources.append((case_id, manifest['source_revision'], expected, source_path.read_bytes(),
            dict(kind='historical', source=str(source_path), manifest=str(manifest_path),
                manifest_sha256=sha256(manifest_path.read_bytes()).hexdigest(), request_id=row['request_id'])))
    raw = synthetic()
    sources.append(('900001.txt', 'synthetic-reference-v1', sha256(raw).hexdigest(), raw, dict(kind='synthetic_reference')))
    for number, count in enumerate((32, 256, 1024), 2):
        # Distinct source instances for scaling, not repeated cached builds.
        raw = ('Preamble é.\r\n' + ''.join(f'[{i}]\r\nThe Court stated a rule. Conditions remain uncertain.\r\n' for i in range(1,count+1)) + '\r\nUnclassified trailing text.').encode()
        sources.append((f'90000{number}.txt', 'synthetic-scaling-v1', sha256(raw).hexdigest(), raw, dict(kind='synthetic_scaling')))
    raw = challenge()
    sources.append(('900005.txt','synthetic-challenge-v1',sha256(raw).hexdigest(),raw,dict(kind='synthetic_challenge')))
    records, frozen, by_case = [], {}, {}
    for case_id, version, expected, raw, provenance in sources:
        tracemalloc.start(); cpu, wall = process_time(), perf_counter()
        index = build_index(case_id, version, expected, raw)
        wall_ms, cpu_ms = (perf_counter()-wall)*1000, (process_time()-cpu)*1000
        retained, peak = tracemalloc.get_traced_memory(); tracemalloc.stop()
        detached = index.to_dict(); blob = encoded(detached); frozen[case_id] = sha256(blob).hexdigest()
        cursor = 0
        for unit in index.partition:
            assert unit.span_bytes[0] == cursor
            cursor = unit.span_bytes[1]
        restored = b''.join(index.slice(*s.span_bytes) for s in index.partition)
        assert cursor == len(raw) and restored == raw and sha256(restored).hexdigest()==expected
        # Repeated lookup reuses this index; does not rebuild or cache runtime.
        start = perf_counter()
        for _ in range(100):
            index.lookup(0,len(raw)); index.neighborhood(0,len(raw), before=0,after=0)
        lookup_us = (perf_counter()-start)*1e6/100
        records.append(dict(query_case_id=case_id, source_version=version, source_hash=expected,
            source_bytes=len(raw), partition_bytes=cursor, byte_coverage=1.0 if raw else None,
            exact_roundtrip=True, build_calls=1, cpu_ms=cpu_ms, wall_ms=wall_ms,
            tracemalloc_retained_bytes=retained, tracemalloc_peak_bytes=peak,
            serialized_index_bytes=len(blob), storage_ratio=len(blob)/len(raw) if raw else None,
            lookup_pair_mean_us=lookup_us, partition_count=len(index.partition),
            signals=dict(Counter(s.kind for s in index.signals)), output_sha256=frozen[case_id], provenance=provenance))
        by_case[case_id] = index
    # Evaluation starts here, after all output fingerprints are fixed.
    reference = reference_for_synthetic(by_case['900001.txt'].raw_bytes)
    metrics = region_metrics(by_case['900001.txt'], reference)
    challenge_reference = reference_for_challenge(by_case['900005.txt'].raw_bytes)
    challenge_metrics = region_metrics(by_case['900005.txt'], challenge_reference)
    dependencies = []
    annotation = args.main_root / 'pipeline_v2/reviews/cm4_citation_intelligence_audit_20261216/CROSS_BATCH_DEPENDENCIES.csv'
    inventory = args.main_root / 'pipeline_v2/reviews/cm4_citation_intelligence_audit_20261216/CITATION_EVENT_INVENTORY.csv'
    inventory_hashes = {}
    if inventory.exists():
        with inventory.open(encoding='utf-8-sig') as stream:
            for row in csv.DictReader(stream):
                inventory_hashes.setdefault(row['query_case_id'], set()).add(row['source_hash'])
    if annotation.exists():
        with annotation.open(encoding='utf-8-sig') as stream:
            for row in csv.DictReader(stream):
                case_id = row['query_case_id']
                if case_id not in by_case: continue
                index = by_case[case_id]
                if inventory_hashes.get(case_id) != {index.source_hash}:
                    raise ValueError('Annotation source binding mismatch')
                span = json.loads(row['byte_offsets']); data = index.slice(*span)
                hits = index.lookup(*span)
                dependencies.append(dict(query_case_id=case_id, writer_request_id=row['writer_request_id'],
                    origin_need_id=row['origin_need_id'], dependency_unit=row['dependency_unit'],
                    dependency_scope=row['dependency_scope'], span_bytes=span,
                    span_sha256=sha256(data).hexdigest(), lookup_hit=bool(hits),
                    lookup_kinds=sorted({s.kind for s in hits}),
                    known_text_prefix_matches=data.decode('utf-8').startswith(row['text_evidence']),
                    whitespace_normalized_prefix_matches=' '.join(data.decode('utf-8').split()).startswith(
                        ' '.join(row['text_evidence'].split()))))
    priority = []
    if '024310.txt' in by_case:
        index = by_case['024310.txt']; text = index.raw_bytes.decode('utf-8')
        heading = re.search(r'(?m)^Footnote\r?$', text)
        entry = re.search(r'(?m)^1\.[ \t]+[^\r\n]+', text[heading.end():]) if heading else None
        if entry:
            left = heading.end()+entry.start(); right = heading.end()+entry.end()
            span = [len(text[:left].encode()), len(text[:right].encode())]
            hits = index.lookup(*span, kinds='footnote')
            priority.append(dict(query_case_id=index.query_case_id, region='Footnote 1', reference_span=span,
                matching_spans=[list(s.span_bytes) for s in hits], found=bool(hits),
                slice_sha256=sha256(index.slice(*span)).hexdigest()))
    if '053591.txt' in by_case:
        index = by_case['053591.txt']
        first = index.paragraph(1)
        if first:
            span = [0,first[0].span_bytes[0]]
            priority.append(dict(query_case_id=index.query_case_id,region='header before paragraph 1',
                reference_span=span, found=bool(index.lookup(*span,kinds='header')),
                slice_sha256=sha256(index.slice(*span)).hexdigest()))
        for number in (18,21):
            hits = index.paragraph(number)
            priority.append(dict(query_case_id=index.query_case_id,region=f'paragraph {number}',
                found=bool(hits), matching_spans=[list(s.span_bytes) for s in hits]))
    for case_id, index in by_case.items():
        assert sha256(encoded(index.to_dict())).hexdigest() == frozen[case_id]
    assert sha256(extractor.read_bytes()).hexdigest() == extractor_sha256
    results = dict(index_version=VERSION, extractor_source_sha256=extractor_sha256, sources=records, missing=missing,
        synthetic_region_reference=reference, synthetic_region_metrics=metrics,
        challenge_reference=challenge_reference, challenge_region_metrics=challenge_metrics,
        historical_dependencies=dependencies, priority_lookups=priority, annotations_loaded_after_output_frozen=True,
        remote_calls=0, note='One build per source; instrumentation includes tracemalloc. Region IoU>=0.5 one-to-one on a small literal reference. Historical lookup success is not cue accuracy or evidence delivery.')
    args.output.mkdir(parents=True, exist_ok=True)
    (args.output/'BENCHMARK.json').write_text(json.dumps(results,ensure_ascii=False,indent=2),encoding='utf-8')
    print(json.dumps(dict(sources=[{key:r[key] for key in ('query_case_id','source_bytes','byte_coverage',
        'cpu_ms','wall_ms','tracemalloc_peak_bytes','serialized_index_bytes')} for r in records],
        synthetic_region_metrics=metrics, challenge_region_metrics=challenge_metrics, priority_lookups=priority,
        historical_dependency_rows=len(dependencies), missing=missing),ensure_ascii=False,indent=2))


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--main-root',type=Path,default=Path('E:/Git/coliee-case-retrieval'))
    parser.add_argument('--output',type=Path,default=Path(__file__).parent)
    main(parser.parse_args())
