"""Session persistence: Save and Load calculation workspaces as JSON (.dwproj / .json)."""

from __future__ import annotations

import datetime
import json
from typing import Any, Dict

from .. import __app_name__, __version__

SESSION_SCHEMA_VERSION = "2.0"


def save_session(filepath: str, state: Dict[str, Any]) -> None:
    """Serialize application state across all tabs to a JSON project file."""
    payload = {
        "application": __app_name__,
        "app_version": __version__,
        "schema_version": SESSION_SCHEMA_VERSION,
        "saved_at": datetime.datetime.now().isoformat(timespec="seconds"),
        "state": state,
    }
    with open(filepath, "w", encoding="utf-8") as fh:
        json.dump(payload, fh, indent=2, ensure_ascii=False)


def load_session(filepath: str) -> Dict[str, Any]:
    """Load and validate a previously saved JSON session file."""
    with open(filepath, "r", encoding="utf-8") as fh:
        payload = json.load(fh)

    if not isinstance(payload, dict) or "state" not in payload:
        raise ValueError("Invalid session file format: missing 'state' section.")
    if not isinstance(payload["state"], dict):
        raise ValueError("Invalid session file format: 'state' must be a JSON object.")
    return payload["state"]
