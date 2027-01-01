from app.services.notifications import confirmed, cancelled, notify
from datetime import datetime,timedelta
from typing import Literal
from pydantic import BaseModel,Field,field_validator,model_validator,ConfigDict
from fastapi import APIRouter,HTTPException,Request,Query,Response
from fastapi.responses import StreamingResponse
from sqlalchemy import select,func,exists,or_,true
from app.core.dependencies import CurrentUser,AdminUser
from app.core.pagination import PageLimit,PageOffset,page_query,page_results,page_headers,validate_page
from app.database import DB,utc_now
from app.models import User,AuditLog,Space,Booking,Ledger,Vehicle,Dispute,GuardAssignment,GatewayOrder
from app.models.market import uid
from app.services.accounts import audit
from app.services import recommendations
from app.services.configuration import read_marketplace_config
from app.services.market import *
import hashlib,hmac,io,os
from app.services.access_codes import qr_image,qr_token,QR_PATTERN
from reportlab.pdfgen import canvas

router=APIRouter(tags=['Marketplace'])
def fail(code,msg): raise HTTPException(code,msg)
def roles(u):return {x.name for x in u.roles}
def require(u,*r):
    if not roles(u).intersection(r):fail(403,'Action is not permitted for your role.')
def scoped(db,u,s):
    return 'admin' in roles(u) or s.owner_id==u.id or ('guard' in roles(u) and db.get(GuardAssignment,(u.id,s.owner_id,s.building)) is not None)
def own(db,u,b):
    return b.driver_id==u.id or scoped(db,u,db.get(Space,b.space_id))
def booking_scope(u):
    """SQL equivalent of own() for list queries; applied before pagination."""
    if 'admin' in roles(u):
        return true()
    space_scope=Space.owner_id==u.id
    if 'guard' in roles(u):
        assigned=exists(select(GuardAssignment.guard_id).where(
            GuardAssignment.guard_id==u.id,
            GuardAssignment.owner_id==Space.owner_id,
            GuardAssignment.building==Space.building))
        space_scope=or_(space_scope,assigned)
    return or_(Booking.driver_id==u.id,exists(select(Space.id).where(
        Space.id==Booking.space_id,space_scope)).correlate(Booking))

def get_booking(db,u,id):
    b=db.get(Booking,id)
    if not b or not own(db,u,b):fail(404,'Booking not found.')
    return b
def model(row,keys):return {k:getattr(row,k) for k in keys.split()}
def space_view(s,private=False):
    d=model(s,'id name area kind vehicle covered rate days opens closes status')
    lat,lon=public_coordinates(s.lat,s.lon)
    d.update(lat=lat,lon=lon,verified=live(s))
    if private:d.update(model(s,'building bay lat lon address access identity permission permission_expiry evidence reason blackouts'))
    return d
def booking_view(db,b,u,secret,space=None,vehicle=None,gateway=None):
    s=space if space is not None else db.get(Space,b.space_id);d=model(b,'id group_id space_id start end expires status payment rate gross commission payout entry exit overstay rating review')
    d.update(space=s.name,area=s.area,bay=s.bay,vehicle=(vehicle if vehicle is not None else db.get(Vehicle,b.vehicle_id)).label)
    if b.driver_id==u.id and b.status in ('CONFIRMED','ACTIVE','COMPLETED'):
        d.update(address=s.address,access=s.access,lat=s.lat,lon=s.lon)
        if b.status in ('CONFIRMED','ACTIVE'):
            purpose='entry' if b.status=='CONFIRMED' else 'exit'
            d['otp']=otp(b,secret,purpose)
            d['qr']=qr_image(b,secret,purpose)
    if gateway is not None and (b.driver_id==u.id or 'admin' in roles(u)):
        d.update(payment_provider='RAZORPAY_TEST',gateway_status=gateway.status,gateway_reason=gateway.reason)
    if 'guard' in roles(u): 
        for k in ('gross','commission','payout','rate','overstay','review','rating','payment'):d.pop(k,None)
    return d
def otp(b,secret,purpose):
    n=int(hmac.new(secret.encode(),f'{b.id}:{b.credential_version}:{purpose}'.encode(),hashlib.sha256).hexdigest()[:12],16)
    return str(n%1000000).zfill(6)
