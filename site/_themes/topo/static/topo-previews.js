// Live previews of the posts Eric wrote on company blogs (the archive's "elsewhere" rows).
//
// Read the Docs' own link previews only cover links on this site, so this does the same for these
// links: on hover or keyboard focus it fetches the post itself (the four blogs are served by Read the
// Docs, which allows cross-origin GETs) and shows its body in the same card, styled by the
// link-preview rules in topo.css. data-preview on each link is the CSS selector for the post's body on
// its blog (_data/blogs.yml). It's progressive enhancement: without it, or on a touch screen, the link
// just goes to the post.
(function () {
  var links = document.querySelectorAll("a[data-preview]");
  if (!links.length || !window.fetch || matchMedia("(hover: none)").matches) return;
  var cache = {};
  var card = null;
  var showTimer = null;
  var hideTimer = null;

  function fetchBody(link) {
    var url = link.href;
    if (!cache[url]) {
      cache[url] = fetch(url).then(function (r) {
        if (!r.ok) throw new Error(url + ": " + r.status);
        // r.url is where any redirect landed, so relative links resolve against the real page.
        return r.text().then(function (html) { return clean(html, link.dataset.preview, r.url); });
      });
      cache[url].catch(function () { delete cache[url]; });
    }
    return cache[url];
  }

  // Keep the post's own text: no scripts, embeds, or heading anchors, and links that work from here.
  function clean(html, selector, base) {
    var page = new DOMParser().parseFromString(html, "text/html");
    var body = page.querySelector(selector);
    if (!body) throw new Error("No " + selector + " in " + base);
    var doc = new DOMParser().parseFromString(body.outerHTML, "text/html");
    doc.querySelectorAll("script, style, iframe, object, form, .headerlink").forEach(function (el) { el.remove(); });
    doc.querySelectorAll("*").forEach(function (el) {
      for (var i = el.attributes.length - 1; i >= 0; i--) {
        var name = el.attributes[i].name;
        if (/^on/i.test(name) || name === "style" || name === "class" || name === "id") el.removeAttribute(name);
      }
      if (el.hasAttribute("href")) el.setAttribute("href", new URL(el.getAttribute("href"), base).href);
      // Old posts have some http:// images, which an https page would block as mixed content.
      if (el.hasAttribute("src")) el.setAttribute("src", new URL(el.getAttribute("src"), base).href.replace(/^http:/, "https:"));
      el.removeAttribute("srcset");
    });
    // The blog's own title goes; the card puts the title from the archive on top instead.
    var h1 = doc.querySelector("h1");
    if (h1) h1.remove();
    return doc.body.innerHTML;
  }

  function place(link) {
    var r = link.getBoundingClientRect();
    var width = Math.min(600, document.documentElement.clientWidth - 20);
    var left = Math.max(10, Math.min(r.left, document.documentElement.clientWidth - width - 10));
    card.style.width = width + "px";
    card.style.left = left + window.scrollX + "px";
    // Below the link if the card fits there, else above it.
    var below = window.innerHeight - r.bottom;
    var top = below >= card.offsetHeight + 16 || below >= r.top ? r.bottom + 10 : r.top - card.offsetHeight - 10;
    card.style.top = Math.max(10, top) + window.scrollY + "px";
  }

  function show(link) {
    fetchBody(link).then(function (body) {
      if (!card) {
        card = document.createElement("div");
        card.className = "tooltip topo-preview";
        card.addEventListener("mouseenter", cancelHide);
        card.addEventListener("mouseleave", scheduleHide);
        document.body.appendChild(card);
      }
      var blog = link.parentNode.querySelector(".topo-elsewhere-blog");
      card.setAttribute("data-linkpreview-href", link.href);
      card.innerHTML = '<div class="tooltip-content"><h1></h1>' + body +
        '<p class="topo-preview-more"><a></a></p></div>';
      card.querySelector("h1").textContent = link.textContent;
      var more = card.querySelector(".topo-preview-more a");
      more.href = link.href;
      more.textContent = "Read it on the " + (blog ? blog.textContent.replace(/\W+$/, "") : "original site") + " →";
      card.style.display = "flex";
      place(link);
    }).catch(function (err) { console.debug(err); });
  }

  function cancelHide() { clearTimeout(hideTimer); hideTimer = null; }
  function scheduleHide() {
    clearTimeout(showTimer);
    cancelHide();
    hideTimer = setTimeout(function () { if (card) card.style.display = ""; }, 300);
  }

  links.forEach(function (link) {
    link.classList.add("link-preview");
    function start() {
      cancelHide();
      clearTimeout(showTimer);
      showTimer = setTimeout(function () { show(link); }, 300);
    }
    link.addEventListener("mouseenter", start);
    link.addEventListener("focus", start);
    link.addEventListener("mouseleave", scheduleHide);
    link.addEventListener("blur", scheduleHide);
  });
  document.addEventListener("keydown", function (e) {
    if (e.key === "Escape" && card) card.style.display = "";
  });
})();
