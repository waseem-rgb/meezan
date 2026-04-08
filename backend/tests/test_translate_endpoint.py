from fastapi.testclient import TestClient

import app.api.translate as translate_module
from app.main import app

client = TestClient(app)


def test_translate_endpoint_batch(monkeypatch):
    def fake_translate_texts(texts, target_lang):
        return [f"{t}-to-{target_lang}" for t in texts]

    monkeypatch.setattr(translate_module, "translate_texts", fake_translate_texts)

    resp = client.post(
        "/api/translate",
        json={"texts": ["Hello", "World"], "target_lang": "ar"},
    )

    assert resp.status_code == 200
    data = resp.json()
    assert data.get("translations") == ["Hello-to-ar", "World-to-ar"]
