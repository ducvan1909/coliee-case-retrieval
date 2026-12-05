"""Pure multi-window lookahead; no canonical coverage or semantic mutation."""
VERSION='survey-packet-v1'

def eligible_followers(ordered,first,*,mode,max_windows=2):
    if max_windows<=1:return []
    result=[];seen={first['unit_handle']}
    for row in ordered:
        if row['unit_handle'] in seen:continue
        if row['score']!=first['score']:break
        if mode=='mechanical_need_local_v1' and row['group_ordinal']!=first['group_ordinal']:break
        result.append(row);seen.add(row['unit_handle'])
        if len(result)>=max_windows-1:break
    return result
