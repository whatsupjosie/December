from modules.contextual_meaning import ContextualMeaningResolver

def test_deictic_ambiguity_requests_discriminating_visual_context():
    r=ContextualMeaningResolver(); s=r.resolve(utterance="What the fuck is that?",source_ref="src1")
    assert s.ambiguity_remaining is True
    q=r.information_request(s); assert q["need"]=="referent" and "visual_frame" in q["best_sources"]

def test_attention_can_resolve_deictic_reference_without_claiming_semantic_authority():
    r=ContextualMeaningResolver(); s=r.resolve(utterance="Why is that doing that?",source_ref="src2",attention={"current_focus":"Connection Failed dialog ws://localhost:8787","confidence":.91})
    assert s.referents and s.referents[0]["source"]=="attention"
    assert "attention:current_focus" in s.evidence_refs

def test_witness_can_beat_surface_but_surface_is_preserved():
    r=ContextualMeaningResolver(); s=r.resolve(utterance="That's just great.",source_ref="src3",witnesses=[{"ref":"event:failure","meaning":"sarcastic disapproval of the failure","confidence":.91}])
    assert s.selected_meaning.startswith("sarcastic")
    assert any(c["meaning"]=="That's just great." for c in s.candidate_meanings)
