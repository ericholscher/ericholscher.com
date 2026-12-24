"""Fetch the Camino de Costa Rica's route from its official site, for its trail page.

The Camino isn't in OpenStreetMap as a route, but caminodecostarica.org draws each stage on a map
(WP Go Maps), whose lines its REST API serves. This joins the stages in order into
scripts/routes/camino-de-costa-rica.json, a list of lines of [latitude, longitude]. A new line
starts where the stages don't meet: after stage 1A the route goes by boat along the canals, which
the trail page draws but doesn't count in the miles. Then run scripts/trail_routes.py.

    python3 scripts/costa_rica_route.py
"""

import json
import math
import re
import urllib.parse
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUTPUT = ROOT / "scripts" / "routes" / "camino-de-costa-rica.json"
SITE = "https://caminodecostarica.org"
STAGES = ["1a", "1b"] + [str(n) for n in range(2, 17)]
GAP_M = 200  # stages further apart than this start a new line
USER_AGENT = "ericholscher.com trail maps (https://www.ericholscher.com/)"


def get(url):
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read().decode()


def meters(a, b):
    lat1, lon1, lat2, lon2 = map(math.radians, (*a, *b))
    h = math.sin((lat2 - lat1) / 2) ** 2 + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    return 6_371_000 * 2 * math.asin(math.sqrt(h))


def main():
    lines = []
    for stage in STAGES:
        page = get(f"{SITE}/discover/stage/stage-{stage}/")
        map_id = re.search(r'id="wpgmza_map_(\d+)"', page).group(1)
        query = urllib.parse.quote(json.dumps({"map_id": map_id}))
        features = json.loads(get(f"{SITE}/wp-json/wpgmza/v1/features/?filter={query}"))
        points = [[round(float(p["lat"]), 6), round(float(p["lng"]), 6)] for p in features["polylines"][0]["polydata"]]
        if lines and meters(lines[-1][-1], points[0]) <= GAP_M:
            lines[-1] += points[1:]
        else:
            lines.append(points)
        print(f"Stage {stage.upper()}: {len(points)} points")
    OUTPUT.parent.mkdir(exist_ok=True)
    OUTPUT.write_text(json.dumps(lines, separators=(",", ":")) + "\n")
    print(f"{OUTPUT.relative_to(ROOT)}: {len(lines)} lines")


if __name__ == "__main__":
    main()
