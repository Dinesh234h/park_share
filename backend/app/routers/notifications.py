from fastapi import APIRouter, HTTPException, Query
from sqlalchemy import func, select, update

from app.core.dependencies import CurrentUser
from app.database import DB, utc_now
from app.models import Notification as N

router = APIRouter(prefix="/notifications", tags=["Notifications"])


def unread(db, user_id):
    return db.scalar(select(func.count(N.id)).where(N.user_id == user_id, N.read_at.is_(None)))


@router.get("/unread")
def count_unread(db: DB, user: CurrentUser):
    return {"unread": unread(db, user.id)}


@router.get("")
def inbox(db: DB, user: CurrentUser, before: int | None = Query(None, gt=0),
          limit: int = Query(20, ge=1, le=50)):
    query = select(N.id, N.kind, N.title, N.message, N.created_at, N.read_at).where(N.user_id == user.id)
    if before is not None:
        query = query.where(N.id < before)
    rows = db.execute(query.order_by(N.id.desc()).limit(limit+1)).mappings().all()
    return {"items": [dict(row) for row in rows[:limit]], "unread": unread(db, user.id),
            "next": rows[limit-1]["id"] if len(rows) > limit else None}


@router.post("/read-all")
def mark_all(db: DB, user: CurrentUser):
    db.execute(update(N).where(N.user_id == user.id, N.read_at.is_(None)).values(read_at=utc_now()))
    db.commit()
    return {"unread": unread(db, user.id)}


@router.post("/{item_id}/read")
def mark_read(item_id: int, db: DB, user: CurrentUser):
    item = db.scalar(select(N).where(N.id == item_id, N.user_id == user.id))
    if item is None:
        raise HTTPException(404, "Notification not found.")
    if item.read_at is None:
        item.read_at = utc_now()
        db.commit()
    return {"unread": unread(db, user.id)}
