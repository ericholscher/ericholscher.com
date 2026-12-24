"""Guards for dark mode, which follows the reader's system setting.

These load the built site in Chromium with a dark color scheme and check what a
reader would see: text that keeps its contrast, land maps that darken with the
page, paper maps that stay light, and printouts that stay light. Build the site first (see test_masthead.py).
"""

import re
from pathlib import Path

import pytest

MAPS = Path(__file__).resolve().parent.parent / "site/_static/maps"
PAGES = [
    "",
    "adventures/",
    "projects/",
    "blog/2016/jul/25/integrating-jinja-rst-sphinx/",
]
# WCAG AA for body text. Every reading color in the dark palette clears it.
MIN_CONTRAST = 4.5

# Parses a computed rgb()/rgba() or color(srgb ...) value and measures contrast against the paper.
CONTRAST_JS = """
(selectors) => {
  const rgb = (c) => {
    const m = c.match(/[\\d.]+/g).map(Number);
    return c.startsWith('color(') ? m.slice(0, 3).map((v) => v * 255) : m.slice(0, 3);
  };
  const lum = (c) => {
    const [r, g, b] = rgb(c).map((v) => {
      v /= 255;
      return v <= 0.03928 ? v / 12.92 : ((v + 0.055) / 1.055) ** 2.4;
    });
    return 0.2126 * r + 0.7152 * g + 0.0722 * b;
  };
  const paper = lum(getComputedStyle(document.body).backgroundColor);
  const out = [];
  for (const sel of selectors) {
    for (const el of document.querySelectorAll(sel)) {
      if (!el.offsetParent) continue;
      const l = lum(getComputedStyle(el).color);
      const ratio = (Math.max(l, paper) + 0.05) / (Math.min(l, paper) + 0.05);
      out.push([sel, Math.round(ratio * 10) / 10]);
      break;
    }
  }
  return {paper, out};
}
"""
# Text that sits on the paper itself, not on a sign or button.
ON_PAPER = [
    ".body h1", ".body p", ".body p a", ".topo-hero-copy h1", ".topo-hero-copy p", ".topo-entry-date",
    ".topo-entry-body h2 a", ".topo-side-label", ".topo-side-block p", ".topo-feature-list dt",
    ".topo-trip-meta", ".topo-tl-meta", ".topo-kind", ".topo-dateline", ".body .highlight .n",
]


@pytest.fixture(scope="module")
def dark(browser):
    context = browser.new_context(viewport={"width": 1280, "height": 900}, color_scheme="dark")
    yield context.new_page()
    context.close()


@pytest.mark.parametrize("path", PAGES)
def test_dark_text_keeps_its_contrast(dark, site_url, path):
    dark.goto(site_url + path)
    result = dark.evaluate(CONTRAST_JS, ON_PAPER)
    assert result["paper"] < 0.05, "the page didn't turn dark"
    assert result["out"], "no text found to check"
    low = [(sel, ratio) for sel, ratio in result["out"] if ratio < MIN_CONTRAST]
    assert not low, f"text below {MIN_CONTRAST}:1 on the dark paper: {low}"


@pytest.mark.parametrize("width", [390, 1280])
def test_dark_pages_fit_the_screen(browser, site_url, width):
    context = browser.new_context(viewport={"width": width, "height": 900}, color_scheme="dark")
    page = context.new_page()
    try:
        for path in PAGES:
            page.goto(site_url + path)
            overflow = page.evaluate("document.documentElement.scrollWidth - innerWidth")
            assert overflow == 0, f"/{path} scrolls sideways by {overflow}px at {width}px"
    finally:
        context.close()


def test_land_maps_carry_their_dark_colors():
    """The land-only trip maps are <img> SVGs, so their dark colors live in each file, not in topo.css."""
    maps = sorted(MAPS.glob("*.svg"))
    assert maps, "no trip maps found"
    missing = [m.name for m in maps if "prefers-color-scheme: dark" not in m.read_text()]
    assert not missing, f"trip maps without dark-mode colors (rerun scripts/trip_maps.py): {missing}"


@pytest.mark.parametrize("path, selector", [
    ("", ".topo-trip-map.is-topo"),
    ("trails/john-muir-trail/", ".topo-trail-canvas"),
])
def test_paper_maps_stay_light(dark, site_url, path, selector):
    """The topo and trail maps are light paper maps, so their labels and marks keep the light colors."""
    dark.goto(site_url + path)
    page_paper, map_paper = dark.evaluate(
        """(sel) => [document.documentElement, document.querySelector(sel)]
            .map((el) => getComputedStyle(el).getPropertyValue('--paper').trim().toUpperCase())""",
        selector,
    )
    assert page_paper != "#F2EBDC", "the page didn't turn dark"
    assert map_paper == "#F2EBDC", f"{selector} took the dark paper color"


def test_printing_from_a_dark_device_stays_light(browser, site_url):
    """Paper is white whatever the screen is set to, so print uses the light colors, code included."""
    context = browser.new_context(color_scheme="dark")
    page = context.new_page()
    try:
        page.emulate_media(media="print", color_scheme="dark")
        page.goto(site_url + PAGES[-1])
        colors = page.evaluate("""() => [document.body, document.querySelector('.body .highlight .n')]
            .map((el) => getComputedStyle(el).color)""")
        dark_ink = [c for c in colors if sum(map(float, re.findall(r"[\d.]+", c)[:3])) < 3 * 128]
        assert dark_ink == colors, f"printed text isn't dark ink: {colors}"
    finally:
        context.close()
