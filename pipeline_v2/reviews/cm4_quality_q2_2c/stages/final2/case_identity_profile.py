"""Host-only CPU case identity observations. Never a model payload or verdict."""
from dataclasses import dataclass, asdict
import re
import unicodedata
from datetime import date
from hashlib import sha256
from .whole_case_source_index import build_index, WholeCaseSourceIndex, VERSION as INDEX_VERSION
from .case_identity_rules import profile_source_regions

PROFILE_VERSION = 'cm4-host-case-identity-profile-v1'
EXTRACTOR_VERSION = 'cm4-case-identity-extractor-v3'
P0 = ('case_name','decision_date','decision_year','court','judges','neutral_citation','reporter_citations')
P1 = ('docket_number','parties','case_aliases','judgment_author','language','decision_type')
STATUSES = ('explicit','inferred','suppressed','conflicting','unknown')
CHECK_LEVELS = ('unchecked','partially_checked','checked')
_SUPPRESSION = r'(?:<[A-Z_]*SUPPRESSED>|\[[A-Z_]*SUPPRESSED\]|\b[A-Z_]+_SUPPRESSED\b)'


def _date_value(text):
    text=text.strip().rstrip('.')
    try:
        if re.fullmatch(r'\d{4}-\d{2}-\d{2}',text): return date.fromisoformat(text).isoformat()
        names=[('january','janvier'),('february','février'),('march','mars'),('april','avril'),('may','mai'),('june','juin'),('july','juillet'),('august','août'),('september','septembre'),('october','octobre'),('november','novembre'),('december','décembre')]
        match=re.fullmatch(r'([A-Za-zéûô]+)\s+(\d{1,2}),\s*(\d{4})|(\d{1,2})\s+([A-Za-zéûô]+)\s+(\d{4})',text,re.I)
        if not match:return None
        month,day,year=match.group(1,2,3) if match.group(1) else (match.group(5),match.group(4),match.group(6))
        month_number=next(i for i,names in enumerate(names,1) if month.lower() in names)
        return date(int(year),month_number,int(day)).isoformat()
    except (ValueError,StopIteration):return None


def _visible_field_span(field, literal):
    """Crop only complete visible date/judge observations beside boundary masks.

    A mask remains evidence of suppression for partially visible identities.
    A complete adjacent observation does not reconstruct the masked material or
    claim that an observed judge is the complete panel.
    """
    marker = _SUPPRESSION
    start = re.match(r'(?:\s*'+marker+r'\s+)*\s*', literal).end()
    if field=='judges':
        # Party text may precede a redacted separator. Only a complete name
        # separated from the final marker by whitespace is eligible below.
        last_marker=list(re.finditer(marker,literal))
        if last_marker and re.match(r'\s+\S',literal[last_marker[-1].end():]):
            start=last_marker[-1].end()+len(literal[last_marker[-1].end():])-len(literal[last_marker[-1].end():].lstrip())
    end_match = re.search(r'(?:\s+'+marker+r')+\s*$', literal)
    end = end_match.start() if end_match else len(literal)
    while end > start and literal[end-1].isspace(): end -= 1
    visible = literal[start:end]
    if re.search(marker, visible): return 0, len(literal)
    complete = field == 'decision_date' and _date_value(visible) is not None
    if field == 'judges':
        complete = bool(re.fullmatch(
            r'(?:.{1,100},\s*(?:J\.|JJ\.|D\.J\.|J\.A\.|C\.J\.|A\.C\.J\.|C\.J\.A\.|Prothonotary|Protonotaire)|'
            r'(?:Justice|Judge|Juge)\s+[^<>\s]+(?:\s+[^<>\s]+)+)', visible))
    return (start,end) if complete else (0,len(literal))


def _name_value(literal):
    """Remove explicit procedural role tags, without expanding party aliases."""
    roles = r'\((?:applicants?|respondents?|appellants?|petitioners?|demandeurs?|demanderesses?|défendeurs?|défenderesses?|intimés?|appelants?)\)'
    has_roles = bool(re.search(roles,literal,re.I))
    value=re.sub(roles,'',literal,flags=re.I)
    value=re.sub(r'\s+', ' ',value).strip()
    if has_roles:
        value=re.sub(r',\s+and\s+',' and ',value,flags=re.I)
    return value


