"""Pull the driveable road network for the hydrant-map coverage area from
Overpass, one bbox tile at a time.

Chunked because a single city-wide query times out from this machine, and
saved per tile so a failure in the middle costs one tile, not the run."""
import json, urllib.request, urllib.parse, ssl, time, os, sys

ctx = ssl.create_default_context(); ctx.check_hostname = False; ctx.verify_mode = ssl.CERT_NONE
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "osm")
HOSTS = ["https://overpass.kumi.systems/api/interpreter",
         "https://overpass-api.de/api/interpreter"]

# Boston plus the nine mutual-aid towns already in the hydrant bundle
S, W, N, E = 42.18, -71.27, 42.45, -70.90
STEP = 0.05                        # ~5.5 km tall, ~4.1 km wide; ~23 km2 per tile,
                                   # just under the 28 km2 query that answered cleanly
# Road centrelines only. Footways are deliberately NOT fetched: OSM maps
# sidewalks as separate ways that often do not connect to the roadway at
# crossings, so including them made routing WORSE - a hydrant 108 ft away
# came out 471 ft on the walkable graph vs 221 ft on roads alone.
ROADS = ("residential|primary|secondary|tertiary|unclassified|living_street|"
         "service|primary_link|secondary_link|tertiary_link|busway|road")

tiles = []
y = S
while y < N:
    x = W
    while x < E:
        tiles.append((round(y,4), round(x,4), round(min(y+STEP,N),4), round(min(x+STEP,E),4)))
        x += STEP
    y += STEP
print(f"{len(tiles)} tiles", flush=True)

done = fail = skip = 0
for i,(s,w,n,e) in enumerate(tiles, 1):
    path = os.path.join(OUT, f"t_{s}_{w}.json")
    if os.path.exists(path) and os.path.getsize(path) > 2:
        skip += 1; continue
    q = f'[out:json][timeout:90];way["highway"~"^({ROADS})$"]({s},{w},{n},{e});out geom;'
    got = None
    for host in HOSTS:
        for attempt in (1,2,3):
            try:
                req = urllib.request.Request(host, data=urllib.parse.urlencode({"data":q}).encode(),
                                             headers={"User-Agent":"hydrant-map-routing/1.0"})
                got = json.load(urllib.request.urlopen(req, context=ctx, timeout=220))
                break
            except Exception as ex:
                time.sleep(5 * attempt)
        if got is not None: break
    if got is None:
        fail += 1
        print(f"  [{i}/{len(tiles)}] FAIL {s},{w}", flush=True)
        continue
    ways = [el for el in got.get("elements",[]) if el.get("type")=="way" and el.get("geometry")]
    slim = [{"h": (el.get("tags") or {}).get("highway"),
             "g": [[round(p["lat"],6), round(p["lon"],6)] for p in el["geometry"]]} for el in ways]
    with open(path, "w") as fh: json.dump(slim, fh, separators=(",",":"))
    done += 1
    if done % 10 == 0 or i == len(tiles):
        print(f"  [{i}/{len(tiles)}] fetched {done}, skipped {skip}, failed {fail}", flush=True)
    time.sleep(0.8)
print(f"DONE fetched={done} skipped={skip} failed={fail}", flush=True)
