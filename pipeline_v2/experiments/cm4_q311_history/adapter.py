"""Validate pre-decision evidence and separate lexical cues from human signals."""
import re
from pipeline_v2.experiments.cm4_q31_review.contracts import strict, span, SIGNALS, VERSION as ADVISORY_VERSION
from pipeline_v2.experiments.cm4_q31_review.quality import analyze_quality

VERSION = 'cm4-q311-history-v1'
IDS = ('episode_id', 'query_case_id', 'candidate_case_id', 'need_id')


def _hash(value):
    return isinstance(value, str) and bool(re.fullmatch('[0-9a-f]{64}', value))


def validate_episode(value):
    fields = (*IDS, 'cutoff_seq', 'request_id', 'provenance', 'evidence', 'grants', 'human_signals')
    strict(value, fields, fields[:-1])
    if any(not isinstance(value[k], str) or not value[k] for k in (*IDS, 'request_id')):
        raise ValueError('Missing episode identity')
    if type(value['cutoff_seq']) is not int or value['cutoff_seq'] < 1:
        raise ValueError('Invalid decision cutoff')
    strict(value['provenance'], ('ledger_sha256', 'manifest_sha256', 'payload_sha256','origin_manifest','cutoff_proof'), ('ledger_sha256', 'manifest_sha256', 'payload_sha256'))
    if not all(_hash(value['provenance'][key]) for key in ('ledger_sha256','manifest_sha256','payload_sha256')): raise ValueError('Invalid provenance hash')
    if 'origin_manifest' in value['provenance'] and (not isinstance(value['provenance']['origin_manifest'],str) or not value['provenance']['origin_manifest']):
        raise ValueError('Invalid origin manifest')
    if 'cutoff_proof' in value['provenance']:
        proof=value['provenance']['cutoff_proof']
        strict(proof,('request_id','admission_seq'),('request_id','admission_seq'))
        if proof['request_id']!=value['request_id'] or type(proof['admission_seq']) is not int or proof['admission_seq']!=value['cutoff_seq']:
            raise ValueError('Cutoff proof mismatch')
    if not isinstance(value['evidence'], list) or not isinstance(value['grants'], list): raise ValueError('Expected evidence/grant arrays')
    seen = set()
    for row in value['evidence']:
        keys = ('ref', 'role', 'case_id', 'source_hash', 'span_bytes', 'text', 'visible_at_seq')
        strict(row, keys, keys)
        if (not isinstance(row['ref'], str) or not row['ref'] or row['ref'] in seen
                or row['role'] not in ('query_case', 'candidate_case')
                or row['case_id'] != value[row['role'] + '_id'] or not _hash(row['source_hash'])
                or not span(row['span_bytes']) or not isinstance(row['text'], str)
                or len(row['text'].encode('utf-8')) != row['span_bytes'][1] - row['span_bytes'][0]
                or type(row['visible_at_seq']) is not int or not 0 < row['visible_at_seq'] <= value['cutoff_seq']):
            raise ValueError('Invalid or future visible evidence')
        seen.add(row['ref'])
    for grant in value['grants']:
        keys = ('id','role','case_id','source_hash','actions','span_bytes','episode_id','need_id','provenance',
                'valid_from_seq','valid_through_seq','evidence_ref')
        strict(grant, (*keys,'origin_proof'), keys)
        if grant['episode_id']!=value['episode_id'] or grant['need_id']!=value['need_id']:
            raise ValueError('Grant outside current episode/need')
        analyze_quality(dict(version=ADVISORY_VERSION, **{key:value[key] for key in IDS}, evidence=[],
            permissions=[{key:grant[key] for key in ('id','role','case_id','source_hash','actions','span_bytes','episode_id','need_id','provenance')}]))
        if grant['provenance']=='LOG_OBSERVED':
            proof=grant.get('origin_proof')
            fields=('kind','tool','target_ref','payload_sha256')
            strict(proof,fields,fields)
            if (proof['kind']!='FROZEN_TOOL_SCHEMA_ENUM' or proof['tool']!='read_query_citation_context'
                    or not isinstance(proof['target_ref'],str) or not proof['target_ref']
                    or proof['payload_sha256']!=value['provenance']['payload_sha256']):
                raise ValueError('Unsupported observed grant origin')
        if grant['evidence_ref'] not in seen: raise ValueError('Grant lacks visible supporting evidence')
        if (type(grant['valid_from_seq']) is not int or type(grant['valid_through_seq']) is not int
                or not 0 < grant['valid_from_seq'] <= value['cutoff_seq'] <= grant['valid_through_seq']):
            raise ValueError('Inactive or future grant')
        supported = next(row for row in value['evidence'] if row['ref'] == grant['evidence_ref'])
        if any(grant[k] != supported[k] for k in ('role','case_id','source_hash')):
            raise ValueError('Grant source mismatch')
    return value


