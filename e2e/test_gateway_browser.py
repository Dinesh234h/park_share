"""Exercise the bundled checkout without network, Razorpay keys or real payment data."""
import json
import os
from pathlib import Path
import socket
import sys
import tempfile
import threading
import time

import httpx
import uvicorn
from playwright.sync_api import sync_playwright, expect

ROOT=Path(__file__).resolve().parents[1]
sys.path[:0]=[str(ROOT/"backend"),str(ROOT/"backend"/"tests")]
from app.core.settings import Settings
from app.main import create_app
from app.routers import payments
from app.services.configuration import initialize_database
from scripts.seed_demo import seed
from test_payments import FakeProvider, KEY, SECRET, WEBHOOK

with tempfile.TemporaryDirectory() as temp:
    settings=Settings(database_url=f"sqlite:///{Path(temp)/'test.db'}",jwt_secret="browser-test-secret-"*3,
                      worker_enabled=False,payment_mode="razorpay_test",razorpay_key_id=KEY,
                      razorpay_key_secret=SECRET,razorpay_webhook_secret=WEBHOOK)
    app=create_app(settings)
    factory=app.state.session_factory
    initialize_database(factory.kw["bind"],factory)
    with factory() as db:
        seed(db)
    fake=FakeProvider()
    original=payments.RazorpayClient
    payments.RazorpayClient=lambda _:fake
    sock=socket.socket();sock.bind(("127.0.0.1",0))
    url=f"http://127.0.0.1:{sock.getsockname()[1]}"
    server=uvicorn.Server(uvicorn.Config(app,log_level="error"))
    thread=threading.Thread(target=server.run,kwargs={"sockets":[sock]},daemon=True)
    thread.start()
    try:
        for _ in range(100):
            try:
                if httpx.get(url+"/api/health",timeout=.3,trust_env=False).is_success:break
            except httpx.HTTPError:pass
            time.sleep(.1)
        else:raise RuntimeError("Test server not available")
        with sync_playwright() as p:
            browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM","/usr/bin/chromium"),headless=True,args=["--no-sandbox"])
            page=browser.new_page(viewport={"width":1440,"height":1000})
            page.route("https://tile.openstreetmap.org/**",lambda route:route.abort())
            errors=[]; loads=[]
            page.on("pageerror",lambda e:errors.append(str(e)))
            def checkout_script(route):
                loads.append(route.request.url)
                route.fulfill(status=200,content_type="application/javascript",body="""
                    window.Razorpay=class {
                        constructor(options){this.options=options}
                        open(){
                            if(!window.__mockProof){this.options.modal.ondismiss();return}
                            this.options.handler(window.__mockProof);
                        }
                    }
                """)
            page.route("https://checkout.razorpay.com/v1/checkout.js",checkout_script)
            page.goto(url)
            page.get_by_role("button",name="driver",exact=True).click()
            expect(page.get_by_text("RAZORPAY TEST · No real payments")).to_be_visible()
            page.get_by_role("link",name="Find parking",exact=True).first.click()
            expect(page.get_by_role("heading",name="3 available spaces")).to_be_visible()
            page.get_by_role("button",name="Reserve",exact=True).first.click()
            page.get_by_role("button",name="Calculate server quote").click()
            expect(page.get_by_text("Total to pay · INR")).to_be_visible()
            with page.expect_response(lambda r:r.url.endswith("/api/bookings") and r.request.method=="POST") as hold:
                page.get_by_role("button",name="Acquire hold & continue").click()
            rows=hold.value.json()
            assert all(row["status"]=="HELD" and row["payment"]=="AWAITING" and "otp" not in row for row in rows)
            expect(page.get_by_role("heading",name="Razorpay test checkout")).to_be_visible()
            expect(page.get_by_text("Reservation held · payment pending")).to_be_visible()
            expect(page.get_by_role("button",name="Simulate successful payment")).to_have_count(0)
            assert not loads
            page.get_by_role("button",name="Pay with Razorpay (test)").click()
            expect(page.get_by_text("Checkout closed.",exact=False)).to_be_visible()
            assert len(loads)==1 and fake.creates==1
            expect(page.get_by_text("Reservation held · payment pending")).to_be_visible()
            oid=next(iter(fake.orders))
            proof=fake.capture(oid)
            page.evaluate("(proof)=>{window.__mockProof=proof}",proof)
            page.get_by_role("button",name="Pay with Razorpay (test)").click()
            expect(page.get_by_text("Razorpay test payment verified!",exact=False)).to_be_visible()
            assert fake.creates==1
            page.get_by_role("link",name="Bookings",exact=True).click()
            expect(page.get_by_text("Razorpay test · CAPTURED",exact=False)).to_be_visible()
            expect(page.get_by_text("ENTRY OTP · one-time credential").first).to_be_visible()
            page.get_by_role("button",name="Check payment status").first.click()
            expect(page.get_by_text("Razorpay test payment verified.",exact=True)).to_be_visible()
            page.get_by_label("Switch demo account").select_option("admin")
            page.get_by_role("link",name="Audit trail").click()
            expect(page.get_by_role("heading",name="Razorpay test orders")).to_be_visible()
            expect(page.get_by_text(oid,exact=True)).to_be_visible()
            assert not errors,errors
            browser.close()
    finally:
        payments.RazorpayClient=original
        server.should_exit=True
        thread.join(timeout=10)
        sock.close()
print("Mocked Razorpay browser E2E: checkout lazily loaded, dismissal, reused order, verified capture, reconciliation and admin audit passed.")
