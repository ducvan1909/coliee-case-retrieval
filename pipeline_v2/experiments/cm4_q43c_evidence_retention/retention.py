"""Literal source binding for protected experimental rows before freeze."""
from hashlib import sha256

def verified_rows(required,actual,raw_reader):
    result=[]
    for row in actual:
        raw=raw_reader(row['case_id']);expected={item['source_hash'] for item in required if item['case_id']==row['case_id']}
        sourcehash=sha256(raw).hexdigest()
        if expected!={sourcehash} or row.get('source_hash',sourcehash)!=sourcehash:raise ValueError('Source binding changed before freeze')
        span=row['span_bytes']
        if not isinstance(span,(list,tuple)) or len(span)!=2 or any(type(n)is not int for n in span):raise ValueError('Invalid protected source interval')
        lo,hi=span
        if not 0<=lo<hi<=len(raw) or raw[lo:hi]!=row['text'].encode('utf-8'):raise ValueError('Source bytes changed before freeze')
        result.append(dict(case_id=row['case_id'],source_hash=sourcehash,span_bytes=[lo,hi],ref=row['ref']))
    return result

def reuse_check(prepared,target,compare):
    """Current coverage plus one actual conclude-schema query-role capability."""
    records=prepared['manifest']['excerpts'];visible=compare([target],records)['preserved'];eligible=False
    aliases=prepared['manifest']['wire_aliases']
    def nodes(value):
        if isinstance(value,dict):
            field=value.get('properties',{}).get('a_refs',{})
            if isinstance(field,dict) and isinstance(field.get('items'),dict) and isinstance(field['items'].get('enum'),list):yield set(field['items']['enum'])
            for child in value.values():yield from nodes(child)
        elif isinstance(value,list):
            for child in value:yield from nodes(child)
    for branch in prepared['manifest']['schema'].get('anyOf',[]):
        if branch.get('properties',{}).get('action',{}).get('const')!='conclude_candidate':continue
        for allowed in nodes(branch.get('properties',{}).get('args',{})):
            canonical={aliases[ref] for ref in allowed if ref in aliases}
            permitted=[row for row in records if row['ref'] in canonical]
            if compare([target],permitted)['preserved']:eligible=True
    return dict(available=visible and eligible,currently_visible=visible,query_ref_schema_eligible=eligible,final_gate_readiness='UNKNOWN',reason='CURRENT_REFERENCE_REUSE_WITHOUT_APPEND' if visible and eligible else 'TARGET_NOT_VISIBLE_OR_NOT_QUERY_ROLE_ELIGIBLE_READ_REQUIRED')
