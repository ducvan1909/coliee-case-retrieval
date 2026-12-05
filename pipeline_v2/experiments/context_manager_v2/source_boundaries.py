"""Literal UTF-8 boundaries. These hints never certify semantic completeness."""
from hashlib import sha256
import re

VERSION = 'cm4-source-boundaries-v1'
_ABBREVIATIONS = {'no','nos','j','jj','para','paras','mr','mrs','ms','dr','v','vs','inc','ltd','co','corp',
                  'hon','jr','sr','prof','p','pp','vol','art','s','ss','st'}
_REPORTER = re.compile(
    r'(?<!\w)(?:D\s*\.\s*L\s*\.\s*R(?:\s*\.)?'
    r'|F\s*\.\s*C\s*\.\s*J(?:\s*\.)?'
    r'|F\s*\.\s*T\s*\.\s*R(?:\s*\.)?'
    r'|S\s*\.\s*C\s*\.\s*R(?:\s*\.)?'
    r'|F\s*\.\s*C\s*\.\s*A(?:\s*\.)?'
    r'|N\s*\.\s*R(?:\s*\.)?'
    r'|Imm\s*\.\s*L\s*\.\s*R(?:\s*\.)?'
    r'|S\s*\.\s*C(?:\s*\.)?)(?!\w)', re.I)
_FULL_CITATION = re.compile(
    r'(?<!\w)(?:\d{4}\s+(?:FCA|CAF|FC|CF|SCC|CSC)\s+\d+'
    r'|(?:\d+\s+)?(?:D\s*\.\s*L\s*\.\s*R\.?|F\s*\.\s*C\s*\.\s*J\.?'
    r'|F\s*\.\s*T\s*\.\s*R\.?|S\s*\.\s*C\s*\.\s*R\.?|N\s*\.\s*R\.?)'
    r'(?:\s*\(\d+\s*(?:st|nd|rd|th)\s*\))?\s*(?:No\s*\.\s*)?\d+)(?!\w)', re.I)


class BoundaryIndex:
    def __init__(self, raw):
        self.raw = bytes(raw)
        self.text = self.raw.decode('utf-8')
        self.source_hash = sha256(self.raw).hexdigest()
        self.offsets = [0]
        for char in self.text:
            self.offsets.append(self.offsets[-1] + len(char.encode('utf-8')))
        # Match directly on raw decoded text so whitespace never concatenates
        # unrelated words and every match maps through the original byte index.
        self.protected = [(m.start(), m.end()) for pattern in (_REPORTER,_FULL_CITATION)
                          for m in pattern.finditer(self.text)]
        self.sentences = []
        for m in re.finditer(r'[.!?](?:["\u201d\u2019\')\]]*)(?:\s+|$)', self.text):
            at = m.start()
            if self._protected(at):
                continue
            word = re.search(r'([\w.]+)\s*$', self.text[max(0, at-80):at])
            if self.text[at] == '.' and word:
                token = word[1]
                if token.lower() in _ABBREVIATIONS or re.fullmatch(r'(?:[A-Za-z]\.)*[A-Za-z]', token):
                    continue
                if at and at+1 < len(self.text) and self.text[at-1].isdigit() and self.text[at+1].isdigit():
                    continue
            after = self.text[m.end():m.end()+8].lstrip('"\u201c\u201d\u2018\u2019(\'')
            if not after or after[0].isupper() or after.startswith('['):
                self.sentences.append(self.offsets[m.end()])
        self.sentences = sorted(set([*self.sentences, len(self.raw)]))
        self.clauses = [self.offsets[m.end()] for m in re.finditer(r'[;:]\s+|(?:\r?\n)+(?=\s*\([a-z0-9]+\))', self.text)
                        if not self._protected(m.start())]
        self.words = [self.offsets[m.end()] for m in re.finditer(r'\s+', self.text)
                      if not any(a < m.end() < b for a,b in self.protected)]
        self.leads = []
        for match in re.finditer(r'\b(?:stated|held|wrote|as follows)\s*:', self.text, re.I):
            at,end=self.offsets[match.start()],self.offsets[match.end()]
            left=max([0,*[v for v in self.sentences if v<=at]])
            self.leads.append((left,end))

    def _protected(self, at):
        return any(a <= at < b for a,b in self.protected)

    def lead_in_span(self, start, scope_start, max_bytes=768):
        """Nearest literal quotation lead-in, never an attribution decision."""
        leads=[]
        for left,end in self.leads:
            if not scope_start<end<=start:
                continue
            left=max(scope_start,left)
            if 0<end-left<=max_bytes:
                leads.append([left,end])
        return leads[-1] if leads else None

    def window_end(self, start, end, target=1024):
        if not 0 <= start < end <= len(self.raw):
            raise ValueError('Source window lies outside source')
        candidates = [v for v in self.sentences if start < v <= end]
        if end not in candidates:
            candidates.append(end)
        before = [v for v in candidates if v <= start+target]
        return max(before) if before else min(candidates)

    def ends(self, start, end, *, fragments=False):
        """Full-sentence candidates first; fragments only after none fit."""
        values = [v for v in [*self.sentences, *getattr(self,'paragraph_ends',())]
                  if start < v <= end]
        if fragments:
            clauses = sorted({v for v in self.clauses if start < v <= end}, reverse=True)
            # Fitting must try clauses before shorter word-level fragments.
            return clauses + sorted({v for v in self.words if start < v <= end}
                                    - set(clauses), reverse=True)
        return sorted(set(values), reverse=True)

    def flags(self, start, end, scope):
        boundaries = {0, len(self.raw), *self.sentences, *getattr(self,'paragraph_ends',())}
        return {'missing_prefix': start not in boundaries, 'missing_suffix': end not in boundaries,
                'boundary_kind': 'sentence' if end in boundaries else 'clause' if end in self.clauses else 'word'}

    def segment_spans(self, start, end):
        cuts = [start, *[v for v in self.sentences if start < v < end], end]
        # List items remain separate selectors; this does not identify a legal test.
        for m in re.finditer(r'(?m)(?:^|\r?\n)[ \t]*(?=\([a-z0-9]+\)[ \t]+)', self.text):
            point = self.offsets[m.end()]
            if start < point < end:
                cuts.append(point)
        cuts = sorted(set(cuts))
        return [(a,b) for a,b in zip(cuts,cuts[1:]) if self.raw[a:b].strip()]
