"""Razorpay sandbox: durable orders, verified captures and exception reconciliation.

Provider reads happen outside physical-bay locks; state changes recheck every
booking under the same lock used by the reservation and maintenance workflows.
"""
import json
import os

from fastapi import APIRouter, HTTPException, Request
from pydantic import Field
from sqlalchemy import select
from starlette.concurrency import run_in_threadpool

from app.core.dependencies import CurrentUser, AdminUser
from app.database import DB, utc_now
from app.services.notifications import confirmed, notify
from app.models import Booking, GatewayOrder, Ledger
from app.routers.market import Strict, booking_view, require
from app.services.accounts import audit
from app.services.market import lock_space, live
from app.services.razorpay import RazorpayClient, require_test, signature_valid, valid_id

router = APIRouter(tags=["Test payments"])


def reject(status, message):
    raise HTTPException(status, message)


def own_booking(db, user, booking_id, admin=False):
    b = db.get(Booking, booking_id)
    if not b or (b.driver_id != user.id and not (admin and any(r.name == "admin" for r in user.roles))):
        reject(404, "Booking not found.")
    return b


def locked_group(db, b):
    space = lock_space(db, b.space_id)
    rows = list(db.scalars(select(Booking).where(Booking.group_id == b.group_id)
                          .order_by(Booking.id).execution_options(populate_existing=True)))
    if not rows or any(x.driver_id != b.driver_id or x.space_id != b.space_id for x in rows):
        reject(409, "Invalid reservation group.")
    record = db.get(GatewayOrder, b.group_id, populate_existing=True)
    return space, rows, record


def eligible(space, rows):
    now = utc_now()
    return space is not None and live(space) and all(
        x.status == "HELD" and x.payment == "AWAITING" and x.expires > now and x.start > now for x in rows
    )


def record_view(record):
    return {k: getattr(record, k) for k in (
        "group_id", "booking_id", "amount", "currency", "order_id", "payment_id",
        "status", "reason", "created_at", "updated_at"
    )}


def order_response(record, settings):
    return {"mode": "razorpay_test", "key_id": settings.razorpay_key_id,
            "order_id": record.order_id, "amount": record.amount, "currency": record.currency}


def response_state(record, rows, user, db, settings):
    return {"status": record.status, "reason": record.reason,
            "bookings": [booking_view(db, b, user, settings.jwt_secret) for b in rows]}


def update_record(db, record, status, reason="", actor=None):
    if status in ("REVIEW_REQUIRED", "REFUNDED_UNFULFILLED") and record.status != status:
        booking = db.get(Booking, record.booking_id)
        title = "Test refund confirmed" if status == "REFUNDED_UNFULFILLED" else "Test payment under review"
        notify(db, booking, booking.driver_id, status.lower(), title, reason)
    record.status = status
    record.reason = reason
    record.updated_at = utc_now()
    audit(db, actor, "gateway." + status.lower(), record.group_id)


@router.get("/payments/config")
def payment_config(request: Request):
    settings = request.app.state.settings
    mode = "disabled" if settings.is_production else settings.payment_mode
    return {"mode": mode}


@router.post("/bookings/{booking_id}/payment/order")
def create_order(booking_id: str, db: DB, u: CurrentUser, request: Request):
    require(u, "driver")
    settings = request.app.state.settings
    require_test(settings)
    b = own_booking(db, u, booking_id)
    space, rows, record = locked_group(db, b)
    if not eligible(space, rows):
        reject(409, "Hold expired or unavailable. Search again.")
    amount = sum(x.gross for x in rows)
    if record:
        if record.status == "OPEN" and record.order_id and record.amount == amount:
            return order_response(record, settings)
        reject(409, "Order creation is pending or needs review. Do not open another checkout for this hold.")
    # Commit a durable intent BEFORE the external POST. Replays cannot issue
    # a second POST even if the network times out or the worker is killed.
    record = GatewayOrder(group_id=b.group_id, booking_id=rows[0].id, amount=amount)
    db.add(record)
    audit(db, u.id, "gateway.creating", b.group_id)
    db.commit()
    try:
        order = RazorpayClient(settings).create_order(record.group_id, amount)
        oid = order.get("id")
        if (not valid_id(oid, "order") or type(order.get("amount")) is not int or
                order["amount"] != amount or order.get("currency") != "INR" or
                order.get("receipt") != record.group_id or order.get("status") != "created"):
            reject(502, "Razorpay order response did not match the reservation.")
    except HTTPException:
        _, _, record = locked_group(db, b)
        update_record(db, record, "CREATE_UNCERTAIN", "Order creation not confirmed; inspect the test dashboard.", u.id)
        db.commit()
        raise
    space, rows, record = locked_group(db, b)
    record.order_id = oid
    update_record(db, record, "OPEN", actor=u.id)
    db.commit()
    if not eligible(space, rows):
        reject(409, "Hold expired during checkout setup. No payment was initiated.")
    return order_response(record, settings)


