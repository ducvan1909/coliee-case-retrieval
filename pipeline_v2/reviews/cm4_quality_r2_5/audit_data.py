"""Read-only raw event reconstruction for R2.5 diagnostic evaluation."""
import argparse
from copy import deepcopy
import csv
from hashlib import sha256
import json
from pathlib import Path
import sqlite3
import sys
import time

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from pipeline_v2.reviews.cm4_quality_r1 import replay_baseline as r1
from pipeline_v2.reviews.cm4_quality_r2_3 import replay_adapter as r23
from pipeline_v2.experiments.context_manager_v2.dual_search import DualSearch
from pipeline_v2.agent_harness.contracts import fingerprint


def raw_bytes(path):
    path=Path(path).resolve()
    if sys.platform=='win32' and len(str(path))>=240 and not str(path).startswith('\\\\?\\'):
        path=Path('\\\\?\\'+str(path))
    return path.read_bytes()


def read(path):
    return json.loads(raw_bytes(path).decode('utf-8'))


def write_csv(path, rows):
    keys = list(dict.fromkeys(key for row in rows for key in row))
    with Path(path).open('w', newline='', encoding='utf-8') as stream:
        writer = csv.DictWriter(stream, fieldnames=keys)
        writer.writeheader(); writer.writerows(rows)


def early_checkpoint(artifact_root, output_path):
    """Source-verified semantic pack; inventory pointers await event validation."""
    artifact_root, output_path = Path(artifact_root), Path(output_path)
    inventory=read(artifact_root/'pipeline_v2/reviews/cm4_adaptive_shortlist_offline_20261216/RESULTS/raw_verified_dataset.json')
    records=[]
    for record in inventory:
        if r1.cohort(record) is None: continue
        for sq in record['search_queries']:
            case_dir=Path(record['case_dir']); wave=sq.get('wave_info') or {}
            path=case_dir/'work/waves'/str(wave.get('wave_id'))/'items'/str(wave.get('item_id'))/'prepared.json'
            prepared=read(path) if path.exists() else {}
            passages=[]
            for rank,row in enumerate(sq['scored_passages'],1):
                copied=deepcopy(row);copied.update(source_rank=rank,source=_source(artifact_root,row));passages.append(copied)
            records.append({'run_id':record['run_id'],'query_case':record['query_case'],'cohort':r1.cohort(record),
                'search_query_id':sq['search_query_id'],'need_id':sq['need_id'],'gold':record['gold'],
                'event_seq':sq['event_result_seq'],'prepared_path':str(path),'need':prepared.get('need',{}),
                'rerank_query':prepared.get('query','UNKNOWN'),'scored_passages':passages,
                'helper':_helper(case_dir,sq,[row['source'].get('text','') for row in passages]),
                'status':'SOURCE_VERIFIED_EVENT_VALIDATION_PENDING'})
    output_path.parent.mkdir(parents=True,exist_ok=True)
    output_path.write_text(json.dumps({'records':records},ensure_ascii=False,separators=(',',':')),encoding='utf-8')
    return len(records)


def _source(artifact_root, row):
    path = artifact_root/'data/task1_train_files_2026/cases'/row['case_id']
    try:
        raw = path.read_bytes()
        digest = sha256(raw).hexdigest()
        start, end = row['span_bytes']
        if digest != row['source_hash'] or not 0 <= start < end <= len(raw):
            raise ValueError('Source mismatch')
        return {'status': 'MEASURED', 'text': raw[start:end].decode('utf-8'),
                'source_path': str(path), 'source_hash': digest, 'span_bytes': [start, end]}
    except (OSError, ValueError, UnicodeError):
        return {'status': 'UNKNOWN'}


def _events(case_dir):
    path = case_dir/'work/native/session/events.sqlite3'
    with sqlite3.connect(path.resolve().as_uri()+'?mode=ro', uri=True) as connection:
        rows = connection.execute("SELECT seq,json_extract(record,'$.action_id'),"
            "json_extract(record,'$.action'),json_extract(record,'$.status'),"
            "json_extract(record,'$.result') FROM events "
            "WHERE json_extract(record,'$.kind') IN ('action_started','action_result') ORDER BY seq").fetchall()
    starts, actions = {}, []
    for seq, aid, action, status, result in rows:
        if action:
            starts[aid] = (seq, json.loads(action))
        elif aid in starts:
            start_seq, act = starts[aid]
            actions.append({'start_seq': start_seq, 'result_seq': seq, 'action_id': aid,
                            'action': act, 'status': status, 'result': json.loads(result) if result else None})
    return path, actions


