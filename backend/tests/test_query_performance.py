"""Query budgets and correctness checks for indexed, paginated marketplace reads."""
from contextlib import contextmanager
from datetime import datetime, timedelta

import pytest
from sqlalchemy import event, select

from app.database import utc_now
from app.models import Booking, Dispute, Space, User, Vehicle
from app.models.market import uid
from app.routers.market import own
from app.services.accounts import create_user
from app.services.market import AREAS, IST
from test_market import demo  # shared fixture with five seeded marketplace accounts


@contextmanager
def count_selects(engine):
    statements = []
    def before_execute(conn, cursor, statement, params, context, executemany):
        if statement.lstrip().upper().startswith(("SELECT", "WITH")):
            statements.append(statement)
    event.listen(engine, "before_cursor_execute", before_execute)
    try:
        yield statements
    finally:
        event.remove(engine, "before_cursor_execute", before_execute)


def search_params():
    start = (utc_now()+timedelta(days=2)).astimezone(IST).replace(hour=10,minute=0,second=0,microsecond=0)
    return {"area":"Indiranagar","start":start.isoformat(),"end":(start+timedelta(hours=1)).isoformat(),"vehicle":"Car"}


def clone(row, **changes):
    data = {c.name: getattr(row, c.name) for c in row.__table__.columns if c.name != "id"}
    return type(row)(id=uid(), **(data | changes))


def test_search_query_count_does_not_grow_with_listings(client, demo):
    engine = client.app.state.session_factory.kw["bind"]
    params = search_params()
    with count_selects(engine) as original:
        first = client.get("/api/v1/search", params=params)
    assert first.status_code == 200
    assert len(first.json()) == 3
    with client.app.state.session_factory() as db:
        source = db.scalar(select(Space).where(Space.name == "Cedar Courtyard"))
        for i in range(100):
            db.add(clone(source, name=f"Performance bay {i}", bay=f"PERF-{i}"))
        db.commit()
    with count_selects(engine) as expanded:
        response = client.get("/api/v1/search", params={**params,"limit":10})
    assert response.status_code == 200, response.text
    assert response.headers["X-Total-Count"] == "103"
    assert len(response.json()) == 10
    # One config read and one set-based search, independent of candidate count.
    assert len(original) == len(expanded) == 2


def test_search_boundary_conflicts_and_global_pagination(client, demo):
    params = search_params()
    start = datetime.fromisoformat(params["start"])
    end = datetime.fromisoformat(params["end"])
    # Use public grid centers and a radius with a rectangle corner outside the circle.
    lat, lon = 12.98, 77.64
    params.pop("area");params.update(lat=lat,lon=lon,radius=1.2)
    with client.app.state.session_factory() as db:
        source = db.scalar(select(Space).where(Space.name == "Cedar Courtyard"))
        old = db.scalar(select(Booking).where(Booking.status == "COMPLETED"))
        cases = [
            ("Inside radius",lat+.01,lon,None),
            ("Outside radius",lat+.02,lon,None),
            ("Inside rectangle outside circle",lat+.01,lon+.01,None),
            ("Confirmed conflict",lat,lon,"CONFIRMED"),
            ("Unexpired hold",lat,lon,"HELD"),
            ("Expired hold",lat,lon,"EXPIRED_HOLD"),
            ("Adjacent reservation",lat,lon,"ADJACENT"),
        ]
        for i,(name,slat,slon,status) in enumerate(cases):
            space = clone(source,name=name,bay=f"BOUND-{i}",lat=slat,lon=slon)
            db.add(space); db.flush()
            if status:
                db.add(clone(old,group_id=uid(),space_id=space.id,
                             start=end if status=="ADJACENT" else start,
                             end=end+timedelta(hours=1) if status=="ADJACENT" else end,
                             entry=None,exit=None,rating=None,
                             status="HELD" if status=="EXPIRED_HOLD" else ("CONFIRMED" if status=="ADJACENT" else status),
                             expires=utc_now()+timedelta(minutes=-5 if status=="EXPIRED_HOLD" else 5)))
        db.commit()
    for sort in ["recommended","price","distance","rating"]:
        all_rows = client.get("/api/search",params={**params,"sort":sort}).json()
        names = {row["name"] for row in all_rows}
        assert {"Inside radius","Expired hold","Adjacent reservation"} <= names
        assert not ({"Outside radius","Inside rectangle outside circle","Confirmed conflict","Unexpired hold"} & names)
        pages=[]
        for offset in range(0,len(all_rows),2):
            response=client.get("/api/search",params={**params,"sort":sort,"limit":2,"offset":offset})
            assert response.status_code==200,response.text
            assert response.headers["X-Total-Count"]==str(len(all_rows))
            assert response.headers["X-Limit"]=="2"
            assert response.headers["X-Offset"]==str(offset)
            pages.extend(response.json())
        assert pages==all_rows
        assert all("address" not in row and "evidence" not in row for row in all_rows)


