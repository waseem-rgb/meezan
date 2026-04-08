#!/usr/bin/env python3
"""
Meezan RAG End-to-End Test Script
Tests the complete RAG pipeline: ingestion, retrieval, summary, and QA.

Usage:
    python -m scripts.e2e_rag_test
    python -m scripts.e2e_rag_test --case_id UAE-CASE-0005
    python -m scripts.e2e_rag_test --reingest
    python -m scripts.e2e_rag_test --timeout 8
"""

import argparse
import json
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path
from typing import Dict, List, Optional, Any

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent.parent))

from app.config import get_settings
from app.rag.ingest import (
    get_collection,
    get_all_case_ids,
    get_case_documents,
    reindex_all_cases,
)
from app.rag.retrieve import retrieve_chunks
from app.rag.summary import generate_case_summary, load_case_summary
from app.utils.text_cleaner import detect_reversed_arabic, get_arabic_ratio

settings = get_settings()

# Test queries in Arabic
TEST_QUERIES = [
    ("ما موضوع الدعوى؟", "facts"),
    ("ما طلبات المدعي؟", "plaintiff_requests"),
    ("ما دفوع المدعى عليه؟", "defendant_defenses"),
    ("ما هو الحكم أو النتيجة؟", "judgment"),
]

NOT_FOUND_PHRASE = "غير موجود في المستندات المتاحة"


class TestResult:
    """Container for test results."""
    
    def __init__(self, name: str):
        self.name = name
        self.passed = False
        self.message = ""
        self.details: Dict[str, Any] = {}
        self.duration_ms = 0
    
    def pass_(self, message: str = ""):
        self.passed = True
        self.message = message or "PASS"
        return self
    
    def fail(self, message: str):
        self.passed = False
        self.message = message
        return self
    
    def to_dict(self) -> Dict:
        return {
            "name": self.name,
            "passed": self.passed,
            "message": self.message,
            "duration_ms": self.duration_ms,
            "details": self.details,
        }


def print_result(result: TestResult, verbose: bool = False):
    """Print test result with emoji."""
    emoji = "✓" if result.passed else "✗"
    status = "PASS" if result.passed else "FAIL"
    print(f"  {emoji} [{status}] {result.name}: {result.message} ({result.duration_ms}ms)")
    if verbose and result.details:
        for k, v in result.details.items():
            print(f"      {k}: {v}")


# =============================================================================
# TEST FUNCTIONS
# =============================================================================

def test_index_exists() -> TestResult:
    """Test that ChromaDB index exists and has data."""
    result = TestResult("Index Exists")
    start = time.time()
    
    try:
        collection = get_collection()
        count = collection.count()
        result.duration_ms = int((time.time() - start) * 1000)
        
        if count == 0:
            return result.fail("Index is empty")
        
        result.details["chunk_count"] = count
        return result.pass_(f"{count} chunks")
        
    except Exception as e:
        result.duration_ms = int((time.time() - start) * 1000)
        return result.fail(f"Error: {e}")


def test_case_has_chunks(case_id: str) -> TestResult:
    """Test that a case has chunks in the index."""
    result = TestResult(f"Case Indexed: {case_id}")
    start = time.time()
    
    try:
        collection = get_collection()
        case_data = collection.get(where={"case_id": case_id})
        chunk_count = len(case_data.get("ids", []))
        result.duration_ms = int((time.time() - start) * 1000)
        
        if chunk_count == 0:
            return result.fail("No chunks")
        
        result.details["chunks"] = chunk_count
        return result.pass_(f"{chunk_count} chunks")
        
    except Exception as e:
        result.duration_ms = int((time.time() - start) * 1000)
        return result.fail(f"Error: {e}")


