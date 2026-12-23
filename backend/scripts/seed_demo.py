from app.core.settings import Settings
from app.database import make_database,utc_now
from app.services.configuration import initialize_database
from app.services.accounts import create_user,find_user
from app.models import Space,Booking,Vehicle,GuardAssignment,Ledger
from app.models.market import uid
from app.services.market import AREAS,pricing
from app.schemas.configuration import MarketplaceConfig
from datetime import timedelta
from sqlalchemy import select
import os
def seed(db):
    accounts={}
    for role,name in [('driver','Kushal Demo'),('owner','Asha Demo'),('manager','Vivek Demo'),('guard','Gate Demo'),('admin','Admin Demo')]:
        email=f'{role}@parkshare.example.com'
        accounts[role]=find_user(db,email) or create_user(db,name,email,'ParkShareDemo123!',{role})
    db.flush()
    if db.scalar(select(Space.id).limit(1)):db.commit();return
    def place(name,area,rate,owner='owner',kind='Residential',vehicle='Car',status='LIVE',opens='00:00',closes='00:00',bay=None,i=0,building='Demo Residence',covered=True):
        la,lo=AREAS[area]
        s=Space(owner_id=accounts[owner].id,name=name,area=area,kind=kind,building=building,bay=bay or uid()[:8],address=f'Fictional demo location • {building}, {area}',lat=la+.001*(i%5+1),lon=lo+.001*(i%4),vehicle=vehicle,covered=covered,rate=rate,days=list(range(7)),opens=opens,closes=closes,access='Present entry OTP to authorized host',evidence='Synthetic permission declaration',identity='verified' if status=='LIVE' else 'pending',permission='verified' if status=='LIVE' else 'pending',permission_expiry=utc_now()+timedelta(days=365),status=status,reason='Demo review',blackouts=[]);db.add(s);db.flush();return s
    s=place('Cedar Courtyard','Indiranagar',2500)
    place('Lotus Residence','Indiranagar',3000,i=2)
    place('Metro Corner','Indiranagar',1800,i=3,covered=False)
    place('Oak Terrace','Koramangala',2800)
    place('Green Grove','Jayanagar',2200)
    place('Sunrise Garage','Indiranagar',1200,vehicle='Two-wheeler')
    place('Garden Bay','Indiranagar',3500,vehicle='SUV')
    place('Pending Residence','Indiranagar',2000,status='SUBMITTED')
    for i in range(50):place(f'Tech Square · N-{i+1:02}','Whitefield',1500,owner='manager',kind='Commercial',opens='20:00',closes='07:00',bay=f'N-{i+1:02}',i=i,building='Tech Square')
    db.add(GuardAssignment(guard_id=accounts['guard'].id,owner_id=accounts['manager'].id,building='Tech Square'))
    db.add(GuardAssignment(guard_id=accounts['guard'].id,owner_id=accounts['owner'].id,building='Demo Residence'))
    v=Vehicle(driver_id=accounts['driver'].id,label='DEMO-CAR-01',category='Car');db.add(v);db.flush()
    now=utc_now()
    for n,st,pt in [(-3,'COMPLETED','CAPTURED'),(-1,'COMPLETED','CAPTURED'),(0,'CONFIRMED','CAPTURED')]:
        start=now+timedelta(days=n,minutes=-2 if n==0 else 0);end=start+timedelta(hours=1);b=Booking(group_id=uid(),space_id=s.id,driver_id=v.driver_id,vehicle_id=v.id,start=start,end=end,expires=now,status=st,payment=pt,rate=s.rate,policy=MarketplaceConfig().model_dump(),**pricing(s.rate,3600),rating=5 if n==-3 else None,entry=start if n<0 else None,exit=end if n<0 else None);db.add(b);db.flush();db.add(Ledger(booking_id=b.id,kind='CAPTURE',gross=b.gross,commission=b.commission,payout=b.payout))
    db.commit()
if __name__=='__main__':
    if os.getenv('PARKSHARE_ENV')=='production':raise SystemExit('Demo seeds prohibited in production.')
    engine,factory=make_database(Settings.load().database_url);initialize_database(engine,factory)
    with factory() as db:seed(db)
    print('Synthetic accounts ready. role@parkshare.example.com / ParkShareDemo123!')
