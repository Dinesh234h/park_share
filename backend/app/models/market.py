from sqlalchemy import String, Integer, Boolean, ForeignKey, JSON, Float, CheckConstraint, UniqueConstraint, Index
from sqlalchemy.orm import Mapped, mapped_column
from app.database import Base, UTCDateTime, utc_now
from datetime import datetime
import uuid

def uid(): return str(uuid.uuid4())

class Space(Base):
    __tablename__='spaces'
    id:Mapped[str]=mapped_column(String(36),primary_key=True,default=uid)
    owner_id:Mapped[int]=mapped_column(ForeignKey('users.id'),index=True)
    name:Mapped[str]=mapped_column(String(100))
    area:Mapped[str]=mapped_column(String(80))
    kind:Mapped[str]=mapped_column(String(20))
    building:Mapped[str]=mapped_column(String(80),default='')
    bay:Mapped[str]=mapped_column(String(40),default='')
    address:Mapped[str]=mapped_column(String(200))
    lat:Mapped[float]=mapped_column(Float)
    lon:Mapped[float]=mapped_column(Float)
    vehicle:Mapped[str]=mapped_column(String(20))
    covered:Mapped[bool]=mapped_column(Boolean)
    rate:Mapped[int]=mapped_column(Integer)
    days:Mapped[list]=mapped_column(JSON)
    opens:Mapped[str]=mapped_column(String(5))
    closes:Mapped[str]=mapped_column(String(5))
    access:Mapped[str]=mapped_column(String(120))
    evidence:Mapped[str]=mapped_column(String(250),default='')
    identity:Mapped[str]=mapped_column(String(20),default='pending')
    permission:Mapped[str]=mapped_column(String(20),default='pending')
    permission_expiry:Mapped[datetime|None]=mapped_column(UTCDateTime(),nullable=True)
    status:Mapped[str]=mapped_column(String(20),default='SUBMITTED',index=True)
    reason:Mapped[str]=mapped_column(String(250),default='')
    blackouts:Mapped[list]=mapped_column(JSON,default=list)
    __table_args__=(CheckConstraint('rate > 0'),UniqueConstraint('owner_id','building','bay'),Index('ix_spaces_search_bounds','status','vehicle','lat','lon'),)

class Vehicle(Base):
    __tablename__='vehicles'
    id:Mapped[str]=mapped_column(String(36),primary_key=True,default=uid)
    driver_id:Mapped[int]=mapped_column(ForeignKey('users.id'),index=True)
    label:Mapped[str]=mapped_column(String(80))
    category:Mapped[str]=mapped_column(String(20))

class Booking(Base):
    __tablename__='bookings'
    id:Mapped[str]=mapped_column(String(36),primary_key=True,default=uid)
    group_id:Mapped[str]=mapped_column(String(36),index=True)
    space_id:Mapped[str]=mapped_column(ForeignKey('spaces.id'),index=True)
    driver_id:Mapped[int]=mapped_column(ForeignKey('users.id'),index=True)
    vehicle_id:Mapped[str]=mapped_column(ForeignKey('vehicles.id'))
    start:Mapped[datetime]=mapped_column(UTCDateTime())
    end:Mapped[datetime]=mapped_column(UTCDateTime())
    expires:Mapped[datetime]=mapped_column(UTCDateTime())
    status:Mapped[str]=mapped_column(String(20),default='HELD',index=True)
    payment:Mapped[str]=mapped_column(String(20),default='AWAITING')
    rate:Mapped[int]=mapped_column(Integer)
    gross:Mapped[int]=mapped_column(Integer)
    commission:Mapped[int]=mapped_column(Integer)
    payout:Mapped[int]=mapped_column(Integer)
    policy:Mapped[dict]=mapped_column(JSON)
    entry:Mapped[datetime|None]=mapped_column(UTCDateTime(),nullable=True)
    exit:Mapped[datetime|None]=mapped_column(UTCDateTime(),nullable=True)
    overstay:Mapped[int]=mapped_column(Integer,default=0)
    credential_version:Mapped[str]=mapped_column(String(36),default=uid)
    rating:Mapped[int|None]=mapped_column(Integer,nullable=True)
    review:Mapped[str]=mapped_column(String(500),default='')
    created_at:Mapped[datetime]=mapped_column(UTCDateTime(),default=utc_now)
    __table_args__=(CheckConstraint('start < "end"'),CheckConstraint('gross = commission + payout'),Index('ix_reservation','space_id','start','end'),Index('ix_bookings_status_expires','status','expires'),Index('ix_bookings_driver_created','driver_id','created_at','id'),Index('ix_bookings_created_id','created_at','id'),Index('ix_bookings_space_rating','space_id','rating'),Index('ix_bookings_status_start','status','start'),Index('ix_bookings_status_end','status','end'),)

class Ledger(Base):
    __tablename__='ledger'
    id:Mapped[int]=mapped_column(primary_key=True)
    booking_id:Mapped[str]=mapped_column(ForeignKey('bookings.id'),index=True)
    kind:Mapped[str]=mapped_column(String(20))
    gross:Mapped[int]=mapped_column(Integer)
    commission:Mapped[int]=mapped_column(Integer)
    payout:Mapped[int]=mapped_column(Integer)
    time:Mapped[datetime]=mapped_column(UTCDateTime(),default=utc_now)
    __table_args__=(UniqueConstraint('booking_id','kind'),CheckConstraint('gross = commission + payout'),)

class Dispute(Base):
    __tablename__='disputes'
    id:Mapped[str]=mapped_column(String(36),primary_key=True,default=uid)
    booking_id:Mapped[str]=mapped_column(ForeignKey('bookings.id'),index=True)
    actor_id:Mapped[int]=mapped_column(ForeignKey('users.id'))
    reason:Mapped[str]=mapped_column(String(500))
    status:Mapped[str]=mapped_column(String(20),default='OPEN')
    resolution:Mapped[str]=mapped_column(String(500),default='')

class GuardAssignment(Base):
    __tablename__='guard_assignments'
    guard_id:Mapped[int]=mapped_column(ForeignKey('users.id'),primary_key=True)
    owner_id:Mapped[int]=mapped_column(ForeignKey('users.id'),primary_key=True)
    building:Mapped[str]=mapped_column(String(80),primary_key=True)


class GatewayOrder(Base):
    """One immutable Razorpay test order per reservation group."""
    __tablename__='gateway_orders'
    group_id:Mapped[str]=mapped_column(String(36),primary_key=True)
    booking_id:Mapped[str]=mapped_column(ForeignKey('bookings.id'),unique=True)
    amount:Mapped[int]=mapped_column(Integer)
    currency:Mapped[str]=mapped_column(String(3),default='INR')
    order_id:Mapped[str|None]=mapped_column(String(80),unique=True,nullable=True)
    payment_id:Mapped[str|None]=mapped_column(String(80),unique=True,nullable=True)
    status:Mapped[str]=mapped_column(String(30),default='CREATING')
    reason:Mapped[str]=mapped_column(String(160),default='')
    created_at:Mapped[datetime]=mapped_column(UTCDateTime(),default=utc_now)
    updated_at:Mapped[datetime]=mapped_column(UTCDateTime(),default=utc_now)
    __table_args__=(CheckConstraint('amount > 0'),CheckConstraint("currency = 'INR'"),
                    CheckConstraint("status IN ('CREATING','OPEN','CREATE_UNCERTAIN','CAPTURED','REVIEW_REQUIRED','REFUNDED_UNFULFILLED')"),
                    Index('ix_gateway_orders_status_updated','status','updated_at'))
