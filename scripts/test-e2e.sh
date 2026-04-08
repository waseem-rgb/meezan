#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
BACKEND_DIR="$ROOT_DIR/backend"
PYTHON_BIN="$BACKEND_DIR/.venv/bin/python"
if [ ! -x "$PYTHON_BIN" ]; then
  PYTHON_BIN="python"
fi

API_URL="http://127.0.0.1:8015"

function ensure_backend() {
  if curl -s "$API_URL/health" > /dev/null 2>&1; then
    echo "Backend already running on $API_URL"
    return 0
  fi

  echo "Starting backend on $API_URL"
  (cd "$BACKEND_DIR" && ./.venv/bin/uvicorn app.main:app --host 0.0.0.0 --port 8015 > /tmp/meezan-backend.log 2>&1 &)

  for i in {1..30}; do
    if curl -s "$API_URL/health" > /dev/null 2>&1; then
      echo "Backend started"
      return 0
    fi
    sleep 1
  done

  echo "Backend failed to start"
  exit 1
}

ensure_backend

pushd "$BACKEND_DIR" > /dev/null
"$PYTHON_BIN" -m app.rag.rebuild --case 0002
"$PYTHON_BIN" -m app.rag.rebuild --case 0003
popd > /dev/null

"$PYTHON_BIN" - <<'PY'
import json
import sys
import urllib.request

API = "http://127.0.0.1:8015"

def get(path):
    with urllib.request.urlopen(API + path) as resp:
        return json.loads(resp.read().decode('utf-8'))

def post(path, data=None):
    data = data or {}
    req = urllib.request.Request(API + path, data=json.dumps(data).encode('utf-8'), headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req) as resp:
        return json.loads(resp.read().decode('utf-8'))

print("Checking search exact match...")
search = get("/api/cases/search?q=0002&mode=exact&lang=en")
ids = [c['case_id'] for c in search.get('cases', [])]
if ids != ["UAE-CASE-0002"]:
    print("FAIL: search result", ids)
    sys.exit(1)
print("PASS: search exact match")

print("Checking summary EN...")
summary_en = post("/api/cases/UAE-CASE-0002/summary?lang=en&refresh=true")
if summary_en.get('language') != 'en' or 'verified_facts' not in summary_en or 'case_title' not in summary_en:
    print("FAIL: summary EN schema")
    sys.exit(1)
print("PASS: summary EN")

print("Checking summary AR...")
summary_ar = post("/api/cases/UAE-CASE-0002/summary?lang=ar&refresh=true")
if summary_ar.get('language') != 'ar' or 'verified_facts' not in summary_ar or 'case_title' not in summary_ar:
    print("FAIL: summary AR schema")
    sys.exit(1)
print("PASS: summary AR")

print("Checking chat with citations...")
chat_req = {"case_id": "UAE-CASE-0002", "question": "ما هي طلبات الأطراف؟", "lang": "ar"}
chat = post("/api/chat", chat_req)
if 'answer' not in chat or not isinstance(chat.get('answer'), list):
    print("FAIL: chat schema")
    sys.exit(1)
first = chat.get('answer')[0] if chat.get('answer') else {}
if not first.get('citations'):
    print("FAIL: chat missing citations")
    sys.exit(1)
print("PASS: chat schema with citations")

print("E2E PASS")
PY
