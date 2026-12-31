"""Narrow Razorpay test-mode API adapter. No live credentials or client amounts."""
import hashlib
import hmac
import os
import re

import httpx
from fastapi import HTTPException

API = "https://api.razorpay.com/v1"


def require_test(settings):
    if settings.payment_mode != "razorpay_test" or os.getenv("PARKSHARE_ENV") == "production":
        raise HTTPException(503, "Razorpay test mode is not configured.")


def signature_valid(secret, message, signature):
    expected = hmac.new(secret.encode(), message, hashlib.sha256).hexdigest()
    return isinstance(signature, str) and re.fullmatch(r"[0-9a-f]{64}", signature) is not None and hmac.compare_digest(expected, signature)


def valid_id(value, prefix):
    return isinstance(value, str) and re.fullmatch(prefix + r"_[A-Za-z0-9]{1,72}", value) is not None


class RazorpayClient:
    def __init__(self, settings):
        require_test(settings)
        self.auth = (settings.razorpay_key_id, settings.razorpay_key_secret)

    def request(self, method, path, **kwargs):
        # Never auto-retry a POST with an ambiguous outcome. TLS verification is on.
        try:
            with httpx.Client(auth=self.auth, timeout=httpx.Timeout(8, connect=4), follow_redirects=False, trust_env=False) as client:
                response = client.request(method, API + path, **kwargs)
                response.raise_for_status()
                value = response.json()
                if not isinstance(value, dict):
                    raise ValueError("Unexpected provider response")
                return value
        except (httpx.HTTPError, ValueError):
            # Do not log provider payloads, keys, or payment details.
            raise HTTPException(502, "Razorpay test service unavailable or returned an invalid response.") from None

    def create_order(self, group, amount):
        return self.request("POST", "/orders", json={
            "amount": amount, "currency": "INR", "receipt": group, "partial_payment": False
        })

    def get_payment(self, payment_id):
        if not valid_id(payment_id, "pay"):
            raise HTTPException(422, "Invalid payment ID.")
        return self.request("GET", "/payments/" + payment_id)

    def get_order(self, order_id):
        if not valid_id(order_id, "order"):
            raise HTTPException(422, "Invalid order ID.")
        return self.request("GET", "/orders/" + order_id)

    def order_payments(self, order_id):
        if not valid_id(order_id, "order"):
            raise HTTPException(422, "Invalid order ID.")
        # Only complete captures may fulfil an order; order partial payments are disabled.
        result = self.request("GET", "/orders/" + order_id + "/payments", params={"count":100})
        items = result.get("items")
        if not isinstance(items, list):
            raise HTTPException(502, "Invalid Razorpay payment collection.")
        return items