class Strict(BaseModel): model_config=ConfigDict(extra='forbid')
class Listing(Strict):
    name:str=Field(min_length=2,max_length=100)
    area:Literal['Indiranagar','Koramangala','Jayanagar','Whitefield','Mallathahalli']
    lat:float|None=None
    lon:float|None=None
    @model_validator(mode='after')
    def validate_pin(self):
        if (self.lat is not None or self.lon is not None) and not pilot_coordinates(self.lat,self.lon):
            raise ValueError('Provide both coordinates within the Bengaluru pilot region.')
        return self
    kind:Literal['Residential','Commercial']='Residential'
    building:str=Field(default='',max_length=80)
    bay:str=Field(default='',max_length=40)
    address:str=Field(min_length=3,max_length=200)
    vehicle:Literal['Car','SUV','Two-wheeler']='Car'
    covered:bool=True
    rate:int=Field(ge=500,le=50000)
    days:list[int]=Field(min_length=1,max_length=7)
    opens:str='10:00'
    closes:str='18:00'
    access:str=Field(max_length=120)
    evidence:str=Field(min_length=3,max_length=250)
    @field_validator('days')
    @classmethod
    def valid_days(cls,v):
        if any(x not in range(7) for x in v) or len(set(v))!=len(v):raise ValueError('Invalid weekdays.')
        return v
    @field_validator('opens','closes')
    @classmethod
    def valid_time(cls,v):
        if len(v)!=5 or time.fromisoformat(v).strftime('%H:%M')!=v:raise ValueError('Use HH:MM.')
        return v
def insert_listing(db,u,body):
    cfg=read_marketplace_config(db)
    if not cfg.min_hourly_paise<=body.rate<=cfg.max_hourly_paise:fail(422,'Rate outside configured range.')
    data=body.model_dump();la,lo=AREAS[body.area]
    lat,lon=data.pop('lat'),data.pop('lon')
    if not data['bay']:data['bay']='B-'+uid()[:7]
    if db.scalar(select(Space).where(Space.owner_id==u.id,Space.building==data['building'],Space.bay==data['bay'])):fail(409,'Duplicate bay.')
    s=Space(owner_id=u.id,lat=lat if lat is not None else la+.001,lon=lon if lon is not None else lo-.001,**data)
    db.add(s);db.flush();audit(db,u.id,'space.submitted',s.id)
    return s
@router.get('/spaces')
def spaces(db:DB,u:CurrentUser,response:Response,limit:PageLimit=None,offset:PageOffset=0):
    require(u,'owner','manager','admin')
    q=select(Space)
    if 'admin' not in roles(u):q=q.where(Space.owner_id==u.id)
    q=page_query(db,q.order_by(Space.name,Space.id),response,limit,offset)
    return [space_view(s,True) for s in db.scalars(q)]
@router.post('/spaces',status_code=201)
def create_space(body:Listing,db:DB,u:CurrentUser):
    require(u,'owner','manager');s=insert_listing(db,u,body);db.commit();return space_view(s,True)
@router.post('/spaces/bulk',status_code=201)
def bulk(body:list[Listing],db:DB,u:CurrentUser):
    require(u,'manager')
    if not 1<=len(body)<=100:fail(422,'1–100 bays per import.')
    result=[space_view(insert_listing(db,u,x),True) for x in body];db.commit();return result
class Decision(Strict):
    identity:Literal['verified','pending','fraud']
    permission:Literal['verified','pending','refused']
    reason:str=Field(min_length=3,max_length=250)
@router.post('/admin/spaces/{id}/decision')
def decision(id:str,body:Decision,db:DB,u:AdminUser):
    s=lock_space(db,id)
    if not s:fail(404,'Space not found.')
    s.identity=body.identity;s.permission=body.permission;s.permission_expiry=utc_now()+timedelta(days=365) if body.permission=='verified' else None
    s.status=trust(s.identity,s.permission,s.permission_expiry,s.access);s.reason=body.reason
    audit(db,u.id,'space.review.'+s.status,s.id);db.commit();return space_view(s,True)
