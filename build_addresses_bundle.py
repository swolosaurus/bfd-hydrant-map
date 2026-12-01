# -*- coding: utf-8 -*-
"""
Build boston_addresses.json(.gz) — the offline geocoder for /next/.

    python -I build_addresses_bundle.py

Source is Boston's Live SAM (Street Address Management) address layer, the
city's own authoritative address point file.

Why `unit IS NULL` : the full layer is 399,241 rows because every apartment,
suite and unit is its own record. For finding a hydrant you want the building,
not the unit, so we take only the 132,079 rows that have no unit. "10 A St"
once, not "10 A St #1" through "#48".

Output record is deliberately tiny — this ships to a phone:

    {"a": "10 A St", "y": 42.34089, "x": -71.0568, "n": "South Boston"}

5 decimal places is about a metre, which is far finer than a hydrant search
needs. The neighbourhood stays because Boston reuses street names: "10 A St"
exists in both South Boston and Hyde Park, and the two are six miles apart.
"""
import gzip
import json
import os
import sys
import time
import urllib.parse
import urllib.request

BASE = ("https://gis.boston.gov/arcgis/rest/services/SAM/"
        "Live_SAM_Address/FeatureServer/0/query")
WHERE = "unit IS NULL OR unit = ''"
PAGE = 2000                      # the service's maxRecordCount
FIELDS = "full_address,mailing_neighborhood"

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_JSON = os.path.join(HERE, "boston_addresses.json")
OUT_GZ = OUT_JSON + ".gz"


def fetch(offset):
    q = urllib.parse.urlencode({
        "where": WHERE,
        "outFields": FIELDS,
        "returnGeometry": "true",
        "outSR": "4326",
        "orderByFields": "objectid",
        "resultOffset": offset,
        "resultRecordCount": PAGE,
        "f": "json",
    })
    req = urllib.request.Request(BASE + "?" + q,
                                 headers={"User-Agent": "hydrant-map-bundle/1.0"})
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode("utf-8"))


def main():
    out = []
    seen = set()
    offset = 0
    t0 = time.time()

    while True:
        for attempt in range(4):
            try:
                data = fetch(offset)
                break
            except Exception as e:                      # transient 500s happen
                if attempt == 3:
                    raise
                print("  retry %d at offset %d (%s)" % (attempt + 1, offset, e))
                time.sleep(3 * (attempt + 1))

        feats = data.get("features") or []
        if not feats:
            break

        for f in feats:
            at = f.get("attributes") or {}
            g = f.get("geometry") or {}
            addr = (at.get("full_address") or "").strip()
            x, y = g.get("x"), g.get("y")
            if not addr or x is None or y is None:
                continue
            rec = {"a": addr,
                   "y": round(y, 5),
                   "x": round(x, 5)}
            hood = (at.get("mailing_neighborhood") or "").strip()
            if hood:
                rec["n"] = hood
            key = (addr.lower(), rec["y"], rec["x"])
            if key in seen:
                continue
            seen.add(key)
            out.append(rec)

        offset += len(feats)
        print("  %6d fetched, %6d kept  (%.0fs)" % (offset, len(out), time.time() - t0))
        if not data.get("exceededTransferLimit") and len(feats) < PAGE:
            break

    out.sort(key=lambda r: r["a"])

    blob = json.dumps(out, separators=(",", ":"), ensure_ascii=False)
    with open(OUT_JSON, "w", encoding="utf-8") as fh:
        fh.write(blob)
    with gzip.open(OUT_GZ, "wb", compresslevel=9) as fh:
        fh.write(blob.encode("utf-8"))

    print("\n%d addresses" % len(out))
    print("  %-28s %7.1f MB" % (os.path.basename(OUT_JSON),
                                os.path.getsize(OUT_JSON) / 1048576.0))
    print("  %-28s %7.1f MB" % (os.path.basename(OUT_GZ),
                                os.path.getsize(OUT_GZ) / 1048576.0))


if __name__ == "__main__":
    sys.exit(main())
