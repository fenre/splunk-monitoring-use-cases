/**
 * Browser-only log line matcher for troubleshooting messages.
 * Loads patterns from /api/v1/messages/lookup-patterns.json (static hosting).
 */
(function () {
  "use strict";

  var patterns = [];
  var loaded = false;

  function normalize(line) {
    var s = line.trim();
    // Drop common syslog prefix: month day time host
    s = s.replace(
      /^[A-Z][a-z]{2}\s+\d{1,2}\s+\d{2}:\d{2}:\d{2}\s+\S+\s+/,
      ""
    );
    // Drop ISO-8601-ish prefix
    s = s.replace(/^\d{4}-\d{2}-\d{2}T[\d:.]+Z?\s+\S+\s+/, "");
    // Drop bracketed process pid
    s = s.replace(/^[a-zA-Z0-9_.-]+(?:\[[0-9]+\])?:\s*/, "");
    return s.trim();
  }

  function scoreMatch(entry, normalized) {
    var names = (entry.programNames || []).concat(entry.aliases || []);
    var nameHit = names.some(function (n) {
      return normalized.indexOf(n) === 0 || normalized.indexOf(n + "[") === 0;
    });
    var re = null;
    try {
      re = new RegExp(entry.matchPattern, "i");
    } catch (e) {
      return -1;
    }
    if (!re.test(normalized)) {
      return -1;
    }
    return nameHit ? 2 : 1;
  }

  function renderResults(hits) {
    var list = document.getElementById("result-list");
    list.innerHTML = "";
    hits.forEach(function (h) {
      var li = document.createElement("li");
      var a = document.createElement("a");
      a.href = "/message/" + encodeURIComponent(h.id) + "/index.html";
      a.textContent =
        h.id +
        " (" +
        h.verificationRung +
        ", " +
        h.sourceKind +
        ")";
      li.appendChild(a);
      list.appendChild(li);
    });
    document.getElementById("results").hidden = hits.length === 0;
  }

  function onMatch() {
    var raw = document.getElementById("logline").value;
    if (!raw.trim()) {
      document.getElementById("status").textContent = "Paste a line first.";
      return;
    }
    if (!loaded) {
      document.getElementById("status").textContent = "Patterns not loaded yet.";
      return;
    }
    var n = normalize(raw);
    var hits = [];
    patterns.forEach(function (p) {
      var sc = scoreMatch(p, n);
      if (sc >= 0) {
        hits.push({ id: p.id, verificationRung: p.verificationRung, sourceKind: p.sourceKind, sc: sc });
      }
    });
    hits.sort(function (a, b) {
      return b.sc - a.sc || a.id.localeCompare(b.id);
    });
    hits = hits.slice(0, 10);
    renderResults(hits);
    document.getElementById("status").textContent =
      hits.length ? "Showing up to 10 matches." : "No message patterns matched.";
  }

  fetch("/api/v1/messages/lookup-patterns.json")
    .then(function (r) {
      return r.json();
    })
    .then(function (data) {
      patterns = data.patterns || [];
      loaded = true;
      document.getElementById("status").textContent =
        "Loaded " + patterns.length + " patterns. Paste a line and click Find.";
    })
    .catch(function () {
      document.getElementById("status").textContent =
        "Could not load lookup patterns. Build the site first.";
    });

  document.getElementById("match-btn").addEventListener("click", onMatch);
})();