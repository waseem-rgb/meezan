"""
Structured logging helpers for Meezan APIs.
"""

import json
import logging
from typing import Any, Dict


logger = logging.getLogger("meezan")


def log_event(event: str, payload: Dict[str, Any]) -> None:
    record = {"event": event, **payload}
    try:
        logger.info(json.dumps(record, ensure_ascii=False))
    except Exception:
        logger.info("event=%s payload=%s", event, payload)
