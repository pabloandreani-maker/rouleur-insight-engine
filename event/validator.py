"""Event validator. Validates payloads against schema registry."""

import re
from dataclasses import dataclass
from typing import Any, Dict, Optional, Tuple

import jsonschema
from jsonschema import Draft202012Validator, FormatChecker

from schemas.registry import get_schema

# Error codes per IMPLEMENTATION_PLAN
INVALID_EVENT_NAME = "INVALID_EVENT_NAME"
INVALID_EVENT_VERSION = "INVALID_EVENT_VERSION"
MISSING_FIELD = "MISSING_FIELD"
INVALID_FIELD_TYPE = "INVALID_FIELD_TYPE"

# UUID v4 pattern
UUID_PATTERN = re.compile(
    r"^[0-9a-f]{8}-[0-9a-f]{4}-[1-5][0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$",
    re.IGNORECASE,
)


@dataclass
class ValidationResult:
    """Result of event validation."""

    valid: bool
    event: Optional[Dict[str, Any]] = None
    error_code: Optional[str] = None
    field: Optional[str] = None
    message: Optional[str] = None


def _is_valid_uuid(value: str) -> bool:
    return isinstance(value, str) and bool(UUID_PATTERN.match(value))


def _map_jsonschema_error(error: jsonschema.ValidationError) -> Tuple[str, Optional[str]]:
    """Map jsonschema ValidationError to (error_code, field)."""
    if error.validator == "required":
        return MISSING_FIELD, error.message.split("'")[1] if "'" in error.message else None
    if error.validator in ("type", "const", "enum"):
        return INVALID_FIELD_TYPE, error.path[0] if error.path else error.json_path
    if error.validator == "format":
        return INVALID_FIELD_TYPE, error.path[0] if error.path else "event_id"
    return INVALID_FIELD_TYPE, str(error.path[0]) if error.path else None


def validate(payload: Dict[str, Any]) -> ValidationResult:
    """
    Validate event payload against schema registry.

    Returns ValidationResult with valid=True and event on success,
    or valid=False with error_code, field, message on failure.
    """
    if not isinstance(payload, dict):
        return ValidationResult(
            valid=False,
            error_code=INVALID_FIELD_TYPE,
            field=None,
            message="Payload must be an object",
        )

    event_name = payload.get("event_name")
    event_version = payload.get("event_version")

    # Check event_name type before lookup
    if not isinstance(event_name, str):
        return ValidationResult(
            valid=False,
            error_code=INVALID_FIELD_TYPE,
            field="event_name",
            message="event_name must be a string",
        )
    if not isinstance(event_version, (int, float)) or int(event_version) != event_version:
        return ValidationResult(
            valid=False,
            error_code=INVALID_FIELD_TYPE,
            field="event_version",
            message="event_version must be an integer",
        )
    event_version_int = int(event_version)

    # Resolve schema - unknown event_name or event_version
    schema = get_schema(event_name, event_version_int)
    if schema is None:
        if event_name not in ("article_view", "newsletter_click"):
            return ValidationResult(
                valid=False,
                error_code=INVALID_EVENT_NAME,
                field="event_name",
                message=f"Unknown event_name: {event_name}",
            )
        return ValidationResult(
            valid=False,
            error_code=INVALID_EVENT_VERSION,
            field="event_version",
            message=f"Unsupported event_version: {event_version_int}",
        )

    # Validate event_id as UUID (jsonschema format may not enforce)
    event_id = payload.get("event_id")
    if event_id is not None and not _is_valid_uuid(str(event_id)):
        return ValidationResult(
            valid=False,
            error_code=INVALID_FIELD_TYPE,
            field="event_id",
            message="event_id must be a valid UUID",
        )

    # Required field check: null is invalid for required fields
    required = schema.get("properties", {}).keys()  # schema required is in "required" key
    required_fields = schema.get("required", [])
    for field in required_fields:
        if field not in payload or payload[field] is None:
            return ValidationResult(
                valid=False,
                error_code=MISSING_FIELD,
                field=field,
                message=f"Missing required field: {field}",
            )

    # Full jsonschema validation
    validator = Draft202012Validator(schema, format_checker=FormatChecker())
    errors = list(validator.iter_errors(payload))
    if errors:
        err = errors[0]
        code, field = _map_jsonschema_error(err)
        return ValidationResult(
            valid=False,
            error_code=code,
            field=field,
            message=err.message,
        )

    # Success: return payload (extra fields retained for forward compatibility)
    return ValidationResult(valid=True, event=dict(payload))
