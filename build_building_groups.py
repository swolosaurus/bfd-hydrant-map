#!/usr/bin/env python3
"""Tag boston_buildings.json.gz with same-building group ids.

WHY THIS EXISTS
---------------
The apps merge a building's parts by EXACT SHARED VERTICES. Walls digitized
separately never coincide, so a part that physically abuts the building is
missed.  Measured on the shipped bundle:

    215 Charles St   highlighted     509 sqft of the  21,029 sqft Liberty Hotel
    10 Rowes Whf                   1,121 sqft of the  95,854 sqft Rowes Wharf
    200 Massachusetts Ave          3,995 sqft of the 152,494 sqft Christian Science
    200 Nashua St                  1,395 sqft of the  42,985 sqft Nashua Street Jail

Merging on geometric TOUCH instead is categorically unsafe in Boston, which is
built wall to wall.  A 2 ft touch-chain from 215 Charles welds 116 parts,
481,469 sqft, 1,001 ft -- straight through Mass General.  Back Bay rows weld 33
houses.  No tolerance works, and SAM address density does not separate the two
(Liberty's chain holds 33 distinct addresses, a Back Bay row 32).

So grouping is decided HERE, offline, by which OpenStreetMap building polygon
contains a part's centroid -- a mapper's judgment of where one building ends.
Row houses are separate OSM polygons and stay separate.

The app UNIONS this group with its own vertex merge, never replaces it: at MGH
the OSM "White Building" is narrower than the campus merge, so replacing would
shrink a good answer.

A SECOND, coarser tier handles hospital campuses.  A hospital is one fireground
but many buildings, and OSM maps the site with `amenity=hospital` and NO
`building` tag -- so the building pass above never sees it.  Mass General came
out at 148,061 sqft of a campus that holds 528,143 sqft across 135 parts.
Parts inside a hospital site get `k`; the app adds that campus only when the
SEARCHED address is itself inside it, so a neighbour that merely abuts the
hospital does not drag the whole complex in.  19 campuses in Boston,
202-1,890 ft across.  Verified the Liberty Hotel (the old Charles St Jail, on
MGH land) falls OUTSIDE the MGH site and keeps its own 21,029 sqft.

RE-RUN THIS after any rebuild of boston_buildings.json.gz -- a fresh bundle has
no `c` fields and the large-building highlights regress silently.

    python build_building_groups.py            # fetch + tag
    python build_building_groups.py --no-fetch # reuse osm_buildings/ cache

osm_buildings/ is ~52 MB of Overpass tiles and is GITIGNORED, so a fresh
clone has to fetch (135 tiles, ~5 min, rate-limited to roughly 1/sec).  The
fetch is resumable: tiles already on disk are skipped, so a failed run is
just re-run.
"""
import gzip, json, math, os, ssl, sys, time, urllib.parse, urllib.request

HERE     = os.path.dirname(os.path.abspath(__file__))
BUNDLE   = os.path.join(HERE, "boston_buildings.json.gz")
CACHE    = os.path.join(HERE, "osm_buildings")       # one file per tile
OVERPASS = "https://overpass-api.de/api/interpreter"
# Boston plus a margin; Deer Island and Long Island included.
S0, W0, N0, E0 = 42.22, -71.20, 42.40, -70.91
STEP = 0.02
FT_PER_DEG_LAT = 364000.0

_ctx = ssl.create_default_context()
_ctx.check_hostname = False
_ctx.verify_mode = ssl.CERT_NONE


