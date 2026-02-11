"""Unit tests for event validator."""

import pytest

from event.validator import (
    INVALID_EVENT_NAME,
    INVALID_EVENT_VERSION,
    MISSING_FIELD,
    INVALID_FIELD_TYPE,
    ValidationResult,
    validate,
)

VALID_ARTICLE_VIEW = {
    "event_id": "550e8400-e29b-41d4-a716-446655440000",
    "event_name": "article_view",
    "event_version": 1,
    "occurred_at": "2025-02-11T14:30:00.000Z",
    "user_id": "usr_abc123",
    "source": "web",
    "content_id": "art_12345",
}

VALID_NEWSLETTER_CLICK = {
    "event_id": "660e8400-e29b-41d4-a716-446655440001",
    "event_name": "newsletter_click",
    "event_version": 1,
    "occurred_at": "2025-02-11T15:00:00.000Z",
    "user_id": "usr_abc123",
    "source": "newsletter",
    "content_id": "art_12345",
}


def test_valid_article_view() -> None:
    result = validate(VALID_ARTICLE_VIEW)
    assert result.valid
    assert result.event is not None
    assert result.event["event_name"] == "article_view"
    assert result.event["event_id"] == "550e8400-e29b-41d4-a716-446655440000"


def test_valid_newsletter_click() -> None:
    result = validate(VALID_NEWSLETTER_CLICK)
    assert result.valid
    assert result.event is not None
    assert result.event["event_name"] == "newsletter_click"


def test_valid_event_with_optional_fields() -> None:
    payload = {**VALID_ARTICLE_VIEW, "anonymous_id": "anon_xyz", "session_id": "sess_123", "metadata": {"scroll_depth": 75}}
    result = validate(payload)
    assert result.valid
    assert result.event["anonymous_id"] == "anon_xyz"
    assert result.event["session_id"] == "sess_123"
    assert result.event["metadata"] == {"scroll_depth": 75}


def test_valid_event_with_extra_fields_forward_compat() -> None:
    payload = {**VALID_ARTICLE_VIEW, "future_field": "ignored"}
    result = validate(payload)
    assert result.valid
    assert "future_field" in result.event


def test_invalid_event_name() -> None:
    payload = {**VALID_ARTICLE_VIEW, "event_name": "unknown_event"}
    result = validate(payload)
    assert not result.valid
    assert result.error_code == INVALID_EVENT_NAME
    assert "unknown_event" in (result.message or "")


def test_invalid_event_version() -> None:
    payload = {**VALID_ARTICLE_VIEW, "event_version": 2}
    result = validate(payload)
    assert not result.valid
    assert result.error_code == INVALID_EVENT_VERSION


def test_missing_required_field_event_id() -> None:
    payload = {**VALID_ARTICLE_VIEW}
    del payload["event_id"]
    result = validate(payload)
    assert not result.valid
    assert result.error_code == MISSING_FIELD
    assert result.field == "event_id"


def test_missing_required_field_user_id() -> None:
    payload = {**VALID_ARTICLE_VIEW}
    del payload["user_id"]
    result = validate(payload)
    assert not result.valid
    assert result.error_code == MISSING_FIELD
    assert result.field == "user_id"


def test_null_required_field_rejected() -> None:
    payload = {**VALID_ARTICLE_VIEW, "user_id": None}
    result = validate(payload)
    assert not result.valid
    assert result.error_code == MISSING_FIELD


def test_invalid_event_id_not_uuid() -> None:
    payload = {**VALID_ARTICLE_VIEW, "event_id": "not-a-uuid"}
    result = validate(payload)
    assert not result.valid
    assert result.error_code == INVALID_FIELD_TYPE
    assert result.field == "event_id"


def test_invalid_source_enum() -> None:
    payload = {**VALID_ARTICLE_VIEW, "source": "mobile"}
    result = validate(payload)
    assert not result.valid
    assert result.error_code == INVALID_FIELD_TYPE


def test_invalid_event_version_type() -> None:
    payload = {**VALID_ARTICLE_VIEW, "event_version": "1"}
    result = validate(payload)
    assert not result.valid
    assert result.error_code == INVALID_FIELD_TYPE


def test_payload_not_dict() -> None:
    result = validate("not a dict")
    assert not result.valid
    assert result.error_code == INVALID_FIELD_TYPE


def test_empty_user_id_rejected() -> None:
    payload = {**VALID_ARTICLE_VIEW, "user_id": ""}
    result = validate(payload)
    assert not result.valid


def test_empty_content_id_rejected() -> None:
    payload = {**VALID_ARTICLE_VIEW, "content_id": ""}
    result = validate(payload)
    assert not result.valid


def test_optional_fields_null_accepted() -> None:
    payload = {
        **VALID_ARTICLE_VIEW,
        "anonymous_id": None,
        "session_id": None,
    }
    result = validate(payload)
    assert result.valid
