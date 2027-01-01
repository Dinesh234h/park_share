from datetime import timedelta
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace
import pytest
from sqlalchemy import select
from app.database import utc_now
from app.models import Booking,Space,Ledger,Vehicle
from app.services.market import *
from scripts.seed_demo import seed
from app.models.market import uid

@pytest.fixture
def demo(client):
    with client.app.state.session_factory() as db:seed(db)
    def login(role):
        r=client.post('/api/auth/login',json={'email':role+'@parkshare.example.com','password':'ParkShareDemo123!'})
        assert r.status_code==200,r.text
        return {'Authorization':'Bearer '+r.json()['access_token']}
    return {role:login(role) for role in ['driver','owner','manager','guard','admin']}

@pytest.fixture
def reservation(client,demo):
    start=utc_now()+timedelta(days=2)
    end=start+timedelta(hours=1)
    # choose a time safely inside the seed's midnight-to-midnight window
    start=start.astimezone(IST).replace(hour=10,minute=0,second=0,microsecond=0);end=start+timedelta(hours=1)
    params={'area':'Indiranagar','start':start.isoformat(),'end':end.isoformat(),'vehicle':'Car'}
    rows=client.get('/api/search',params=params).json()
    assert len(rows)>=3,rows
    v=client.get('/api/vehicles',headers=demo['driver']).json()[0]
    return {'space_id':rows[0]['id'],'vehicle_id':v['id'],'windows':[{'start':start.isoformat(),'end':end.isoformat()}]}

def post(client,path,h,json=None):return client.post('/api'+path,headers=h,json=json)
def test_money_math():
    assert pricing(2500,5400)=={'gross':3750,'commission':563,'payout':3187}
    assert pricing(10000,3600)=={'gross':10000,'commission':1500,'payout':8500}
    assert pricing(15000,1800)['gross']==7500
@pytest.mark.parametrize('util,gross,net',[(1,440000,374000),(.8,352000,299200),(.6,264000,224400),(.4,176000,149600)])
def test_residential_projection(util,gross,net):
    p=pricing(2500,176*3600*util);assert p['gross']==gross and p['payout']==net
def test_commercial_projection():
    p=pricing(1500,50*11*30*3600*.6);assert p=={'gross':14850000,'commission':2227500,'payout':12622500}
def test_haversine():
    assert distance(12,77,12,77)==0
    assert distance(0,0,0,1)==pytest.approx(111.195,abs=.01)
def test_overlap():
    assert not overlap(1,2,2,3)
    assert overlap(1,3,2,4) and overlap(1,4,2,3) and overlap(1,3,1,3)
@pytest.mark.parametrize('identity,permission,expiry,access,want',[
    ('fraud','verified',1,'gate','REJECTED'),('verified','refused',1,'gate','REJECTED'),('pending','verified',1,'gate','VERIFY_FIRST'),('verified','verified',-1,'gate','VERIFY_FIRST'),('verified','verified',1,'','MODIFY_LISTING'),('verified','verified',1,'gate','LIVE')])
def test_trust(identity,permission,expiry,access,want):
    assert trust(identity,permission,utc_now()+timedelta(days=expiry),access)==want
def test_overnight_and_blackout():
    s=SimpleNamespace(days=[0],opens='20:00',closes='07:00',blackouts=[])
    a=datetime(2027,1,4,21,tzinfo=IST);b=a+timedelta(hours=8)
    assert within(s,a,b)
    assert not within(s,a,b+timedelta(hours=3))
    s.blackouts=[{'start':(a+timedelta(hours=1)).isoformat(),'end':(a+timedelta(hours=2)).isoformat()}]
    assert not within(s,a,b)
def test_search_privacy_ranking(client,demo,reservation):
    w=reservation['windows'][0];rows=client.get('/api/search',params={'area':'Indiranagar',**w,'vehicle':'Car'}).json()
    assert all(x['verified'] and x['status']=='LIVE' and 'address' not in x and 'evidence' not in x for x in rows)
    assert rows==sorted(rows,key=lambda x:(-x['score'],x['distance'],x['rate'],x['id']))
