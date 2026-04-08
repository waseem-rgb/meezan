"""
Case ID normalization helpers.
Accepts numeric short codes (e.g., 0003) and resolves to full case IDs.
"""

import os
import re
from typing import Optional

from app.config import get_settings


def resolve_case_id(case_id: Optional[str]) -> str:
    if not case_id:
        return ""

    case_id = case_id.strip()
    if not case_id:
        return ""

    upper = case_id.upper()
    if upper.startswith("UAE-CASE-"):
        return upper

    if re.fullmatch(r"\d{1,6}", case_id):
        padded = case_id.zfill(4)
        candidate = f"UAE-CASE-{padded}"
        settings = get_settings()
        try:
            for cid in os.listdir(settings.cases_storage_dir):
                path = os.path.join(settings.cases_storage_dir, cid)
                if os.path.isdir(path) and cid.endswith(padded):
                    return cid
        except Exception:
            pass
        return candidate

    return case_id
