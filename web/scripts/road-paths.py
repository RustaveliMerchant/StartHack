# Generates src/data/road-paths.json: OSRM road geometry for truck tours (results.json stays untouched).
import json, time, urllib.request
d = json.load(open('src/data/results.json'))
def simplify(pts, tol=0.00003):
    if len(pts) < 3: return pts
    (ax, ay), (bx, by) = pts[0], pts[-1]
    best, idx = -1, 0
    for i in range(1, len(pts)-1):
        px, py = pts[i]; dx, dy = bx-ax, by-ay; L = dx*dx+dy*dy
        t = 0 if L == 0 else max(0, min(1, ((px-ax)*dx+(py-ay)*dy)/L))
        dist = ((px-ax-t*dx)**2+(py-ay-t*dy)**2)**.5
        if dist > best: best, idx = dist, i
    if best <= tol: return [pts[0], pts[-1]]
    return simplify(pts[:idx+1], tol)[:-1] + simplify(pts[idx:], tol)
out = {}
for scope, v in d['scopes'].items():
    out[scope] = []
    for t in v['tours']:
        if t['chain'] != 'road': continue
        start = t['path'][0]
        pts = [start] + [[s['lat'], s['lon']] for s in t['stops']] + [t['path'][-1]]
        url = 'https://router.project-osrm.org/route/v1/driving/' + ';'.join(f'{p[1]},{p[0]}' for p in pts) + '?overview=full&geometries=geojson'
        for attempt in range(5):
            try:
                j = json.load(urllib.request.urlopen(url, timeout=30)); break
            except Exception as e:
                print('retry', e); time.sleep(3)
        line = [[round(lat, 5), round(lon, 5)] for lon, lat in j['routes'][0]['geometry']['coordinates']]
        out[scope].append({'tour': t['tour'], 'group': t['group'], 'path': simplify(line)})
        time.sleep(0.5)
    print(scope, len(out[scope]))
json.dump(out, open('src/data/road-paths.json', 'w'), separators=(',', ':'))
