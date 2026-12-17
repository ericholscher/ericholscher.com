The Sphinx repo that powers http://ericholscher.com

Theme
-----

The site uses a custom Sphinx theme called ``topo``, which lives in ``site/_themes/topo/``.
It inherits Sphinx's ``basic`` theme and adds its own layout and stylesheet.
Fonts are self-hosted under ``site/_themes/topo/static/fonts/``.
Sidebar blocks are plain Jinja templates in ``site/_templates/sidebar/`` and are safe to edit by hand.

The home page and ``blog/index`` listings are rendered by the theme from ABlog's post data.
The home page leads with "Favorite posts": the first ``featured`` (3) entries of ``site/_data/favorites.yml``, each a
post's path and a one-line summary, with a link to the full list on ``/favorite-posts/``, then the eight most recent posts, then the topic cards.
``blog/index`` shows the 20 latest posts, then pages by year: ABlog's year pages (``blog/archive/<year>/``) get
newer and older year links. The Archive page (``blog/archive/archive/``) lists every title by year.
Retired pages forward elsewhere through Read the Docs redirects, kept in ``redirects.yml`` at the repo root, for example
``/bike/`` and ``/backpacking/`` to the Adventures page. The ``Sync redirects`` GitHub workflow applies the file with
`readthedocs-cli <https://pypi.org/project/readthedocs-cli/>`_ on pushes to ``main`` (a dry run on pull requests), using
an ``RTD_TOKEN`` repository secret, and skips with a notice until that secret exists. Until then the build also
writes a meta-refresh page at each old URL that no longer has a page of its own (``topo_redirect_pages`` in
``site/_ext/topo_site.py``). Read the Docs only redirects URLs that 404, so remove those pages once the sync is running.