_NEUTRAL = re.compile(r'\b(?:18|19|20|21)\d{2}\s+(?:FC|FCA|SCC|CF|CAF|CSC|ONCA|ONSC|ONCJ|BCCA|BCSC|ABCA|ABQB|ABKB|SKCA|SKQB|SKKB|MBCA|MBQB|MBKB|NBCA|NBQB|NBKB|NSCA|NSSC|PECA|PESC|NLCA|NLSC|YKCA|YKSC|NTCA|NTSC|NUCA|NUCJ|QCCA|QCCS|QCCQ|TCC|CCI|CMAC|CACM)\s+\d+\b')
_REPORTER_ABBR = r'(?:F\.?T\.?R\.?(?:\s*(?:Tbed\.?\s*[A-Z]{2}\.?|Uned\.?))?|F\.?C\.?|S\.?C\.?R\.?|D\.?L\.?R\.?|O\.?J\.?|O\.?R\.?|B\.?C\.?L\.?R\.?|W\.?W\.?R\.?|N\.?R\.?|C\.?C\.?C\.?|C\.?R\.?)'
_REPORTER = re.compile(r'(?:\[\d{4}\]\s*(?:\d+\s+)?'+_REPORTER_ABBR+r'\s*(?:\([^)]+\)\s*)?(?:No\.?\s*)?\d+|\d+\s+'+_REPORTER_ABBR+r'\s*(?:\([^)]+\)\s*)?\d+)',re.I)


def _citation_matches(content, field):
    matches=tuple((_NEUTRAL if field=='neutral_citation' else _REPORTER).finditer(content))
    neutral=tuple(_NEUTRAL.finditer(content))
    markers=tuple(re.finditer(_SUPPRESSION,content))
    safe=[]
    for match in matches:
        if field=='reporter_citations' and any(n.start()<match.end() and match.start()<n.end() for n in neutral):
            continue
        contaminated=False
        for marker in markers:
            if marker.start()<match.end() and match.start()<marker.end():
                contaminated=True
            # A locator suffix after a hidden year is not an independent
            # citation. A complete bracket-year begins its own observation.
            if marker.end()<=match.start():
                gap=content[marker.end():match.start()]
                if not gap.strip() and not match.group().startswith('['):
                    contaminated=True
            if marker.start()>=match.end() and not content[match.end():marker.start()]:
                contaminated=True
        if not contaminated:safe.append(match)
    return tuple(safe)


def _neutral_value(literal):
    return re.sub(r'\b(?:CF|CAF|CSC)\b',lambda m:{'CF':'FC','CAF':'FCA','CSC':'SCC'}[m.group()],literal.strip())


def _standalone_citation_block(content):
    """A header line wholly made of citations, docket locators and delimiters."""
    rest=re.sub(_SUPPRESSION,'',content)
    rest=_NEUTRAL.sub('',rest)
    rest=_REPORTER.sub('',rest)
    rest=re.sub(r'\b[A-Z]{1,5}-\d+(?:-\d+)+\b','',rest)
    rest=re.sub(r'</?TempCite>','',rest,flags=re.I)
    return not re.sub(r'[\s;,/()\[\].–—-]+','',rest)


def _court_value(literal):
    value=re.sub(r'\s+',' ',literal).strip()
    return re.sub(r'^(Federal Court of Canada)\s+(Trial Division)$',r'\1, \2',value,flags=re.I)


def _running_caption(content):
    # Citation-bearing abbreviated page captions are not the official style.
    return bool(re.search(r'^RUNNING HEADER\b',content,re.I) or
                _NEUTRAL.search(content) or _REPORTER.search(content) or
                re.search(r'(?:\(\d{4}\)|\[DATE_SUPPRESSED\])[, ]+.*'+_REPORTER_ABBR,content,re.I))


