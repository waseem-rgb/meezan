from fastapi.testclient import TestClient

import app.api.chat as chat_module
from app.main import app


client = TestClient(app)


def test_chat_groundedness_guard(monkeypatch):
    def fake_retrieve_chunks(*args, **kwargs):
        return []

    monkeypatch.setattr(chat_module, "retrieve_chunks", fake_retrieve_chunks)
    chat_module._retrieval_cache.clear()
    chat_module._response_cache.clear()

    resp = client.post(
        "/api/chat",
        json={"case_id": "UAE-CASE-0002", "question": "What are the party requests?", "lang": "en"},
        headers={"x-role": "magistrate", "x-lang": "en"},
    )
    assert resp.status_code == 200
    data = resp.json()
    answer = data.get("answer") or []
    assert isinstance(answer, list)
    assert answer[0]["text"] == "Not found in provided documents."
    assert answer[0]["citations"] == []
    assert data.get("missing_evidence")
    assert data.get("confidence") == "low"
