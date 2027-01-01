from datetime import timedelta
from types import SimpleNamespace

from sqlalchemy import select

from app.database import utc_now
from app.models import Booking, Space
from app.services.accounts import create_user
from app.services.market import IST
from app.services.recommendations import city_outlook, rank
from test_market import demo
from test_query_performance import search_params, clone


def test_recommendations_auth_history_and_paging(client, demo):
    path = "/api/recommendations"
    params = search_params()
    assert client.get(path, params=params).status_code == 401
    for role in ("owner", "manager", "guard", "admin"):
        assert client.get(path, params=params, headers=demo[role]).status_code == 403
    def get(**changes):
        return client.get(path, params=params | changes, headers=demo["driver"])
    assert get(priority="unknown").status_code == 422
    assert get(offset=1).status_code == 422
    response = get()
    assert response.status_code == 200, response.text
    assert "no-store" in response.headers["cache-control"]
    data = response.json()
    assert data["history_count"] == 2 and data["city_availability"] is None
    rows = data["results"]
    assert rows[0]["name"] == "Cedar Courtyard"
    assert "You’ve parked here before" in rows[0]["match"]["reasons"]
    assert all(not set(r).intersection({"address", "owner_id", "access", "driver_id"}) for r in rows)
    assert get(priority="budget").json()["results"][0]["name"] == "Metro Corner"
    page = get(limit=1, offset=1)
    assert page.headers["x-total-count"] == str(len(rows))
    assert page.json()["results"] == rows[1:2]
    public = client.get("/api/search", params=params).json()
    assert all("match" not in r for r in public)
    assert public[0]["name"] == "Metro Corner"
    assert get(vehicle="SUV").json()["history_count"] == 0
    assert get(vehicle="Bus").json()["results"] == []


def test_other_driver_cold_start_and_own_bay(client, demo):
    with client.app.state.session_factory() as db:
        driver = create_user(db, "Second Driver", "second@example.com", "StrongPassword12", {"driver","owner"})
        db.flush()
        sample = db.scalar(select(Space).where(Space.name == "Cedar Courtyard"))
        db.add(clone(sample, owner_id=driver.id, name="My private bay", bay="self"))
        db.commit()
    token = client.post("/api/auth/login", json={"email":"second@example.com","password":"StrongPassword12"}).json()["access_token"]
    params = search_params()
    r = client.get("/api/v1/recommendations", params=params | {"driver_id":1},
                   headers={"Authorization":"Bearer "+token}).json()
    assert r["history_count"] == 0
    assert len(r["results"]) == 3
    assert all(x["score"] == x["match"]["base_score"] and x["name"] != "My private bay"
               for x in r["results"])


def test_exclude_conflicts_and_unqualified_history(client, demo):
    params = search_params()
    with client.app.state.session_factory() as db:
        old = db.scalar(select(Booking).where(Booking.status=="COMPLETED"))
        from datetime import datetime
        start = datetime.fromisoformat(params["start"])
        db.add(clone(old, status="CONFIRMED", start=start, end=start+timedelta(hours=1)))
        db.add(clone(old, status="CANCELLED", group_id="excluded"))
        db.add(clone(old, status="COMPLETED", group_id="expired-history",
                     start=old.start-timedelta(days=190), end=old.end-timedelta(days=190)))
        db.add(clone(old, status="COMPLETED"))  # duplicate group
        db.commit()
    data = client.get("/api/recommendations", headers=demo["driver"], params=params).json()
    assert data["history_count"] == 2
    assert len(data["results"]) == 2
    assert all(x["name"] != "Cedar Courtyard" for x in data["results"])


def test_priorities_and_stable_order():
    def rows():
        return [dict(id=k, score=.6, rate=rate, distance=d, covered=True)
                for k,rate,d in [("c",2500,.9),("a",2500,.9),("b",4000,.1)]]
    assert rank(rows(), [], "nearby", 1)[0]["id"] == "b"
    assert rank(rows(), [], "budget", 1)[0]["id"] == "a"
    trips = [SimpleNamespace(rate=2500, space_id="c", covered=True)] * 20
    top = rank(rows(), trips, "balanced", 1)[0]
    assert top["id"] == "c" and top["match"]["history_weight"] == .32


def test_city_signal_scope(monkeypatch):
    from app.services import hourly_demand
    now = utc_now().astimezone(IST)
    def fake_report(db, owner_id, stamp, *, context_hour):
        assert owner_id is None and context_hour == now.hour
        return {"values": [{"eligible_bays":20, "available":2}]}
    monkeypatch.setattr(hourly_demand, "report", fake_report)
    assert city_outlook(None, now+timedelta(days=1), now) == "limited"
    assert city_outlook(None, now+timedelta(days=8), now) is None
    assert city_outlook(None, now, now) is None


def test_city_forecast_requires_history_and_open_operators(client, demo):
    now = utc_now()
    today = now.astimezone(IST).replace(hour=0, minute=0, second=0, microsecond=0)
    arrival = today + timedelta(days=2, hours=21)
    with client.app.state.session_factory() as db:
        third = create_user(db, "Third Owner", "third@example.com", "StrongPassword12", {"owner"})
        sample = db.scalar(select(Space).where(Space.name == "Cedar Courtyard"))
        db.add(clone(sample, owner_id=third.id, bay="extra"))
        db.flush()
        assert city_outlook(db, arrival, now) is None  # insufficient historical activity
        old = db.scalar(select(Booking).where(Booking.status == "COMPLETED"))
        for i in range(1, 57):
            start = today - timedelta(days=i) + timedelta(hours=21)
            db.add(clone(old, start=start, end=start+timedelta(hours=1), group_id=str(i)))
        db.flush()
        assert city_outlook(db, arrival, now) == "plentiful"
        # At noon the manager's overnight bays are closed.
        assert city_outlook(db, arrival-timedelta(hours=9), now) is None