def _comparison(field,value):
    if field=='case_name':
        # Typography and the EN/FR versus separator do not change parties.
        key=''.join(c for c in unicodedata.normalize('NFKD',value.casefold()) if not unicodedata.combining(c))
        key=re.sub(r"[’']",'',key)
        key=re.sub(r'(?<=\s)c\.?(?=\s)','v',key)
        return re.sub(r'[^\w]+',' ',key).strip()
    if field=='neutral_citation':
        return _neutral_value(value)
    if field=='court':
        return {'cour fédérale':'federal court','cour suprême du canada':'supreme court of canada',
                'cour d’appel fédérale':'federal court of appeal',"cour d'appel fédérale":'federal court of appeal'}.get(value.lower(),value.lower())
    return value


@dataclass(frozen=True)
class ProfileValue:
    value: str
    raw_text: str
    span_bytes: tuple[int, int]
    method: str
    status: str
    reason: str
    ref: str


@dataclass(frozen=True)
class ProfileField:
    name: str
    status: str
    check_level: str
    values: tuple[ProfileValue, ...] = ()


@dataclass(frozen=True)
class CaseIdentityProfile:
    case_id: str
    source_role: str
    source_version: str
    source_hash: str
    fields: tuple[ProfileField, ...]
    profile_version: str = PROFILE_VERSION
    extractor_version: str = EXTRACTOR_VERSION

    def field(self, name):
        return next(field for field in self.fields if field.name == name)

    def to_dict(self):
        """Detached HOST record, containing mandatory private source metadata."""
        return asdict(self)


def _judge_key(value):
    value=re.sub(r'\b(?:Justice|Judge|Juge|The Honourable|Mr|Mme|M)\b\.?\s*','',value,flags=re.I)
    value=re.sub(r',\s*(?:J\.|JJ\.|D\.J\.|J\.A\.|C\.J\.|A\.C\.J\.|Prothonotary|Protonotaire)\s*$','',value,flags=re.I)
    return _comparison('case_name',value)


def _field_status(name, found, raw):
    if name=='judges':
        panels=[]; grouped={}
        for item in found:
            if item.method=='self_header_label:judges' and item.status!='suppressed':
                # A comma before another explicit judicial title separates
                # members; a surname/suffix comma remains part of one name.
                members = re.split(r';|\s+(?:and|et)\s+|,\s*(?=(?:Justice|Judge|Juge)\s)', item.value)
                panels.append(frozenset(_judge_key(n) for n in members if n.strip()))
            elif item.method in ('first_paragraph_panel','ending_panel'):
                line_start=raw.rfind(b'\n',0,item.span_bytes[0])+1
                grouped.setdefault((item.method,line_start),set()).add(_judge_key(item.value))
        panels.extend(frozenset(v) for v in grouped.values())
        if len(set(panels))>1:return 'conflicting'
    if name=='reporter_citations' and any(v.status!='suppressed' for v in found):
        return 'explicit'
    distinct={_comparison(name,v.value) for v in found}
    return 'conflicting' if len(distinct)>1 and name not in ('judges','reporter_citations') else (found[0].status if found else 'unknown')


def _ref(case_id, role, version, digest, field, span, method):
    return 'host-profile-' + sha256(repr((PROFILE_VERSION,EXTRACTOR_VERSION,case_id,role,version,digest,field,span,method)).encode()).hexdigest()


def _source(case_id, role, version, expected_hash, raw, index):
    if role not in ('query case','candidate case'):
        raise ValueError('Expected query case or candidate case source role')
    if not isinstance(raw,(bytes,bytearray,memoryview)):
        raise TypeError('Case source must be bytes')
    raw = bytes(raw)
    if sha256(raw).hexdigest() != expected_hash:
        raise ValueError('Case profile source hash mismatch')
    if index is None:
        index = build_index(case_id,version,expected_hash,raw)
    if (not isinstance(index,WholeCaseSourceIndex) or index.version != INDEX_VERSION
            or index.query_case_id != case_id or index.source_version != version
            or index.source_hash != expected_hash or index.raw_bytes != raw):
        raise ValueError('Case profile index source/version mismatch')
    cursor=0
    for part in index.partition:
        if part.span_bytes[0]!=cursor: raise ValueError('Invalid index partition')
        cursor=part.span_bytes[1]
    if cursor!=len(raw): raise ValueError('Incomplete index partition')
    for part in (*index.partition,*index.signals):
        if (part.query_case_id!=case_id or part.source_version!=version or part.source_hash!=expected_hash):
            raise ValueError('Foreign source row in case profile index')
        index.slice(*part.span_bytes).decode('utf-8')
    return raw,index