class Pause(Strict):paused:bool
@router.post('/spaces/{id}/pause')
def pause(id:str,body:Pause,db:DB,u:CurrentUser):
    s=lock_space(db,id)
    if not s or s.owner_id!=u.id:fail(404,'Space not found.')
    if s.status not in ('LIVE','PAUSED'):fail(409,'Only approved spaces can be paused.')
    if not body.paused and trust(s.identity,s.permission,s.permission_expiry,s.access)!='LIVE':fail(409,'Review required.')
    s.status='PAUSED' if body.paused else 'LIVE';audit(db,u.id,'space.'+s.status,s.id);db.commit();return space_view(s,True)
class Window(Strict):
    start:datetime
    end:datetime
@router.post('/spaces/{id}/blackout')
def blackout(id:str,body:Window,db:DB,u:CurrentUser):
    s=lock_space(db,id)
    if not s or s.owner_id!=u.id:fail(404,'Space not found.')
    validate_time(body.start,body.end,read_marketplace_config(db))
    if conflict(db,id,body.start,body.end):fail(409,'Existing reservation conflicts with this closure.')
    s.blackouts=[*s.blackouts,{'start':body.start.isoformat(),'end':body.end.isoformat()}];audit(db,u.id,'space.blackout',id);db.commit();return space_view(s,True)
@router.get('/search')
def search(db:DB,response:Response,start:datetime,end:datetime,area:str|None=None,lat:float|None=None,lon:float|None=None,vehicle:str='Car',radius:float=Query(1,gt=0,le=20),sort:str='recommended',limit:PageLimit=None,offset:PageOffset=0):
    validate_page(limit,offset)
    rows = search_candidates(db, start, end, area, lat, lon, vehicle, radius, sort, utc_now())
    return page_results(rows,response,limit,offset)


@router.get('/recommendations')
def recommended_spaces(db:DB,u:CurrentUser,response:Response,start:datetime,end:datetime,area:str|None=None,lat:float|None=None,lon:float|None=None,vehicle:str='Car',radius:float=Query(1,gt=0,le=20),priority:recommendations.Priority='balanced',limit:PageLimit=None,offset:PageOffset=0):
    require(u, 'driver')
    validate_page(limit, offset)
    response.headers['Cache-Control'] = 'private, no-store'
    now = utc_now()
    rows = search_candidates(db, start, end, area, lat, lon, vehicle, radius,
                             'recommended', now, exclude_owner=u.id)
    trips = recommendations.recent_trips(db, u.id, vehicle, now)
    ranked = recommendations.rank(rows, trips, priority, radius)
    outlook = recommendations.city_outlook(db, start, now) if rows else None
    return dict(results=page_results(ranked, response, limit, offset),
                history_count=len(trips), priority=priority, city_availability=outlook)


def search_candidates(db, start, end, area, lat, lon, vehicle, radius, sort, now, exclude_owner=None):
    cfg=read_marketplace_config(db);validate_time(start,end,cfg,now)
    if lat is not None or lon is not None:
        if area is not None or not pilot_coordinates(lat,lon):fail(422,'Choose either a locality or both coordinates within the Bengaluru pilot region.')
        la,lo=lat,lon
    else:
        if area not in AREAS:fail(422,'Choose a Bengaluru pilot locality.')
        la,lo=AREAS[area]
    out=[]
    low_lat,high_lat,low_lon,high_lon=search_bounds(la,lo,radius)
    # Filter geography and conflicting intervals in SQL. A single aggregated
    # rating per candidate owner includes reviews from all of that owner's bays.
    candidates=select(Space.id,Space.owner_id).where(
        Space.status=='LIVE',Space.vehicle==vehicle,
        Space.lat.between(low_lat-PUBLIC_GRID_HALF,high_lat+PUBLIC_GRID_HALF),
        Space.lon.between(low_lon-PUBLIC_GRID_HALF,high_lon+PUBLIC_GRID_HALF),
        ~exists(select(Booking.id).where(*blocking_booking_conditions(Space.id,start,end,now)))
    )
    if exclude_owner is not None:
        candidates = candidates.where(Space.owner_id != exclude_owner)
    candidates = candidates.cte('search_candidates')
    ratings=(select(Space.owner_id,func.avg(Booking.rating).label('rating'))
             .join(Booking,Booking.space_id==Space.id)
             .where(Booking.rating.is_not(None),Space.owner_id.in_(select(candidates.c.owner_id)))
             .group_by(Space.owner_id).subquery())
    query=(select(Space,ratings.c.rating)
           .join(candidates,candidates.c.id==Space.id)
           .outerjoin(ratings,ratings.c.owner_id==Space.owner_id))
    for s,rating in db.execute(query):
        d=distance(la,lo,*public_coordinates(s.lat,s.lon))
        if d>radius or not live(s) or not within(s,start,end):continue
        # PostgreSQL AVG returns Decimal for integer ratings; SQLite returns float.
        rating_value=float(rating) if rating is not None else cfg.default_rating_tenths/10
        out.append({**space_view(s),'distance':round(d,3),'rating':round(rating_value,1),'new_owner':rating is None,'gross':pricing(s.rate,(end-start).total_seconds(),cfg.commission_bps)['gross']})
    maxprice=max([x['rate'] for x in out],default=1)
    for x in out:
        x['components']=[cfg.distance_weight/100*max(0,1-x['distance']/radius),cfg.price_weight/100*(1-x['rate']/maxprice),cfg.rating_weight/100*x['rating']/5,cfg.verified_weight/100]
        x['score']=round(sum(x['components']),4)
    key={'price':lambda x:x['rate'],'distance':lambda x:x['distance'],'rating':lambda x:-x['rating']}.get(sort,lambda x:-x['score'])
    rows=sorted(out,key=lambda x:(key(x),x['distance'],x['rate'],x['id']))
    return rows