def test_retrieval(case_id: str, query: str, timeout_s: float) -> TestResult:
    """Test retrieval returns chunks within timeout."""
    result = TestResult(f"Retrieval: {query[:25]}...")
    start = time.time()
    
    try:
        chunks = retrieve_chunks(query=query, case_id=case_id, top_k=8)
        result.duration_ms = int((time.time() - start) * 1000)
        
        # Check timeout
        if result.duration_ms > timeout_s * 1000:
            return result.fail(f"Timeout ({result.duration_ms}ms > {timeout_s*1000}ms)")
        
        if not chunks:
            return result.fail("No chunks retrieved")
        
        # Check case scoping
        wrong_case = [c for c in chunks if c.case_id != case_id]
        if wrong_case:
            return result.fail(f"Wrong case chunks: {len(wrong_case)}")
        
        # Check for Arabic content
        arabic_chunks = sum(1 for c in chunks if get_arabic_ratio(c.text_ar or "") > 0.3)
        
        result.details["chunks"] = len(chunks)
        result.details["arabic_chunks"] = arabic_chunks
        result.details["top_score"] = round(chunks[0].score, 4) if chunks else 0
        
        return result.pass_(f"{len(chunks)} chunks, score={result.details['top_score']}")
        
    except Exception as e:
        result.duration_ms = int((time.time() - start) * 1000)
        return result.fail(f"Error: {e}")


def test_chunk_quality(case_id: str) -> TestResult:
    """Test chunk text quality (not reversed)."""
    result = TestResult(f"Chunk Quality: {case_id}")
    start = time.time()
    
    try:
        collection = get_collection()
        case_data = collection.get(
            where={"case_id": case_id},
            limit=10,
            include=["metadatas"]
        )
        
        texts = []
        for meta in (case_data.get("metadatas") or []):
            if meta and "text_ar" in meta:
                texts.append(meta["text_ar"])
        
        result.duration_ms = int((time.time() - start) * 1000)
        
        if not texts:
            return result.fail("No text in chunks")
        
        # Check for reversed text
        reversed_count = sum(1 for t in texts if detect_reversed_arabic(t))
        reversed_ratio = reversed_count / len(texts)
        
        result.details["checked"] = len(texts)
        result.details["reversed"] = reversed_count
        
        if reversed_ratio > 0.3:
            return result.fail(f"{reversed_count}/{len(texts)} reversed")
        
        return result.pass_(f"{len(texts)} OK")
        
    except Exception as e:
        result.duration_ms = int((time.time() - start) * 1000)
        return result.fail(f"Error: {e}")


def test_summary_valid_json(case_id: str) -> TestResult:
    """Test summary is valid JSON with required fields."""
    result = TestResult(f"Summary Schema: {case_id}")
    start = time.time()
    
    try:
        summary = load_case_summary(case_id)
        result.duration_ms = int((time.time() - start) * 1000)
        
        if not summary:
            return result.fail("No summary found")
        
        # Check for structured summary
        structured = summary.get("summary_structured_ar") or summary.get("summary_structured")
        if not structured:
            return result.fail("No structured summary")
        
        # Required fields
        required = ["verified_facts", "plaintiff_requests", "defendant_defenses"]
        missing = [f for f in required if f not in structured]
        
        if missing:
            return result.fail(f"Missing: {missing}")
        
        return result.pass_("Valid schema")
        
    except Exception as e:
        result.duration_ms = int((time.time() - start) * 1000)
        return result.fail(f"Error: {e}")


def test_summary_has_citations(case_id: str) -> TestResult:
    """Test summary has non-empty citations."""
    result = TestResult(f"Summary Citations: {case_id}")
    start = time.time()
    
    try:
        summary = load_case_summary(case_id)
        result.duration_ms = int((time.time() - start) * 1000)
        
        if not summary:
            return result.fail("No summary")
        
        structured = summary.get("summary_structured_ar") or summary.get("summary_structured")
        if not structured:
            return result.fail("No structured data")
        
        # Count citations
        total_citations = 0
        for section in ["verified_facts", "plaintiff_requests", "defendant_defenses"]:
            items = structured.get(section, [])
            for item in items:
                citations = item.get("citations", [])
                total_citations += len(citations)
        
        result.details["citations"] = total_citations
        
        if total_citations < 1:
            return result.fail("No citations")
        
        return result.pass_(f"{total_citations} citations")
        
    except Exception as e:
        result.duration_ms = int((time.time() - start) * 1000)
        return result.fail(f"Error: {e}")