def _helper(case_dir, sq, source_documents, scored_rows=None):
    locator = sq.get('reranker_call') or {}
    call_dir = locator.get('call_dir')
    if not call_dir:
        return {'status': 'UNKNOWN', 'reason': 'Helper locator absent'}
    path = case_dir/'work/helper-rpc/calls'/call_dir/'admission.json'
    try:
        admission = read(path)
        payload = admission.get('payload') or {}
        documents = payload.get('documents')
        query = payload.get('query')
        if not isinstance(query, str) or not isinstance(documents, list):
            return {'status': 'UNKNOWN', 'admission_path': str(path), 'admission_keys': list(admission),
                    'reason': 'Actual helper query/documents absent'}
        if (locator.get('request_id') and admission.get('request_id')!=locator['request_id']
                or locator.get('query_sha256') and sha256(query.encode('utf-8')).hexdigest()!=locator['query_sha256']):
            raise ValueError('Helper identity mismatch')
        actual_hashes = [sha256(doc.encode('utf-8')).hexdigest() for doc in documents]
        source_hashes = [sha256(doc.encode('utf-8')).hexdigest() for doc in source_documents]
        raw_path = path.with_name('raw.json')
        receipt = read(raw_path) if raw_path.exists() else {}
        mapping=[]
        for index,digest in enumerate(actual_hashes):
            possible=[row['hit_ref'] for row,source_digest in zip(scored_rows or [],source_hashes)
                      if source_digest==digest and index<len(receipt.get('scores',[])) and row['score']==receipt['scores'][index]]
            mapping.append({'document_index':index,'matching_hit_refs':possible,'status':'EXACT' if len(possible)==1 else 'UNKNOWN'})
        return {'status': 'MEASURED' if sorted(actual_hashes) == sorted(source_hashes) else 'UNVERIFIED_DOCUMENT_MATCH',
                'ordered_input_score_mapping':mapping,
                'ordered_mapping_status':'EXACT' if mapping and all(m['status']=='EXACT' for m in mapping) else 'UNKNOWN',
                'admission_path': str(path), 'admission_sha256': sha256(raw_bytes(path)).hexdigest(),
                'request_id': admission.get('request_id'), 'call_id': admission.get('call_id'),
                'query': query, 'query_sha256': sha256(query.encode('utf-8')).hexdigest(),
                'documents': documents, 'document_sha256': actual_hashes,
                'document_lengths_chars': [len(doc) for doc in documents],
                'receipt': receipt, 'truncation': 'UNKNOWN_NO_PER_DOCUMENT_TOKEN_RECEIPT'}
    except (OSError, ValueError, TypeError):
        return {'status': 'UNKNOWN', 'reason': 'Helper artifact unreadable', 'admission_path': str(path)}


def _raw_channels(case_dir, need_id, branch_records=None):
    found = []
    for path in (case_dir/'work/waves').glob('*/items/*/prepared.json'):
        prepared = read(path)
        need = prepared.get('need') or {}
        if need.get('source_need_id') != need_id:
            continue
        if branch_records is not None and fingerprint(prepared.get('branch_records')) != fingerprint(branch_records):
            continue
        for channel_path in path.parent.glob('branches/*/*.json'):
            if channel_path.name not in ('lexical.json', 'vector.json', 'hybrid.json'):
                continue
            data = read(channel_path)
            for rank, hit in enumerate(data.get('hits') or [], 1):
                found.append({'branch': channel_path.parent.name, 'channel': channel_path.stem,
                              'rank': hit.get('rank', rank), 'case_id': hit.get('case_id'),
                              'source_path': str(channel_path)})
            for channel, values in (data.get('channels') or {}).items():
                if not isinstance(values, (dict,list)):
                    continue
                for rank, hit in enumerate(values if isinstance(values,list) else values.get('hits') or [], 1):
                    found.append({'branch': channel_path.parent.name, 'channel': channel,
                                  'rank': hit.get('rank', rank), 'case_id': hit.get('case_id'),
                                  'source_path': str(channel_path)})
    return found