def fetch_osm():
    os.makedirs(CACHE, exist_ok=True)
    tiles, s = [], S0
    while s < N0:
        w = W0
        while w < E0:
            tiles.append((round(s, 4), round(w, 4)))
            w = round(w + STEP, 4)
        s = round(s + STEP, 4)
    done = skipped = failed = 0
    for i, (s, w) in enumerate(tiles):
        path = os.path.join(CACHE, "%s_%s.json" % (s, w))
        if os.path.exists(path):
            skipped += 1
            continue
        q = ('[out:json][timeout:120];(way["building"](%s,%s,%s,%s););out geom tags;'
             % (s, w, round(s + STEP, 4), round(w + STEP, 4)))
        try:
            req = urllib.request.Request(
                OVERPASS, data=urllib.parse.urlencode({"data": q}).encode(),
                headers={"User-Agent": "hydrant-maps-build/1.0"})
            d = json.load(urllib.request.urlopen(req, timeout=180, context=_ctx))
            out = []
            for el in d.get("elements", []):
                g = el.get("geometry")
                if not g or len(g) < 4:
                    continue
                out.append({"i": el["id"],
                            "n": el.get("tags", {}).get("name"),
                            "r": [[round(p["lon"], 7), round(p["lat"], 7)] for p in g]})
            with open(path, "w") as fh:
                json.dump(out, fh)
            done += 1
        except Exception as ex:
            failed += 1
            print("  tile %s,%s FAILED %s" % (s, w, type(ex).__name__), flush=True)
        time.sleep(1.1)
        if (i + 1) % 20 == 0:
            print("  %d/%d  fetched=%d cached=%d failed=%d"
                  % (i + 1, len(tiles), done, skipped, failed), flush=True)
    print("OSM fetch: %d new, %d cached, %d failed" % (done, skipped, failed))
    # Partial OSM data silently UNDER-groups, which looks like the original bug.
    if failed:
        sys.exit("refusing to tag from incomplete OSM data -- re-run to retry "
                 "the %d failed tile(s)" % failed)


def fetch_sites():
    """Hospital campus outlines: amenity=hospital, usually with no building tag."""
    path = os.path.join(CACHE, "_hospital_sites.json")
    if os.path.exists(path):
        with open(path) as fh:
            return json.load(fh)
    q = ('[out:json][timeout:180];'
         '(way["amenity"="hospital"](%s,%s,%s,%s);'
         ' relation["amenity"="hospital"](%s,%s,%s,%s););out geom tags;'
         % (S0, W0, N0, E0, S0, W0, N0, E0))
    req = urllib.request.Request(
        OVERPASS, data=urllib.parse.urlencode({"data": q}).encode(),
        headers={"User-Agent": "hydrant-maps-build/1.0"})
    d = json.load(urllib.request.urlopen(req, timeout=240, context=_ctx))
    out = []
    for el in d.get("elements", []):
        g = el.get("geometry")
        if not g or len(g) < 4:
            continue
        out.append({"i": el["id"], "n": el.get("tags", {}).get("name"),
                    "r": [[round(p["lon"], 7), round(p["lat"], 7)] for p in g]})
    os.makedirs(CACHE, exist_ok=True)
    with open(path, "w") as fh:
        json.dump(out, fh)
    print("hospital sites fetched: %d" % len(out))
    return out


def load_osm():
    if not os.path.isdir(CACHE):
        sys.exit("no %s -- run without --no-fetch first" % CACHE)
    seen, out = set(), []
    for fn in sorted(os.listdir(CACHE)):
        if fn.startswith("_"):            # _hospital_sites.json is not a tile
            continue
        with open(os.path.join(CACHE, fn)) as fh:
            for w in json.load(fh):
                if w["i"] in seen:          # a building on a tile seam is in both
                    continue
                seen.add(w["i"])
                lats = [p[1] for p in w["r"]]
                lons = [p[0] for p in w["r"]]
                w["b"] = (min(lats), min(lons), max(lats), max(lons))
                out.append(w)
    return out


