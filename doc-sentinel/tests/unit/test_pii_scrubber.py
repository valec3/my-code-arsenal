"""Unit tests for the PII scrubber."""

from doc_sentinel.domain.pii_scrubber import scrub_pii


def test_scrub_pii_redacts_sensitive_tokens_and_counts() -> None:
    sample = (
        "Contact: ana.perez@example.com, DNI: 12345678, "
        "Phone: +51 999-888-777, Key: sk-abcdefghijklmnop1234."
    )
    cleaned, counts = scrub_pii(sample)

    assert "ana.perez@example.com" not in cleaned
    assert "12345678" not in cleaned
    assert "999-888-777" not in cleaned
    assert "sk-abcdefghijklmnop1234" not in cleaned
    assert counts == {"email": 1, "gov_id": 1, "phone": 1, "secret_token": 1}