class VehicleInput(Strict):
    label:str=Field(min_length=2,max_length=80)
    category:Literal['Car','SUV','Two-wheeler']
@router.get('/vehicles')
def vehicles(db:DB,u:CurrentUser):
    require(u,'driver');return [model(v,'id label category') for v in db.scalars(select(Vehicle).where(Vehicle.driver_id==u.id))]
@router.post('/vehicles',status_code=201)
def add_vehicle(body:VehicleInput,db:DB,u:CurrentUser):
    require(u,'driver');v=Vehicle(driver_id=u.id,**body.model_dump());db.add(v);db.commit();return model(v,'id label category')
class Reservation(Strict):
    space_id:str
    vehicle_id:str
    windows:list[Window]=Field(min_length=1,max_length=31)
def check_reservation(db,u,body,locking=False):
    require(u,'driver');s=lock_space(db,body.space_id) if locking else db.get(Space,body.space_id)
    v=db.get(Vehicle,body.vehicle_id);cfg=read_marketplace_config(db)
    if not v or v.driver_id!=u.id:fail(404,'Vehicle not found.')
    if not s or not live(s):fail(409,'Space is not available or approved.')
    if v.category!=s.vehicle:fail(422,'Vehicle incompatible.')
    if s.owner_id==u.id:fail(403,'You cannot rent your own bay.')
    windows=sorted(body.windows,key=lambda w:w.start)
    for i,w in enumerate(windows):
        validate_time(w.start,w.end,cfg)
        if not within(s,w.start,w.end):fail(409,'Requested time is outside available hours or blocked.')
        if conflict(db,s.id,w.start,w.end):fail(409,'Bay already held or booked for the interval.')
        if i and overlap(windows[i-1].start,windows[i-1].end,w.start,w.end):fail(422,'Requested nights overlap.')
    return s,cfg,windows
@router.post('/quotes')
def quote(body:Reservation,db:DB,u:CurrentUser,request:Request):
    s,cfg,windows=check_reservation(db,u,body)
    parts=[pricing(s.rate,(w.end-w.start).total_seconds(),cfg.commission_bps) for w in windows]
    return {k:sum(p[k] for p in parts) for k in ('gross','commission','payout')}|{'rate':s.rate,'occurrences':len(parts),'mode':request.app.state.settings.payment_mode.upper(),'hold_minutes':cfg.hold_minutes}
@router.post('/bookings',status_code=201)
def hold(body:Reservation,db:DB,u:CurrentUser,request:Request):
    s,cfg,windows=check_reservation(db,u,body,True);cleanup(db,space_id=s.id);group=uid();result=[]
    for w in windows:
        b=Booking(group_id=group,space_id=s.id,driver_id=u.id,vehicle_id=body.vehicle_id,start=w.start,end=w.end,expires=utc_now()+timedelta(minutes=cfg.hold_minutes),rate=s.rate,policy=cfg.model_dump(),**pricing(s.rate,(w.end-w.start).total_seconds(),cfg.commission_bps))
        db.add(b);db.flush();audit(db,u.id,'booking.held',b.id);result.append(booking_view(db,b,u,request.app.state.settings.jwt_secret))
    db.commit();return result
