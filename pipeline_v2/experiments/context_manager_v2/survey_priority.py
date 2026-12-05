"""Deterministic mechanical ordering of canonical pending source intervals."""
from hashlib import sha256
import re
from pipeline_v2.agent_harness.contracts import HarnessError, fingerprint

VERSION = 'mechanical_priority_v1'
MODES = ('source_order', VERSION, 'mechanical_need_observe_v1', 'mechanical_need_local_v1')
_HEADING = re.compile(r'(?im)^[ \t]*(?:issues?|analysis|reasons(?: for judgment)?|applicable law|the law|legal framework)[ \t]*[:.]?[ \t]*\r?$')
_CITATION = re.compile(r'<FRAGMENT_SUPPRESSED>|\b\d{4}\s+(?:FC|FCA|SCC|CF|CAF|CSC)\s+\d+|\b(?:F\s*\.\s*C\s*\.\s*J|D\s*\.\s*L\s*\.\s*R|F\s*\.\s*T\s*\.\s*R|S\s*\.\s*C\s*\.\s*R)\b',re.I)
_QUOTE = re.compile(r'["\u201c\u201d]|\b(?:stated|held|as follows|at para(?:graph)?\.?\s*\d+)\b',re.I)
_ENUM = re.compile(r'(?m)(?:^|[;:]\s*|\n)[ \t]*\((?:[a-z]|[ivx]+|\d+)\)[ \t]+')


class PriorityIndex:
    def __init__(self, raw, paragraphs, *, group_size=3):
        if type(group_size) is not int or not 1 <= group_size <= 3:
            raise HarnessError('Survey priority group size must be 1..3')
        self.raw = bytes(raw); self.source_hash = sha256(self.raw).hexdigest()
        self.raw.decode('utf-8')
        self.group_size = group_size; self.units = []
        seen_handles = set()
        for i,row in enumerate(paragraphs):
            a,b = row['span_bytes']
            if (type(a) is not int or type(b) is not int or not 0 <= a < b <= len(self.raw)):
                raise HarnessError('Survey unit is outside its pinned source')
            handle = row.get('handle', row.get('paragraph_handle', str(i)))
            if not isinstance(handle, str) or handle in seen_handles:
                raise HarnessError('Survey canonical handles must be unique strings')
            seen_handles.add(handle)
            text = self.raw[a:b].decode('utf-8')
            features, matches = {}, {}
            for name,pattern in (('heading_hint',_HEADING),('citation_hint',_CITATION),('quotation_hint',_QUOTE),('enumeration_hint',_ENUM)):
                match=pattern.search(text); features[name]=int(match is not None)
                matches[name]=([a+len(text[:match.start()].encode('utf-8')),a+len(text[:match.end()].encode('utf-8'))] if match else None)
            self.units.append({'unit_handle':handle, 'span_bytes':[a,b],
                               'features':features,'matched_spans':matches,'score':2*features['heading_hint']+2*features['citation_hint']+features['quotation_hint']+features['enumeration_hint']})
        self.units.sort(key=lambda r:(*r['span_bytes'],r['unit_handle']))
        # A standalone heading can live outside canonical paragraph metadata.
        # Credit only its immediate following paragraph, never an entire section.
        text=self.raw.decode('utf-8')
        for match in _HEADING.finditer(text):
            heading=[len(text[:match.start()].encode('utf-8')),
                     len(text[:match.end()].encode('utf-8'))]
            if any(a<=heading[0] and heading[1]<=b for a,b in (r['span_bytes'] for r in self.units)):
                continue
            following=next((r for r in self.units if r['span_bytes'][0]>=heading[1]),None)
            if following and not self.raw[heading[1]:following['span_bytes'][0]].strip():
                following['features']['heading_hint']=1
                following['matched_spans']['heading_hint']=heading
                following['score']=2+2*following['features']['citation_hint']+following['features']['quotation_hint']+following['features']['enumeration_hint']
        # Missing metadata is represented by immutable source gaps. A partial
        # pending interval in a gap retains that gap's identity and group.
        completed = []
        cursor = 0
        for row in self.units:
            a,b = row['span_bytes']
            if a < cursor:
                raise HarnessError('Survey canonical units overlap')
            if cursor < a:
                completed.append(self._fallback(cursor,a))
            completed.append(row)
            cursor = b
        if cursor < len(self.raw):
            completed.append(self._fallback(cursor,len(self.raw)))
        self.units = completed
        per_score={}
        for row in self.units:
            ordinal=per_score.get(row['score'],0); per_score[row['score']]=ordinal+1
            row['group_ordinal']=ordinal//group_size
        self.rules_fingerprint=fingerprint([VERSION,self.source_hash,group_size,
            [_HEADING.pattern,_CITATION.pattern,_QUOTE.pattern,_ENUM.pattern], [2,2,1,1],
            [(r['unit_handle'],r['span_bytes'],r['features']) for r in self.units]])

    @staticmethod
    def _fallback(start,end):
        return {'unit_handle':f'fallback-{start}-{end}', 'span_bytes':[start,end],
                'score':0,'features':{},'matched_spans':{}}

    def candidates(self,pending):
        result=[]
        for left,right in pending:
            if (type(left) is not int or type(right) is not int
                    or not 0 <= left < right <= len(self.raw)):
                raise HarnessError('Pending interval lies outside source')
            cursor=left
            for row in self.units:
                a,b=row['span_bytes']
                if b<=cursor or a>=right:continue
                start=max(cursor,a);end=min(right,b)
                if start<end:result.append({**row,'span_bytes':[start,end]});cursor=end
            if cursor < right:
                raise HarnessError('Survey index lost pending source bytes')
        return result

    def order(self,pending,*,mode=VERSION,relevance=None):
        if mode not in MODES:raise HarnessError('Unknown survey read order')
        candidates=self.candidates(pending); relevance=relevance or {}
        if mode=='source_order': key=lambda r:(*r['span_bytes'],r['unit_handle'])
        elif mode=='mechanical_need_local_v1': key=lambda r:(-r['score'],r['group_ordinal'],-relevance.get(r['unit_handle'],0),*r['span_bytes'],r['unit_handle'])
        else:key=lambda r:(-r['score'],*r['span_bytes'],r['unit_handle'])
        return sorted(candidates,key=key)