class Verification(Strict):
    razorpay_order_id: str = Field(pattern=r"^order_[A-Za-z0-9]{1,72}$")
    razorpay_payment_id: str = Field(pattern=r"^pay_[A-Za-z0-9]{1,72}$")
    razorpay_signature: str = Field(pattern=r"^[0-9a-f]{64}$")


def provider_capture(settings, record, payment_id):
    client = RazorpayClient(settings)
    payment = client.get_payment(payment_id)
    order = client.get_order(record.order_id)
    if (payment.get("id") != payment_id or payment.get("order_id") != record.order_id or
            type(payment.get("amount")) is not int or payment["amount"] != record.amount or
            payment.get("currency") != record.currency or order.get("id") != record.order_id or
            type(order.get("amount")) is not int or order["amount"] != record.amount or
            order.get("currency") != record.currency or order.get("receipt") != record.group_id):
        reject(409, "Provider payment does not match this reservation.")
    # Never fulfil an authorized-only payment or one with refunded funds.
    refunded = payment.get("amount_refunded")
    if type(refunded) is not int or not 0 <= refunded <= record.amount:
        reject(502, "Invalid provider refund amount.")
    if payment.get("status") not in ("captured", "refunded") or order.get("status") != "paid" or order.get("amount_paid") != record.amount:
        reject(409, "Payment is not captured yet. Check payment status from My bookings.")
    if payment.get("status") == "captured" and payment.get("captured") is not True:
        reject(409, "Payment is not captured yet.")
    return refunded


def apply_capture(db, record, payment_id, refunded, actor=None):
    """Function runs only with provider-confirmed order/payment facts."""
    b = db.get(Booking, record.booking_id)
    space, rows, record = locked_group(db, b)
    if record.payment_id and record.payment_id != payment_id:
        reject(409, "A different payment has already been recorded for this order.")
    # No gateway payment may be reused by another group, even on retries.
    other = db.scalar(select(GatewayOrder.group_id).where(
        GatewayOrder.payment_id == payment_id, GatewayOrder.group_id != record.group_id))
    if other:
        reject(409, "Payment has already been linked to another reservation.")
    if record.status == "CAPTURED":
        # Out-of-band refunds for fulfilled groups require manual reconciliation.
        # Never issue a second capture/ledger posting.
        if refunded and record.reason != "Provider refund observed; manual ledger reconciliation required.":
            record.reason = "Provider refund observed; manual ledger reconciliation required."
            record.updated_at = utc_now()
            audit(db, actor, "gateway.fulfilled_refund_review", record.group_id)
            notify(db, b, b.driver_id, "refund_review", "Test refund under review", record.reason)
        db.commit()
        return record, rows
    if record.status in ("REVIEW_REQUIRED", "REFUNDED_UNFULFILLED"):
        if refunded == record.amount and record.status != "REFUNDED_UNFULFILLED":
            update_record(db, record, "REFUNDED_UNFULFILLED", "Full test refund confirmed; no booking was fulfilled.", actor)
        db.commit()
        return record, rows
    record.payment_id = payment_id
    if refunded == record.amount:
        update_record(db, record, "REFUNDED_UNFULFILLED", "Full test refund confirmed; no booking was fulfilled.", actor)
    elif refunded or record.status != "OPEN" or not eligible(space, rows):
        update_record(db, record, "REVIEW_REQUIRED",
                      "Capture cannot fulfil this hold; review and refund in the test dashboard.", actor)
    else:
        for x in rows:
            x.status = "CONFIRMED"
            x.payment = "CAPTURED"
            confirmed(db, x, space)
            db.add(Ledger(booking_id=x.id, kind="CAPTURE", gross=x.gross, commission=x.commission, payout=x.payout))
            audit(db, actor, "payment.CAPTURED", x.id)
        update_record(db, record, "CAPTURED", actor=actor)
    db.commit()
    return record, rows


