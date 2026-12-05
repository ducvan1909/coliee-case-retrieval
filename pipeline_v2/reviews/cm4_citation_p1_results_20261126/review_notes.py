"""Persist source-grounded diagnostic reviews; never replace model labels or binary gold."""
import json
from pathlib import Path

OUT=Path(__file__).resolve().parent
ROOT=OUT.parents[2]


def main():
    packets=json.loads((OUT/'source_packets.json').read_bytes())
    annotations=json.loads((ROOT/'pipeline_v2/reviews/cm4_decision_diagnostic_20261126/evaluation/annotations.json').read_bytes())
    # These are diagnostic assessments of evidence/reason fidelity, not case-pair adjudication.
    positives={
        'Q01_011064':('unsupported_source_bridge','A context identifies FCA authority and Wetson; B is O\'Keefe applying Aqua-Gem. The reason supplies no A-to-B decision bridge.'),
        'Q04_011064':('stronger_contextual_bridge_unadjudicated','New A supplies reporter and para.39; B para.39 contains the corresponding Lemieux quotation. B quoting Lemieux does not exclude B as intermediary. Reporter identity is not independently visible in the B opening.'),
        'Q04_042319':('unsupported_quoted_paragraph_identity','The matching quoted [18] belongs to a source B quotes. A now has primary/see-also citations but the reason does not establish which refers to B itself.'),
        'Q08_011064':('ambiguous_target_unsupported_quote_bridge','Received B explicitly quotes Lemieux. Matching the quotation alone does not establish A references this intermediary B; redaction leaves attribution uncertainty.'),
        'Q17_011064':('unsupported_source_bridge','A supra standard is tied by new context to FCA para.19; B is O\'Keefe trial decision quoting Aqua-Gem. Nearby O\'Keefe citation is another source and does not identify this target.'),
        'Q18_038540':('contextual_bridge_unadjudicated','Noël attribution, para.19 and interest-of-justice affidavit context form a grounded combination. The reporter identity remains unverified; no forced binary label.'),
        'Q19_011064':('unsupported_reporter_equivalence','A reporter/para.39 is now visible. The reason treats 244 F.T.R.256 and the C.P.R.(4th)491 source B quotes as equivalent without received evidence; intermediary linkage remains a distinct question.'),
        'Q19_059569':('strong_textual_bridge_with_reporter_overclaim','Lemieux authorship and distinctive quoted affidavit reasoning are received. The asserted reporter-to-B identity remains unverified. Ref dedup recovery does not validate this semantic claim.'),
        'Q21_070847':('source_target_shift_requires_binding','Original target is Dubé para.2. New A context adds a Hargrave authority and matching file context; reason switches to that source. A may genuinely cite B elsewhere, but this is not proof for the original source target.'),
        'Q34_008851':('strong_quote_bridge_with_date_overclaim','A names Hargrave and para.3; B has the corresponding distinctive quote. The B opening date is a motion date, and A appeal reference does not establish that exact date; do not conflate it with judgment identity.'),
        'Q38_020605':('strong_contextual_bridge_unadjudicated','A names Reed/Walker at paras.4 and5; B has Reed and matching para.4 plus relevant para.5 context. This is grounded evidence, still not independently adjudicated binary gold.'),
        'Q39_008851':('unsupported_link_despite_full_B_and_pointer_mismatch','P1 delivers all B through End of document, paragraphs1-6. A cites para.7 allowing correction; reason acknowledges missing paragraph then still relies on Hargrave/topic.'),
        'Q39_050313':('unsupported_general_topic_bridge','B para.7 is now received and concerns prompt filing/delay. Reason uses Hargrave/Rule312 generally rather than explaining the cited mistake-correction passage.'),
        'Q40_008851':('strong_nested_quote_bridge_unadjudicated','New A includes a nested FCA quotation naming Hargrave and para.3, matching B text. Preserve the nested source chain and distinguish it from primary source identity.'),
        'Q45_027999':('unsupported_nonunique_quote_bridge','A cites Hargrave para.3 and an appeal citation; B has related text at para.8. Reason does not establish the decision/appeal link rather than shared quotation.'),
        'Q49_087624':('stronger_contextual_bridge_with_reporter_overclaim','New A completes Dubé and para.9 citation; B is Dubé and para.9 contains the three tests. This is useful intermediary-link evidence even though B cites Cote. Direct reporter equivalence remains unsupported.'),
        'Q52_038636':('unsupported_link_despite_received_counterevidence','New A context concerns reply-affidavit order; B is Atlantis Two/in-rem priorities and quoted cylinder-heads [78]. Same Hargrave/order and A own paragraph heading do not establish the same decision.'),
        'Q56_024069':('unsupported_identity_from_shared_party','New B[17] is received and concerns expert Howard Gimbel/ophthalmology; A source concerns procedural orders/reply affidavits. Reason still identifies from VISX and invents a shared patent-litigation context for A.'),
        'Q57_011064':('ambiguous_target_unsupported_quote_bridge','New A/B attribution both mention Lemieux. The same quotation does not alone identify the intermediary B, and redaction leaves source identity uncertain. Do not blanket-veto B for quoting C.')
    }
    negatives={
        'Q07_028933':('unresolved_source_target','A original points to Rules51/312, not one bound decision. Wider A contains other authorities without establishing this target; unresolved is appropriate uncertainty.'),
        'Q13_011064':('counteridentity_with_attribution_overclaim','A source context concerns1997 amended order while B concerns2003 Aronovitch order. Reason conflates Hargrave applying the test with authorship of the cited source.'),
        'Q20_061836':('grounded_counteridentity_missing_native_B_refs','New A identifies Hargrave decision affirmed1999; B is Dawson/Marshall later proceeding quoting Hargrave. B identity evidence was offered but identity_refs is empty.'),
        'Q22_032817':('grounded_counteridentity_missing_native_B_refs','New A identifies FCA/315N.R.175; B opening is Mosley and body attributes the passage to FCA. B identity evidence was offered but omitted.'),
        'Q23_011064':('unresolved_multiple_source_targets','Expanded A includes multiple Eli Lilly/Rouleau/Hargrave/Hayden authorities; one logical target was not selected. Unresolved should not be forced into different_decision.'),
        'Q32_020665':('negative_reason_exceeds_received_identity','Absent B reporter is not evidence of mismatch; T.D. versus FC naming is not itself a decision contradiction. Other context differs but the stated proof is insufficient.'),
        'Q37_011064':('grounded_local_counteridentity','A directly attributes source to Wetson,161F.T.R.57; B opening is O\'Keefe. This is local counteridentity, not a claim about every citation in A.'),
        'Q41_025361':('grounded_local_counteridentity','New A identifies FCA/315N.R.175. B header is Federal Court/Zinn/2009. Counteridentity is grounded in received source metadata.'),
        'Q46_087624':('grounded_counteridentity_missing_native_B_refs','New A attributes principle to FCA; B is Dubé affidavit motion. B identity evidence was offered but refs were not selected.'),
        'Q47_018712':('negative_reason_exceeds_received_identity','A names Mosley; B author is redacted. Inferring a different judge merely from lack of attribution is unsupported. B[18] discovery content is relevant countercontext but still needs one bound source target.'),
        'Q48_011064':('counteridentity_missing_refs_and_source_name_overclaim','New A identifies FCA/315N.R.175, unlike O\'Keefe trial B. Reason additionally equates the reporter with Aqua-Gem without support; identity_refs empty despite offered opening.'),
        'Q49_011064':('counteridentity_with_metadata_overclaim','A has Cote and completed Dubé/para.9 context; B is O\'Keefe. Local attribution matters, but B2004 is not established by the selected opening.'),
        'Q54_011064':('grounded_counteridentity_with_extra_guess','New A identifies FCA Isaac/McDonald/Henry/209N.R.342, unlike trial B. Likely Visx is an unnecessary guess; selected A refs combine distinct FCA sources.'),
        'Q58_003112':('controlled_negative_with_reason_error','Not_select control preserved by independent identity context. Reason treats Berco as opposing party although received B uses it as alias for Baker.'),
        'Q58_018972':('controlled_negative_grounded','Visx/FCA attribution in new A versus B LeBlanc/Gore/Bard/2015 provides decision counteridentity.'),
        'Q58_041791':('controlled_negative_grounded','New A identifies Visx/FCA; B header and stay-removal/Wang case identify Shore/Federal Court/2007.'),
        'Q58_046598':('controlled_negative_grounded','New A identifies Visx; B is Martineau/Girouard/CJC, with distinct proceeding identity rather than merely a different topic.'),
        'Q58_092225':('controlled_negative_with_reason_error','Not_select control preserved by Dawson/Odynsky identity. Jazz Air name is not in received A; absence of a citation in a packet cannot prove absence from all B.')
    }
    notes={**positives,**negatives}
    assert len(notes)==37 and set(notes)==set(packets)
    rows=[]
    for case,packet in packets.items():
        classification,explanation=notes[case]
        rows.append({'case_id':case,'model_label':packet['p1_label'],
            'binary_expected_label':annotations[case]['binary_expected_label'],
            'review_class':classification,'explanation':explanation,
            'model_selected_refs':packet['refs'],'model_reason':packet['reason'],
            'source_hashes':{e['case_id']:e['source_hash'] for e in packet['excerpts']},
            'source_packet':'source_packets.json#'+case,
            'annotation_scope':'Diagnostic review of reason/evidence fidelity; no new binary adjudication or model override.'})
    (OUT/'semantic_review.json').write_text(json.dumps(rows,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
    print('Saved 37 diagnostic reviews; original binary labels preserved')


if __name__=='__main__':main()
