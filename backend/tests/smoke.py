#!/usr/bin/env python3
"""
Meezan Smoke Tests
Basic tests to verify system functionality

Usage:
    cd backend
    source venv/bin/activate
    python tests/smoke.py
    
    OR with pytest:
    pytest tests/smoke.py -v
"""

import os
import sys

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import httpx
import pytest

BASE_URL = os.getenv("API_URL", "http://localhost:8015")


def test_health_endpoint():
    """Test /health endpoint returns healthy status"""
    print("\n[TEST] Health endpoint...")

    response = httpx.get(f"{BASE_URL}/health", timeout=10)

    assert response.status_code == 200, f"Expected 200, got {response.status_code}"

    data = response.json()
    assert data.get("status") == "healthy", f"Expected healthy status, got {data}"
    assert "status_ar" in data, "Missing Arabic status"

    print(f"  ✓ Health check passed: {data['status']}")
    print(f"  ✓ Arabic: {data['status_ar']}")
    return True


def test_root_endpoint():
    """Test root endpoint returns system info"""
    print("\n[TEST] Root endpoint...")

    response = httpx.get(f"{BASE_URL}/", timeout=10)

    assert response.status_code == 200

    data = response.json()
    assert data.get("system") == "Meezan"
    assert "name_ar" in data

    print(f"  ✓ System: {data['system']}")
    print(f"  ✓ Arabic name: {data['name_ar']}")
    return True


def test_cases_list():
    """Test GET /api/cases returns case list"""
    print("\n[TEST] Cases list endpoint...")

    response = httpx.get(f"{BASE_URL}/api/cases", timeout=10)

    assert response.status_code == 200

    data = response.json()
    assert "cases" in data, "Missing cases in response"
    assert "total" in data, "Missing total count"

    print(f"  ✓ Found {data['total']} cases")

    if data['cases']:
        first_case = data['cases'][0]
        print(f"  ✓ First case: {first_case.get('case_id')}")

    return True


def test_case_detail():
    """Test GET /api/cases/UAE-CASE-0002 returns case detail"""
    print("\n[TEST] Case detail endpoint...")

    case_id = "UAE-CASE-0002"
    response = httpx.get(f"{BASE_URL}/api/cases/{case_id}", timeout=30)

    assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"

    data = response.json()
    assert data.get("case_id") == case_id, "Wrong case_id returned"
    assert "case_number_ar" in data, "Missing Arabic case number"
    assert "document_count" in data, "Missing document count"

    print(f"  ✓ Case ID: {data['case_id']}")
    print(f"  ✓ Arabic: {data['case_number_ar']}")
    print(f"  ✓ Document count: {data['document_count']}")

    return True


def test_chat_magistrate():
    """Test POST /api/chat with magistrate role"""
    print("\n[TEST] Chat with magistrate role...")

    response = httpx.post(
        f"{BASE_URL}/api/chat",
        headers={"x-role": "magistrate", "x-lang": "ar"},
        json={
            "case_id": "UAE-CASE-0002",
            "question": "ما هي وقائع القضية؟",
            "lang": "ar",
        },
        timeout=60,
    )

    assert response.status_code == 200, f"Expected 200, got {response.status_code}: {response.text}"

    data = response.json()
    assert "answer" in data, "Missing answer"
    assert isinstance(data["answer"], list)
    assert "confidence" in data, "Missing confidence"

    first = data["answer"][0] if data["answer"] else {}
    print(f"  ✓ Answer: {first.get('text', '')[:100]}...")
    print(f"  ✓ Citations: {len(first.get('citations') or [])}")
    print(f"  ✓ Confidence: {data['confidence']}")

    return True


def run_all_tests():
    """Run all smoke tests"""
    print("=" * 60)
    print("  Meezan Smoke Tests")
    print("  اختبارات نظام ميزان")
    print("=" * 60)

    tests = [
        test_health_endpoint,
        test_root_endpoint,
        test_cases_list,
        test_case_detail,
        test_chat_magistrate,
    ]

    passed = 0
    failed = 0

    for test_func in tests:
        try:
            if test_func():
                passed += 1
        except Exception as e:
            failed += 1
            print(f"  ✗ Test failed: {test_func.__name__}")
            print(f"    Error: {str(e)}")

    print("\n" + "=" * 60)
    print(f"  Tests completed: {passed} passed, {failed} failed")
    print("=" * 60)

    return failed == 0


if __name__ == "__main__":
    success = run_all_tests()
    sys.exit(0 if success else 1)
