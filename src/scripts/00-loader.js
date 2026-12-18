/* Cisco UI catalog — chunk 0: lazy-bootstrap loader.
 *
 * Fetches /api/catalog-index.json, reconstructs the catalog globals from
 * lightweight UC stubs, then runs __bootstrapCatalogState().
 *
 * Heavy per-UC fields (full SPL, narrative, references, screenshots)
 * are NOT in the index. The detail panel lazy-fetches them from
 * /api/cat-{cat}.json on first open via __ensureFullUC().
 *
 * Public surface:
 *   window.__catalogReady   — Promise<void>; resolves when DATA + globals
 *                             are populated and __bootstrapCatalogState()
 *                             has run. initApp() must `await` this.
 *   window.__catalogIndex   — the parsed catalog-index.json.
 *   window.EQUIPMENT_APP_INDEX_URL — path to /api/v1/equipment/app-index.json
 *                             (when present on the catalog-index payload).
 *   window.__ensureFullUC(uc_id) — returns Promise<void> that resolves when
 *                             the UC's heavy fields are merged into DATA.
 *                             Cheap if already loaded.
 *   window.dispatchEvent(new Event("catalog:ready"))  — fired exactly once.
 */

(function() {
  if (typeof window === "undefined") return;

  // Root-absolute so the SPA works from any depth (e.g. /embed/...).
  // Override via window.__CATALOG_API_BASE if hosting under a non-root prefix.
  var API_BASE = (typeof window.__CATALOG_API_BASE === "string" && window.__CATALOG_API_BASE)
    ? window.__CATALOG_API_BASE.replace(/\/+$/, "")
    : "/api";

  var CATALOG_INDEX_URL = API_BASE + "/catalog-index.json";
  var CATEGORY_URL = function(catId) { return API_BASE + "/cat-" + catId + ".json"; };

  var dispatchedReady = false;
  var fullCatPromises = {};
  var fullUCPromises = {};

  window.__catalogReady = new Promise(function(resolve, reject) {
    fetch(CATALOG_INDEX_URL, { credentials: "same-origin" })
      .then(function(res) {
        if (!res.ok) {
          throw new Error("catalog-index HTTP " + res.status);
        }
        return res.json();
      })
      .then(function(idx) {
        window.__catalogIndex = idx;
        _populateGlobalsFromIndex(idx);
        if (typeof __bootstrapCatalogState === "function") {
          __bootstrapCatalogState();
        }
        _dispatchReady();
        resolve();
      })
      .catch(function(err) {
        console.error("[loader] catalog-index fetch failed:", err);
        // Surface a minimal empty state so the SPA still renders shell UI.
        window.DATA = window.DATA || [];
        if (typeof __bootstrapCatalogState === "function") {
          try { __bootstrapCatalogState(); } catch (e) {}
        }
        _dispatchReady();
        resolve();
      });
  });

  function _dispatchReady() {
    if (dispatchedReady) return;
    dispatchedReady = true;
    try {
      window.dispatchEvent(new Event("catalog:ready"));
    } catch (e) {
      // IE-style fallback (we don't ship to IE but be polite).
      var ev = document.createEvent("Event");
      ev.initEvent("catalog:ready", true, true);
      window.dispatchEvent(ev);
    }
  }

  function _populateGlobalsFromIndex(idx) {
    if (!idx || typeof idx !== "object") return;
    if (idx.site) window.SITE_CUSTOM = idx.site;
    if (Array.isArray(idx.equipment)) window.EQUIPMENT = idx.equipment;
    if (idx.catGroups && typeof idx.catGroups === "object") window.CAT_GROUPS = idx.catGroups;
    if (idx.catMeta && typeof idx.catMeta === "object") window.CAT_META = idx.catMeta;
    if (idx.filterFacets && typeof idx.filterFacets === "object") window.FILTER_FACETS = idx.filterFacets;
    if (Array.isArray(idx.recentlyAdded)) {
      try {
        window.RECENTLY_ADDED = new Set(idx.recentlyAdded);
      } catch (e) {
        window.RECENTLY_ADDED = idx.recentlyAdded;
      }
    }
    if (idx.regulations) window.REGULATIONS = idx.regulations;
    if (idx.equipmentAppIndexUrl) {
      window.EQUIPMENT_APP_INDEX_URL = idx.equipmentAppIndexUrl;
    }

    var cats = (idx.categories || []).map(function(c) {
      return { i: c.i, n: c.n, s: (c.subs || []).map(function(s) {
        var sub = { i: s.i, n: s.n, u: [] };
        if (s.desc) sub.desc = s.desc;
        if (s.links) sub.links = s.links;
        return sub;
      }) };
    });
    var catById = {};
    var subKey = function(cat, subId) { return cat + "|" + subId; };
    cats.forEach(function(c) { catById[c.i] = c; });

    var subIndex = {};
    // A duplicated sub id keeps its last entry, so carry the first
    // entry's text and links over to it.
    cats.forEach(function(c) {
      c.s.forEach(function(s) {
        var prev = subIndex[subKey(c.i, s.i)];
        if (prev) {
          if (!s.desc && prev.desc) s.desc = prev.desc;
          if (!s.links && prev.links) s.links = prev.links;
        }
        subIndex[subKey(c.i, s.i)] = s;
      });
    });

    (idx.ucs || []).forEach(function(stub) {
      var sub = subIndex[subKey(stub.cat, stub.sub)];
      if (!sub) return;
      // The stub *is* the UC for browse-time purposes; per-UC heavy fields
      // are merged in lazily by __ensureFullUC().
      sub.u.push(stub);
    });

    window.DATA = cats;
  }

  // --------------------------------------------------------------------
  // Detail-panel lazy hydration
  // --------------------------------------------------------------------

  /** Fetch /api/cat-{catId}.json once and merge heavy fields into the
   *  matching UC stubs in window.DATA. Returns a Promise<void>. */
  window.__ensureFullCategory = function(catId) {
    var key = String(catId);
    if (fullCatPromises[key]) return fullCatPromises[key];

    fullCatPromises[key] = fetch(CATEGORY_URL(catId), { credentials: "same-origin" })
      .then(function(res) {
        if (!res.ok) throw new Error("cat-" + catId + " HTTP " + res.status);
        return res.json();
      })
      .then(function(catFull) {
        _mergeCategoryFull(catId, catFull);
      })
      .catch(function(err) {
        console.error("[loader] cat-" + catId + " fetch failed:", err);
        // Allow retry on next call.
        delete fullCatPromises[key];
        throw err;
      });
    return fullCatPromises[key];
  };

  /** Convenience: ensure a single UC's heavy fields are merged. */
  window.__ensureFullUC = function(ucId) {
    if (!ucId) return Promise.resolve();
    if (fullUCPromises[ucId]) return fullUCPromises[ucId];
    var catId = parseInt(String(ucId).split(".")[0], 10);
    if (!catId || isNaN(catId)) return Promise.resolve();
    fullUCPromises[ucId] = window.__ensureFullCategory(catId);
    return fullUCPromises[ucId];
  };

  function _mergeCategoryFull(catId, catFull) {
    if (!catFull || !Array.isArray(catFull.s)) return;
    var stubCat = (window.DATA || []).find(function(c) { return c.i === catId; });
    if (!stubCat) return;

    // cat-22 (regulatory compliance) intentionally emits duplicate sub
    // entries on the same id (e.g. "22.3" appears twice — DORA core +
    // DORA-extended-clauses). _populateGlobalsFromIndex resolves those
    // down to ONE canonical bucket per id (last-write-wins via
    // subIndex[]), so the merge has to mirror that: build the lookup
    // keyed by sub.i (last wins), seed _ucMap once per *bucket*, walk
    // every fullSub against the canonical bucket, and only delete
    // _ucMap in a single final pass after all of catFull.s has been
    // processed. The previous implementation deleted _ucMap inside
    // the catFull.s loop, which crashed on the second occurrence of a
    // duplicate sub id (the same stubSub then had _ucMap === undefined
    // and `stubSub._ucMap[fullUC.i]` threw). The crash rejected the
    // lazy-load promise and the detail panel never re-rendered the
    // heavy fields (SPL, implementation, references) for any UC under
    // the duplicated subcategory — the symptom users hit when they
    // clicked through to a UC from compliance-story.html.
    var stubSubMap = {};
    stubCat.s.forEach(function(sub) {
      stubSubMap[sub.i] = sub;
    });
    Object.keys(stubSubMap).forEach(function(subId) {
      var sub = stubSubMap[subId];
      sub._ucMap = {};
      sub.u.forEach(function(uc, idx) { sub._ucMap[uc.i] = idx; });
    });

    catFull.s.forEach(function(fullSub) {
      var stubSub = stubSubMap[fullSub.i];
      if (!stubSub) return;
      (fullSub.u || []).forEach(function(fullUC) {
        var stubIdx = stubSub._ucMap[fullUC.i];
        if (typeof stubIdx === "number") {
          // Merge heavy fields onto the existing stub *in place* so any
          // existing references (ucIndex[].uc) keep pointing at the same
          // object. Stub fields take precedence for shape consistency.
          var stub = stubSub.u[stubIdx];
          for (var key in fullUC) {
            if (!Object.prototype.hasOwnProperty.call(fullUC, key)) continue;
            if (key in stub) continue; // already in stub
            stub[key] = fullUC[key];
          }
        } else {
          // Stub didn't exist for this UC — append the full record.
          stubSub.u.push(fullUC);
          stubSub._ucMap[fullUC.i] = stubSub.u.length - 1;
        }
      });
    });

    stubCat.s.forEach(function(sub) { delete sub._ucMap; });
  }
})();
