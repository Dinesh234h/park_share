from datetime import datetime,timedelta,time,timezone
from zoneinfo import ZoneInfo
from decimal import Decimal,ROUND_HALF_UP
from math import radians,degrees,sin,cos,asin,sqrt
from sqlalchemy import select, update,text
from app.models.market import Booking,Space
from app.database import utc_now
from fastapi import HTTPException
IST=ZoneInfo('Asia/Kolkata')
AREAS={'Indiranagar':(12.9784,77.6408),'Koramangala':(12.9352,77.6245),'Jayanagar':(12.9250,77.5838),'Whitefield':(12.9698,77.7500),'Mallathahalli':(12.9528,77.5031)}
# The pilot accepts destinations and owner pins inside this Bengaluru bounding box.
PILOT_BOUNDS=(12.75,13.20,77.35,77.90)
PUBLIC_GRID_HALF=.005000001
def pilot_coordinates(lat,lon):
    a,b,c,d=PILOT_BOUNDS
    return lat is not None and lon is not None and a<=lat<=b and c<=lon<=d

def public_coordinates(lat,lon):
    # Every public spatial calculation uses this same 0.01-degree grid.
    # Otherwise repeated radius queries could infer the private point.
    return round(lat,2),round(lon,2)

def rounded(n): return int(Decimal(n).quantize(Decimal(1),rounding=ROUND_HALF_UP))
def pricing(rate,seconds,commission=1500):
    b=rounded(Decimal(rate)*Decimal(str(seconds))/3600)
    c=rounded(Decimal(b)*commission/10000)
    return {'gross':b,'commission':c,'payout':b-c}
def overlap(a,b,c,d): return a<d and c<b
def distance(lat,lon,lat2,lon2):
    a=sin(radians(lat2-lat)/2)**2+cos(radians(lat))*cos(radians(lat2))*sin(radians(lon2-lon)/2)**2
    return 12742*asin(sqrt(max(0,min(1,a))))
def search_bounds(lat,lon,radius):
    # Conservative bounding rectangle for Bengaluru's local search radii.
    # Exact great-circle distance is still evaluated for each candidate.
    angular=radius/6371
    lat_delta=degrees(angular)+1e-9
    lon_delta=degrees(asin(sin(angular)/cos(radians(lat))))+1e-9
    return lat-lat_delta,lat+lat_delta,lon-lon_delta,lon+lon_delta

def trust(identity,permission,expiry,access,conflict=False,now=None):
    now=now or utc_now()
    if identity=='fraud' or permission=='refused': return 'REJECTED'
    if identity!='verified' or permission!='verified' or not expiry or expiry<=now: return 'VERIFY_FIRST'
    if not access.strip() or conflict: return 'MODIFY_LISTING'
    return 'LIVE'
def live(s):
    return s.status=='LIVE' and trust(s.identity,s.permission,s.permission_expiry,s.access)=='LIVE'
def within(s,start,end):
    if not start.tzinfo or not end.tzinfo or start>=end:return False
    a=start.astimezone(IST); b=end.astimezone(IST)
    for day in [a.date()-timedelta(days=1),a.date()]:
        if day.weekday() not in s.days: continue
        op=time.fromisoformat(s.opens);cl=time.fromisoformat(s.closes)
        x=datetime.combine(day,op,IST); y=datetime.combine(day+timedelta(days=cl<=op),cl,IST)
        if x<=a and b<=y:
            return not any(overlap(start,end,datetime.fromisoformat(z['start']),datetime.fromisoformat(z['end'])) for z in s.blackouts)
    return False
def validate_time(start,end,config,now=None):
    now=now or utc_now()
    if not start.tzinfo or not end.tzinfo or start<now or end>now+timedelta(days=90) or (end-start).total_seconds()<config.min_booking_minutes*60:
        raise HTTPException(422,'Choose a future interval of at least the minimum duration inside 90 days.')
def lock_space(db,id):
    # SQLite uses a database writer lock; PostgreSQL serializes all writes per physical bay.
    if db.bind.dialect.name=='sqlite':
        db.execute(text('UPDATE spaces SET rate=rate WHERE id=:id'),{'id':id})
    return db.scalar(select(Space).where(Space.id==id).with_for_update().execution_options(populate_existing=True))
def cleanup(db,now=None,space_id=None):
    now=now or utc_now()
    q=update(Booking).where(Booking.status=='HELD',Booking.expires<=now)
    if space_id is not None:q=q.where(Booking.space_id==space_id)
    db.execute(q.values(status='EXPIRED',payment='EXPIRED'))
def blocking_booking_conditions(space_id,start,end,now):
    return (Booking.space_id==space_id, Booking.start<end, Booking.end>start,
            (Booking.status.in_(['CONFIRMED','ACTIVE']) |
             ((Booking.status=='HELD') & (Booking.expires>now))))

def conflict(db,id,start,end):
    return db.scalar(select(Booking.id).where(*blocking_booking_conditions(id,start,end,utc_now())).limit(1))
