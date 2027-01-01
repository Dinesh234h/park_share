from pathlib import Path
from base64 import b64encode
root=Path(__file__).resolve().parents[1]
dist=root/'frontend/dist'
css=next((dist/'assets').glob('*.css')).read_text()
js=next((dist/'assets').glob('*.js')).read_text().replace('LOCAL DEMO · No real payments','OFFLINE PREVIEW · Browser simulation').replace('Calculate server quote','Calculate preview quote').replace('Distances are calculated on the server; private coordinates are withheld.','Illustrative distances in offline demo data. No private location data.').replace('Actual demo ledger postings · no bank transfers','Simulated offline ledger · no bank transfers')
# Keep the downloaded HTML self-contained while the live application serves
# cacheable WebP images as independent assets.
for photo in (dist/'assets').glob('*.webp'):
    url='/assets/'+photo.name
    if url not in js:raise ValueError(f'No bundled reference to {url}')
    js=js.replace(url,'data:image/webp;base64,'+b64encode(photo.read_bytes()).decode('ascii'))
shim=(root/'preview/offline.js').read_text()
license='\n\n'.join((dist/name).read_text() for name in ('leaflet-license.txt','jsqr-license.txt'))
html='<!doctype html><!-- '+license+' --><html lang="en"><head><meta charset="UTF-8"><meta name="viewport" content="width=device-width, initial-scale=1.0"><title>ParkShare offline preview</title><style>'+css+'</style></head><body><div id="root"></div><script>'+shim+'</script><script type="module">'+js.replace('</script','<\\/script')+'</script></body></html>'
(root/'preview/ParkShare_Interactive_Preview.html').write_text(html)