def test_search_rating_average_and_unrated_fallback(client,demo):
    start=(utc_now()+timedelta(days=2)).astimezone(IST).replace(hour=10,minute=0,second=0,microsecond=0)
    params={'area':'Indiranagar','start':start.isoformat(),'end':(start+timedelta(hours=1)).isoformat(),'vehicle':'Car'}
    with client.app.state.session_factory() as db:
        completed=list(db.scalars(select(Booking).where(Booking.status=='COMPLETED').order_by(Booking.start)))
        assert len(completed)==2
        completed[0].rating=5
        completed[1].rating=2
        db.commit()
    response=client.get('/api/search',params=params)
    assert response.status_code==200,response.text
    rows=response.json()
    assert rows
    assert all(row['rating']==3.5 and not row['new_owner'] for row in rows)
    assert all(row['components'][2]==pytest.approx(0.14) for row in rows)
    with client.app.state.session_factory() as db:
        for booking in db.scalars(select(Booking).where(Booking.rating!=None)):
            booking.rating=None
        db.commit()
    response=client.get('/api/search',params=params)
    assert response.status_code==200,response.text
    rows=response.json()
    assert rows
    assert all(row['rating']==3.0 and row['new_owner'] for row in rows)
    assert all(row['components'][2]==pytest.approx(0.12) for row in rows)
def test_hold_capture_idempotent_refund(client,demo,reservation):
    h=demo['driver'];q=post(client,'/quotes',h,reservation).json()
    r=post(client,'/bookings',h,reservation);assert r.status_code==201,r.text
    b=r.json()[0];assert b['gross']==q['gross'] and b['status']=='HELD' and 'address' not in b
    assert post(client,'/bookings',h,reservation).status_code==409
    id=b['id']
    for _ in range(2):
        r=post(client,f'/bookings/{id}/pay',h,{'success':True});assert r.status_code==200,r.text
        assert r.json()[0]['status']=='CONFIRMED' and 'otp' in r.json()[0] and 'address' in r.json()[0]
    assert client.get('/api/bookings/'+id+'/receipt.pdf',headers=h).content.startswith(b'%PDF')
    assert post(client,f'/bookings/{id}/cancel',h).json()['payment']=='REFUNDED'
    with client.app.state.session_factory() as db:
        rows=list(db.scalars(select(Ledger).where(Ledger.booking_id==id)))
        assert len(rows)==2 and sum(x.gross for x in rows)==0 and sum(x.payout for x in rows)==0
    assert post(client,'/bookings',h,reservation).status_code==201
def test_parallel_same_bay(client,demo,reservation):
    with ThreadPoolExecutor(2) as pool:
        rs=list(pool.map(lambda _:post(client,'/bookings',demo['driver'],reservation).status_code,range(2)))
    assert sorted(rs)==[201,409]
def test_hold_expiry_and_late_pay(client,demo,reservation):
    b=post(client,'/bookings',demo['driver'],reservation).json()[0]
    with client.app.state.session_factory() as db:
        db.get(Booking,b['id']).expires=utc_now()-timedelta(minutes=1);db.commit()
    assert post(client,'/bookings',demo['driver'],reservation).status_code==201
    assert post(client,f"/bookings/{b['id']}/pay",demo['driver'],{'success':True}).status_code==409
def test_payment_failure_release(client,demo,reservation):
    b=post(client,'/bookings',demo['driver'],reservation).json()[0]
    assert post(client,f"/bookings/{b['id']}/pay",demo['driver'],{'success':False}).json()[0]['payment']=='FAILED'
    assert post(client,'/bookings',demo['driver'],reservation).status_code==201
def test_revocation_blocks_capture(client,demo,reservation):
    b=post(client,'/bookings',demo['driver'],reservation).json()[0]
    assert post(client,f"/admin/spaces/{b['space_id']}/decision",demo['admin'],{'identity':'verified','permission':'refused','reason':'Revoked'}).json()['status']=='REJECTED'
    assert post(client,f"/bookings/{b['id']}/pay",demo['driver'],{'success':True}).status_code==409
