import pytest
import os
from app.database import Base,make_database
from fastapi.testclient import TestClient
from app.core.settings import Settings
from app.main import create_app
from app.services.accounts import create_user

@pytest.fixture
def database_url(tmp_path):
    url=os.getenv("PARKSHARE_TEST_POSTGRES_URL")
    if url:
        from sqlalchemy.engine import make_url
        if not (make_url(url).database or "").endswith("_test"):
            pytest.fail("PostgreSQL test database name must end with _test")
        engine,_=make_database(url)
        with engine.begin() as connection:
            Base.metadata.drop_all(connection)
            connection.exec_driver_sql("DROP TABLE IF EXISTS alembic_version")
        engine.dispose()
    return url or f"sqlite:///{tmp_path / 'test.db'}"


@pytest.fixture
def client(database_url):
    app = create_app(Settings(database_url=database_url, jwt_secret="testing-secret-" * 4, login_attempts=3, worker_enabled=False))
    with TestClient(app) as c:
        yield c

@pytest.fixture
def register(client):
    def do_register(**changes):
        body = {"name":"Kiran Rao","email":"kiran@example.com","password":"StrongPassword12","roles":["driver","owner"],"consent":True}
        return client.post("/api/auth/register",json={**body,**changes})
    return do_register

@pytest.fixture
def admin(client):
    with client.app.state.session_factory() as db:
        create_user(db,"Test Admin","admin@example.com","StrongPassword12",{"admin"})
        db.commit()
    response=client.post("/api/auth/login",json={"email":"admin@example.com","password":"StrongPassword12"})
    assert response.status_code == 200
    return {"Authorization":"Bearer "+response.json()["access_token"]}
