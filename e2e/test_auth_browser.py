"""Run against a freshly seeded local ParkShare server; uses disposable demo accounts."""
from playwright.sync_api import sync_playwright, expect
import os

URL=os.getenv("PARKSHARE_URL","http://127.0.0.1:8000")
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv("CHROMIUM","/usr/bin/chromium"),headless=True,args=["--no-sandbox"])
    page=browser.new_page()
    errors=[]
    page.on("pageerror",lambda e:errors.append(str(e)))
    page.goto(URL)
    with page.expect_response(lambda r:r.url.endswith("/api/auth/login") and r.ok) as login:
        page.get_by_role("button",name="driver",exact=True).click()
    first=login.value.json()
    expect(page.get_by_role("heading",name="Welcome, Kushal")).to_be_visible()
    def cookie():
        return next(c for c in page.context.cookies() if c["name"]=="parkshare_refresh")
    c=cookie()
    assert c["httpOnly"] and c["sameSite"]=="Strict"
    assert page.evaluate("sessionStorage.getItem('parkshare_token')===null && localStorage.getItem('parkshare_token')===null")
    assert "parkshare_refresh" not in page.evaluate("document.cookie")
    # Reload restores the user from the cookie, without browser-stored bearer.
    with page.expect_response(lambda r:r.url.endswith("/api/auth/refresh") and r.ok):
        page.reload()
    expect(page.get_by_role("heading",name="Welcome, Kushal")).to_be_visible()
    assert cookie()["value"]!=c["value"]
    # Simulate one expired bearer response; real refresh and retry must recover.
    page.route("**/api/bookings",lambda route:route.fulfill(status=401,content_type="application/json",body='{"detail":"Expired"}'),times=1)
    with page.expect_response(lambda r:r.url.endswith("/api/auth/refresh") and r.ok):
        page.get_by_role("link",name="Bookings",exact=True).click()
    expect(page.get_by_text("ENTRY OTP · one-time credential").first).to_be_visible()
    with page.expect_response(lambda r:r.url.endswith("/api/auth/login") and r.ok):
        page.get_by_label("Switch demo account").select_option("owner")
    expect(page.get_by_role("heading",name="Welcome, Asha")).to_be_visible()
    assert page.request.get(URL+"/api/users/me",headers={"Authorization":"Bearer "+first["access_token"]}).status==401
    # Confirm logout revokes the session and reload does not restore it.
    page.get_by_role("button",name="Sign out",exact=True).click()
    page.get_by_role("link",name="Sign in",exact=True).click()
    expect(page.get_by_role("heading",name="Welcome back")).to_be_visible()
    page.reload()
    expect(page.get_by_role("heading",name="Welcome back")).to_be_visible()
    assert not any(c["name"]=="parkshare_refresh" for c in page.context.cookies())
    assert not errors,errors
    print("Browser auth: HttpOnly cookie, rotation, one retry, demo role switch and logout passed.")
    browser.close()