def test_guard_access_and_replay(client,demo):
    h=demo['driver'];g=demo['guard'];b=next(x for x in client.get('/api/bookings',headers=h).json() if x['status']=='CONFIRMED')
    id=b['id'];url=f'/bookings/{id}/access'
    assert post(client,url,g,{'otp':'000000','vehicle':b['vehicle'],'purpose':'entry'}).status_code in (403,409)
    body={'otp':b['otp'],'vehicle':b['vehicle'],'purpose':'entry'}
    r=post(client,url,g,body);assert r.status_code==200,r.text
    assert r.json()['status']=='ACTIVE' and 'gross' not in r.json()
    assert post(client,url,g,body).status_code==403
    current=next(x for x in client.get('/api/bookings',headers=h).json() if x['id']==id)
    assert post(client,url,g,{'otp':current['otp'],'vehicle':b['vehicle'],'purpose':'exit'}).json()['status']=='COMPLETED'
    assert post(client,f'/bookings/{id}/review',h,{'rating':5,'review':'Works well'}).status_code==200
    assert post(client,f'/bookings/{id}/review',h,{'rating':5,'review':'Duplicate'}).status_code==409
    assert client.get('/api/reports/earnings',headers=g).status_code==403
    assert client.get('/api/admin/audit',headers=g).status_code==403
def test_listing_submission_and_permissions(client,demo):
    data={'name':'Test host parking','area':'Indiranagar','address':'Synthetic','rate':2500,'days':list(range(7)),'access':'OTP','evidence':'Synthetic declaration'}
    r=post(client,'/spaces',demo['owner'],data);assert r.status_code==201,r.text
    id=r.json()['id'];assert r.json()['status']=='SUBMITTED'
    body={'identity':'verified','permission':'verified','reason':'Synthetic review'}
    assert post(client,f'/admin/spaces/{id}/decision',demo['owner'],body).status_code==403
    assert post(client,f'/admin/spaces/{id}/decision',demo['admin'],body).json()['status']=='LIVE'
    assert post(client,f'/spaces/{id}/pause',demo['manager'],{'paused':True}).status_code==404
    assert post(client,f'/spaces/{id}/pause',demo['owner'],{'paused':True}).json()['status']=='PAUSED'
def test_blackout_and_group_atomicity(client,demo,reservation):
    h=demo['driver']; w=reservation['windows'][0];w2={k:(datetime.fromisoformat(v)+timedelta(days=1)).isoformat() for k,v in w.items()}
    assert post(client,'/bookings',h,reservation).status_code==201
    assert post(client,f"/spaces/{reservation['space_id']}/blackout",demo['owner'],w).status_code==409
    assert post(client,'/bookings',h,{**reservation,'windows':[w,w2]}).status_code==409
    assert post(client,'/bookings',h,{**reservation,'windows':[w2]}).status_code==201
def test_report_and_dispute(client,demo):
    b=next(x for x in client.get('/api/bookings',headers=demo['driver']).json() if x['status']=='COMPLETED')
    r=post(client,f"/bookings/{b['id']}/dispute",demo['driver'],{'reason':'Demo access incident'})
    assert r.status_code==200
    assert post(client,f"/admin/disputes/{r.json()['id']}/resolve",demo['admin'],{'reason':'Resolved after review'}).json()['status']=='RESOLVED'
    rpt=client.get('/api/reports/earnings',headers=demo['owner']).json()
    assert rpt['gross']==rpt['commission']+rpt['payout']
    assert client.get('/api/reports/earnings.pdf',headers=demo['owner']).content.startswith(b'%PDF')
def test_bulk_duplicate_atomic(client,demo):
    data={'name':'New office','building':'Test Tower','bay':'T-01','kind':'Commercial','area':'Whitefield','address':'Synthetic','rate':1500,'days':list(range(7)),'access':'OTP','evidence':'Synthetic declaration','opens':'20:00','closes':'07:00'}
    assert post(client,'/spaces/bulk',demo['manager'],[data,data]).status_code==409
    assert not any(x['building']=='Test Tower' for x in client.get('/api/spaces',headers=demo['manager']).json())
def test_worker_no_show_and_release(client,demo):
    from scripts.worker import run_once
    with client.app.state.session_factory() as db:
        b=db.scalar(select(Booking).where(Booking.status=='CONFIRMED'))
        id=b.id;b.start=utc_now()-timedelta(hours=2);b.end=utc_now()-timedelta(hours=1);db.commit()
    run_once(client.app.state.session_factory)
    run_once(client.app.state.session_factory)
    with client.app.state.session_factory() as db:
        assert db.get(Booking,id).status=='NO_SHOW'
