"""Draw a walk with no single mapped route along the trails around it, for its trail page.

Some walks, like the Wind River Range in 2016, went partly off-trail and follow no OpenStreetMap
route relation. For those, the trail in site/_data/trails.json lists "sections", each a list of
public places in order (lakes, passes, trailheads, by their mapped position, never a photo's), and a
"bbox". This downloads the paths and tracks in the box from OpenStreetMap and takes the shortest
way along them from place to place, so the line is approximate: it follows mapped trails where the
walk may have gone cross-country. The trail page says so.

Writes scripts/routes/<trail>.json, one line per section, for scripts/trail_routes.py.

    uv run --group photos python scripts/network_route.py wind-river-range
"""

import json
import sys
from pathlib import Path

import trail_routes as tr

TILE = 0.125  # degrees: the OSM API returns at most 50,000 nodes per request
PATHS = {"path", "footway", "track", "bridleway"}
MAP = "https://api.openstreetmap.org/api/0.6/map.json?bbox={},{},{},{}"


def network(bbox):
    s, w, n, e = bbox
    nodes, edges, ends = {}, {}, set()
    lat = s
    while lat < n:
        lon = w
        while lon < e:
            box = [round(v, 3) for v in (lon, lat, lon + TILE, lat + TILE)]
            path = tr.fetch(MAP.format(*box), tr.CACHE / "map-{}_{}_{}_{}.json".format(*box))
            for el in json.loads(path.read_text())["elements"]:
                if el["type"] == "node":
                    nodes[el["id"]] = (el["lat"], el["lon"])
            for el in json.loads(path.read_text())["elements"]:
                if el["type"] == "way" and el.get("tags", {}).get("highway") in PATHS:
                    for a, b in zip(el["nodes"], el["nodes"][1:]):
                        d = tr.meters(nodes[a], nodes[b])
                        edges.setdefault(a, {})[b] = d
                        edges.setdefault(b, {})[a] = d
                    ends.update((el["nodes"][0], el["nodes"][-1]))
            lon += TILE
        lat += TILE
    tr.join_ends(nodes, edges, ends, tr.JOIN_M * 2)  # tiles split ways, and backcountry mapping has gaps
    return nodes, edges


def main():
    tr.SNAP_KM = 1.0  # a lake's middle can be a little way off the trail past it
    slug = sys.argv[1]
    trail = next(t for t in json.loads(tr.TRAILS.read_text()) if t["slug"] == slug)
    nodes, edges = network(trail["bbox"])
    lines = []
    for section in trail["sections"]:
        stops = [tr.nearest(nodes, edges, (p["lat"], p["lon"])) for p in section]
        route = [stops[0]]
        for stop in stops[1:]:
            route += tr.shortest_path(edges, route[-1], [stop])[1:]
        lines.append([tr.coords(nodes[n], 6) for n in route])
        print(f"{section[0]['name']} to {section[-1]['name']}: {len(route)} points")
    out = tr.ROOT / trail["line"]
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(lines, separators=(",", ":")) + "\n")
    print(f"{out.relative_to(tr.ROOT)}: {len(lines)} lines")


if __name__ == "__main__":
    main()
