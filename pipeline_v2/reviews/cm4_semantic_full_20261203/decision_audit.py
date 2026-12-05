"""Persist source-grounded reviewer judgments; does not change accepted decisions."""
from pathlib import Path
from hashlib import sha256
import json
ROOT=Path(__file__).resolve().parents[3];OUT=Path(__file__).resolve().parent
review_raw=(ROOT/'pipeline_v2/reviews/cm4_fresh_053591_20261201/evaluation/terminal-review.json').read_bytes()
review_sha='c0e07daa885f282fa73848042f42726c69ef7b0eba62281a0a07ad41a4853777'
assert sha256(review_raw).hexdigest()==review_sha
review=json.loads(review_raw)
ds=[d for group in review['decisions'].values() for d in group.values()]
# M: evidence of target-identity mismatch; U: identity not established either way.
# V/P/I: reason principally valid / partly valid with unsupported premises / invalid crucial premise.
TABLE='''0 U/P Patent-cost motion; alleged1992 date is application/hearing, no self reporter bridge.
1 M/V MacKay1997 header differs from2004 target.
2 U/P Gibson patent action; topic mismatch alone not identity proof, no reporter bridge.
3 M/V Shore2006 header differs from2004 target.
4 M/V Tremblay-Lamer2006; quoted2004No782 is not selfNo1739.
6 M/V Pelletier2001 differs from2004 target.
7 M/P deMontigny2006 differs; quoting another source alone would not exclude B.
8 M/P B2010 quotes324FTR71/2008FC227; query contains multiple reporter targets.
19 M/P Russell differs fromLagace; opening2013 belongs to reviewed officer decision.
20 M/P Manson differs; opening2012 is reviewed decision date.
21 M/V Russell2016 differs fromLagace2008.
23 M/P Russell differs; opening2012 is administrative decision.
24 M/P O'Keefe differs; opening2011 is administrative decision.
25 M/V Pinard differs fromLagace.
26 M/P Mosley/Gonzalez differs; short opening does not independently prove judgment year.
27 M/V Persaud2012/Russell differs fromLagace2008.
28 M/P Temporary2013 reporter differs from target metadata but is not absolute judgment-date proof.
30 U/P Shore quotesHarrington; No601 selfidentity absent; BquotingC does not independently excludeB.
31 U/P Fawaz/Shore; applicant procedural-fairness argument, no selfNo601 bridge.
32 M/V Crampton2010 header differs from2008.
33 M/V Crampton2010 header differs from2008.
34 U/V Gleason standard-of-review opinion lacks selfNo601 linkage.
35 M/P Fawaz2012 metadata differs; reason does not distinguish applicant argument from holding.
36 M/P Talipoglu2014 metadata differs; date-role distinction needed.
37 M/V Talipoglu2014FC172 differs from2008.
38 M/P Guxholli2013 metadata differs; correctness rule itself not reporter identity.
39 U/V Available para8 back-reference evidence does not establish quoted authority identity.
40 M/V Teitelbaum explicitly quotesHarrington2007FC651; not nestedHarrington authority itself.
41 M/V Doumbouya2007FC1186 explicitly quotesHarrington paragraphs7-12.
42 M/P Shore differs fromHarrington; Buio quotation not exactA8; likelyBuio is speculation.
43 M/P Strickland2014 differs fromHarrington2007; rule discussesStratas/Hughes.
45 U/V Stratas quotation/hardship without selfpara8 identity bridge.
46 M/P Annis differs fromHarrington; events2012 not independently judgment date.
47 M/P Pinard differs; hardship citations not selfpara8; likely-not attribution speculative.
68 M/V Mandamin2011 differs from2005/2008; Uddin quotation not Bidentity.
69 U/V Rennie/Jamaica establishment facts lack reporter identity; nationality not exclusion.
70 M/V July2013 header differs from2005/2008.
71 U/P Shore quotesBuio; selfNo1014/366 absent; quotingBuio alone not exclusion.
72 M/V Somasundaram2014FC1165 differs from2005/2008.
73 U/I Arrival dates2009/2011 and Colombia/Mexico facts are not target judgment identity.
74 M/V Mandamin2011 differs from2005/2008; Uddin cited withinB.
75 M/P B2014 metadata differs; headnote year needs date-role distinction.
76 U/P Mosley/Gonzalez later facts; asserted expected parties/judge not supplied byA.
78 M/V Rothstein/FC differs fromLordLoreburn/HL target; quotesother authorities.
79 M/V Walsh/CanadianArmedForces differs fromLordLoreburn/HL.
80 M/P deMontigny2009 differs fromHL; preserve intermediateRothstein layer.
81 M/V Blanchard/IRBGuideline7 differs fromLordLoreburn/HL.
82 M/V Southcott/FC differs fromHL; rule attributed other authorities.
83 M/V Diner/FCcitizenship differs fromHL; citesFCAfairness rule.
84 M/P Rothstein/labour differs fromHL; expected targetparties unknown.
85 M/P Rothstein1994/TD differs fromHL; accepted b_refs empty, quote-attribution premise not supported there.
86 M/V Barnes2006/FC differs fromHL; fairness passage attributed earlierauthority.
87 M/P Russell/FC quotesFCApara14; distinctHLidentity but additional citation layer skipped.
88 M/V Shore2008 explicitly quotesFCA2002No457, not outerDecary authority itself.
89 M/P Shore differs fromDecary; applicant difference alone invalid, judge mismatch valid.
90 M/P Shore/Rizvi2009 differs fromDecary/FCA; attribution actually points to outerquotation.
91 M/V Beaudry/FC2007 introducesFCA interpretation ofSuresh, different outeridentity.
92 M/V Russell2011 header differs fromDecary/FCA.
93 M/V Bedard2011 explicitly quotesDecary2002, not that authority itself.
94 M/V Shore/FC usesSureshpara34, not selfDecary/FCA.
96 U/V Gagne medicaltopic lacks self324FTR71 bridge.
97 U/P Gonzalez2013FC153 lacks324bridge; year alone not reporter mapping.
98 U/P Mandamin2008 correctnessrule lacks324bridge; asserted date-reporter incompatibility unproven.
100 U/V Russell/Shokohi extrinsicevidence rule lacks324selfbridge.
101 M/P MacKay1997/Mancia; reason inventsLevel fromImmLRfragment, asserted targetname unsupported.
102 U/V Mosley/OlveraRamirez record rule lacks324bridge.
103 U/P Shore/Toora; supplied identity lacks explicit285FTR45mapping; no324bridge.
104 U/P Mainville2010/Saifee; date alone does not establish reporter mismatch.
105 M/P Strickland2013 differs fromLagace2008/Harrington2007; reason mixes different needtargets.
106 M/P Mandamin2011 differs; applicantPRRA/H&Cargument not identity; likelyanother speculative.
107 M/V Ogbebor2011 differs fromnested2007authority.
108 M/P Jama2014/deMontigny differs; reason aggregates four citations acrossneeds.
109 M/V Strickland2013 differs from2007target; subject match not identity.
110 M/P Russell2010 differs; lack-of-metadata premise only true of selected opening.
111 M/P Shore differs fromHarrington; quotedFCAparas9-10 not selfpara7; judge stronger than quoteabsence.
113 M/V Strickland/Chekroun differs fromHarrington; officer dates not judgmentdate.
114 M/P Scott2012 differs fromnestedHarrington; allfourtargetlist imprecise.
115 M/P Kane differs fromouterDecary; brokenD.L.reporter not case name.
116 M/V Diner/Guadron later events differs fromDecary/FCA; noDLR139selfbridge.
117 M/P Noel differs fromDecary; quotesSCCBaker; D.L.is not an authorityname.
118 M/V Kane2012 context differs fromDecary/FCA; noouteridentity bridge.
119 M/P Mandamin/Yoo quotesBaker; identifyingB as D.L.is not proper identity criterion.
120 M/P Kobita2012 differs; notbeingD.L.is category error despite defensible nonselection.
121 M/P Guadron/Diner differs; reason mixes innerBaker and outertarget.
123 M/P Chandidas2013 differs; quotesSCC75; D.L.namingerror.
124 M/P Blais2006 differs fromDecary/FCA; quotesBaker75; D.L.namingerror.
135 M/V Zinn2008 header differs from2007No882.
136 M/P Blais differs fromHarrington; quotesdeMontignythenLutfy; quotechain alone not exclusion.
138 M/V Heneghan2009 header differs from2007.
139 M/P Pinard differs fromHarrington; filename difference irrelevant.
140 M/P Barrak2008 differs; rulequotespriorauthority; reporterdatealone weaker.
141 M/V Zinn2008 header differs from2007; exact selfneutralcitation unnecessary to show mismatch.
142 M/V ZinnOctober2008 header differs from2007.
143 M/P Russell differs fromHarrington; November2010 is officerdecision, notjudgment.
144 M/V Beaudry2010 header differs from2007.'''
mapping={int(line.split(' ',2)[0]):line.split(' ',2)[1:] for line in TABLE.splitlines()}
assert len(mapping)==95
special={
5:('U','I','Officer-decision2004 mistaken for judgment year; unresolved may still be appropriate.'),
22:('MATCH','I','Lagace2008/header/quotedparas match; Bquoting2007C does not defeat outerA-to-B.'),
29:('U','I','A No601 visible; reason falsely says that number suppressed; Bselfidentity still uncertain.'),
44:('MATCH','I','Exactpara8 source matches; comparing A2010 itself withB2007 is invalid.'),
77:('U','I','Mexican applicants belong toA; authority need not share A nationality.'),
95:('M','I','BFC2006 quotesDecaryFCA2002; exactquotation does not establish Bselfidentity.'),
99:('U','I','324FTR71 to2013temporaryreporter mapping invented without sourcebridge; benchmarkFP.'),
112:('LAYER_AMBIGUOUS','P','Near-duplicateLagace text; outerLagace vsnestedHarrington target changes judgment; do not force extraFN.'),
122:('M','I','Reason equates DLR139 outerDecary reporter with Baker; nonselection may still be right.'),
137:('MATCH','V','Harrington2007 paragraph1 identity+quotation match, benchmarkTP.')}
outer=set(range(9,19))|set(range(48,68))|set(range(125,135))
assert len(outer)==40 and len(set(mapping)|set(special)|outer)==145
raw_cache={}
for ref,r in review['source_records'].items():
    c=r['case_id'];raw=raw_cache.setdefault(c,(ROOT/'data/task1_train_files_2026/cases'/c).read_bytes())
    a,b=r['span_bytes'];part=raw[a:b]
    assert sha256(raw).hexdigest()==r['source_hash'] and part.decode('utf-8')==r['text'] and sha256(part).hexdigest()==r['text_sha256']
