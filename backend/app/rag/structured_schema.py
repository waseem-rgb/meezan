"""
Structured output JSON Schema for Meezan judicial responses.
"""

JUDICIAL_OUTPUT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["language", "case_id", "task", "answer"],
    "properties": {
        "language": {"type": "string", "enum": ["ar", "en"]},
        "case_id": {"type": "string"},
        "task": {"type": "string", "enum": ["case_summary", "qa_answer"]},
        "answer": {
            "type": "object",
            "additionalProperties": False,
            "required": [
                "title",
                "facts",
                "party_requests",
                "defenses_or_reasons",
                "key_dates_and_procedures",
                "evidence_or_attachments",
                "outcome_or_current_status",
                "missing_information",
                "confidence",
            ],
            "properties": {
                "title": {"type": "string"},
                "facts": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["statement", "evidence_ids"],
                        "properties": {
                            "statement": {"type": "string"},
                            "evidence_ids": {"type": "array", "items": {"type": "string"}},
                        },
                    },
                },
                "party_requests": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["statement", "evidence_ids"],
                        "properties": {
                            "statement": {"type": "string"},
                            "evidence_ids": {"type": "array", "items": {"type": "string"}},
                        },
                    },
                },
                "defenses_or_reasons": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["statement", "evidence_ids"],
                        "properties": {
                            "statement": {"type": "string"},
                            "evidence_ids": {"type": "array", "items": {"type": "string"}},
                        },
                    },
                },
                "key_dates_and_procedures": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["date", "event", "evidence_ids"],
                        "properties": {
                            "date": {"type": ["string", "null"]},
                            "event": {"type": "string"},
                            "evidence_ids": {"type": "array", "items": {"type": "string"}},
                        },
                    },
                },
                "evidence_or_attachments": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["statement", "evidence_ids"],
                        "properties": {
                            "statement": {"type": "string"},
                            "evidence_ids": {"type": "array", "items": {"type": "string"}},
                        },
                    },
                },
                "outcome_or_current_status": {
                    "type": "object",
                    "additionalProperties": False,
                    "required": ["statement", "evidence_ids"],
                    "properties": {
                        "statement": {"type": "string"},
                        "evidence_ids": {"type": "array", "items": {"type": "string"}},
                    },
                },
                "missing_information": {
                    "type": "array",
                    "items": {
                        "type": "object",
                        "additionalProperties": False,
                        "required": ["needed", "why_needed"],
                        "properties": {
                            "needed": {"type": "string"},
                            "why_needed": {"type": "string"},
                        },
                    },
                },
                "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
            },
        },
    },
}

CHAT_OUTPUT_SCHEMA = {
    "type": "object",
    "additionalProperties": False,
    "required": ["language", "case_id", "answer", "missing_evidence", "confidence"],
    "properties": {
        "language": {"type": "string", "enum": ["ar", "en"]},
        "case_id": {"type": "string"},
        "answer": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["text", "evidence_ids"],
                "properties": {
                    "text": {"type": "string"},
                    "evidence_ids": {"type": "array", "items": {"type": "string"}},
                },
            },
        },
        "missing_evidence": {
            "type": "array",
            "items": {
                "type": "object",
                "additionalProperties": False,
                "required": ["text", "suggested_document"],
                "properties": {
                    "text": {"type": "string"},
                    "suggested_document": {"type": "string"},
                },
            },
        },
        "confidence": {"type": "string", "enum": ["high", "medium", "low"]},
    },
}