class Pay(Strict):success:bool=True
@router.post('/bookings/{id}/pay')
def pay(id:str,body:Pay,db:DB,u:CurrentUser,request:Request):
    if request.app.state.settings.is_production or request.app.state.settings.payment_mode!='local_demo':fail(503,'Local demo payments are disabled in this mode.')
    b=get_booking(db,u,id)
    if b.driver_id!=u.id:fail(403,'Only the driver can pay.')
    s=lock_space(db,b.space_id)
    if db.get(GatewayOrder,b.group_id):fail(409,'Use Razorpay test checkout for this order.')
    group=list(db.scalars(select(Booking).where(Booking.group_id==b.group_id).execution_options(populate_existing=True)))
    if all(x.payment=='CAPTURED' for x in group):return [booking_view(db,x,u,request.app.state.settings.jwt_secret) for x in group]
    if not live(s) or any(x.status!='HELD' or x.expires<=utc_now() for x in group):fail(409,'Hold expired or listing permission changed. Search again.')
    for x in group:
        if body.success:
            x.status='CONFIRMED';x.payment='CAPTURED'
            confirmed(db, x, s)
            db.add(Ledger(booking_id=x.id,kind='CAPTURE',gross=x.gross,commission=x.commission,payout=x.payout))
        else:
            x.status='CANCELLED';x.payment='FAILED'
            notify(db, x, x.driver_id, "failed", "Payment failed", "The hold was released. No booking was confirmed.")
        audit(db,u.id,'payment.'+x.payment,x.id)
    db.commit();return [booking_view(db,x,u,request.app.state.settings.jwt_secret) for x in group]
@router.get('/bookings')
def bookings(db:DB,u:CurrentUser,request:Request,response:Response,limit:PageLimit=None,offset:PageOffset=0):
    response.headers['Cache-Control']='no-store'
    validate_page(limit,offset)
    cleanup(db);db.commit()
    query=(select(Booking,Space,Vehicle,GatewayOrder).join(Space,Space.id==Booking.space_id)
           .join(Vehicle,Vehicle.id==Booking.vehicle_id).outerjoin(GatewayOrder,GatewayOrder.group_id==Booking.group_id).where(booking_scope(u))
           .order_by(Booking.created_at.desc(),Booking.id.desc()))
    query=page_query(db,query,response,limit,offset)
    return [booking_view(db,b,u,request.app.state.settings.jwt_secret,space,vehicle,gateway)
            for b,space,vehicle,gateway in db.execute(query)]
@router.post('/bookings/{id}/cancel')
def cancel(id:str,db:DB,u:CurrentUser,request:Request):
    b=get_booking(db,u,id)
    if 'guard' in roles(u):fail(403,'Guards cannot cancel bookings.')
    space=lock_space(db,b.space_id);db.refresh(b)
    amt=None
    if b.status=='CANCELLED':return booking_view(db,b,u,request.app.state.settings.jwt_secret)
    if b.status not in ('HELD','CONFIRMED'):fail(409,'Booking cannot be cancelled now.')
    if b.payment=='CAPTURED':
        if db.get(GatewayOrder,b.group_id):fail(409,'Captured Razorpay test bookings require manual refund review; no simulated refund is issued.')
        full=b.driver_id!=u.id or (b.start-utc_now()).total_seconds()>=b.policy['cancellation_full_minutes']*60
        amt=b.gross if full else rounded(Decimal(b.gross)*b.policy['cancellation_partial_bps']/10000)
        c=rounded(Decimal(b.commission)*amt/b.gross)
        db.add(Ledger(booking_id=b.id,kind='REFUND',gross=-amt,commission=-c,payout=-(amt-c)))
        b.payment='REFUNDED' if full else 'PARTIAL_REFUND'
    else:b.payment='RELEASED'
    cancelled(db, b, space, amt)
    b.status='CANCELLED';audit(db,u.id,'booking.cancelled',b.id);db.commit();return booking_view(db,b,u,request.app.state.settings.jwt_secret)