def test_pg_exclusion_constraint(client,demo,reservation):
    if client.app.state.session_factory.kw['bind'].dialect.name!='postgresql':
        pytest.skip('Requires dedicated real PostgreSQL server')
    from sqlalchemy.exc import IntegrityError
    b=post(client,'/bookings',demo['driver'],reservation).json()[0]
    with client.app.state.session_factory() as db:
        old=db.get(Booking,b['id'])
        data={col.name:getattr(old,col.name) for col in Booking.__table__.columns if col.name!='id'}
        db.add(Booking(**data))
        with pytest.raises(IntegrityError):db.commit()
        db.rollback()


def test_operator_analytics(client, demo):
    path = '/api/reports/analytics'
    for role in ('guard', 'driver'):
        assert client.get(path, headers=demo[role]).status_code == 403
    assert client.get(path+'?days=91', headers=demo['admin']).status_code == 422
    reports = [client.get(path, headers=demo[r]).json() for r in ('owner','manager','admin')]
    owner, manager, admin = reports
    assert len(admin['daily']) == 7 and len(admin['hourly']) == 24
    assert owner['live'] + manager['live'] == admin['live']
    assert admin['occupied'] == 0
    assert sum(admin['hourly']) == 3
    assert sorted(sum(r['hourly']) for r in (owner, manager)) == [0,3]
    for role, report in zip(('owner','manager','admin'), reports):
        earnings = client.get('/api/reports/earnings', headers=demo[role]).json()
        assert sum(d['gross'] for d in report['daily']) == earnings['gross']
        assert sum(d['payout'] for d in report['daily']) == earnings['payout']


def test_hourly_demand_endpoint(client, demo):
    path = '/api/reports/demand-forecast'
    for role in ('guard', 'driver'):
        assert client.get(path, headers=demo[role]).status_code == 403
    sample = client.get(path, headers=demo['owner']).json()
    assert sample['synthetic'] and len(sample['values']) == 168
    assert all(v['eligible_bays'] == 20 and v['known_reserved'] is None for v in sample['values'])
    # Add 56 complete IST days of bookings to one owner, not the manager.
    today = utc_now().astimezone(IST).replace(hour=0, minute=0, second=0, microsecond=0)
    with client.app.state.session_factory() as db:
        source = db.scalar(select(Booking).where(Booking.status == 'COMPLETED').limit(1))
        template = {c.name: getattr(source,c.name) for c in Booking.__table__.columns
                    if c.name not in ('id','group_id','credential_version','start','end','expires','created_at','entry','exit')}
        for day in range(1,57):
            start = today-timedelta(days=day)+timedelta(hours=9)
            db.add(Booking(**template,group_id=uid(),start=start,end=start+timedelta(hours=2),
                           expires=start,created_at=start-timedelta(days=1),entry=start,exit=start+timedelta(hours=2)))
        # Known reservation in a normally open hour, and a blackout in another.
        start = today+timedelta(days=1,hours=14)
        template.update(status='CONFIRMED')
        db.add(Booking(**template,group_id=uid(),start=start,end=start+timedelta(hours=1),
                       expires=start,created_at=today))
        space = db.get(Space,template['space_id'])
        space.blackouts=[{'start': (start+timedelta(hours=1)).isoformat(),
                          'end': (start+timedelta(hours=2)).isoformat()}]
        db.commit()
    response=client.get(path,headers=demo['owner'])
    assert response.status_code==200,response.text
    report=response.json()
    assert not report['synthetic'] and report['active_days']==56
    assert report['observed_starts']>=56 and report['inventory_count']==7
    assert report['values'][14]['known_reserved']==1
    assert report['values'][14]['reserved']>=1
    assert report['values'][15]['eligible_bays']==6
    assert all(0<=v['reserved']<=v['eligible_bays'] and v['available']>=0
               and abs(v['reserved']+v['available']-v['eligible_bays'])<.011 for v in report['values'])
    manager=client.get(path,headers=demo['manager']).json()
    assert manager['synthetic'] and manager['observed_starts']==0
    admin=client.get(path,headers=demo['admin']).json()
    assert not admin['synthetic'] and admin['inventory_count']==57
    assert admin['values'][14]['known_reserved']==1