def build_profile(case_id, source_role, source_version, expected_hash, raw, *, index=None):
    raw,index = _source(case_id,source_role,source_version,expected_hash,raw,index)
    text = raw.decode('utf-8'); values = {name:[] for name in P0}
    # Q2.1's historical query_case_id property is an internal source locator.
    # Candidate case profiles retain their own ID and explicit candidate role.
    regions=profile_source_regions(raw,index)
    header_span=next(((a,b) for kind,a,b in regions if kind=='header'),(0,0))
    header=raw[header_span[0]:header_span[1]].decode('utf-8')
    lines = list(re.finditer(r'[^\r\n]+',header))
    def add(field, start, end, method, status='explicit', value=None, reason='Anchored self-header observation'):
        offset,limit = _visible_field_span(field,text[start:end])
        start,end = start+offset,start+limit
        literal = text[start:end]; span=(len(text[:start].encode()),len(text[:end].encode()))
        if not literal.strip(): return
        if re.search(_SUPPRESSION,literal):
            status='suppressed'; value=literal
        elif field=='neutral_citation':
            value=_neutral_value(literal)
            if value!=literal.strip():reason+='; equivalent French neutral court code normalized lexically'
        elif field=='case_name':
            value=_name_value(literal)
        elif field=='court':
            value=_court_value(literal)
        elif field=='decision_date':
            value=_date_value(literal)
            if value is None:return
        value = literal.strip() if value is None else value
        item=ProfileValue(value,literal,span,method,status,reason,
            _ref(case_id,source_role,source_version,expected_hash,field,span,method))
        if item not in values[field]: values[field].append(item)
    labels = {
        'case_name':r'(?:Case name|Style of cause|Intitulé|Nom de l.affaire)',
        'decision_date':r'(?:Decision date|Date of decision|Date of judgment|Judgment date|Date de (?:la )?décision|Date du jugement)',
        'court':r'(?:Court|Cour|Tribunal)', 'judges':r'(?:Judges?|Before(?:\s*/\s*Devant)?|Coram|Juges?|Devant)',
        'neutral_citation':r'(?:Neutral citation(?:\s*/\s*Référence neutre)?|Référence neutre(?:\s*/\s*Neutral citation)?)',
        'reporter_citations':r'(?:Reporter citations?|Reported citations?|Références? publiées?|Temp\.?\s*Cite|Cite As)',
    }
    official_name_label=any(re.match(labels['case_name']+r'\s*:',line.group().strip(),re.I) for line in lines)
    foreign_header=False
    for line_number,line in enumerate(lines):
        content=line.group().strip(); leading=len(line.group())-len(line.group().lstrip()); start=line.start()+leading
        byte_start=len(text[:start].encode());byte_end=len(text[:start+len(content)].encode())
        if index.lookup(byte_start,byte_end,kinds='quotation'): continue
        if re.fullmatch(r'(?:Decision under review|Décision attaquée|Court below|Appealed decision|Quoted decision|Cited decision)\s*:',content,re.I):
            foreign_header=True
            continue
        if re.match(r'Indexed as\s*:',content,re.I):continue
        if foreign_header:
            if re.match(r'(?:'+ '|'.join(labels.values())+r')\s*:',content,re.I):foreign_header=False
            else:continue
        court_end=start+len(content)
        court_literal=None
        court_match=re.fullmatch(r'(?:(?:Court|Cour|Tribunal)\s*:\s*)?(Federal Court of Canada)',content,re.I)
        if court_match and line_number+1<len(lines):
            following=next((entry for entry in lines[line_number+1:line_number+5] if entry.group().strip()),None)
            gap=header[line.end():following.start()] if following else ''
            if following and len(gap)<=256 and gap.count('\n')<=4 and following.group().strip().lower()=='trial division':
                court_end=following.end()
                court_start=start+court_match.start(1)
                if not index.lookup(len(text[:court_start].encode()),len(text[:court_end].encode()),kinds='quotation'):
                    court_literal=(court_start,court_end)
        if court_literal:
            add('court',*court_literal,'standalone_court_header')
            continue
        # A structured foreign/administrative header item is skipped locally;
        # it must not truncate a later explicit date of the present decision.
        if re.match(r'^(?:Decision under review|Décision attaquée|Hearing(?: date)?|Date (?:of hearing|d.audience)|Signed|Signé|Administrative date)\s*:',content,re.I):continue
        # A line reporting another decision or a party statement cannot become
        # an explicit self-identity merely by containing a lexical match.
        if re.search(r'\b(?:citing|cited|quoted|follows|relies|officer|hearing|audience|applicant submits|demandeur soutient)\b',content,re.I): continue
        labeled=False
        for field,pattern in labels.items():
            match=re.fullmatch(pattern+r'\s*:\s*(.+)',content,re.I)
            if match:
                a=start+match.start(1);b=start+match.end(1)
                matches=_citation_matches(text[a:b],field) if field in ('neutral_citation','reporter_citations') else ()
                if matches:
                    for citation in matches:
                        add(field,a+citation.start(),a+citation.end(),'self_header_label:'+field)
                elif not (field=='reporter_citations' and _NEUTRAL.search(text[a:b]) and not re.search(_SUPPRESSION,text[a:b])):
                    add(field,a,b,'self_header_label:'+field)
                labeled=True
        if labeled: continue
        dated = re.fullmatch(r'(?:Arrêt du|Jugement du|Décision du|Decision of)\s+(.+)',content,re.I)
        if dated:
            add('decision_date',start+dated.start(1),start+dated.end(1),'self_header_label:decision_date')
            continue
        if re.fullmatch(r'(?:Federal Court(?: of (?:Canada|Appeal))?|Supreme Court of Canada|Cour fédérale|Cour suprême du Canada|Cour d.appel fédérale)',content,re.I):
            add('court',start,start+len(content),'standalone_court_header')
        elif re.fullmatch(r'.{1,100},\s*(?:J\.|JJ\.|D\.J\.|J\.A\.|C\.J\.|A\.C\.J\.|C\.J\.A\.|Prothonotary|Protonotaire)',
                          content[slice(*_visible_field_span('judges',content))]):
            add('judges',start,start+len(content),'standalone_judicial_header')
        elif (re.fullmatch(r'.{1,100}\s+(?:v\.|c\.)\s+.{1,100}',content)
              and not official_name_label and not _running_caption(content)
              and not re.search(r'\b(?:Act|Loi|R\.?\s*S\.?\s*C\.?|S\.?\s*C\.?|chapter|chapitre|section|sect\.)\b|\bc\.\s+[A-Z]-\d',content,re.I)):
            add('case_name',start,start+len(content),'standalone_style_header')
        elif (re.fullmatch(r'(?:In the matter of|Dans l.affaire de)\s+.{1,250}',content,re.I)
              and not official_name_label
              and not re.search(r'\b(?:Act|Loi|statute|section|chapitre)\b',content,re.I)
              and not re.fullmatch(r'(?:In the matter of|Dans l.affaire de)\s+(?:an?|the|une?|la)\s+(?:application|request|proceeding|petition|demande|requête)',content,re.I)):
            add('case_name',start,start+len(content),'standalone_matter_caption')
        if _standalone_citation_block(content):
            for field in ('neutral_citation','reporter_citations'):
                for citation in _citation_matches(content,field):
                    add(field,start+citation.start(),start+citation.end(),'standalone_citation_header')
        # A reporter-bearing running caption is its own header observation;
        # prose or a separate cited/appealed decision is never accepted here.
        elif re.fullmatch(r'.{1,100}\s+(?:v\.|c\.)\s+.{1,100}\s+\(\d{4}\),?\s*.+',content):
            tail=re.search(r'\(\d{4}\),?\s*(.+)',content)
            if tail:
                trailing=re.sub(r'\s*\((?:FC|FCA|SCC|CF|CAF|CSC)\)\s*$','',tail.group(1))
                if _standalone_citation_block(trailing):
                    for citation in _citation_matches(trailing,'reporter_citations'):
                        add('reporter_citations',start+tail.start(1)+citation.start(),start+tail.start(1)+citation.end(),'running_caption_reporter')
    # Unlabelled dates are only hypotheses when accompanied by self-header
    # court/judge cues; they never become explicit solely from position.
    date_pattern=r'(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},\s+\d{4}|\d{4}-\d{2}-\d{2}|\d{1,2}\s+(?:janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)\s+\d{4}'
    if values['court'] or values['judges']:
        for number,line in enumerate(lines):
            content=line.group().strip()
            if index.lookup(len(text[:line.start()].encode()),len(text[:line.end()].encode()),kinds='quotation'):continue
            if number and re.search(r'hearing|audience|administrative|officer|under review',lines[number-1].group(),re.I):
                continue
            visible_date=content[slice(*_visible_field_span('decision_date',content))]
            if re.fullmatch('(?:'+date_pattern+r')\.?',visible_date,re.I):
                start=line.start()+len(line.group())-len(line.group().lstrip())
                add('decision_date',start,start+len(content),'unlabelled_self_header_date','inferred',
                    reason='Standalone date with self-header cues; decision versus hearing date unresolved')
    # New regions are limited to own panel cues and initial judicial voice.
    # Writer/signer labels alone never add a person to a complete panel.
    for kind,left,right in regions:
        if kind=='header':continue
        region=raw[left:right].decode('utf-8')
        char_left=len(raw[:left].decode('utf-8'))
        if kind=='publisher_notice':
            notice=re.fullmatch(r'[ \t]*This case is unedited, therefore contains no summary\. This case was originally cited as (.+)\.[ \t]*\r?',region)
            if notice and not index.lookup(left,right,kinds=('quotation','footnote')):
                cited=notice.group(1)
                if _standalone_citation_block(cited):
                    for citation in _citation_matches(cited,'reporter_citations'):
                        a=char_left+notice.start(1)+citation.start();b=char_left+notice.start(1)+citation.end()
                        add('reporter_citations',a,b,'publisher_original_citation',reason='Exact own-case publisher notice in bounded preamble before first paragraph')
            continue
        for line in re.finditer(r'[^\r\n]+',region):
            content=line.group()
            panel=re.match(r'\s*(?:\[\d+\]\s*)?(?:Before|Coram|Devant|Present|Présents?)\s*:\s*(.+)',content,re.I)
            if panel and (kind!='first_paragraph' or re.fullmatch(r'\s*(?:\[\d+\]\s*)?',region[:line.start()])):
                tail=panel.group(1)
                # Explicit title-based members; prose after the first completed
                # sentence is excluded, rather than searched for other names.
                boundary=re.search(r'\.(?:\s+[A-ZÀ-ÖØ-Þ]|\s*$)',tail)
                if boundary:tail=tail[:boundary.start()]
                members=list(re.finditer(r'(?:Justice|Judge|Juge)\s+[A-ZÀ-ÖØ-Þ][\w’\'-]*(?:\s+(?!(?:and|et|As|The|Le|La)\b)[A-ZÀ-ÖØ-Þ][\w’\'-]*)*',tail))
                remainder=tail
                for member in reversed(members):remainder=remainder[:member.start()]+remainder[member.end():]
                if members and not re.sub(r'\b(?:and|et)\b|[\s,;&]+','',remainder,flags=re.I):
                    for member in members:
                        a=char_left+line.start()+panel.start(1)+member.start();b=a+len(member.group())
                        if not index.lookup(len(text[:a].encode()),len(text[:b].encode()),kinds=('quotation','footnote')):
                            add('judges',a,b,kind+'_panel',reason='Explicit own-panel introduction; observed members retain separate source spans')
                continue
            if kind!='first_paragraph':continue
            own_panel=re.fullmatch(r'\s*The present panel is (?P<name>(?:Justice|Judge|Juge) [A-ZÀ-ÖØ-Þ][\w’\'-]*(?:[ \t]+[A-ZÀ-ÖØ-Þ][\w’\'-]*){0,4},[ \t]*(?:J\.|J\.A\.|C\.J\.|A\.C\.J\.))\s*',content)
            if own_panel:
                a=char_left+line.start()+own_panel.start('name');b=char_left+line.start()+own_panel.end('name')
                if not index.lookup(len(text[:a].encode()),len(text[:b].encode()),kinds=('quotation','footnote')):
                    add('judges',a,b,'first_paragraph_panel',reason='Explicit present-panel declaration in bounded first paragraph')
                continue
            voice=re.match(r"\s*\[\d+\]\s*(?P<name>[A-ZÀ-ÖØ-Þ][\w’'-]*(?:[ \t]+[A-ZÀ-ÖØ-Þ][\w’'-]*){0,4},[ \t]*(?:J\.|D\.J\.|J\.A\.|C\.J\.|A\.C\.J\.|Prothonotary|Protonotaire))[ \t]*(?:[:—–]|\r?\n|$)",region) if line.start()==0 else None
            if voice:
                a=char_left+line.start()+voice.start('name');b=char_left+line.start()+voice.end('name')
                if not index.lookup(len(text[:a].encode()),len(text[:b].encode()),kinds=('quotation','footnote')):
                    known={_judge_key(v.value) for v in values['judges']}
                    complete_panel=any(v.method=='self_header_label:judges' or v.method.endswith('_panel') for v in values['judges'])
                    explicit_known={_judge_key(v.value) for v in values['judges'] if v.status=='explicit'}
                    voice_key=_judge_key(voice.group('name'))
                    if voice_key not in explicit_known and (not complete_panel or voice_key in known):
                        add('judges',a,b,'first_paragraph_judicial_voice','inferred',reason='Initial own judicial voice; does not establish the complete panel')
    for item in tuple(values['decision_date']):
        year=re.search(r'\b(?:18|19|20|21)\d{2}\b',item.raw_text)
        if year and item.status!='suppressed':
            # Retain the complete original date evidence for the derived year.
            add('decision_year',len(raw[:item.span_bytes[0]].decode()),len(raw[:item.span_bytes[1]].decode()),
                'year_from_date','inferred',year.group(),'Year derived from date observation; inherits date uncertainty')
    fields=[]
    for name in P0:
        found=tuple(values[name]); status=_field_status(name,found,raw)
        fields.append(ProfileField(name,status,'partially_checked',found))
    fields.extend(ProfileField(name,'unknown','unchecked') for name in P1)
    profile=CaseIdentityProfile(case_id,source_role,source_version,expected_hash,tuple(fields))
    validate_profile(profile,raw)
    return profile