def test_list_scope_and_pages(client, demo):
    with client.app.state.session_factory() as db:
        other=create_user(db,"Separate renter","other@example.com","SeparateUser123!",{"driver","owner"})
        v=Vehicle(driver_id=other.id,label="TEST-OTHER",category="Car")
        db.add(v);db.flush()
        source=db.scalar(select(Space).where(Space.name=="Cedar Courtyard"))
        old=db.scalar(select(Booking).where(Booking.status=="COMPLETED"))
        manager=db.scalar(select(Space).where(Space.building=="Tech Square"))
        private=clone(source,owner_id=other.id,name="Private other bay",building="Unassigned location",bay="OTHER")
        db.add(private);db.flush()
        for space in (manager,private):
            b=clone(old,space_id=space.id,driver_id=other.id,vehicle_id=v.id,group_id=uid(),rating=None)
            db.add(b)
        db.flush()
        for booking in db.scalars(select(Booking)):
            db.add(Dispute(booking_id=booking.id,actor_id=booking.driver_id,reason="Synthetic test dispute"))
        db.commit()
    login=client.post("/api/auth/login",json={"email":"other@example.com","password":"SeparateUser123!"})
    assert login.status_code==200
    actors={**demo,"other":{"Authorization":"Bearer "+login.json()["access_token"]}}
    for role,headers in actors.items():
        email="other@example.com" if role=="other" else role+"@parkshare.example.com"
        with client.app.state.session_factory() as db:
            actor=db.scalar(select(User).where(User.email==email))
            expected={b.id for b in db.scalars(select(Booking)) if own(db,actor,b)}
        for path in ("/bookings","/disputes"):
            full=client.get("/api"+path,headers=headers)
            assert full.status_code==200,full.text
            full_rows=full.json()
            assert {row["id" if path=="/bookings" else "booking_id"] for row in full_rows}==expected
            paged=[]
            for offset in range(0,len(full_rows)+1,2):
                r=client.get("/api/v1"+path,headers=headers,params={"limit":2,"offset":offset})
                assert r.status_code==200,r.text
                assert r.headers["X-Total-Count"]==str(len(full_rows))
                paged.extend(r.json())
            assert paged==full_rows
            if role=="guard":
                assert all("address" not in row and "gross" not in row for row in full_rows)
    for role in ("owner","manager","admin","other"):
        owner=actors[role]
        full=client.get("/api/spaces",headers=owner).json()
        r=client.get("/api/spaces",headers=owner,params={"limit":1,"offset":1})
        assert r.status_code==200,r.text
        assert r.headers["X-Total-Count"]==str(len(full))
        assert r.json()==full[1:2]
    full=client.get("/api/reports/earnings",headers=demo["owner"]).json()
    r=client.get("/api/reports/earnings",headers=demo["owner"],params={"limit":1,"offset":1})
    assert r.status_code==200,r.text
    assert r.headers["X-Total-Count"]==str(len(full["entries"]))
    assert r.json()=={**full,"entries":full["entries"][1:2]}


@pytest.mark.parametrize("bad_page",[{"limit":0},{"limit":101},{"limit":-1},{"offset":-1},{"offset":2147483648},{"offset":1}])
def test_pagination_validation(client,demo,bad_page):
    for path in ("/spaces","/bookings","/disputes","/reports/earnings"):
        assert client.get("/api"+path,headers=demo["owner"],params=bad_page).status_code==422
    assert client.get("/api/search",params={**search_params(),**bad_page}).status_code==422


def test_booking_list_query_count_is_bounded(client,demo):
    engine=client.app.state.session_factory.kw["bind"]
    headers=demo["driver"]
    with count_selects(engine) as original:
        first=client.get("/api/bookings",headers=headers,params={"limit":1})
    assert first.status_code==200
    assert first.headers["X-Total-Count"]=="3"
    with client.app.state.session_factory() as db:
        source=db.scalar(select(Booking).where(Booking.status=="COMPLETED"))
        original_space=db.get(Space,source.space_id)
        # Different bays mean the previous per-booking lookups would grow here.
        for i in range(50):
            space=clone(original_space,name=f"Booking budget {i}",bay=f"BOOK-BUDGET-{i}")
            db.add(space);db.flush()
            db.add(clone(source,space_id=space.id,group_id=uid(),rating=None))
        db.commit()
    with count_selects(engine) as expanded:
        response=client.get("/api/bookings",headers=headers,params={"limit":10})
    assert response.status_code==200,response.text
    assert response.headers["X-Total-Count"]=="53"
    assert len(response.json())==10
    assert len(original)==len(expanded)==4
