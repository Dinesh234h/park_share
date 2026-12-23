"""Optional real-browser smoke test; use a fresh disposable database.
Requires pip install playwright and playwright install chromium.
Start the API and Vite server, and create admin@example.com (name Demo Admin) locally using
the create_admin script. Set PARKSHARE_TEST_ADMIN_PASSWORD before running.
"""
import os
import uuid
from pathlib import Path
from playwright.sync_api import sync_playwright, expect

BASE_URL = os.getenv("PARKSHARE_TEST_URL", "http://127.0.0.1:5173")
SCREENSHOTS = Path(__file__).resolve().parents[2] / "docs" / "previews"
SCREENSHOTS.mkdir(parents=True, exist_ok=True)
EMAIL = f"test-{uuid.uuid4().hex[:8]}@example.com"
PASSWORD = "BrowserTestPass123"

with sync_playwright() as p:
    options = {"headless": True, "args": ["--no-sandbox"]}
    if os.getenv("CHROMIUM_PATH"):
        options["executable_path"] = os.environ["CHROMIUM_PATH"]
    browser = p.chromium.launch(**options)
    page = browser.new_page(viewport={"width":1440,"height":900})
    errors = []
    page.on("pageerror", lambda error: errors.append(str(error)))
    page.goto(BASE_URL)
    expect(page.get_by_role("heading",name="Welcome back")).to_be_visible()
    page.screenshot(path=str(SCREENSHOTS / "login.png"),full_page=True)
    page.get_by_role("link",name="Create an account").click()
    page.get_by_label("Full name").fill("Kiran Rao")
    page.get_by_label("Email address").fill(EMAIL)
    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_text("Space owner",exact=True).click()
    page.get_by_text("I consent to ParkShare",exact=False).click()
    page.get_by_role("button",name="Create account").click()
    expect(page.get_by_role("heading",name="Welcome, Kiran.")).to_be_visible()
    page.screenshot(path=str(SCREENSHOTS / "dashboard.png"),full_page=True)
    page.get_by_role("link",name="Profile and roles").click()
    page.get_by_label("Full name").fill("Kiran Kumar")
    page.get_by_role("button",name="Save changes").click()
    expect(page.get_by_role("status")).to_have_text("Your account has been updated.")
    page.get_by_text("Building manager",exact=True).click()
    page.get_by_role("button",name="Add roles").click()
    expect(page.get_by_text("Add a marketplace role")).not_to_be_visible()
    page.get_by_role("link",name="Overview").click()
    expect(page.get_by_role("heading",name="Building manager")).to_be_visible()
    page.reload()
    expect(page.get_by_role("heading",name="Welcome, Kiran.")).to_be_visible()
    page.get_by_role("button",name="Sign out").click()
    expect(page.get_by_role("heading",name="Welcome back")).to_be_visible()
    page.get_by_label("Email address").fill(EMAIL)
    page.get_by_label("Password").fill(PASSWORD)
    page.get_by_role("button",name="Sign in").click()
    expect(page.get_by_role("heading",name="Welcome, Kiran.")).to_be_visible()
    page.goto(BASE_URL+"/dashboard/configuration")
    expect(page.get_by_role("heading",name="Welcome, Kiran.")).to_be_visible()
    page.get_by_role("button",name="Sign out").click()
    page.get_by_label("Email address").fill("admin@example.com")
    page.get_by_label("Password").fill(os.environ["PARKSHARE_TEST_ADMIN_PASSWORD"])
    page.get_by_role("button",name="Sign in").click()
    expect(page.get_by_role("heading",name="Welcome, Demo.")).to_be_visible()
    page.get_by_role("link",name="Configuration",exact=True).click()
    expect(page.get_by_role("heading",name="Marketplace configuration")).to_be_visible()
    page.get_by_label("Commission (basis points)").fill("1400")
    page.get_by_role("button",name="Save configuration").click()
    expect(page.get_by_role("status")).to_have_text("Marketplace configuration saved.")
    page.get_by_label("Commission (basis points)").fill("1500")
    page.get_by_role("button",name="Save configuration").click()
    expect(page.get_by_role("status")).to_have_text("Marketplace configuration saved.")
    page.get_by_role("button",name="Sign out").click()
    page.set_viewport_size({"width":390,"height":844})
    expect(page.get_by_role("heading",name="Welcome back")).to_be_visible()
    assert page.evaluate("document.documentElement.scrollWidth === innerWidth"), "Horizontal overflow on mobile"
    page.screenshot(path=str(SCREENSHOTS/"mobile-login.png"),full_page=True)
    assert not errors, errors
    browser.close()
print("PASS: registration, profile editing, role addition, refresh, logout/login, role restriction, admin settings, mobile layout; no uncaught browser errors.")
