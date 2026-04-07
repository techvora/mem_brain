import urllib.request
import json

def request(url, method="GET", headers=None, data=None):
    headers = headers or {}
    if data:
        data = json.dumps(data).encode("utf-8")
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method=method)
    try:
        with urllib.request.urlopen(req) as response:
            return json.loads(response.read().decode())
    except urllib.error.HTTPError as e:
        return {"error": e.code, "detail": e.read().decode()}

# Login
login_res = request("http://localhost:8000/auth/login", "POST", data={"email":"alice@exec.ai","password":"exec123"})
token = login_res.get("access_token")
assert token, "Login failed"
auth_hdrs = {"Authorization": f"Bearer {token}"}

print("1. List memories:", len(request("http://localhost:8000/memories", headers=auth_hdrs)))

pending = request("http://localhost:8000/memories/pending", headers=auth_hdrs)
print("2. List pending:", len(pending))

create = request("http://localhost:8000/memories", "POST", headers=auth_hdrs, data={
    "memory_class": "personal", "title": "Test mem", "raw_content": "I prefer dark mode."
})
print("3. Created memory status:", create.get("approval_status"))

pending_id = pending[0]["id"] if pending else None
if pending_id:
    app_res = request(f"http://localhost:8000/memories/{pending_id}/approve", "PATCH", headers=auth_hdrs, data={
        "visibility_scope": ["assistant"]
    })
    print("4. Approve pending:", app_res.get("approval_status"))
    
    audit = request(f"http://localhost:8000/memories/{pending_id}/audit", headers=auth_hdrs)
    print("5. Audit events:", [e["event_type"] for e in audit] if isinstance(audit, list) else audit)

carol_res = request("http://localhost:8000/auth/login", "POST", data={"email":"carol@exec.ai","password":"asst123"})
c_token = carol_res.get("access_token")
c_hdrs = {"Authorization": f"Bearer {c_token}"}
print("6. Carol sees memories:", len(request("http://localhost:8000/memories", headers=c_hdrs)))

if pending_id:
    c_app = request(f"http://localhost:8000/memories/{pending_id}/approve", "PATCH", headers=c_hdrs, data={"visibility_scope":["assistant"]})
    print("7. Carol approve error status:", c_app.get("error"))

