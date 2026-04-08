"""
Translation endpoint for chat history.
"""

import json
from typing import List

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, Field
from openai import OpenAI

from app.config import get_settings
from app.utils.logging import log_event

router = APIRouter()
settings = get_settings()

MAX_BATCH = 20
MAX_CHARS = 4000

TRANSLATION_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["translations"],
    "properties": {
        "translations": {"type": "array", "items": {"type": "string"}},
    },
}


class TranslateRequest(BaseModel):
    texts: List[str] = Field(default_factory=list)
    target_lang: str = Field(..., description="ar|en")


def _normalize_texts(texts: List[str]) -> List[str]:
    cleaned = []
    for text in texts:
        if not text:
            cleaned.append("")
            continue
        trimmed = text.strip()
        cleaned.append(trimmed[:MAX_CHARS])
    return cleaned


def _translate_batch(texts: List[str], target_lang: str) -> List[str]:
    if not settings.use_openai:
        raise HTTPException(
            status_code=502,
            detail={
                "error_ar": "تعذر الترجمة لعدم توفر مفتاح OpenAI",
                "error_en": "OpenAI key not configured",
                "code": "OPENAI_NOT_CONFIGURED",
            },
        )

    prompt = (
        "<TARGET_LANG>\n"
        f"{target_lang}\n"
        "</TARGET_LANG>\n\n"
        "<TEXTS>\n"
        f"{json.dumps(texts, ensure_ascii=False)}\n"
        "</TEXTS>\n\n"
        "Return JSON with translations in the same order."
    )

    client = OpenAI(api_key=settings.openai_api_key, max_retries=0)
    response = client.chat.completions.create(
        model=settings.openai_chat_model,
        messages=[
            {
                "role": "system",
                "content": (
                    "You are a translation engine. "
                    "Translate only, do not summarize. "
                    "Preserve names, numbers, and legal terms. "
                    "Output JSON only."
                ),
            },
            {"role": "user", "content": prompt},
        ],
        temperature=0,
        top_p=1,
        max_tokens=1200,
        response_format={
            "type": "json_schema",
            "json_schema": {
                "name": "TranslationSchema",
                "strict": True,
                "schema": TRANSLATION_SCHEMA,
            },
        },
        timeout=12,
    )

    message = response.choices[0].message
    content = getattr(message, "content", None)
    if content:
        data = json.loads(content)
    else:
        parsed = getattr(message, "parsed", None)
        data = parsed if parsed else {}
    translations = data.get("translations") or []
    if len(translations) != len(texts):
        raise HTTPException(
            status_code=502,
            detail={
                "error_ar": "تعذر الترجمة بسبب استجابة غير صحيحة",
                "error_en": "Translation response length mismatch",
                "code": "TRANSLATION_MISMATCH",
            },
        )
    return translations


def translate_texts(texts: List[str], target_lang: str) -> List[str]:
    normalized = _normalize_texts(texts)
    if not normalized:
        return []

    output: List[str] = []
    for i in range(0, len(normalized), MAX_BATCH):
        batch = normalized[i:i + MAX_BATCH]
        output.extend(_translate_batch(batch, target_lang))
    return output


@router.post("/translate")
async def translate_endpoint(request: TranslateRequest):
    if request.target_lang not in ("ar", "en"):
        raise HTTPException(status_code=400, detail={"error": "target_lang must be ar|en"})

    texts = request.texts or []
    if not texts:
        return {"translations": []}

    translations = translate_texts(texts, request.target_lang)
    log_event(
        "translate_request",
        {"count": len(texts), "target_lang": request.target_lang},
    )

    return {"translations": translations}