def run(artifact_root, output_dir):
    artifact_root, output_dir = Path(artifact_root), Path(output_dir)
    results_dir = output_dir/'RESULTS'; results_dir.mkdir(parents=True, exist_ok=True)
    pack_path = results_dir/'evidence_pack.json'
    if pack_path.exists():
        raise FileExistsError('Use a fresh output directory; evidence pack already exists')
    wall, cpu = time.perf_counter(), time.process_time()
    inventory_path = artifact_root/'pipeline_v2/reviews/cm4_adaptive_shortlist_offline_20261216/RESULTS/raw_verified_dataset.json'
    labels_path = artifact_root/'data/task1_train_files_2026/clean_task1_train_labels_2026.json'
    labels = {key if key.endswith('.txt') else key+'.txt':
              [value if value.endswith('.txt') else value+'.txt' for value in values]
              for key, values in read(labels_path).items()}
    records, diffs, manifests = [], [], []
    for record in read(inventory_path):
        cohort = r1.cohort(record)
        if cohort is None:
            continue
        case_dir = Path(record['case_dir'])
        try:
            db, actions = _events(case_dir)
        except (OSError,sqlite3.Error,ValueError):
            db, actions = case_dir/'work/native/session/events.sqlite3', []
        searches = {action['action_id']: action for action in actions if action['action']['action'] == 'search_corpus'}
        manifests.append({'run_id': record['run_id'], 'query_case': record['query_case'],
                          'db_path': str(db), 'gold_label_match_inventory': sorted(labels[record['query_case']]) == sorted(record['gold'])})
        for index, sq in enumerate(record['search_queries']):
            item = {'cohort': cohort, 'run_id': record['run_id'], 'query_case': record['query_case'],
                    'search_query_id': sq['search_query_id'], 'need_id': sq['need_id'],
                    'event_seq': sq['event_result_seq'], 'gold': labels[record['query_case']], 'db_path': str(db)}
            try:
                event = searches[sq['search_query_id']]
                if event['result_seq'] != sq['event_result_seq'] or event['status'] != 'success':
                    raise ValueError('Raw search event mismatch')
                result = event['result']; obs = result['observation']
                prepared, scores = r1.reconstruct(obs)
                replay = DualSearch(r1.forbidden).finish(prepared, scores)
                match = replay.observation == obs and list(replay.candidates) == result['candidates']
                rows = deepcopy(obs['dual_retrieval']['scored_passages'])
                for rank, row in enumerate(rows, 1):
                    row['source_rank'] = rank
                    row['source'] = _source(artifact_root, row)
                next_start = (searches[record['search_queries'][index+1]['search_query_id']]['start_seq']
                              if index+1 < len(record['search_queries']) else float('inf'))
                review = [action for action in actions if event['result_seq'] < action['start_seq'] < next_start
                          and action['action']['action'] in ('open_candidate_passages', 'conclude_candidate')]
                aliases={'case-'+fingerprint([sq['search_query_id'],case])[:16]:case for case in result['candidates']}
                current=None
                for action in review:
                    if action['action']['action']=='open_candidate_passages' and action['status']=='success':
                        current=aliases.get(action['action']['args'].get('candidate_ref'))
                    action['candidate_case']=current
                helper = _helper(case_dir, sq, [row['source'].get('text', '') for row in rows],rows)
                item.update(status='MEASURED' if match else 'MISMATCH', action=event['action'],
                    observation=obs, scored_passages=rows, candidates=result['candidates'], review_actions=review,
                    raw_channels=_raw_channels(case_dir, sq['need_id'],obs['dual_retrieval']['branches']), helper=helper)
                diffs.append({**{key:item[key] for key in ('cohort','run_id','query_case','search_query_id','event_seq')},
                    'pairs':len(result['candidates']), 'hits':len(obs['hits']), 'exact_match':match,
                    'ordered_refs_sha256':fingerprint([hit['hit_ref'] for hit in obs['hits']]),
                    'observation_sha256':fingerprint(obs)})
            except (KeyError, ValueError, TypeError, OSError) as error:
                item.update(status='UNKNOWN', error_class=type(error).__name__)
            records.append(item)
    pack_path.write_text(json.dumps({'records':records}, ensure_ascii=False, separators=(',',':')), encoding='utf-8')
    write_csv(output_dir/'BASELINE_DIFF.csv', diffs)
    manifest = {'records':len(records), 'known':sum(r['status']=='MEASURED' for r in records),
        'unknown':sum(r['status']=='UNKNOWN' for r in records), 'sources':manifests,
        'input_hashes':{str(path):sha256(path.read_bytes()).hexdigest() for path in (inventory_path,labels_path)},
        'evidence_pack_path':str(pack_path), 'evidence_pack_sha256':sha256(pack_path.read_bytes()).hexdigest(),
        'code_hashes':{str(path):sha256(path.read_bytes()).hexdigest() for path in
                       (Path(__file__),Path(__file__).with_name('diagnostics.py'))},
        'wall_s':time.perf_counter()-wall,'cpu_s':time.process_time()-cpu,'new_requests':0}
    (output_dir/'DATA_MANIFEST.json').write_text(json.dumps(manifest,indent=2),encoding='utf-8')
    return manifest


if __name__ == '__main__':
    parser=argparse.ArgumentParser();parser.add_argument('--artifact-root',type=Path,required=True)
    parser.add_argument('--output-dir',type=Path,default=Path(__file__).parent)
    args=parser.parse_args();print(json.dumps(run(args.artifact_root,args.output_dir),indent=2))