def lookup_order(db, booking):
    record = db.get(GatewayOrder, booking.group_id)
    if not record or not record.order_id:
        reject(409, "No confirmed Razorpay checkout order for this hold.")
    return record


@router.post("/bookings/{booking_id}/payment/verify")
def verify(booking_id: str, body: Verification, db: DB, u: CurrentUser, request: Request):
    require(u, "driver")
    settings = request.app.state.settings
    require_test(settings)
    b = own_booking(db, u, booking_id)
    record = lookup_order(db, b)
    if body.razorpay_order_id != record.order_id or not signature_valid(
            settings.razorpay_key_secret, (record.order_id + "|" + body.razorpay_payment_id).encode(),
            body.razorpay_signature):
        reject(400, "Invalid checkout signature or order.")
    refunded = provider_capture(settings, record, body.razorpay_payment_id)
    record, rows = apply_capture(db, record, body.razorpay_payment_id, refunded, u.id)
    return response_state(record, rows, u, db, settings)


@router.post("/bookings/{booking_id}/payment/reconcile")
def reconcile(booking_id: str, db: DB, u: CurrentUser, request: Request):
    settings = request.app.state.settings
    require_test(settings)
    b = own_booking(db, u, booking_id, admin=True)
    record = lookup_order(db, b)
    payment_id = record.payment_id
    if not payment_id:
        payments = RazorpayClient(settings).order_payments(record.order_id)
        captured = [p.get("id") for p in payments if isinstance(p, dict)
                    and p.get("status") in ("captured", "refunded") and valid_id(p.get("id"), "pay")]
        if len(captured) > 1:
            reject(409, "Unexpected multiple captured payments. Review the test dashboard.")
        if not captured:
            return {"status": "PENDING", "reason": "No captured test payment found. An open hold may still be paid."}
        payment_id = captured[0]
    refunded = provider_capture(settings, record, payment_id)
    record, rows = apply_capture(db, record, payment_id, refunded, u.id)
    return response_state(record, rows, u, db, settings)


@router.get("/admin/payments")
def admin_payments(db: DB, u: AdminUser):
    return [record_view(r) for r in db.scalars(select(GatewayOrder)
            .order_by(GatewayOrder.updated_at.desc(), GatewayOrder.group_id).limit(100))]


def handle_webhook(factory, settings, payload):
    if not isinstance(payload, dict) or payload.get("event") not in ("payment.captured", "payment.refunded", "refund.processed"):
        return {"status": "ignored"}
    try:
        data = payload["payload"]
        entity = data["payment"]["entity"]
        order_id, payment_id = entity["order_id"], entity["id"]
    except (KeyError, TypeError):
        # refund.processed can provide only a refund entity. Driver/admin
        # reconciliation polls the recorded order and payment directly.
        return {"status": "ignored"}
    if not valid_id(order_id, "order") or not valid_id(payment_id, "pay"):
        reject(422, "Invalid webhook payment identifiers.")
    with factory() as db:
        record = db.scalar(select(GatewayOrder).where(GatewayOrder.order_id == order_id))
        if not record:
            return {"status": "ignored"}
        refunded = provider_capture(settings, record, payment_id)
        record, _ = apply_capture(db, record, payment_id, refunded)
        return {"status": record.status}


@router.post("/payments/webhook")
async def webhook(request: Request):
    settings = request.app.state.settings
    require_test(settings)
    # Verify the exact raw bytes, not reserialized JSON. Bound memory use.
    raw = bytearray()
    async for chunk in request.stream():
        raw.extend(chunk)
        if len(raw) > 65536:
            reject(413, "Webhook body too large.")
    if not signature_valid(settings.razorpay_webhook_secret, raw,
                           request.headers.get("X-Razorpay-Signature")):
        reject(400, "Invalid webhook signature.")
    try:
        payload = json.loads(raw)
    except (ValueError, UnicodeError):
        reject(400, "Invalid webhook JSON.")
    return await run_in_threadpool(handle_webhook, request.app.state.session_factory, settings, payload)
