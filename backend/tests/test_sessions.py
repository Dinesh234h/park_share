"""Session lifecycle, replay protection, browser boundaries and revocation."""
from concurrent.futures import ThreadPoolExecutor
from dataclasses import replace
from datetime import timedelta
import hashlib
import secrets

import jwt
import pytest
from sqlalchemy import select, delete

from app.core.settings import Settings
from app.database import utc_now
from app.models import AuthSession, UsedRefreshToken, User
from app.services.accounts import create_user
from app.services.sessions import COOKIE, CSRF_HEADER, EXPECTED_HEADER

HEAD = {CSRF_HEADER: "1"}
def bearer(data):
    return {"Authorization": "Bearer " + data["access_token"]}
def refresh(client, raw=None, **headers):
    return client.post("/api/auth/refresh", headers={**HEAD, **({"Cookie":f"{COOKIE}={raw}"} if raw else {}), **headers})
def login(client,email="kiran@example.com",password="StrongPassword12"):
    r=client.post("/api/auth/login",json={"email":email,"password":password})
    assert r.status_code==200,r.text
    return r.json()

def test_cookie_rotation_and_reuse(client,register):
    r=register()
    assert r.status_code==201,r.text
    data=r.json()
    raw=client.cookies.get(COOKIE)
    cookie=r.headers["set-cookie"].lower()
    assert "httponly" in cookie and "samesite=strict" in cookie and "path=/api" in cookie
    assert "domain=" not in cookie and raw not in r.text
    claims=jwt.decode(data["access_token"],client.app.state.settings.jwt_secret,algorithms=["HS256"],audience="parkshare-api",issuer="parkshare")
    assert claims["sid"]==data["session_id"] and claims["exp"]-claims["iat"]<=900
    with client.app.state.session_factory() as db:
        assert db.get(AuthSession,data["session_id"]).refresh_hash==hashlib.sha256(raw.encode()).hexdigest()
    assert client.get("/api/users/me",headers=bearer(data)).status_code==200
    assert client.get("/api/users/me").status_code==401
    rotated=refresh(client)
    assert rotated.status_code==200,rotated.text
    new=rotated.json()
    assert new["session_id"]==data["session_id"] and client.cookies.get(COOKIE)!=raw
    with client.app.state.session_factory() as db:
        assert db.get(UsedRefreshToken,hashlib.sha256(raw.encode()).hexdigest()).session_id==data["session_id"]
    assert refresh(client,raw).status_code==401
    assert client.get("/api/users/me",headers=bearer(new)).status_code==401
    assert client.get("/api/users/me",headers=bearer(data)).status_code==401

def test_guessed_token_does_not_revoke(client,register):
    data=register().json()
    raw=client.cookies.get(COOKIE)
    assert refresh(client,data["session_id"]+"."+secrets.token_urlsafe(32)).status_code==401
    assert client.get("/api/users/me",headers=bearer(data)).status_code==200
    assert refresh(client,raw).status_code==200

def test_concurrent_refresh_replay(client,register):
    data=register().json()
    raw=client.cookies.get(COOKIE)
    with ThreadPoolExecutor(max_workers=2) as pool:
        results=list(pool.map(lambda _:refresh(client,raw),range(2)))
    assert sorted(r.status_code for r in results)==[200,401]
    new=next(r.json() for r in results if r.status_code==200)
    assert client.get("/api/users/me",headers=bearer(new)).status_code==401
    assert client.get("/api/users/me",headers=bearer(data)).status_code==401

def test_logout_independent_sessions_and_logout_all(client,register):
    first=register().json()
    second=login(client)
    other=register(email="other@example.com").json()
    rows=client.get("/api/auth/sessions",headers=bearer(second)).json()
    assert {row["id"] for row in rows}=={first["session_id"],second["session_id"]}
    assert [row["id"] for row in rows if row["current"]]==[second["session_id"]]
    # Cookie for a different user must not be refreshed or cleared by old tab.
    response=refresh(client,**{EXPECTED_HEADER:second["session_id"]})
    assert response.status_code==401 and "set-cookie" not in response.headers
    r=client.post("/api/auth/logout",headers={**HEAD,**bearer(first),EXPECTED_HEADER:first["session_id"]})
    assert r.status_code==204 and "set-cookie" not in r.headers
    assert client.get("/api/users/me",headers=bearer(first)).status_code==401
    assert client.get("/api/users/me",headers=bearer(second)).status_code==200
    third=login(client)
    assert client.post("/api/auth/logout-all",headers={**HEAD,**bearer(third)}).status_code==204
    for d in (second,third):
        assert client.get("/api/users/me",headers=bearer(d)).status_code==401
    assert client.get("/api/users/me",headers=bearer(other)).status_code==200

@pytest.mark.parametrize("field",["expires_at","idle_expires_at"])
def test_expiry_checked_on_access_and_refresh(client,register,field):
    data=register().json()
    with client.app.state.session_factory() as db:
        setattr(db.get(AuthSession,data["session_id"]),field,utc_now()-timedelta(seconds=1))
        db.commit()
    assert client.get("/api/users/me",headers=bearer(data)).status_code==401
    assert refresh(client).status_code==401

def test_cookie_endpoints_csrf_and_security_headers(client,register):
    r=register()
    assert r.status_code==201
    assert r.headers["cache-control"]=="no-store"
    assert r.headers["x-content-type-options"]=="nosniff"
    assert r.headers["x-frame-options"]=="DENY"
    assert client.post("/api/auth/refresh").status_code==403
    assert refresh(client,Origin="https://evil.example.com").status_code==403
    assert client.post("/api/auth/logout",headers=HEAD|{"Origin":"https://evil.example.com"}).status_code==403
    assert client.post("/api/auth/login",headers={"Origin":"https://evil.example.com"},json={"email":"kiran@example.com","password":"StrongPassword12"}).status_code==403
    assert refresh(client,Origin="http://testserver").status_code==200
    bad=register(email="invalid",password="unique-secret")
    assert bad.status_code==422 and "unique-secret" not in bad.text

def test_demo_disabled_and_secure_configuration(client,register):
    with client.app.state.session_factory() as db:
        create_user(db,"Demo","admin@parkshare.example.com","StrongPassword12",{"admin"})
        db.commit()
    data=login(client,"admin@parkshare.example.com")
    client.app.state.settings=replace(client.app.state.settings,demo_enabled=False,cookie_secure=True)
    assert client.get("/api/auth/config").json()=={"demo_enabled":False}
    assert client.get("/api/users/me",headers=bearer(data)).status_code==401
    assert refresh(client).status_code==401
    assert client.post("/api/auth/login",json={"email":"admin@parkshare.example.com","password":"StrongPassword12"}).status_code==401
    r=register()
    assert r.status_code==201 and "; secure" in r.headers["set-cookie"].lower()
    assert register(email="driver@parkshare.example.com").status_code==409
    with pytest.raises(ValueError,match="Production requires"):
        Settings(database_url="sqlite://",jwt_secret="x"*40,environment="production")
    Settings(database_url="sqlite://",jwt_secret="x"*40,environment="production",demo_enabled=False,cookie_secure=True,cors_origins=())
