#!/usr/bin/env bash
set -euo pipefail

BACKEND_URL="http://localhost:8015"

if curl -s "$BACKEND_URL/health" > /dev/null 2>&1; then
  echo "Backend already running on $BACKEND_URL"
else
  echo "Backend not running on $BACKEND_URL"
  exit 1
fi

curl -X POST "$BACKEND_URL/api/admin/reindex" \
  -H "x-role: admin" \
  -H "Content-Type: application/json" \
  -d '{}'

echo "\nDemo data seeded."

echo "\nAccess points:"

echo "   API Health: $BACKEND_URL/health"
