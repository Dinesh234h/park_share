from pathlib import Path
from playwright.sync_api import sync_playwright,expect
import os
with sync_playwright() as p:
    b=p.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),headless=True,args=['--no-sandbox'])
    page=b.new_page(viewport={'width':1200,'height':900});errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    requests=[]
    page.on('request',lambda r:requests.append(r.url) if r.url.startswith(('http://','https://')) else None)
    page.goto((Path(__file__).parent/'ParkShare_Interactive_Preview.html').resolve().as_uri())
    page.get_by_role('button',name='driver',exact=True).click()
    expect(page.get_by_role('heading',name='Welcome, Kushal')).to_be_visible()
    expect(page.get_by_text('OFFLINE PREVIEW',exact=False)).to_be_visible()
    page.get_by_role('link',name='Find parking',exact=True).first.click()
    expect(page.get_by_role('heading',name='3 available spaces')).to_be_visible()
    expect(page.get_by_text('Offline preview',exact=True)).to_be_visible()
    expect(page.get_by_role('button',name='Load street map')).to_have_count(0)
    page.get_by_role('button',name='Reserve',exact=True).first.click()
    page.get_by_role('button',name='Calculate preview quote').click()
    expect(page.get_by_text('Total to pay · INR')).to_be_visible()
    page.get_by_role('button',name='Acquire hold & continue').click()
    page.get_by_role('button',name='Simulate successful payment').click()
    expect(page.get_by_text('Sandbox payment captured!',exact=False)).to_be_visible()
    page.get_by_role('link',name='Bookings',exact=True).click()
    expect(page.get_by_text('ENTRY OTP · one-time credential').first).to_be_visible()
    # Offline preview deliberately keeps the manual OTP path, with no camera access.
    seeded=page.locator('.booking-card').filter(has=page.get_by_text('482619',exact=True))
    ref=seeded.locator('.record small').inner_text().split(' · ')[1]
    page.get_by_label('Switch demo account').select_option('guard')
    expect(page.get_by_role('link',name='Gate roster',exact=True)).to_be_visible()
    page.get_by_role('link',name='Gate roster',exact=True).click()
    row=page.locator('.booking-card').filter(has_text=ref)
    expect(row.get_by_role('button',name='Scan QR')).to_have_count(0)
    row.get_by_label('One-time code').fill('482619')
    row.get_by_label('Vehicle label').fill('DEMO-CAR-01')
    row.get_by_role('button',name='Check in').click()
    expect(row.get_by_text('ACTIVE',exact=True)).to_be_visible()
    row.get_by_label('One-time code').fill('172839')
    row.get_by_label('Vehicle label').fill('DEMO-CAR-01')
    row.get_by_role('button',name='Check out').click()
    expect(row.get_by_text('COMPLETED',exact=True)).to_be_visible()
    page.get_by_label('Switch demo account').select_option('owner')
    expect(page.get_by_role('heading',name='Welcome, Asha')).to_be_visible()
    page.get_by_role('link',name='Parking spaces').click()
    expect(page.get_by_role('heading',name='My parking spaces')).to_be_visible(); expect(page.get_by_role('heading',name='Cedar Courtyard',exact=True)).to_be_visible()
    page.set_viewport_size({'width':360,'height':800})
    assert page.evaluate('document.documentElement.scrollWidth<=innerWidth')
    assert not requests,requests
    assert not errors,errors
    b.close()
print('Offline preview smoke passed: role login, discovery, quote/hold/payment, access pass, owner switch, responsive layout.')
