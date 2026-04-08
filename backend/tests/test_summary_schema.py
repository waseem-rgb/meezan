from app.rag.summary import get_or_create_summary


def _validate_section_items(items):
    assert isinstance(items, list)
    assert items, "Section should contain at least one item"
    for item in items:
        assert "text" in item
        assert "citations" in item
        assert isinstance(item["citations"], list)


def test_summary_schema_shape():
    case_id = "UAE-CASE-0002"
    summary_ar_payload = get_or_create_summary(case_id, lang="ar", force_refresh=False, use_openai=False)
    summary_en_payload = get_or_create_summary(case_id, lang="en", force_refresh=False, use_openai=False)

    summary_ar = summary_ar_payload.get("summary_structured_ar") or {}
    summary_en = summary_en_payload.get("summary_structured_en") or {}

    for data in (summary_ar, summary_en):
        assert isinstance(data, dict)
        assert data.get("case_id") == case_id
        assert data.get("language") in ("ar", "en")
        assert "case_title" in data
        assert isinstance(data["case_title"], dict)
        assert "text" in data["case_title"]
        assert "citations" in data["case_title"]
        assert "verified_facts" in data
        assert "plaintiff_requests" in data
        assert "defendant_defenses" in data
        assert "key_dates_procedures" in data
        assert "evidence_list" in data
        assert "current_status_outcome" in data
        assert "missing_from_file" in data

        _validate_section_items(data["verified_facts"])
        _validate_section_items(data["plaintiff_requests"])
        _validate_section_items(data["defendant_defenses"])
        assert isinstance(data["key_dates_procedures"], list)
        _validate_section_items(data["current_status_outcome"])
        assert isinstance(data["evidence_list"], list)
        assert isinstance(data["missing_from_file"], list)
