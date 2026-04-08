import pytest

from app.rag.retrieve import retrieve_chunks


def test_retrieval_filtered_by_case_id():
    case_id = "UAE-CASE-0002"
    chunks = retrieve_chunks("وقائع القضية", case_id=case_id, top_k=6)
    if not chunks:
        pytest.skip("No chunks indexed for case; run reindex to validate retrieval filter.")
    assert all(chunk.case_id == case_id for chunk in chunks)