rows=[]
for i,d in enumerate(ds):
    if i in mapping:
        code,basis=mapping[i];identity,reason=code.split('/')
    elif i in special:identity,reason,basis=special[i]
    else:
        identity='OUTER_TARGET_NOT_PRESERVED';reason='P'
        basis='Reviewed reason and identity evidence: narrative simplifies outerDecary quotation into directBaker/Suresh; negative not thereby proven wrong.'
    rows.append({'index':i,'query_id':d['query_id'],'candidate_id':d['candidate_id'],
        'accepted_label':d['citation_relation'],'accepted_reason':d['reason'],
        'a_refs':d['a_refs'],'identity_refs':d['identity_refs'],'b_refs':d['b_refs'],
        'identity_evidence_assessment':identity,'reason_quality':reason,'review_basis':basis,
        'review_status':'examined_available_evidence_not_benchmark_relabel',
        'deep_identity_label_adjudication':i not in outer})
result={'kind':'human_source_grounded_exhaustive_evidence_audit_not_new_model_labels',
    'terminal_review_sha256':review_sha,
    'pairs_examined':len(rows),'refs_verified':len(review['source_records']),'new_provider_calls':0,
    'definitions':{'M':'evidence supports current-target identity mismatch; local only',
        'U':'identity not established either way','MATCH':'source context links authority toB',
        'V':'reason principally supported','P':'mixed valid and unsupported/simplified premises',
        'I':'important premise invalid/unsupported'},
    'limits':['Not an accuracy score or replacement gold','40 outer-target rows retain explicit layer ambiguity; not40 wrong labels',
        'Reason cap240 limits reasoning reconstruction; no completion invented','Identity evidence and label taxonomy assessed separately'],
    'rows':rows}
folder=OUT/'decisions';folder.mkdir(exist_ok=True)
(folder/'audit.json').write_text(json.dumps(result,ensure_ascii=False,indent=2),encoding='utf-8')
print('EXAMINED',len(rows),'REFS_VERIFIED',len(review['source_records']))
