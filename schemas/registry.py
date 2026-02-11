"""Event schema registry. Returns JSON schema for (event_name, event_version)."""

from pathlib import Path
from typing import Dict, Optional, Tuple

import json

_SCHEMA_DIR = Path(__file__).parent

# V1 supported event types (event_purchase weight=0)
V1_EVENT_NAMES = frozenset({"article_view", "newsletter_click", "event_purchase"})
V1_EVENT_VERSION = 1

# Cache loaded schemas
_schemas: Dict[Tuple[str, int], dict] = {}


def get_schema(event_name: str, event_version: int) -> Optional[dict]:
    """Return JSON schema for (event_name, event_version), or None if not supported."""
    if event_version != V1_EVENT_VERSION or event_name not in V1_EVENT_NAMES:
        return None

    key = (event_name, event_version)
    if key not in _schemas:
        path = _SCHEMA_DIR / f"{event_name}_v{event_version}.json"
        if not path.exists():
            return None
        with open(path) as f:
            _schemas[key] = json.load(f)

    return _schemas[key]


def is_supported(event_name: str, event_version: int) -> bool:
    """Return True if (event_name, event_version) is supported."""
    return get_schema(event_name, event_version) is not None
