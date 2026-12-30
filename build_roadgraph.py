"""Turn the fetched OSM way tiles into a routing graph the phone can carry.

Why this exists: hydrants are ranked by straight-line distance, which is
wrong whenever a block, a highway or water sits in the way. At 645 Morrissey
Blvd the 2nd-nearest hydrant by straight line (292 ft) is 1,212 ft by road -
7th of the eight shown - while the 4th (355 ft) is really the 2nd at 536 ft.

Output: boston_roads.json.gz
  {"v":1, "s":<coord scale>, "n":[lat,lng deltas...], "e":[edge index deltas...]}
Nodes are sorted on a spatial grid first so the deltas stay small and gzip
has something to work with. Edges are undirected and stored once.
"""
import json, gzip, math, os, sys, collections

HERE = os.path.dirname(os.path.abspath(__file__))
TILES = os.path.join(HERE, "osm")
SCALE = 1_000_000          # 6 dp ~ 0.1 m, matches the fetch rounding

def ft(a, b, c, d):
    R = 20902231.0
    p1, p2 = math.radians(a), math.radians(c)
    dp, dl = p2 - p1, math.radians(d - b)
    x = math.sin(dp/2)**2 + math.cos(p1)*math.cos(p2)*math.sin(dl/2)**2
    return 2 * R * math.asin(math.sqrt(x))

def load():
    adj = collections.defaultdict(set)
    files = [f for f in os.listdir(TILES) if f.startswith("t_")]
    nways = 0
    for f in files:
        try:
            with open(os.path.join(TILES, f)) as fh:
                ways = json.load(fh)
        except Exception:
            continue
        for w in ways:
            g = w["g"]; nways += 1
            for i in range(len(g) - 1):
                a = (int(round(g[i][0]*SCALE)), int(round(g[i][1]*SCALE)))
                b = (int(round(g[i+1][0]*SCALE)), int(round(g[i+1][1]*SCALE)))
                if a != b:
                    adj[a].add(b); adj[b].add(a)
    print(f"  tiles {len(files)}, ways {nways}, welded nodes {len(adj):,}", flush=True)
    return adj

def largest_component(adj):
    seen, best = set(), []
    for start in adj:
        if start in seen: continue
        comp, stack = [], [start]
        seen.add(start)
        while stack:
            u = stack.pop(); comp.append(u)
            for v in adj[u]:
                if v not in seen: seen.add(v); stack.append(v)
        if len(comp) > len(best): best = comp
    return set(best)

def main():
    adj = load()
    if not adj:
        print("no tiles yet"); return 1
    keep = largest_component(adj)
    print(f"  largest connected component: {len(keep):,} of {len(adj):,} "
          f"({len(keep)/len(adj)*100:.1f}%)", flush=True)

    # spatial sort so neighbouring nodes land next to each other and the
    # deltas gzip down instead of being random 8-digit integers
    nodes = sorted(keep, key=lambda p: (p[0] // 2000, p[1] // 2000, p[0], p[1]))
    idx = {p: i for i, p in enumerate(nodes)}

    edges = set()
    for u in keep:
        iu = idx[u]
        for v in adj[u]:
            if v in keep:
                iv = idx[v]
                if iu < iv: edges.add((iu, iv))
    edges = sorted(edges)
    print(f"  edges: {len(edges):,}", flush=True)

    nd, prev = [], (0, 0)
    for p in nodes:
        nd.append(p[0] - prev[0]); nd.append(p[1] - prev[1]); prev = p
    ed, pa = [], 0
    for a, b in edges:
        ed.append(a - pa); ed.append(b - a); pa = a

    out = {"v": 1, "s": SCALE, "n": nd, "e": ed}
    raw = json.dumps(out, separators=(",", ":"))
    p_json = os.path.join(HERE, "boston_roads.json")
    with open(p_json, "w") as fh: fh.write(raw)
    p_gz = p_json + ".gz"
    with open(p_json, "rb") as s, gzip.open(p_gz, "wb", compresslevel=9) as d:
        d.writelines(s)
    print(f"  raw  {os.path.getsize(p_json)/1e6:6.2f} MB")
    print(f"  gzip {os.path.getsize(p_gz)/1e6:6.2f} MB")
    return 0

if __name__ == "__main__":
    sys.exit(main())