def point_in_ring(x, y, ring):
    inside = False
    n = len(ring)
    for i in range(n):
        xi, yi = ring[i]
        xj, yj = ring[i - 1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
    return inside


def main():
    if "--no-fetch" not in sys.argv:
        fetch_osm()
    osm = load_osm()
    sites = fetch_sites()
    print("OSM buildings (deduped): %s   hospital sites: %d" % (format(len(osm), ","), len(sites)))

    with gzip.open(BUNDLE) as fh:
        parts = json.load(fh)
    print("BPDA parts: %s" % format(len(parts), ","))

    # grid the OSM bboxes so each part is tested against a handful, not 238k
    cell = 0.002
    grid = {}
    for idx, w in enumerate(osm):
        b = w["b"]
        for gy in range(int(b[0] / cell), int(b[2] / cell) + 1):
            for gx in range(int(b[1] / cell), int(b[3] / cell) + 1):
                grid.setdefault((gy, gx), []).append(idx)

    host = [-1] * len(parts)
    for p, rec in enumerate(parts):
        b = rec["b"]
        cy, cx = (b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0
        for idx in grid.get((int(cy / cell), int(cx / cell)), ()):
            ob = osm[idx]["b"]
            if not (ob[0] <= cy <= ob[2] and ob[1] <= cx <= ob[3]):
                continue
            if point_in_ring(cx, cy, osm[idx]["r"]):
                host[p] = idx
                break

    members = {}
    for p, h in enumerate(host):
        if h >= 0:
            members.setdefault(h, []).append(p)
    multi = {h: m for h, m in members.items() if len(m) > 1}
    print("placed inside an OSM building: %s" % format(sum(1 for h in host if h >= 0), ","))
    print("groups of 2+ parts: %s  covering %s parts"
          % (format(len(multi), ","), format(sum(len(m) for m in multi.values()), ",")))

    # ── campus tier: hospital sites ──────────────────────────────────────
    for site in sites:
        lats = [p[1] for p in site["r"]]
        lons = [p[0] for p in site["r"]]
        site["b"] = (min(lats), min(lons), max(lats), max(lons))
    camp = [-1] * len(parts)
    for p, rec in enumerate(parts):
        b = rec["b"]
        cy, cx = (b[0] + b[2]) / 2.0, (b[1] + b[3]) / 2.0
        for si, site in enumerate(sites):
            sb = site["b"]
            if not (sb[0] <= cy <= sb[2] and sb[1] <= cx <= sb[3]):
                continue
            if point_in_ring(cx, cy, site["r"]):
                camp[p] = si
                break
    cmembers = {}
    for p, si in enumerate(camp):
        if si >= 0:
            cmembers.setdefault(si, []).append(p)
    cmulti = {si: m for si, m in cmembers.items() if len(m) > 1}
    print("hospital campuses with 2+ parts: %d  covering %s parts"
          % (len(cmulti), format(sum(len(m) for m in cmulti.values()), ",")))

    for rec in parts:
        rec.pop("c", None)
        rec.pop("k", None)
    # order ids by first member so the field gzips well
    for gid, h in enumerate(sorted(multi, key=lambda k: min(multi[k]))):
        for p in multi[h]:
            parts[p]["c"] = gid

    for kid, si in enumerate(sorted(cmulti, key=lambda k: min(cmulti[k]))):
        for p in cmulti[si]:
            parts[p]["k"] = kid

    before = os.path.getsize(BUNDLE)
    blob = gzip.compress(json.dumps(parts, separators=(",", ":")).encode(), 9)
    with open(BUNDLE, "wb") as fh:
        fh.write(blob)
    print("bundle: %.2f MB -> %.2f MB  (%+.1f KB)"
          % (before / 1048576.0, len(blob) / 1048576.0, (len(blob) - before) / 1024.0))
    print("\nBump BOTH BUNDLE_VER in index.html AND the buildings `ver` in "
          "next/index.html (and the sw CACHE), or phones keep the untagged\n"
          "bundle -- the live app caches the PARSED bundle in IndexedDB under "
          "bundle_v${BUNDLE_VER} and a sw bump alone does not clear it.")


if __name__ == "__main__":
    main()