class Access(Strict):
    otp:str|None=Field(default=None,pattern=r'^[0-9]{6}$')
    qr_token:str|None=Field(default=None,pattern=QR_PATTERN,max_length=86)
    vehicle:str=Field(min_length=1,max_length=80)
    purpose:Literal['entry','exit']
    @model_validator(mode='after')
    def one_credential(self):
        if (self.otp is None)==(self.qr_token is None):
            raise ValueError('Provide exactly one access credential: OTP or QR.')
        return self
@router.post('/bookings/{id}/access')
def access(id:str,body:Access,db:DB,u:CurrentUser,request:Request):
    require(u,'guard','owner','manager')
    b=get_booking(db,u,id);s=lock_space(db,b.space_id)
    if not scoped(db,u,s):fail(403,'Outside your assigned building.')
    db.refresh(b);now=utc_now()
    request.app.state.access_limiter.check([(f'{u.id}:{id}',b.policy.get('otp_max_attempts',5))])
    secret=request.app.state.settings.jwt_secret
    if body.qr_token is not None:
        valid=hmac.compare_digest(body.qr_token,qr_token(b,secret,body.purpose))
    else:
        valid=hmac.compare_digest(body.otp,otp(b,secret,body.purpose))
    if not valid or body.vehicle!=db.get(Vehicle,b.vehicle_id).label:fail(403,'Invalid access credential or vehicle.')
    if body.purpose=='entry':
        if b.status!='CONFIRMED' or not live(s) or now<b.start or now>b.start+timedelta(minutes=b.policy['no_show_minutes']):fail(409,'Entry is outside allowed booking state or time.')
        if db.scalar(select(Booking.id).where(Booking.space_id==s.id,Booking.status=='ACTIVE')):fail(409,'Bay is physically occupied.')
        b.status='ACTIVE';b.entry=now
    else:
        if b.status!='ACTIVE':fail(409,'Check in before checkout.')
        b.status='COMPLETED';b.exit=now
        extra=max(0,(now-b.end).total_seconds()-b.policy['overstay_grace_minutes']*60)
        b.overstay=rounded(Decimal(b.rate)*Decimal(str(extra))/3600*b.policy['overstay_multiplier_bps']/10000)
    b.credential_version=uid()
    audit(db,u.id,'access.'+body.purpose,b.id)
    if body.qr_token is not None:audit(db,u.id,'access.qr.'+body.purpose,b.id)
    db.commit();return booking_view(db,b,u,request.app.state.settings.jwt_secret)
class Review(Strict):
    rating:int=Field(ge=1,le=5)
    review:str=Field(max_length=500)
@router.post('/bookings/{id}/review')
def review(id:str,body:Review,db:DB,u:CurrentUser):
    b=get_booking(db,u,id)
    if b.driver_id!=u.id or b.status!='COMPLETED' or b.rating is not None:fail(409,'Review is available once after completion.')
    b.rating=body.rating;b.review=body.review;audit(db,u.id,'review.created',id);db.commit();return {'status':'saved'}
class Issue(Strict):reason:str=Field(min_length=5,max_length=500)
@router.post('/bookings/{id}/dispute')
def dispute(id:str,body:Issue,db:DB,u:CurrentUser):
    b=get_booking(db,u,id);d=Dispute(booking_id=id,actor_id=u.id,reason=body.reason);db.add(d);db.flush();audit(db,u.id,'dispute.opened',d.id);db.commit();return {'id':d.id}
@router.get('/disputes')
def disputes(db:DB,u:CurrentUser,response:Response,limit:PageLimit=None,offset:PageOffset=0):
    query=select(Dispute).join(Booking,Booking.id==Dispute.booking_id).where(booking_scope(u)).order_by(Dispute.id)
    query=page_query(db,query,response,limit,offset)
    return [model(d,'id booking_id reason status resolution') for d in db.scalars(query)]
@router.post('/admin/disputes/{id}/resolve')
def resolve(id:str,body:Issue,db:DB,u:AdminUser):
    d=db.get(Dispute,id)
    if not d:fail(404,'Dispute not found.')
    d.status='RESOLVED';d.resolution=body.reason;audit(db,u.id,'dispute.resolved',id);db.commit();return model(d,'id status resolution')
