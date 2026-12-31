"""Public discovery uses one consistent location grid, including radius membership."""
from sqlalchemy import select

from app.models import Space, Booking
from app.services.market import distance
from app.database import utc_now
from test_market import demo, reservation, post
from test_query_performance import search_params

def test_coordinate_search_and_legacy_alias(client, demo):
    params=search_params()
    legacy=client.get('/api/search',params=params)
    assert legacy.status_code==200
    coords={k:v for k,v in params.items() if k!='area'} | {'lat':12.9784,'lon':77.6408}
    response=client.get('/api/v1/search',params=coords)
    assert response.status_code==200
    assert response.json()==legacy.json()
    assert len(response.json())==3
    for row in response.json():
        assert row['distance']==round(distance(coords['lat'],coords['lon'],row['lat'],row['lon']),3)
        assert 'address' not in row and 'building' not in row and 'bay' not in row

def test_invalid_location_pairs(client,demo):
    base={k:v for k,v in search_params().items() if k!='area'}
    for bad in ({},{'lat':12.98},{'lon':77.64},{'lat':13.8,'lon':77.64},
                {'lat':'NaN','lon':77.64},{'lat':12.98,'lon':'Infinity'},
                {'area':'Indiranagar','lat':12.98,'lon':77.64},{'area':'Delhi'}):
        assert client.get('/api/search',params=base|bad).status_code==422

def test_public_pin_cannot_be_refined_by_radius_or_rank(client,demo):
    params={k:v for k,v in search_params().items() if k!='area'} | {'lat':12.98,'lon':77.64,'radius':.01}
    first=client.get('/api/search',params=params).json()
    assert len(first)==3
    with client.app.state.session_factory() as db:
        bay=db.scalar(select(Space).where(Space.name=='Cedar Courtyard'))
        bay.lat=12.9849;bay.lon=77.6449;db.commit()
    second=client.get('/api/search',params=params).json()
    assert first==second
    assert all(row['distance']==0 for row in second)

def test_precise_location_only_after_confirmation(client,demo,reservation):
    held=post(client,'/bookings',demo['driver'],reservation).json()[0]
    assert 'lat' not in held and 'lon' not in held and 'address' not in held
    url=f"/bookings/{held['id']}/pay"
    confirmed=post(client,url,demo['driver'],{'success':True})
    assert confirmed.status_code==200
    row=next(x for x in client.get('/api/bookings',headers=demo['driver']).json() if x['id']==held['id'])
    with client.app.state.session_factory() as db:
        space=db.get(Space,held['space_id'])
        assert (row['lat'],row['lon'])==(space.lat,space.lon)
    for role in ('owner','guard','admin'):
        for row in client.get('/api/bookings',headers=demo[role]).json():
            assert 'lat' not in row and 'lon' not in row
    post(client,f"/bookings/{held['id']}/cancel",demo['driver'])
    row=next(x for x in client.get('/api/bookings',headers=demo['driver']).json() if x['id']==held['id'])
    assert 'lat' not in row and 'lon' not in row

def test_owner_coordinates_optional_and_validated(client,demo):
    listing={'name':'Test pin','area':'Indiranagar','building':'Test','bay':'PIN','address':'Synthetic',
             'days':list(range(7)),'rate':2500,'access':'Demo','evidence':'Demo'}
    for bad in ({'lat':12.98},{'lon':77.64},{'lat':90,'lon':77.64}):
        assert post(client,'/spaces',demo['owner'],listing|bad).status_code==422
    response=post(client,'/spaces',demo['owner'],listing|{'lat':12.98123,'lon':77.64321})
    assert response.status_code==201,response.text
    assert (response.json()['lat'],response.json()['lon'])==(12.98123,77.64321)
    legacy=post(client,'/spaces',demo['owner'],listing|{'bay':'LEGACY'})
    assert legacy.status_code==201,legacy.text
