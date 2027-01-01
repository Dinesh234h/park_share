from playwright.sync_api import sync_playwright,expect
import os
import base64
URL=os.getenv('PARKSHARE_URL','http://127.0.0.1:8000')
with sync_playwright() as p:
    browser=p.chromium.launch(executable_path=os.getenv('CHROMIUM','/usr/bin/chromium'),headless=True,args=['--no-sandbox'])
    page=browser.new_page(viewport={'width':1440,'height':1000},accept_downloads=True)
    # Intercept the external provider before discovery: no real tile traffic in CI.
    tiles={'fail':True,'requests':0}
    png=base64.b64decode('iVBORw0KGgoAAAANSUhEUgAAAAEAAAABCAQAAAC1HAwCAAAAC0lEQVR42mNk+A8AAQUBAScY42YAAAAASUVORK5CYII=')
    def tile_route(route):
        tiles['requests']+=1
        if tiles['fail']:
            route.abort()
        else:
            route.fulfill(status=200,content_type='image/png',body=png)
    page.route('https://tile.openstreetmap.org/**',tile_route)
    errors=[]
    page.on('pageerror',lambda e:errors.append(str(e)))
    page.goto(URL);expect(page.get_by_role('heading',name='Welcome back')).to_be_visible()
    page.get_by_role('button',name='driver',exact=True).click()
    expect(page.get_by_role('heading',name='Welcome, Kushal')).to_be_visible()
    page.screenshot(path='docs/previews/marketplace-dashboard.png',full_page=True)
    page.get_by_role('link',name='Find parking',exact=True).first.click()
    expect(page.get_by_role('heading',name='3 available spaces')).to_be_visible(timeout=10000)
    page.screenshot(path='docs/previews/marketplace-discover.png',full_page=True)
    expect(page.locator('.parking-map .parking-price-pin')).to_have_count(1)
    expect(page.get_by_text('Street tiles unavailable.',exact=False)).to_be_visible()
    assert tiles['requests']>0, 'street map must request tiles automatically'
    expect(page.get_by_role('button',name='Load street map',exact=True)).to_have_count(0)
    tiles['fail']=False
    page.get_by_role('button',name='Retry street map').click()
    page.wait_for_function("document.querySelector('.leaflet-tile-loaded') !== null")
    expect(page.get_by_text('Street tiles unavailable.',exact=False)).to_have_count(0)
    expect(page.get_by_role('button',name='Retry street map')).to_have_count(0)
    expect(page.get_by_role('link',name='OpenStreetMap contributors')).to_be_visible()
    first=page.locator('.result-card').first
    expect(first.get_by_role('heading')).to_have_text('Metro Corner')
    page.get_by_role('button',name='Personalize results').click()
    expect(first.get_by_role('heading')).to_have_text('Cedar Courtyard',timeout=30000)
    expect(page.locator('.match-panel')).to_contain_text('2 recent completed trips')
    first.get_by_text('Why this result?').click()
    expect(first.locator('details')).to_contain_text('You’ve parked here before')
    expect(first.locator('details')).to_contain_text('Trip history 16%')
    page.get_by_role('button',name='Lower cost').click()
    expect(first.get_by_role('heading')).to_have_text('Metro Corner')
    page.get_by_role('button',name='Closer first').click()
    expect(page.locator('.result-card')).to_have_count(3)
    page.set_viewport_size({'width':360,'height':850})
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'mobile preferences overflow'
    page.get_by_role('button',name='Use standard ranking').click()
    expect(first.get_by_role('heading')).to_have_text('Metro Corner')
    expect(page.locator('.match-reason')).to_have_count(0)
    page.set_viewport_size({'width':1440,'height':1000})
    page.context.grant_permissions(['geolocation'])
    page.context.set_geolocation({'latitude':12.9784,'longitude':77.6408})
    page.get_by_role('button',name='Use my location').click()
    expect(page.get_by_text('Selected coordinates:',exact=False)).to_be_visible()
    with page.expect_response(lambda r:'/api/search?' in r.url and 'lat=12.9784' in r.url) as result:
        page.get_by_role('button',name='Search',exact=True).click()
    assert result.value.ok
    expect(page.get_by_role('heading',name='3 available spaces')).to_be_visible()
    page.get_by_role('button',name='Use locality instead').click()
    page.get_by_role('button',name='Choose on map').click()
    page.locator('.parking-map').click(position={'x':120,'y':200})
    expect(page.get_by_text('Selected coordinates:',exact=False)).to_be_visible()
    page.get_by_role('button',name='Use locality instead').click()
    page.locator('.parking-map .parking-price-pin').click()
    expect(page.locator('.map-popup button')).to_have_count(3)
    page.locator('.map-popup button').first.click()
    expect(page.get_by_role('dialog')).to_be_visible()
    page.get_by_role('button',name='Calculate server quote').click()
    expect(page.get_by_text('Total to pay · INR')).to_be_visible()
    page.get_by_role('button',name='Acquire hold & continue').click()
    expect(page.get_by_role('heading',name='Sandbox checkout')).to_be_visible()
    page.get_by_role('button',name='Simulate successful payment').click()
    expect(page.get_by_text('Sandbox payment captured!',exact=False)).to_be_visible()
    page.get_by_role('link',name='Bookings',exact=True).click()
    expect(page.get_by_text('ENTRY OTP · one-time credential').first).to_be_visible()
    with page.expect_download() as d:
        page.get_by_role('button',name='Receipt').first.click()
    path=d.value.path()
    assert open(path,'rb').read(4)==b'%PDF'
    page.get_by_label('Switch demo account').select_option('owner')
    expect(page.get_by_role('heading',name='Welcome, Asha')).to_be_visible()
    page.get_by_role('link',name='Earnings',exact=True).click()
    revenue=page.locator('.revenue-distribution')
    expect(revenue.get_by_text('Owner share',exact=True)).to_be_visible()
    expect(revenue.get_by_text('Platform commission',exact=True)).to_be_visible()
    expect(revenue.locator('.earn-segment.owner')).to_be_visible()
    expect(revenue.locator('.earn-segment.commission')).to_be_visible()
    with page.expect_download(timeout=10000) as statement:
        page.get_by_role('button',name='Statement PDF').click()
    with open(statement.value.path(),'rb') as document:
        assert document.read(5)==b'%PDF-'
    page.get_by_role('link',name='Parking spaces').click()
    page.get_by_role('button',name='Add parking space').click()
    page.get_by_label('Listing name').fill('Browser smoke bay')
    page.get_by_role('button',name='Submit for verification').click()
    expect(page.get_by_text('Changes saved.')).to_be_visible()
    page.get_by_label('Switch demo account').select_option('admin')
    expect(page.get_by_role('heading',name='Welcome, Admin')).to_be_visible()
    page.get_by_role('link',name='Parking spaces').click()
    card=page.locator('.space-card').filter(has=page.get_by_role('heading',name='Browser smoke bay'))
    expect(card.get_by_text('SUBMITTED',exact=True)).to_be_visible()
    card.get_by_role('button',name='Approve',exact=True).click()
    expect(card.get_by_text('LIVE',exact=True)).to_be_visible()
    page.get_by_label('Switch demo account').select_option('manager')
    expect(page.get_by_role('heading',name='Welcome, Vivek')).to_be_visible()
    page.get_by_role('link',name='Parking spaces').click()
    expect(page.get_by_role('heading',name='50 physical bays')).to_be_visible()
    page.get_by_label('Switch demo account').select_option('guard')
    expect(page.get_by_role('heading',name='Welcome, Gate')).to_be_visible()
    page.get_by_role('link',name='Gate roster',exact=True).click()
    expect(page.get_by_role('heading',name='Gate access roster')).to_be_visible()
    page.set_viewport_size({'width':360,'height':850})
    page.get_by_label('Switch demo account').select_option('driver')
    expect(page.get_by_role('heading',name='Welcome, Kushal')).to_be_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'mobile overflow'
    page.get_by_role('link',name='Find parking',exact=True).first.click()
    expect(page.get_by_role('heading',name='Find parking')).to_be_visible()
    assert page.evaluate('document.documentElement.scrollWidth <= innerWidth'), 'mobile discovery overflow'
    page.screenshot(path='docs/previews/marketplace-mobile.png',full_page=True)
    assert not errors,errors
    browser.close()
print('Browser E2E: passed driver discovery, quote, hold, payment, PDF, owner submission, admin approval, manager inventory, guard roster and 360px responsive checks.')