def test_summary_arabic(case_id: str) -> TestResult:
    """Test summary contains Arabic text."""
    result = TestResult(f"Summary Arabic: {case_id}")
    start = time.time()
    
    try:
        summary = load_case_summary(case_id)
        result.duration_ms = int((time.time() - start) * 1000)
        
        if not summary:
            return result.fail("No summary")
        
        # Check Arabic text in structured summary
        structured = summary.get("summary_structured_ar") or summary.get("summary_structured") or {}
        
        # Convert structured data to text for Arabic ratio check
        import json
        text_ar = json.dumps(structured, ensure_ascii=False)
        arabic_ratio = get_arabic_ratio(text_ar)
        
        result.details["arabic_ratio"] = round(arabic_ratio, 2)
        
        if arabic_ratio < 0.2:  # Lower threshold for structured JSON
            return result.fail(f"Low Arabic: {arabic_ratio}")
        
        return result.pass_(f"Arabic={round(arabic_ratio*100)}%")
        
    except Exception as e:
        result.duration_ms = int((time.time() - start) * 1000)
        return result.fail(f"Error: {e}")


def test_qa_response(case_id: str, query: str, timeout_s: float) -> TestResult:
    """Test QA response is valid."""
    result = TestResult(f"QA: {query[:25]}...")
    start = time.time()
    
    try:
        # Just test retrieval + basic response structure
        chunks = retrieve_chunks(query=query, case_id=case_id, top_k=8)
        result.duration_ms = int((time.time() - start) * 1000)
        
        if result.duration_ms > timeout_s * 1000:
            return result.fail(f"Timeout ({result.duration_ms}ms)")
        
        if not chunks:
            # Valid response: no chunks = not_found
            result.details["not_found"] = True
            return result.pass_("Valid (no evidence)")
        
        # Check chunks have Arabic
        arabic_chunks = sum(1 for c in chunks if get_arabic_ratio(c.text_ar or "") > 0.3)
        
        result.details["chunks"] = len(chunks)
        result.details["arabic"] = arabic_chunks
        
        return result.pass_(f"{len(chunks)} chunks")
        
    except Exception as e:
        result.duration_ms = int((time.time() - start) * 1000)
        return result.fail(f"Error: {e}")


# =============================================================================
# MAIN TEST RUNNER
# =============================================================================

def run_case_tests(case_id: str, timeout_s: float, verbose: bool = False) -> List[TestResult]:
    """Run all tests for a case."""
    results = []
    
    print(f"\n━━━ Testing: {case_id} ━━━")
    
    # Basic tests
    result = test_case_has_chunks(case_id)
    results.append(result)
    print_result(result, verbose)
    
    if not result.passed:
        print("  ⚠ Skipping remaining tests")
        return results
    
    # Chunk quality
    result = test_chunk_quality(case_id)
    results.append(result)
    print_result(result, verbose)
    
    # Retrieval tests
    for query, section in TEST_QUERIES:
        result = test_retrieval(case_id, query, timeout_s)
        results.append(result)
        print_result(result, verbose)
    
    # Summary tests
    result = test_summary_valid_json(case_id)
    results.append(result)
    print_result(result, verbose)
    
    result = test_summary_has_citations(case_id)
    results.append(result)
    print_result(result, verbose)
    
    result = test_summary_arabic(case_id)
    results.append(result)
    print_result(result, verbose)
    
    # QA tests
    for query, section in TEST_QUERIES[:2]:  # Test first 2 queries
        result = test_qa_response(case_id, query, timeout_s)
        results.append(result)
        print_result(result, verbose)
    
    return results