Topics are ABlog categories. The ones listed in ``site/_data/categories.json`` (slug to title and intro)
get a landing page with an intro, and a card on the home page. A post joins a topic with ``:category: <slug>``.
The Adventures page (``site/adventures.rst``) is one list of trips by year, built from three hand-edited
JSON files: ``site/_data/hikes.json`` (the outings), ``site/_data/places.json`` (the map's pins), and
``site/_data/trips.json``, which groups them into trips (a region and season, like "Southeast Asia, winter 2026").
``site/_ext/topo_trips.py`` puts every outing in exactly one trip: the trip that names it, or for a trip marked
``"home": true``, that trip for the outing's year ("Close to home, 2024"), or else a trip of its own.
Places in no trip go on that year's "Also" line.
Each trip has its own map, on the home page and in the Adventures list: one topo map with its places named,
each drawn as what it was on the ground. A place in places.json can have a ``"shape"``: a park's OpenStreetMap
boundary (``{"osm": "R3724941"}``), a trail page's route (``{"trail": "john-muir-trail"}``), or a stretch of a
waymarked route (``{"route": [relation ids], "from": [lat, lon], "to": [lat, lon]}``); anything else is a pin.
``scripts/trip_shapes.py`` fetches the shapes into ``site/_data/trip_shapes.json``, and ``scripts/trip_topo.py``
draws each trip's map with MapLibre in Chromium into ``site/_static/maps/<trip>-card.webp`` (the home page) and
``<trip>-topo.webp`` (the Adventures page, where opening a trip swaps in the same map live, from
``trip-map.js``). ``scripts/trip_maps.py`` draws a flat fallback from Natural Earth. All three are committed;
rerun them after changing a trip's places, and the build warns when a map is missing.
Trips marked ``"feature": true`` in hikes.json are listed under "The long ones" and get a gold diamond in the list.
Trips and filters are permalinks: ``/adventures/#europe-2018`` opens that trip, ``/adventures/#2016`` jumps to the
year, and ``/adventures/#trek`` or ``/adventures/#long`` shows only those trips (and dims the rest on the map).
The world map above the list is an overview: tap a year to show its places, or a pin to name it and link to its trips.
It expands to fill the screen, with drag to pan and zoom by pinch, ctrl+scroll, or the on-map buttons
(plain scroll and double-click also zoom once it is expanded).
Each hike has a ``kind``: ``thru-hike`` (end to end), ``trek`` (multi-day, hut or village based), ``hiking`` (a stay spent hiking from a base), ``backpacking``, ``summit``, ``day-hike``, ``camping``, ``rafting``, ``kayak``, ``cruise``, ``road-trip``, or ``bike``.

Year letters
------------

Each year can have a letter at ``site/adventures/<year>.md``: a short story of the year, month by month,
with a few photos for each month. ``2025.md`` and ``2026.md`` are started as drafts.

* **Drafts and publishing.** A letter starts with ``{post}`` and no date, which ABlog treats as a draft:
  it builds at ``/adventures/<year>/`` but isn't listed anywhere. Give it a date (```{post} 2026-12-31```)
  and it is published like any post, in the blog, the feeds, and the Outside topic, and the Adventures
  page links to it from that year ("Read the 2026 letter").
* **The year at a glance.** Each letter ends with that year's trips from ``hikes.json`` and a map of its
  places from ``places.json``, cropped to where they are. Write the story;
  the data takes care of itself.
* **Photos.** Export a few picks per month from Photos as JPEG, then make clean copies, resized and with all
  location and camera metadata removed so nothing private lands in this public repo::

      uv run --group photos scripts/prepare_photos.py ~/Desktop/picks/*.jpg --out site/_static/photos/2026

  Name them for the month and place (``04-camino-sunset.jpg``). Lay out two or three in a row under a month::

      ````{container} topo-photos
      ```{figure} /_static/photos/2026/04-camino-sunset.jpg
      Sunset over the Pacific, at the end of the trail.
      ```
      ```{figure} /_static/photos/2026/04-cloud-forest.jpg
      Cloud forest above San Gerardo.
      ```
      ````

  The photos in a row share one height and keep their own shape, so nothing is cropped. On a phone they stack.

Finding trips in your photos
----------------------------

``scripts/photo_trips.py`` turns an osxphotos export into one row per trip,
with dates, place names, and a guessed kind, to help fill ``hikes.json`` and ``places.json``::

    uvx --python 3.12 osxphotos query --location --json > photo-places.json
    python3 scripts/photo_trips.py photo-places.json --outdoor-only > trips.csv

Photos near any "lived" place in ``places.json`` are left out. To also leave out family and other
places, list them in ``photo-skip.json`` next to the export: by coordinates (``{"lat": ..., "lon": ..., "km": 25}``)
or by place name (``{"place": "Virginia"}``, matched against city, state, region, country, and address, with ``*`` wildcards).
For one-offs, pass ``--skip-near LAT,LON[,KM]`` or ``--skip-place NAME``.
Each row lists the trip's main towns in ``towns``, with days photographed in each. Tune the depth with
``--towns`` (most per trip, default 3) and ``--town-share`` (a town with this share of the photos is listed even if it never led a day, default 0.2).
All three files are gitignored, so those places stay on your machine. The script uses only the standard library.

Trail pages
-----------

Each long trail can have its own page (``site/trails/<trail>.rst``, with a ``.. trail:: <trail>`` directive):
the route on a shaded relief map, its elevation profile, the passes, and the nights.

1. Add the trail to ``site/_data/trails.json``: its ``hikes.json`` entry, the OpenStreetMap route
   relations it followed (look them up on `Waymarked Trails <https://hiking.waymarkedtrails.org/>`_),
   and where the walk started and ended. ``spurs`` are side trails drawn but not counted.
2. Trace the route, its elevation, and the passes on it::

       uv run --group photos python scripts/trail_routes.py

   This writes ``site/_data/trail_routes.json`` and ``site/_static/trails/<trail>-relief.webp``. The route is
   the public trail from OpenStreetMap, never a GPS track.
3. Add the nights from your photos, as trail miles (no coordinates are printed or written)::

       python3 scripts/photo_trips.py photo-places.json --nights john-muir-trail
       python3 scripts/photo_trips.py photo-places.json --nights john-muir-trail --write

   Or type them into ``trails.json`` by hand: ``{"night": 1, "date": "2026-07-01", "mile": 12}``,
   or ``"town"`` instead of ``"mile"`` for a night off the trail (``"off": true`` if the town doesn't matter).
4. Point the ``hikes.json`` entry's ``link`` at the page.

Dependencies live in ``pyproject.toml`` and are pinned in ``uv.lock``; Read the Docs installs the ``docs`` group with uv.
To build locally::

    uv sync
    cd site && uv run sphinx-build -b dirhtml . _build/dirhtml

``uv sync --all-groups`` also installs ``sphinx-autobuild`` (``uv run sphinx-autobuild site site/_build/dirhtml -b dirhtml``)
and what ``import_substack.py`` needs. To update everything, run ``uv lock --upgrade`` and rebuild.
