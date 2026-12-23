"""Development maintenance runner; repeated transitions are safe under bay lock."""
import time
from app.core.settings import Settings
from app.database import make_database,utc_now
from app.services.market import lock_space,cleanup
from app.models import Booking,Space
from app.services.accounts import audit
from sqlalchemy import select
from datetime import timedelta

def run_once(factory):
    with factory() as db:
        ids=list(db.scalars(select(Space.id).order_by(Space.id)))
    for id in ids:
        with factory() as db:
            lock_space(db,id)
            cleanup(db,space_id=id)
            for b in db.scalars(select(Booking).where(Booking.space_id==id,Booking.status=='CONFIRMED')):
                if utc_now()>b.start+timedelta(minutes=b.policy['no_show_minutes']):
                    b.status='NO_SHOW';audit(db,None,'booking.no_show',b.id)
            db.commit()
if __name__=='__main__':
    _,factory=make_database(Settings.load().database_url)
    while True:
        run_once(factory);time.sleep(30)
