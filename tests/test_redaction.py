from voiceguard.redaction import redact_text


def test_email_and_phone_are_redacted():
    result = redact_text("Contact me at alex@example.com or +1 415 555 0123")
    assert "alex@example.com" not in result
    assert "+1 415 555 0123" not in result
    assert "[REDACTED_EMAIL]" in result
    assert "[REDACTED_PHONE]" in result
