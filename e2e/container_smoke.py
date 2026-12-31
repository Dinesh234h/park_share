"""Check a disposable ParkShare demo on loopback only."""
import json
import re
import sys
from urllib.request import Request, urlopen

base = f"http://127.0.0.1:{int(sys.argv[1]) if len(sys.argv)>1 else 8000}"


def read(path, body=None, token=None):
    headers = {}
    if token:
        headers["Authorization"] = "Bearer " + token
    if body:
        headers["Content-Type"] = "application/json"
    request = Request(base + path, json.dumps(body).encode() if body else None, headers)
    with urlopen(request, timeout=10) as response:
        return response.read()


assert json.loads(read("/api/health"))["database"] == "connected"
asset = re.search(r'src="(/assets/[^"]+\.js)"', read("/").decode())
assert asset and b"Parking analytics" in read(asset.group(1))
login = json.loads(read("/api/auth/login", {
    "email": "owner@parkshare.example.com", "password": "ParkShareDemo123!"
}))
report = json.loads(read("/api/reports/analytics", token=login["access_token"]))
assert report["live"] > 0 and len(report["forecast"]["values"]) == 7
print("Frontend, database, owner login, analytics and forecast passed.")
