"""Local BM25 over the query case only, using accepted source-bound needs, never gold."""
from collections import Counter
from math import log
import re
from pipeline_v2.agent_harness.contracts import fingerprint

VERSION='survey-need-bm25-v1'
def tokens(text):return re.findall(r'\w+',text.casefold())

class NeedIndex:
    def __init__(self,raw,units):
        self.docs={r['unit_handle']:Counter(tokens(raw[r['span_bytes'][0]:r['span_bytes'][1]].decode('utf-8'))) for r in units}
        self.lengths={k:sum(v.values()) for k,v in self.docs.items()};self.average=sum(self.lengths.values())/max(1,len(self.docs)) or 1
        self.df=Counter(t for doc in self.docs.values() for t in doc);self.cached={}

    def queries(self,context,digest):
        from .source_gate import query_text
        result=[]
        for ref,row in sorted(context.get('source_gate',{}).items()):
            if row.get('status')!='approved' or row.get('source_hash')!=digest or row.get('deferred'):continue
            text=query_text(row)
            result.append((ref,row.get('decision_revision',1),text))
        return result

    def relevance(self,context,digest):
        queries=self.queries(context,digest);binding=fingerprint([VERSION,digest,queries])
        if binding in self.cached:return self.cached[binding],binding
        result={k:0. for k in self.docs};n=len(self.docs)
        for _,_,text in queries:
            scores={}
            for key,doc in self.docs.items():
                value=0.
                for term in set(tokens(text)):
                    freq=doc.get(term,0)
                    if freq:
                        idf=log(1+(n-self.df[term]+.5)/(self.df[term]+.5))
                        value+=idf*freq*2.2/(freq+1.2*(.25+.75*self.lengths[key]/self.average))
                scores[key]=max(0.,value)
            maximum=max(scores.values(),default=0)
            if maximum:
                for key,value in scores.items():result[key]=max(result[key],value/maximum)
        # Keep only the current query set: bounded, source statistics stay fixed.
        self.cached={binding:result}
        return result,binding
