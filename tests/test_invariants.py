from voiceguard.invariants import verify_invariants


def test_assistant_before_consent_violates_invariant(event_factory):
    events = [
        event_factory(seq=1, event_type="assistant_message", speaker="assistant"),
        event_factory(seq=2, event_type="call_end", speaker="system"),
    ]
    assert any(item.code == "MISSING_PRIOR_CONSENT" for item in verify_invariants(events))


def test_non_monotonic_sequence_is_detected(event_factory):
    events = [
        event_factory(seq=2, event_type="consent"),
        event_factory(seq=1, event_type="call_end", speaker="system"),
    ]
    assert any(item.code == "NON_MONOTONIC_SEQUENCE" for item in verify_invariants(events))


def test_event_after_end_is_detected(event_factory):
    events = [
        event_factory(seq=1, event_type="consent"),
        event_factory(seq=2, event_type="call_end", speaker="system"),
        event_factory(seq=3, event_type="user_message"),
    ]
    assert any(item.code == "EVENT_AFTER_CALL_END" for item in verify_invariants(events))


def test_duplicate_terminal_is_detected(event_factory):
    events = [
        event_factory(seq=1, event_type="consent"),
        event_factory(seq=2, event_type="call_end", speaker="system"),
        event_factory(seq=3, event_type="call_end", speaker="system"),
    ]
    assert any(item.code == "MULTIPLE_CALL_ENDS" for item in verify_invariants(events))