def report(db,u,response=None,limit=None,offset=0):
    require(u,'owner','manager','admin')
    q=select(Ledger).join(Booking).join(Space)
    sq=select(Space)
    if 'admin' not in roles(u):q=q.where(Space.owner_id==u.id);sq=sq.where(Space.owner_id==u.id)
    validate_page(limit,offset)
    totals=db.execute(q.with_only_columns(
        func.count(Ledger.id),func.coalesce(func.sum(Ledger.gross),0),
        func.coalesce(func.sum(Ledger.commission),0),func.coalesce(func.sum(Ledger.payout),0)
    )).one()
    q=q.order_by(Ledger.time.desc(),Ledger.id.desc())
    if limit is not None:
        page_headers(response,totals[0],limit,offset)
        q=q.limit(limit).offset(offset)
    entries=list(db.scalars(q));ss=list(db.scalars(sq))
    return {'spaces':len(ss),'live':sum(live(s) for s in ss),'pending':sum(s.status in ('SUBMITTED','VERIFY_FIRST','MODIFY_LISTING') for s in ss),'gross':totals[1],'commission':totals[2],'payout':totals[3],'entries':[model(e,'booking_id kind gross commission payout time') for e in entries]}
@router.get('/reports/earnings')
def earnings(db:DB,u:CurrentUser,response:Response,limit:PageLimit=None,offset:PageOffset=0):
    return report(db,u,response,limit,offset)
def pdf(title,lines):
    buf=io.BytesIO();c=canvas.Canvas(buf);c.setFont('Helvetica-Bold',18);c.drawString(40,800,title);c.setFont('Helvetica',11);y=770
    for line in lines:
        if y<45:c.showPage();c.setFont('Helvetica',11);y=800
        c.drawString(40,y,str(line)[:100]);y-=19
    c.save();buf.seek(0);return StreamingResponse(buf,media_type='application/pdf',headers={'Content-Disposition':'attachment; filename="parkshare.pdf"'})
@router.get('/reports/earnings.pdf')
def earnings_pdf(db:DB,u:CurrentUser):
    r=report(db,u);return pdf('ParkShare earnings statement',['LOCAL DEMO - no real funds',u.name,'Gross INR %.2f | Commission INR %.2f | Net INR %.2f'%(r['gross']/100,r['commission']/100,r['payout']/100)]+[f"{e['booking_id'][:8]} {e['kind']} INR {e['gross']/100:.2f}" for e in r['entries']])
@router.get('/bookings/{id}/receipt.pdf')
def receipt(id:str,db:DB,u:CurrentUser):
    b=get_booking(db,u,id)
    if 'guard' in roles(u):fail(403,'Not permitted.')
    if b.payment not in ('CAPTURED','REFUNDED','PARTIAL_REFUND'):fail(409,'No captured payment.')
    return pdf('ParkShare receipt',['LOCAL DEMO - no real funds',b.id,db.get(Space,b.space_id).name,str(b.start.astimezone(IST)),str(b.end.astimezone(IST)),f'INR {b.gross/100:.2f}',b.payment])
@router.get('/admin/audit')
def audit_list(db:DB,u:AdminUser):
    return [model(a,'id actor_id action target created_at') for a in db.scalars(select(AuditLog).order_by(AuditLog.id.desc()).limit(100))]


@router.get('/reports/analytics')
def analytics(db: DB, u: CurrentUser, days: int = Query(7, ge=1, le=90)):
    from app.services.analytics import summarize
    if not roles(u).intersection({'owner', 'manager', 'admin'}):
        fail(403, 'Operator access required.')
    return summarize(db, None if 'admin' in roles(u) else u.id, days, utc_now())


@router.get('/reports/demand-forecast', tags=['Demand forecast'])
def demand_forecast(db: DB, u: CurrentUser):
    """Next seven complete IST days; same operator scope as analytics."""
    if not roles(u).intersection({'owner', 'manager', 'admin'}):
        fail(403, 'Operator access required.')
    from app.services.hourly_demand import report
    return report(db, None if 'admin' in roles(u) else u.id, utc_now())
