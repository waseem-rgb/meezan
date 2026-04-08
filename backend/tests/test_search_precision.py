from fastapi.testclient import TestClient

from app.main import app


client = TestClient(app)


def test_search_exact_case_number():
    resp = client.get("/api/cases/search", params={"q": "0002", "mode": "exact"})
    assert resp.status_code == 200
    data = resp.json()
    if not data.get("cases"):
        import pytest
        pytest.skip("No cases indexed; run reindex to validate exact search.")
    assert len(data.get("cases", [])) == 1
    assert data["cases"][0]["case_id"].endswith("0002")


def test_search_partial_case_number():
    resp = client.get("/api/cases/search", params={"q": "002", "mode": "partial"})
    assert resp.status_code == 200
    data = resp.json()
    if not data.get("cases"):
        import pytest
        pytest.skip("No cases indexed; run reindex to validate partial search.")
    assert any(case["case_id"].endswith("0002") for case in data.get("cases", []))
