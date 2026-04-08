"""
Render structured case summary JSON into brief UI text.
"""

from typing import Dict, List


def render_summary_brief(data: Dict, lang: str) -> str:
    answer = data.get("answer") or {}
    title = (answer.get("title") or "").strip()
    facts = answer.get("facts") or []
    party_requests = answer.get("party_requests") or []
    defenses = answer.get("defenses_or_reasons") or []
    outcome = answer.get("outcome_or_current_status") or {}
    missing = answer.get("missing_information") or []

    def has_doc_keyword(text: str) -> bool:
        keywords = ["مستند", "مرفق", "فاتورة", "عقد", "إيصال", "محضر", "تقرير", "مراسلة"]
        return any(k in text for k in keywords)

    doc_mentions = []
    for item in facts + party_requests + defenses:
        statement = (item.get("statement") or "").strip()
        if statement and has_doc_keyword(statement):
            doc_mentions.append(statement)

    lines: List[str] = []

    if lang == "ar":
        lines.append("عنوان القضية")
    else:
        lines.append("Case Title")
    if title:
        lines.append(f"- {title}")
    else:
        lines.append(f"- {'غير مذكور صراحة في المستندات المتاحة' if lang == 'ar' else 'Not stated explicitly in available documents'}")

    lines.append("")
    lines.append("الوقائع الثابتة" if lang == "ar" else "Established facts")
    added = 0
    for item in facts:
        fact = (item.get("statement") or "").strip()
        if fact:
            lines.append(f"- {fact}")
            added += 1
        if added >= 10:
            break
    if added == 0:
        lines.append(f"- {'غير مذكور صراحة في المستندات المتاحة' if lang == 'ar' else 'Not stated explicitly in available documents'}")

    lines.append("")
    lines.append("طلبات المدعي" if lang == "ar" else "Claimant requests")
    if party_requests:
        added = False
        for item in party_requests:
            statement = (item.get("statement") or "").strip()
            if statement:
                lines.append(f"- {statement}")
                added = True
        if not added:
            lines.append(f"- {'غير مذكور صراحة في المستندات المتاحة' if lang == 'ar' else 'Not stated explicitly in available documents'}")
    else:
        lines.append(f"- {'غير مذكور صراحة في المستندات المتاحة' if lang == 'ar' else 'Not stated explicitly in available documents'}")

    lines.append("")
    lines.append("دفوع المدعى عليه" if lang == "ar" else "Defendant defenses")
    if defenses:
        for item in defenses:
            statement = (item.get("statement") or "").strip()
            if statement:
                lines.append(f"- {statement}")
    else:
        lines.append(f"- {'غير مذكور صراحة في المستندات المتاحة' if lang == 'ar' else 'Not stated explicitly in available documents'}")

    lines.append("")
    lines.append("المستندات والمرفقات" if lang == "ar" else "Documents and attachments")
    if doc_mentions:
        for s in doc_mentions[:6]:
            lines.append(f"- {s}")
    else:
        lines.append(f"- {'غير مذكور صراحة في المستندات المتاحة' if lang == 'ar' else 'Not stated explicitly in available documents'}")

    lines.append("")
    lines.append("النتيجة / الوضع الحالي" if lang == "ar" else "Outcome / current status")
    out_statement = (outcome.get("statement") or "").strip()
    out_evidence = outcome.get("evidence_ids") or []
    if out_statement and out_evidence:
        lines.append(f"- {out_statement}")
    else:
        lines.append(f"- {'غير مذكور صراحة في المستندات المتاحة' if lang == 'ar' else 'Not stated explicitly in available documents'}")

    lines.append("")
    lines.append("ما ينقص من الملف" if lang == "ar" else "What is missing from the file")
    if missing:
        for item in missing:
            needed = (item.get("needed") or "").strip()
            why = (item.get("why_needed") or "").strip()
            if needed:
                if why:
                    lines.append(f"- {needed} ({why})")
                else:
                    lines.append(f"- {needed}")
    else:
        lines.append(f"- {'غير مذكور صراحة في المستندات المتاحة' if lang == 'ar' else 'Not stated explicitly in available documents'}")

    return "\n".join(lines).strip()
