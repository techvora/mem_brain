#!/bin/bash
set -e
BASE="http://localhost:8000"
echo "=== Executive AI Assistant Smoke Test ==="

# 1. Health check
echo -n "1. Health check... "
curl -sf $BASE/health | python3 -c "import sys,json; d=json.load(sys.stdin); assert d['status']=='ok'" && echo "PASS"

# 2. Login all 5 users
echo "2. Login all users..."
for email_pass in "alice@exec.ai:exec123" "bob@exec.ai:cos123" "carol@exec.ai:asst123" "dave@exec.ai:asst123" "eve@exec.ai:guest123"; do
  email=$(echo $email_pass | cut -d: -f1)
  pass=$(echo $email_pass | cut -d: -f2)
  curl -sf -X POST $BASE/auth/login -H "Content-Type: application/json" \
    -d "{\"email\":\"$email\",\"password\":\"$pass\"}" | \
    python3 -c "import sys,json; d=json.load(sys.stdin); assert 'access_token' in d" && echo "  PASS: $email"
done

# 3. Get alice's token
ALICE_TOKEN=$(curl -sf -X POST $BASE/auth/login -H "Content-Type: application/json" \
  -d '{"email":"alice@exec.ai","password":"exec123"}' | \
  python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

# 4. List memories
echo -n "3. Memory listing (executive >= 6)... "
COUNT=$(curl -sf $BASE/memories -H "Authorization: Bearer $ALICE_TOKEN" | \
  python3 -c "import sys,json; print(len(json.load(sys.stdin)))")
[ "$COUNT" -ge 6 ] && echo "PASS: $COUNT memories" || echo "FAIL: expected >=6, got $COUNT"

# 5. Create a memory
echo -n "4. Create memory... "
MEMORY=$(curl -sf -X POST $BASE/memories \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"memory_class":"personal","title":"Smoke test memory","raw_content":"This is a smoke test preference."}')
MEMORY_ID=$(echo $MEMORY | python3 -c "import sys,json; print(json.load(sys.stdin)['id'])")
echo "PASS: $MEMORY_ID"

# 6. Approve it
echo -n "5. Approve memory... "
curl -sf -X PATCH $BASE/memories/$MEMORY_ID/approve \
  -H "Authorization: Bearer $ALICE_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"visibility_scope":["assistant"]}' | \
  python3 -c "import sys,json; d=json.load(sys.stdin); assert d['approval_status']=='approved'" && echo "PASS"

# 7. Projects list
echo -n "6. Projects list (>= 2)... "
PROJ_COUNT=$(curl -sf $BASE/projects -H "Authorization: Bearer $ALICE_TOKEN" | \
  python3 -c "import sys,json; print(len(json.load(sys.stdin)))")
[ "$PROJ_COUNT" -ge 2 ] && echo "PASS: $PROJ_COUNT projects" || echo "FAIL: expected >=2"

# 8. Carol token + restricted view
CAROL_TOKEN=$(curl -sf -X POST $BASE/auth/login -H "Content-Type: application/json" \
  -d '{"email":"carol@exec.ai","password":"asst123"}' | \
  python3 -c "import sys,json; print(json.load(sys.stdin)['access_token'])")

echo -n "7. Carol RBAC — cannot approve memory (expect 403)... "
HTTP_CODE=$(curl -sf -o /dev/null -w "%{http_code}" -X PATCH $BASE/memories/$MEMORY_ID/approve \
  -H "Authorization: Bearer $CAROL_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"visibility_scope":["assistant"]}' || true)
[ "$HTTP_CODE" == "403" ] && echo "PASS" || echo "FAIL: got $HTTP_CODE"

# 9. Audit log
echo -n "8. Audit log (>= 2 events)... "
AUDIT_COUNT=$(curl -sf $BASE/memories/$MEMORY_ID/audit -H "Authorization: Bearer $ALICE_TOKEN" | \
  python3 -c "import sys,json; print(len(json.load(sys.stdin)))")
[ "$AUDIT_COUNT" -ge 2 ] && echo "PASS: $AUDIT_COUNT events" || echo "FAIL: expected >=2"

echo ""
echo "=== Smoke test complete ==="