def run_test_suite(
    case_ids: Optional[List[str]] = None,
    reingest: bool = False,
    timeout_s: float = 8.0,
    verbose: bool = False
) -> Dict[str, Any]:
    """Run the full E2E test suite."""
    
    print("╔════════════════════════════════════════════════════════════╗")
    print("║         Meezan RAG End-to-End Test Suite                   ║")
    print("╚════════════════════════════════════════════════════════════╝")
    
    start_time = time.time()
    all_results: List[TestResult] = []
    
    # Optionally reingest
    if reingest:
        print("\n[Step 1] Reingesting with --reset_index...")
        try:
            result = reindex_all_cases()
            print(f"  ✓ Reindexed: {result.get('total_chunks', 0)} chunks")
        except Exception as e:
            print(f"  ✗ Reindex failed: {e}")
            return {"success": False, "error": str(e)}
    
    # Global tests
    print("\n━━━ Global Tests ━━━")
    
    result = test_index_exists()
    all_results.append(result)
    print_result(result, verbose)
    
    if not result.passed:
        print("\n⚠ Index empty - run with --reingest")
        return {
            "success": False,
            "error": "Index empty",
            "passed": 0,
            "failed": 1,
        }
    
    # Select cases
    if not case_ids:
        available = get_all_case_ids()
        # Prioritize known test cases
        priority = ["UAE-CASE-0005", "UAE-CASE-0012", "UAE-CASE-0019", "UAE-CASE-0001"]
        case_ids = [c for c in priority if c in available][:2]
        if not case_ids:
            case_ids = available[:2]
    
    print(f"\n[Testing {len(case_ids)} cases with {timeout_s}s timeout]")
    
    # Run case tests
    for case_id in case_ids:
        case_results = run_case_tests(case_id, timeout_s, verbose)
        all_results.extend(case_results)
    
    # Summary
    elapsed = time.time() - start_time
    passed = sum(1 for r in all_results if r.passed)
    failed = sum(1 for r in all_results if not r.passed)
    
    print("\n╔════════════════════════════════════════════════════════════╗")
    print("║                    TEST SUMMARY                            ║")
    print("╠════════════════════════════════════════════════════════════╣")
    print(f"║  Total:    {len(all_results):4}                                        ║")
    print(f"║  Passed:   {passed:4}  ✓                                      ║")
    print(f"║  Failed:   {failed:4}  ✗                                      ║")
    print(f"║  Duration: {elapsed:5.1f}s                                      ║")
    print("╚════════════════════════════════════════════════════════════╝")
    
    success = failed == 0
    
    # Save results
    results_dir = os.path.join(settings.cases_storage_dir, "..", "debug_runs")
    os.makedirs(results_dir, exist_ok=True)
    
    timestamp = datetime.utcnow().strftime('%Y%m%d_%H%M%S')
    results_path = os.path.join(results_dir, f"e2e_test_{timestamp}.json")
    
    with open(results_path, "w", encoding="utf-8") as f:
        json.dump({
            "timestamp": datetime.utcnow().isoformat(),
            "success": success,
            "passed": passed,
            "failed": failed,
            "duration_seconds": round(elapsed, 2),
            "timeout_s": timeout_s,
            "cases_tested": case_ids,
            "results": [r.to_dict() for r in all_results]
        }, f, ensure_ascii=False, indent=2)
    
    print(f"\n📄 Results: {results_path}")
    
    if success:
        print("\n✓ ALL TESTS PASSED")
    else:
        print("\n✗ SOME TESTS FAILED:")
        for r in all_results:
            if not r.passed:
                print(f"  - {r.name}: {r.message}")
    
    return {
        "success": success,
        "passed": passed,
        "failed": failed,
        "duration_seconds": round(elapsed, 2),
        "results_file": results_path,
    }


def main():
    parser = argparse.ArgumentParser(description="Meezan RAG E2E Test")
    
    parser.add_argument("--case_id", type=str, nargs="+", help="Case ID(s) to test")
    parser.add_argument("--reingest", action="store_true", help="Reingest before testing")
    parser.add_argument("--timeout", type=float, default=8.0, help="Timeout per operation (s)")
    parser.add_argument("--verbose", "-v", action="store_true", help="Verbose output")
    
    args = parser.parse_args()
    
    result = run_test_suite(
        case_ids=args.case_id,
        reingest=args.reingest,
        timeout_s=args.timeout,
        verbose=args.verbose
    )
    
    if not result.get("success"):
        sys.exit(1)


if __name__ == "__main__":
    main()
