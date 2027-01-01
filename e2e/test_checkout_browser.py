"""Run against a fresh development demo with local_demo payments."""
import os
from pathlib import Path
from tempfile import TemporaryDirectory
from playwright.sync_api import sync_playwright, expect

URL=os.getenv("PARKSHARE_URL","http://127.0.0.1:8000")
with TemporaryDirectory() as temp, sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM","/usr/bin/chromium"),headless=True,args=["--no-sandbox"])
    page=browser.new_page(viewport={"width":1440,"height":1000})
    page.route("https://tile.openstreetmap.org/**",lambda route:route.abort())
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto(URL)
    expect(page.get_by_role("heading",name="Welcome back")).to_be_visible()
    expect(page.get_by_text("VTU mini-project",exact=False)).to_have_count(0)
    password=page.get_by_label("Password",exact=True)
    expect(password).to_have_attribute("type","password")
    page.get_by_role("button",name="Show password").click()
    expect(password).to_have_attribute("type","text")
    page.get_by_role("button",name="Hide password").click()
    expect(password).to_have_attribute("type","password")
    preview=os.getenv("CHECKOUT_SCREENSHOT_DIR",temp)
    Path(preview).mkdir(parents=True,exist_ok=True)
    page.screenshot(path=str(Path(preview)/"login.png"))
    page.get_by_role("button",name="driver",exact=True).click()
    expect(page.get_by_role("heading",name="Welcome, Kushal")).to_be_visible()

    # A transient config failure must block hold creation instead of offering
    # a fallback that could bypass a configured gateway.
    page.route("**/api/payments/config",lambda route:route.fulfill(
        status=503,content_type="application/json",body='{"detail":"Temporarily unavailable"}'),times=1)
    page.get_by_role("link",name="Find parking",exact=True).first.click()
    expect(page.get_by_role("heading",name="3 available spaces")).to_be_visible()
    page.get_by_role("button",name="Reserve",exact=True).first.click()
    page.get_by_role("button",name="Calculate server quote").click()
    expect(page.get_by_text("Total to pay · INR")).to_be_visible()
    dialog=page.get_by_role("dialog")
    expect(dialog.get_by_role("button",name="Acquire hold & continue")).to_be_disabled()
    dialog.get_by_role("button",name="Retry").click()
    expect(dialog.get_by_role("button",name="Acquire hold & continue")).to_be_enabled()
    with page.expect_response(lambda r:r.url.endswith("/api/bookings") and r.request.method=="POST") as hold:
        dialog.get_by_role("button",name="Acquire hold & continue").click()
    data=hold.value.json()
    assert all(x["status"]=="HELD" and x["payment"]=="AWAITING" and "otp" not in x for x in data)
    expect(dialog.get_by_text("Reservation held · payment pending")).to_be_visible()
    expect(dialog.get_by_text("Local simulation only")).to_be_visible()
    expect(dialog.get_by_role("button",name="Pay with Razorpay (test)")).to_have_count(0)
    page.screenshot(path=str(Path(preview)/"checkout.png"))
    page.set_viewport_size({"width":360,"height":850})
    assert dialog.evaluate("el=>el.scrollWidth<=el.clientWidth")
    page.screenshot(path=str(Path(preview)/"checkout-mobile.png"))
    dialog.get_by_role("button",name="Close and pay later").click()
    page.get_by_role("link",name="Open My bookings").click()
    card=page.locator(".booking-card").filter(has_text="#"+data[0]["id"][:8])
    expect(card.get_by_text("HELD",exact=True)).to_be_visible()
    expect(card.get_by_text("AWAITING",exact=False)).to_be_visible()
    expect(card.get_by_alt_text("QR access code")).to_have_count(0)
    with page.expect_response(lambda r:r.url.endswith("/pay") and r.request.method=="POST") as paid:
        card.get_by_role("button",name="Pay demo hold").click()
    assert all(x["status"]=="CONFIRMED" and x["payment"]=="CAPTURED" for x in paid.value.json())
    expect(card.get_by_text("CONFIRMED",exact=True)).to_be_visible()
    expect(card.get_by_alt_text("QR access code")).to_be_visible()
    assert not errors,errors
    browser.close()
print("Checkout browser: login controls, config outage/retry, unpaid hold, mobile layout, resumed payment and signed access passed.")