def derive_signals(value):
    """Lexical cues are observations, not citation identity or attribution verdicts."""
    validate_episode(value)
    signals = []
    for row in value['evidence']:
        text = row['text']
        cues = []
        if re.search(r'\[NAME_SUPPRESSED\]', text, re.I): cues.append(('suppressed_name','suppressed'))
        if re.search(r'\b(?:para(?:graph)?s?\.?|¶)\s*\d+', text, re.I): cues.append(('unresolved_paragraph','unknown'))
        if re.search(r'\b(?:adopt|apply|agree with)\b.{0,100}\b(?:quot|reason|rule|analysis)', text, re.I | re.S): cues.append(('adopted_quote','unknown'))
        if re.search(r'\b(?:quot(?:e|ed|ing)|citing)\b', text, re.I): cues.append(('nested_quote','unknown'))
        if re.search(r'\b(?:judgment|decision|decided)\b', text, re.I) and re.search(r'\[\d{4}\]', text): cues.append(('decision_reporter_year','unknown'))
        if re.search(r'\b(?:Justice|Judge|J\.)\b', text) and re.search(r'\b(?:quot|signed)', text, re.I): cues.append(('quoted_signing_judge','unknown'))
        for signal, status in cues:
            context_offers = [grant for grant in value['grants'] if signal in ('nested_quote','adopted_quote','quoted_signing_judge')
                and row['role']=='query_case' and grant['role']=='query_case' and grant['evidence_ref']==row['ref']
                and 'read_source' in grant['actions']
                and grant.get('origin_proof',{}).get('kind')=='FROZEN_TOOL_SCHEMA_ENUM'
                and grant['span_bytes'][0]<=row['span_bytes'][0] and row['span_bytes'][1]<=grant['span_bytes'][1]]
            offer = min(context_offers,key=lambda grant:grant['span_bytes'][1]-grant['span_bytes'][0]) if context_offers else None
            signals.append(dict(ref=row['ref'], signal=signal, status=status, subject='UNRESOLVED_SUBJECT',
                                target_span=list(offer['span_bytes']) if offer else None, origin='AUTO_LEXICAL',
                                target_origin='TARGET_FROM_ACTIVE_CONTEXT_OFFER' if offer else 'UNRESOLVED',
                                meaning='CUE_ONLY_NOT_SEMANTIC_DETECTION'))
    for row in value.get('human_signals', []):
        keys = ('ref','signal','status','subject','target_span')
        strict(row, keys, keys)
        if row['ref'] not in {item['ref'] for item in value['evidence']} or row['signal'] not in SIGNALS:
            raise ValueError('Unbound human signal')
        signals.append(dict(row, origin='HUMAN_DECLARED', meaning='NOT_AUTOMATICALLY_DETECTED'))
    return signals


def adapt_episode(value):
    signals = derive_signals(value)
    evidence = {row['ref']: row for row in value['evidence']}
    grants = [{key: item[key] for key in ('id','role','case_id','source_hash','actions','span_bytes','episode_id','need_id','provenance')}
              for item in value['grants']]
    observations = []
    for signal in signals:
        source = evidence[signal['ref']]
        item = {key: source[key] for key in ('ref','role','case_id','source_hash','span_bytes')}
        item.update({key: signal[key] for key in ('signal','status','subject','target_span')})
        item['covered_spans'] = [row['span_bytes'] for row in value['evidence'] if all(row[k] == source[k] for k in ('role','case_id','source_hash'))]
        target=signal['target_span']
        matching = [grant for grant in value['grants'] if all(grant[k] == source[k] for k in ('role','case_id','source_hash'))
                    and grant['episode_id']==value['episode_id'] and grant['need_id']==value['need_id']
                    and 'read_source' in grant['actions']
                    and target is not None and grant['span_bytes'][0]<=target[0] and target[1]<=grant['span_bytes'][1]]
        if matching: item['permission_id'] = min(matching,key=lambda grant:grant['span_bytes'][1]-grant['span_bytes'][0])['id']
        observations.append(item)
    advisory = analyze_quality(dict(version=ADVISORY_VERSION, **{key:value[key] for key in IDS}, evidence=observations, permissions=grants))
    return dict(version=VERSION, mode='ADVISORY_ONLY', **{key:value[key] for key in IDS}, request_id=value['request_id'],
        cutoff_seq=value['cutoff_seq'], provenance=value['provenance'], signal_detection=signals, advisory=advisory,
        coverage=dict(visible_evidence=len(evidence), active_grants=len(grants), auto_lexical_cues=sum(s['origin']=='AUTO_LEXICAL' for s in signals),
                      human_declared_signals=sum(s['origin']=='HUMAN_DECLARED' for s in signals),
                      missing_permissions=sum(w['action']=='MISSING_PERMISSION' for w in advisory['warnings']),
                      missing_targets=sum(w['action']=='UNRESOLVED_TARGET' for w in advisory['warnings']),
                      signals_without_proven_role_source_grant=sum(not any(all(g[k]==evidence[s['ref']][k] for k in ('role','case_id','source_hash')) for g in grants) for s in signals),
                      candidate_bounded_grants=sum(g['role']=='candidate_case' for g in grants),
                      permission_assessment='UNKNOWN' if not signals or any(s['target_span'] is None for s in signals)
                          or any(w['action']=='MISSING_PERMISSION' for w in advisory['warnings']) else 'PROVEN_FOR_DECLARED_TARGETS'),
        semantic_detection='UNKNOWN', historical_tp_effect='UNKNOWN', runtime_authority=False)


def adapt_export(value):
    strict(value, ('version','episodes','mode','source_inventory_sha256'), ('version','episodes'))
    if value['version'] != VERSION or not isinstance(value['episodes'], list): raise ValueError('Invalid export version')
    if value.get('mode','ADVISORY_ONLY')!='ADVISORY_ONLY': raise ValueError('Only advisory export allowed')
    if 'source_inventory_sha256' in value and not _hash(value['source_inventory_sha256']): raise ValueError('Invalid source inventory hash')
    if len({row.get('episode_id') for row in value['episodes']}) != len(value['episodes']): raise ValueError('Duplicate episode')
    return [adapt_episode(row) for row in value['episodes']]
