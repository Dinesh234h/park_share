from datetime import timedelta, timezone
import jwt
from sqlalchemy import select
from app.database import utc_now
from app.models import AuditLog, Configuration, User
from app.core.security import ISSUER, verify_password
from app.services.accounts import create_user
from app.services.configuration import initialize_database

def headers(response):
    return {"Authorization":"Bearer "+response.json()["access_token"]}

def test_health(client):
    assert client.get("/api/health").json()["database"]=="connected"

def test_registration_multi_role_hash_consent_and_utc(client, register):
    r=register()
    assert r.status_code==201, r.text
    body=r.json()
    assert body["user"]["roles"]==["driver","owner"]
    assert "password_hash" not in body["user"]
    with client.app.state.session_factory() as db:
        user=db.scalar(select(User))
        assert user.password_hash.startswith("$argon2id$")
        assert verify_password("StrongPassword12",user.password_hash)
        assert user.consent_at.tzinfo == timezone.utc
        assert user.kyc_status=="not_submitted"
        assert db.scalar(select(AuditLog)).action=="account.registered"

def test_normalized_duplicate_email(register):
    assert register(email="KIRAN@example.com").status_code==201
    assert register(email="kiran@example.com").status_code==409

def test_registration_validation(register):
    for update in [{"consent":False},{"password":"short"},{"roles":[]},{"roles":["admin"]},{"roles":["guard"]},{"email":"invalid"},{"name":"  "},{"kyc_status":"verified"}]:
        assert register(**update).status_code==422

def test_login_profile_and_update(client,register):
    assert register().status_code==201
    r=client.post("/api/auth/login",json={"email":"KIRAN@example.com","password":"StrongPassword12"})
    assert r.status_code==200
    assert client.get("/api/users/me",headers=headers(r)).json()["name"]=="Kiran Rao"
    new=client.patch("/api/users/me",json={"name":"Kiran Kumar"},headers=headers(r))
    assert new.json()["name"]=="Kiran Kumar"
    assert client.patch("/api/users/me",json={"name":"  "},headers=headers(r)).status_code==422

def test_login_failure_and_rate_limit(client,register):
    register()
    body={"email":"kiran@example.com","password":"wrong"}
    for _ in range(3):
        assert client.post("/api/auth/login",json=body).status_code==401
    assert client.post("/api/auth/login",json=body).status_code==429

def test_unknown_email_generic_failure(client):
    assert client.post("/api/auth/login",json={"email":"missing@example.com","password":"wrong"}).json()["detail"]=="Invalid email or password."

def test_auth_required_and_tampered_token(client,register):
    assert client.get("/api/users/me").status_code==401
    r=register()
    token=r.json()["access_token"]
    assert client.get("/api/users/me",headers={"Authorization":"Bearer "+token+"tampered"}).status_code==401

def test_expired_token(client,register):
    uid=register().json()["user"]["id"]
    now=utc_now()
    token=jwt.encode({"sub":str(uid),"iat":now-timedelta(hours=2),"exp":now-timedelta(hours=1),"iss":ISSUER,"jti":"expired"},client.app.state.settings.jwt_secret,algorithm="HS256")
    assert client.get("/api/users/me",headers={"Authorization":"Bearer "+token}).status_code==401

def test_disabled_user_cannot_access(client,register):
    r=register()
    with client.app.state.session_factory() as db:
        user=db.get(User,r.json()["user"]["id"])
        user.active=False; db.commit()
    assert client.get("/api/users/me",headers=headers(r)).status_code==401

def test_multiple_roles_and_escalation_prevention(client,register):
    r=register(roles=["driver"])
    h=headers(r)
    assert client.post("/api/users/me/roles",json={"roles":["owner","manager"]},headers=h).status_code==422
    assert client.post("/api/users/me/roles",json={"roles":["owner"]},headers=h).json()["roles"]==["driver","owner"]
    assert client.post("/api/users/me/roles",json={"roles":["admin"]},headers=h).status_code==422
    assert client.post("/api/users/me/roles",json={"roles":["owner"]},headers=h).status_code==200

def test_admin_access_denied_for_marketplace_users(client,register):
    h=headers(register())
    config=client.get("/api/configuration").json()
    assert client.put("/api/admin/configuration",json=config,headers=h).status_code==403
    assert client.get("/api/admin/overview",headers=h).status_code==403

def test_admin_configuration_read_update_validation_and_audit(client,admin):
    r=client.get("/api/configuration")
    assert r.json()["commission_bps"]==1500
    config=r.json()
    config["commission_bps"]=1200
    assert client.put("/api/admin/configuration",json=config,headers=admin).status_code==200
    assert client.get("/api/configuration").json()["commission_bps"]==1200
    for change in [{"distance_weight":41},{"min_hourly_paise":60000},{"commission_bps":-1},{"commission_bps":12.5}]:
        assert client.put("/api/admin/configuration",json={**config,**change},headers=admin).status_code==422
    with client.app.state.session_factory() as db:
        assert db.get(Configuration,"marketplace").updated_by is not None
        assert db.scalar(select(AuditLog).where(AuditLog.action=="configuration.updated")) is not None

def test_delete_request_idempotent_and_admin_summary(client,register,admin):
    h=headers(register())
    r1=client.post("/api/users/me/deletion-request",headers=h)
    r2=client.post("/api/users/me/deletion-request",headers=h)
    assert r1.json()["deletion_requested_at"]==r2.json()["deletion_requested_at"]
    assert client.get("/api/admin/overview",headers=admin).json()=={"total_users":2,"deletion_requests":1}

def test_staff_cannot_add_public_roles(client,admin):
    assert client.post("/api/users/me/roles",json={"roles":["driver"]},headers=admin).status_code==403
    with client.app.state.session_factory() as db:
        create_user(db,"Gate Guard","guard@example.com","StrongPassword12",{"guard"});db.commit()
    guard=headers(client.post("/api/auth/login",json={"email":"guard@example.com","password":"StrongPassword12"}))
    assert client.post("/api/users/me/roles",headers=guard,json={"roles":["owner"]}).status_code==403
    assert client.get("/api/admin/overview",headers=guard).status_code==403

def test_database_initialization_idempotent(client):
    engine=client.app.state.session_factory.kw["bind"]
    initialize_database(engine,client.app.state.session_factory)
    assert client.get("/api/configuration").status_code==200
