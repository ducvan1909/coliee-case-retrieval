"""Literal source-interval accounting; no read, cite or verdict authority."""


def gaps(span, coverage):
    at, end = span
    if type(at) is not int or type(end) is not int or not 0 <= at < end:
        raise ValueError('Invalid source span')
    missing = []
    for lo, hi in sorted(coverage, key=lambda interval: (interval[0], interval[1])):
        if type(lo) is not int or type(hi) is not int or not 0 <= lo < hi:
            raise ValueError('Invalid coverage span')
        if hi <= at or lo >= end:
            continue
        if lo > at:
            missing.append([at, min(lo, end)])
        at = max(at, hi)
    if at < end:
        missing.append([at, end])
    return missing


def union_bytes(intervals):
    total, high = 0, -1
    for lo, hi in sorted(intervals, key=lambda interval: (interval[0], interval[1])):
        if type(lo) is not int or type(hi) is not int or not 0 <= lo < hi:
            raise ValueError('Invalid source span')
        total += max(0, hi - max(lo, high))
        high = max(high, hi)
    return total


def compare(required_records, actual_records):
    actual = {}
    refs = set()
    for row in actual_records:
        actual.setdefault((row['case_id'], row['source_hash']), []).append(row['span_bytes'])
        refs.add(row.get('ref'))
    losses, grouped, missing_refs = [], {}, []
    for row in required_records:
        key = row['case_id'], row['source_hash']
        missing = gaps(row['span_bytes'], actual.get(key, []))
        if row.get('ref') and row['ref'] not in refs:
            missing_refs.append(row['ref'])
        if missing:
            losses.append(dict(case_id=key[0], source_hash=key[1], ref=row.get('ref'), spans=missing))
            grouped.setdefault(key, []).extend(missing)
    total = sum(union_bytes(intervals) for intervals in grouped.values())
    return dict(preserved=total == 0, missing_unique_bytes=total,
                missing_ref_ids=list(dict.fromkeys(missing_refs)), losses=losses,
                scope='LITERAL_COVERAGE_ONLY_NOT_READ_OR_CITE_AUTHORITY')