def validate_profile(profile, raw, *, expected_role=None, expected_version=None, expected_case_id=None, expected_hash=None):
    if not isinstance(profile,CaseIdentityProfile): raise ValueError('Expected host CaseIdentityProfile')
    if not isinstance(raw,(bytes,bytearray,memoryview)):raise TypeError('Case source must be bytes')
    raw=bytes(raw)
    try:raw.decode('utf-8')
    except UnicodeDecodeError as exc:raise ValueError('Case source is not strict UTF-8') from exc
    if (profile.profile_version!=PROFILE_VERSION or profile.extractor_version!=EXTRACTOR_VERSION
            or sha256(raw).hexdigest()!=profile.source_hash or
            (expected_role is not None and profile.source_role!=expected_role) or
            (expected_version is not None and profile.source_version!=expected_version) or
            (expected_case_id is not None and profile.case_id!=expected_case_id) or
            (expected_hash is not None and profile.source_hash!=expected_hash)):
        raise ValueError('Case profile source/version/role mismatch')
    if (not isinstance(profile.case_id,str) or not re.fullmatch(r'[0-9]{6}\.txt',profile.case_id)
            or profile.source_role not in ('query case','candidate case') or not isinstance(profile.source_version,str) or not profile.source_version.strip()):
        raise ValueError('Invalid case profile source metadata')
    if tuple(f.name for f in profile.fields)!=P0+P1: raise ValueError('Invalid profile fields')
    for field in profile.fields:
        if field.status not in STATUSES or field.check_level not in CHECK_LEVELS: raise ValueError('Invalid field status')
        if ((not field.values and field.status!='unknown') or (field.values and field.status=='unknown')
                or (field.check_level=='unchecked' and field.values)):
            raise ValueError('Inconsistent field status/check level')
        if field.name in P1 and (field.values or field.check_level!='unchecked' or field.status!='unknown'):
            raise ValueError('Unsupported P1 field must remain unchecked')
        if field.name in P0 and field.check_level!='partially_checked':
            raise ValueError('Extractor only partially checks supported fields')
        expected_status=_field_status(field.name,field.values,raw)
        if field.status!=expected_status: raise ValueError('Field/value status inconsistency')
        for item in field.values:
            methods={'case_name':('standalone_style_header','standalone_matter_caption'),'court':('standalone_court_header',),
                     'judges':('standalone_judicial_header','first_paragraph_panel','ending_panel','first_paragraph_judicial_voice'),'neutral_citation':('standalone_neutral_header','standalone_citation_header'),
                     'reporter_citations':('standalone_citation_header','running_caption_reporter','publisher_original_citation'),
                     'decision_date':('unlabelled_self_header_date',),'decision_year':('year_from_date',)}
            if item.method not in ('self_header_label:'+field.name,*methods.get(field.name,())):
                raise ValueError('Unsupported extraction method for field')
            allowed=('inferred',) if item.method in ('year_from_date','first_paragraph_judicial_voice') else (
                ('inferred','suppressed') if item.method=='unlabelled_self_header_date' else ('explicit','suppressed'))
            if item.status not in allowed:raise ValueError('Unsupported status for extraction method')
            a,b=item.span_bytes
            if type(a) is not int or type(b) is not int or not 0<=a<b<=len(raw): raise ValueError('Invalid profile span')
            try: literal=raw[a:b].decode('utf-8');raw[:a].decode('utf-8');raw[:b].decode('utf-8')
            except UnicodeDecodeError as exc: raise ValueError('Invalid UTF-8 profile span') from exc
            if (literal!=item.raw_text or item.status not in STATUSES or not item.method or not item.reason or
                    item.ref!=_ref(profile.case_id,profile.source_role,profile.source_version,profile.source_hash,field.name,item.span_bytes,item.method)):
                raise ValueError('Profile evidence/ref mismatch')
            if item.method=='year_from_date':
                if (field.name!='decision_year' or item.status!='inferred' or item.value not in re.findall(r'\b(?:18|19|20|21)\d{2}\b',literal)
                        or not any(v.span_bytes==item.span_bytes for v in profile.field('decision_date').values)):
                    raise ValueError('Invalid derived year evidence')
            elif field.name=='decision_date' and item.status!='suppressed':
                if item.value!=_date_value(literal) or _date_value(literal) is None:raise ValueError('Invalid date evidence')
            elif field.name=='neutral_citation' and item.status!='suppressed':
                if item.value!=_neutral_value(literal):raise ValueError('Invalid normalized neutral citation evidence')
            elif field.name=='court' and item.status!='suppressed':
                if item.value!=_court_value(literal):raise ValueError('Invalid normalized court evidence')
            elif field.name=='case_name' and item.status!='suppressed':
                if item.value!=_name_value(literal):raise ValueError('Invalid normalized caption evidence')
            elif item.value!=literal.strip():
                raise ValueError('Profile value differs from original evidence')
            if item.status=='suppressed' and not re.search(_SUPPRESSION,literal):
                raise ValueError('Suppression requires a literal source marker')
            if item.status!='suppressed' and re.search(_SUPPRESSION,literal):
                raise ValueError('Suppressed evidence cannot be explicit')
    return True


def resolve_ref(profile, ref, raw):
    validate_profile(profile,raw)
    matches=[v for f in profile.fields for v in f.values if v.ref==ref]
    if len(matches)!=1: raise ValueError('Unknown or ambiguous host profile ref')
    return matches[0].raw_text
