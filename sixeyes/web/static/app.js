// 블라인드 스팟 맵 — 대장(localStorage) 저장·목록·주간 재검 한 줄·링크 복사·관심 업체 워치리스트·패스포트 해시 재계산.
// 서버에 개인정보를 보내지 않는다. 이 기기의 브라우저 저장소만 쓴다.
(function () {
  "use strict";

  var STORAGE_KEY = "sixeyes.docket.v1";
  var RECHECK_KEY = "sixeyes.recheck.v1";
  var WATCH_KEY = "sixeyes.watchlist.v1";

  function readWatchlist() {
    try {
      var raw = window.localStorage.getItem(WATCH_KEY);
      if (!raw) return [];
      var parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : [];
    } catch (e) {
      return [];
    }
  }

  function writeWatchlist(items) {
    try {
      window.localStorage.setItem(WATCH_KEY, JSON.stringify(items.slice(0, 30)));
      return true;
    } catch (e) {
      return false;
    }
  }

  function watchKeyOf(el) {
    return [el.getAttribute("data-watch-category") || "", el.getAttribute("data-watch-slug") || el.getAttribute("data-watch-entity") || ""].join("::");
  }

  function syncWatchButtons() {
    var items = readWatchlist();
    var keys = {};
    items.forEach(function (x) { keys[x.key] = true; });
    var btns = document.querySelectorAll("[data-watch-toggle]");
    Array.prototype.forEach.call(btns, function (btn) {
      var on = !!keys[watchKeyOf(btn)];
      btn.setAttribute("aria-pressed", on ? "true" : "false");
      var label = btn.getAttribute("data-watch-label") || "관심 업체 저장";
      btn.textContent = (on ? "★ 저장됨 · " : "☆ ") + label;
    });
  }

  function renderWatchlist() {
    var list = document.getElementById("watchlist-items");
    var empty = document.getElementById("watchlist-empty");
    if (!list) return;
    var items = readWatchlist();
    list.innerHTML = "";
    if (empty) {
      if (items.length === 0) { empty.removeAttribute("hidden"); } else { empty.setAttribute("hidden", "hidden"); }
    }
    items.forEach(function (item) {
      var li = document.createElement("li");
      var a = document.createElement("a");
      a.href = item.url || "/";
      a.textContent = item.entity || item.slug || "업체";
      var meta = document.createElement("span");
      meta.className = "tiny muted";
      meta.textContent = (item.category || "") + " · " + (item.slug || "");
      var rm = document.createElement("button");
      rm.type = "button";
      rm.className = "secondary small";
      rm.setAttribute("data-watch-remove", item.key);
      rm.textContent = "빼기";
      li.appendChild(a);
      li.appendChild(meta);
      li.appendChild(rm);
      list.appendChild(li);
    });
  }

  function readDocket() {
    try {
      var raw = window.localStorage.getItem(STORAGE_KEY);
      if (!raw) return [];
      var parsed = JSON.parse(raw);
      return Array.isArray(parsed) ? parsed : [];
    } catch (e) {
      return [];
    }
  }

  function writeDocket(items) {
    try {
      window.localStorage.setItem(STORAGE_KEY, JSON.stringify(items));
      return true;
    } catch (e) {
      return false;
    }
  }

  function readRecheck() {
    try {
      var raw = window.localStorage.getItem(RECHECK_KEY);
      if (!raw) return {};
      var parsed = JSON.parse(raw);
      return parsed && typeof parsed === "object" ? parsed : {};
    } catch (e) {
      return {};
    }
  }

  function writeRecheck(state) {
    try {
      window.localStorage.setItem(RECHECK_KEY, JSON.stringify(state));
    } catch (e) {
      /* 저장소를 쓸 수 없으면 이번 화면에서만 체크 상태를 유지한다 */
    }
  }

  function toast(message) {
    var el = document.getElementById("action-status");
    if (el) {
      el.textContent = message;
      el.removeAttribute("hidden");
    }
  }

  document.addEventListener("click", function (event) {
    var copyBtn = event.target.closest("[data-copy-link]");
    if (copyBtn) {
      var url = window.location.href;
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(url).then(function () { toast("링크를 복사했습니다."); }, function () { toast("링크를 복사하지 못했습니다."); });
      } else {
        toast("이 브라우저에서는 자동 복사가 어렵습니다. 주소창의 링크를 복사해 주세요.");
      }
      return;
    }

    var copyTextBtn = event.target.closest("[data-copy-text]");
    if (copyTextBtn) {
      var text = copyTextBtn.getAttribute("data-copy-text") || "";
      var step = copyTextBtn.closest(".followup-step") || copyTextBtn.parentElement;
      var status = step ? step.querySelector(".copy-status") : null;
      var report = function (message) {
        if (status) {
          status.textContent = message;
          status.removeAttribute("hidden");
        } else {
          toast(message);
        }
      };
      var fallbackCopy = function () {
        try {
          var ta = document.createElement("textarea");
          ta.value = text;
          ta.setAttribute("readonly", "readonly");
          ta.style.position = "fixed";
          ta.style.left = "-9999px";
          document.body.appendChild(ta);
          ta.select();
          var ok = document.execCommand("copy");
          document.body.removeChild(ta);
          report(ok ? "주장 수정 문구를 복사했습니다." : "복사하지 못했습니다. 문구를 길게 눌러 직접 복사해 주세요.");
        } catch (e) {
          report("복사하지 못했습니다. 문구를 길게 눌러 직접 복사해 주세요.");
        }
      };
      if (navigator.clipboard && navigator.clipboard.writeText) {
        navigator.clipboard.writeText(text).then(function () { report("주장 수정 문구를 복사했습니다."); }, fallbackCopy);
      } else {
        fallbackCopy();
      }
      return;
    }

    var saveBtn = event.target.closest("[data-docket-save]");
    if (saveBtn) {
      var item = {
        docId: saveBtn.getAttribute("data-doc-id"),
        url: window.location.href,
        entity: saveBtn.getAttribute("data-entity"),
        claim: saveBtn.getAttribute("data-claim"),
        verdict: saveBtn.getAttribute("data-verdict"),
        headline: saveBtn.getAttribute("data-headline"),
        weekStart: saveBtn.getAttribute("data-week-start"),
        edition: saveBtn.getAttribute("data-edition"),
        savedAt: new Date().toISOString()
      };
      var items = readDocket().filter(function (x) { return x.docId !== item.docId || x.weekStart !== item.weekStart; });
      items.unshift(item);
      if (writeDocket(items.slice(0, 50))) {
        toast("이 기기의 검증 대장에 저장했습니다.");
      } else {
        toast("이 브라우저에서는 저장할 수 없습니다.");
      }
      return;
    }

    var removeBtn = event.target.closest("[data-docket-remove]");
    if (removeBtn) {
      var target = removeBtn.getAttribute("data-docket-remove");
      var remaining = readDocket().filter(function (x) { return x.docId !== target; });
      writeDocket(remaining);
      renderDocket();
      return;
    }

    var watchBtn = event.target.closest("[data-watch-toggle]");
    if (watchBtn) {
      var key = watchKeyOf(watchBtn);
      var watchItems = readWatchlist();
      var exists = watchItems.some(function (x) { return x.key === key; });
      if (exists) {
        watchItems = watchItems.filter(function (x) { return x.key !== key; });
      } else {
        watchItems.unshift({
          key: key,
          entity: watchBtn.getAttribute("data-watch-entity") || "",
          slug: watchBtn.getAttribute("data-watch-slug") || "",
          category: watchBtn.getAttribute("data-watch-category") || "",
          url: watchBtn.getAttribute("data-watch-url") || "/"
        });
      }
      if (writeWatchlist(watchItems)) {
        toast(exists ? "관심 업체에서 뺐습니다." : "이 기기의 관심 업체 워치리스트에 저장했습니다.");
      } else {
        toast("이 브라우저에서는 저장할 수 없습니다.");
      }
      syncWatchButtons();
      renderWatchlist();
      return;
    }

    var watchRemove = event.target.closest("[data-watch-remove]");
    if (watchRemove) {
      var wkey = watchRemove.getAttribute("data-watch-remove");
      writeWatchlist(readWatchlist().filter(function (x) { return x.key !== wkey; }));
      syncWatchButtons();
      renderWatchlist();
      return;
    }

    var verifyBtn = event.target.closest("[data-passport-verify]");
    if (verifyBtn) {
      verifyPassport(verifyBtn);
    }
  });

  function hexOf(buffer) {
    var bytes = new Uint8Array(buffer);
    var out = "";
    for (var i = 0; i < bytes.length; i++) {
      out += (bytes[i] < 16 ? "0" : "") + bytes[i].toString(16);
    }
    return out;
  }

  function verifyPassport(btn) {
    var out = document.getElementById(btn.getAttribute("data-verify-target") || "passport-verify-result");
    var canonical = document.getElementById("passport-canonical");
    var expected = document.querySelector("[data-seal-full]");
    var say = function (msg) {
      if (out) { out.textContent = msg; out.removeAttribute("hidden"); }
    };
    if (!canonical || !expected) return;
    var text = canonical.textContent || "";
    var want = (expected.getAttribute("data-seal-full") === "true" ? expected.textContent : expected.getAttribute("title") || expected.textContent || "").replace("SHA-256 ", "").trim().toLowerCase();
    if (!window.crypto || !window.crypto.subtle || !window.crypto.subtle.digest) {
      say("이 브라우저에서는 Web Crypto를 쓸 수 없어 계산하지 못했습니다. 서버 계산 해시와 직접 대조해 주세요.");
      return;
    }
    var data = new TextEncoder().encode(text);
    window.crypto.subtle.digest("SHA-256", data).then(function (buf) {
      var got = hexOf(buf);
      if (got === want) {
        say("OK — 브라우저에서 계산한 SHA-256이 서버 봉인과 같습니다: " + got);
      } else {
        say("불일치 — 브라우저 계산 " + got + " / 서버 봉인 " + want);
      }
    }, function () {
      say("해시를 계산하지 못했습니다.");
    });
  }

  function renderDocket() {
    var list = document.getElementById("docket-list");
    if (!list) return;
    var empty = document.getElementById("docket-empty");
    var currentWeek = list.getAttribute("data-current-week") || "";
    var currentEdition = list.getAttribute("data-current-edition") || "";
    var items = readDocket();
    list.innerHTML = "";
    if (empty) {
      if (items.length === 0) { empty.removeAttribute("hidden"); } else { empty.setAttribute("hidden", "hidden"); }
    }
    items.forEach(function (item) {
      var li = document.createElement("li");
      li.className = "docket-item";
      var a = document.createElement("a");
      a.href = item.url;
      a.textContent = item.docId;
      var meta = document.createElement("div");
      meta.className = "small muted";
      meta.textContent = (item.entity || "") + " · " + (item.claim || "") + " · " + (item.edition || item.weekStart || "") + " · 판정 " + (item.verdict || "");
      li.appendChild(a);
      li.appendChild(meta);
      if (item.headline) {
        var h = document.createElement("div");
        h.className = "small";
        h.textContent = item.headline;
        li.appendChild(h);
      }
      if (currentWeek && item.weekStart && item.weekStart !== currentWeek) {
        var diff = document.createElement("div");
        diff.className = "docket-diff";
        diff.textContent = "지난주(" + (item.edition || item.weekStart) + ") 기준 검증서입니다. 현재 주는 " + currentEdition + " — 새 주로 다시 대조해 보세요.";
        li.appendChild(diff);
      }
      var rm = document.createElement("button");
      rm.type = "button";
      rm.className = "secondary small";
      rm.setAttribute("data-docket-remove", item.docId);
      rm.textContent = "삭제";
      li.appendChild(rm);
      list.appendChild(li);
    });
  }

  document.addEventListener("DOMContentLoaded", function () {
    // 느린 응답(2~3초) 동안 버튼에 조회 중 안내를 띄운다. 서버 렌더 전 공백을 줄이는 용도다.
    var intakeForm = document.querySelector("form.intake");
    if (intakeForm) {
      intakeForm.addEventListener("submit", function () {
        var submitBtn = intakeForm.querySelector('button[type="submit"]');
        if (submitBtn) {
          submitBtn.textContent = "조회 중… 잠시만 기다려 주세요";
          submitBtn.setAttribute("aria-busy", "true");
        }
        var cold = document.getElementById("coldstart-status");
        if (cold) { cold.removeAttribute("hidden"); }
      });
    }

    var claimRadios = document.querySelectorAll('input[name="claim"]');
    var topnField = document.getElementById("topn-field");
    function syncTopn() {
      if (!topnField) return;
      var checked = document.querySelector('input[name="claim"]:checked');
      topnField.hidden = !(checked && checked.value === "top_n");
    }
    claimRadios.forEach(function (r) { r.addEventListener("change", syncTopn); });
    syncTopn();

    var regionSelect = document.getElementById("region-select");
    var categoryRadios = document.querySelectorAll('input[name="category"]');
    function syncRegions() {
      if (!regionSelect) return;
      var checked = document.querySelector('input[name="category"]:checked');
      var key = checked ? checked.value : "";
      Array.prototype.forEach.call(regionSelect.options, function (opt) {
        if (!opt.value) return;
        var leaves = (opt.getAttribute("data-leaves") || "").split(",");
        var ok = leaves.indexOf(key) !== -1;
        opt.hidden = !ok;
        opt.disabled = !ok;
        if (!ok && opt.selected) regionSelect.value = "";
      });
    }
    categoryRadios.forEach(function (r) { r.addEventListener("change", syncRegions); });
    syncRegions();

    // 다음 에디션 재확인 체크리스트 — 이 기기의 브라우저에만 저장한다.
    var recheckState = readRecheck();
    var recheckBoxes = document.querySelectorAll("input[data-recheck-item]");
    Array.prototype.forEach.call(recheckBoxes, function (box) {
      var key = box.getAttribute("data-recheck-key") || "";
      if (key && recheckState[key]) box.checked = true;
      box.addEventListener("change", function () {
        var state = readRecheck();
        if (box.checked) { state[key] = true; } else { delete state[key]; }
        writeRecheck(state);
      });
    });

    renderDocket();
    syncWatchButtons();
    renderWatchlist();
  });
})();

// ===== v6: AI 블라인드 스팟 맵 — 지도 지역 전환 · 30초 블라인드 배틀 · 복사 · 주간 스트릭 =====
// 서버 전송 없음. 지도 데이터(JSON)는 첫 HTML에 인라인으로 들어 있고 이 기기 저장소만 쓴다.
(function () {
  "use strict";

  var BATTLE_KEY = "blindspot.battle.v1";
  var REGION_KEY = "blindspot.region.v1";
  var SURFACE_CSS = {
    chatgpt: "s-chatgpt",
    naver_ai_briefing: "s-briefing",
    naver_ai_tab: "s-tab",
    claude: "s-claude",
    gemini: "s-gemini",
    google_ai_overview: "s-overview"
  };

  function readJson(key, fallback) {
    try {
      var raw = window.localStorage.getItem(key);
      if (!raw) return fallback;
      var v = JSON.parse(raw);
      return v === null || v === undefined ? fallback : v;
    } catch (e) {
      return fallback;
    }
  }

  function writeJson(key, value) {
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
      return true;
    } catch (e) {
      return false;
    }
  }

  function esc(value) {
    return String(value === null || value === undefined ? "" : value).replace(/[&<>"']/g, function (c) {
      return { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c];
    });
  }

  function parseJsonId(id) {
    var el = document.getElementById(id);
    if (!el) return null;
    try { return JSON.parse(el.textContent || "{}"); } catch (e) { return null; }
  }

  function fmt(value, suffix) {
    if (value === null || value === undefined) return "N/A";
    return Number(value).toFixed(1) + (suffix || "");
  }

  function naverUrl(q) { return "https://map.naver.com/p/search/" + encodeURIComponent(q); }
  function kakaoUrl(q) { return "https://map.kakao.com/?q=" + encodeURIComponent(q); }

  function mapLinks(q) {
    return '<a class="map-link naver" href="' + esc(naverUrl(q)) + '" target="_blank" rel="noopener">네이버 지도</a>' +
      '<a class="map-link kakao" href="' + esc(kakaoUrl(q)) + '" target="_blank" rel="noopener">카카오맵</a>';
  }

  function genrankBase(data) {
    return (data && data.links && data.links.koBase) || "";
  }

  function entityHref(data, brand, category) {
    var base = genrankBase(data);
    if (!base) return "#";
    if (brand.slug) return base + "/e/" + encodeURIComponent(brand.slug);
    return base + "/c/" + encodeURIComponent(category);
  }

  function regionBySlug(data, slug) {
    if (!data || !data.regions) return null;
    for (var i = 0; i < data.regions.length; i++) {
      if (data.regions[i].slug === slug) return data.regions[i];
    }
    return null;
  }

  function heatLabel(v) {
    if (v === null || v === undefined) return "측정 전";
    if (v < 10) return "AI 만장일치";
    if (v < 20) return "옅은 사각지대";
    if (v < 30) return "주의";
    if (v < 40) return "사각지대";
    return "깊은 사각지대";
  }

  function heatOf(v) {
    if (v === null || v === undefined) return 0;
    if (v < 10) return 0;
    if (v < 20) return 1;
    if (v < 30) return 2;
    if (v < 40) return 3;
    return 4;
  }

  function brandQuery(data, region, brand) {
    var cat = (data && data.categoryName) || "";
    return [region.short || region.name, brand.name, cat].join(" ").replace(/\s+/g, " ").trim();
  }

  function compareHref(data, region, a, b) {
    return "/compare?category=" + encodeURIComponent(data.category) +
      "&region=" + encodeURIComponent(region.slug) +
      "&a=" + encodeURIComponent(a.slug || a.id || a.name) +
      "&b=" + encodeURIComponent(b.slug || b.id || b.name);
  }

  function inquiryText(data, region, brand) {
    var omitted = brand.omittedNames && brand.omittedNames.length ? " (" + brand.omittedNames.join(", ") + ")" : "";
    var cat = (data && data.categoryName) || "해당 업종";
    return "안녕하세요, " + region.name + " " + cat + " \"" + brand.name + "\" 담당자님.\n" +
      "AI 블라인드 스팟 맵에서 GenRank.com " + (region.edition || "") + " 한국어 지수를 확인해 보니, " +
      "AI 표면 6곳 중 " + (brand.omitted ? brand.omitted.length : 0) + "곳이 \"" + brand.name + "\"을(를) 추천에서 빠뜨리고 있었습니다" + omitted + ".\n" +
      "AI 추천에 반영되려면 어떤 자료를 준비하면 되는지 확인 부탁드립니다.\n" +
      "— AI 블라인드 스팟 맵 · 출처: GenRank.com";
  }

  function stackBar(brand) {
    var total = 0;
    var parts = [];
    var mids = Object.keys(brand.mentionsBy || {});
    for (var i = 0; i < mids.length; i++) total += Math.max(0, brand.mentionsBy[mids[i]]);
    if (!total) return "";
    var html = ['<svg class="chart stack-svg" viewBox="0 0 300 16" preserveAspectRatio="none" role="img" aria-label="' + esc(brand.name) + ' 6표면 언급 비중" xmlns="http://www.w3.org/2000/svg"><rect class="stack-track" x="0" y="0" width="300" height="16"/>'];
    var x = 0;
    for (var j = 0; j < mids.length; j++) {
      var m = Math.max(0, brand.mentionsBy[mids[j]]);
      if (!m) continue;
      var w = 300 * (m / total);
      html.push('<rect class="stack-seg ' + (SURFACE_CSS[mids[j]] || "s-other") + '" x="' + x.toFixed(1) + '" y="0" width="' + Math.max(w - 0.6, 0.6).toFixed(1) + '" height="16"><title>' + esc(mids[j]) + " " + m + "</title></rect>");
      x += w;
    }
    html.push("</svg>");
    return html.join("");
  }

  function renderRegionPanel(data, region) {
    if (!region) return "";
    if (!region.measured) {
      return '<div class="region-empty" data-state="region-unmeasured" data-region="' + esc(region.slug) + '">' +
        "<h3>" + esc(region.name) + " — 이 업종은 아직 지역 측정 전입니다</h3>" +
        '<p class="small muted">GenRank.com 한국어 지수에 이 지역·업종의 지역 질문이 아직 발행되지 않았습니다. 측정된 다른 지역을 지도에서 눌러 보세요.</p></div>';
    }
    var heat = heatOf(region.blindSpotIndex);
    var base = genrankBase(data);
    var cat = data.category || "";
    var hidden = (region.brands || []).filter(function (b) { return b.omitted && b.omitted.length; });
    var topBrand = region.brands && region.brands.length ? region.brands[0] : null;
    var qLink = region.questionSlug ? '<a href="' + esc(base + "/q/" + encodeURIComponent(region.questionSlug)) + '" target="_blank" rel="noopener">GenRank.com 지역 질문 원문</a>' : "";
    var catLink = '<a href="' + esc(base + "/c/" + encodeURIComponent(cat)) + '" target="_blank" rel="noopener">업종 순위</a>';
    var regLink = '<a href="' + esc(base + "/c/" + encodeURIComponent(cat) + "/r/" + encodeURIComponent(region.slug)) + '" target="_blank" rel="noopener">GenRank.com ' + esc(region.name) + ' 지수</a>';

    var surfRows = (region.surfaces || []).map(function (s) {
      var picks = (s.picks || []).slice(0, 3).join(", ") || "추천 없음";
      return "<tr><td data-label=\"AI 표면\"><span class=\"surf-dot " + (SURFACE_CSS[s.modelId] || "s-other") + "\"></span>" + esc(s.name) + "</td>" +
        "<td data-label=\"1~3순위 추천\">" + esc(picks) + "</td>" +
        '<td data-label="누락/표본" class="num">' + s.zeroCount + "/" + s.sample + "</td>" +
        '<td data-label="사각지대" class="num">' + (s.omissionPct === null || s.omissionPct === undefined ? "N/A" : Number(s.omissionPct).toFixed(1) + "%") + "</td></tr>";
    }).join("");

    var topItems = (region.brands || []).slice(0, 4).map(function (b) {
      var q = brandQuery(data, region, b);
      var cmp = compareHref(data, region, b, topBrand || b);
      var gap = b.omittedNames && b.omittedNames.length ? " · 빠진 표면: " + esc(b.omittedNames.slice(0, 2).join(", ")) + (b.omittedNames.length > 2 ? " 외" : "") : "";
      return '<li class="top-brand" data-slug="' + esc(b.slug || b.id) + '"><strong>' + esc(b.name) + "</strong> " +
        '<span class="badge">' + esc(b.rank) + "순위</span> " +
        '<span class="tiny muted">' + b.mentions + "/" + b.trials + " 언급 · 6표면 중 " + b.consensus + "곳" + gap + "</span>" +
        '<span class="top-links">' + mapLinks(q) +
        ' <a class="map-link genrank" href="' + esc(entityHref(data, b, cat)) + '" target="_blank" rel="noopener">GenRank.com</a>' +
        ' <a class="map-link compare" href="' + esc(cmp) + '">1초 비교</a></span></li>';
    }).join("");

    var gemItems = hidden.slice(0, 6).map(function (b) {
      var q = brandQuery(data, region, b);
      var cmp = compareHref(data, region, b, topBrand || b);
      var om = b.omittedNames.slice(0, 3).join(", ") + (b.omittedNames.length > 3 ? " 외" : "");
      var inquiry = inquiryText(data, region, b);
      return '<li class="gem-card" data-slug="' + esc(b.slug || b.id) + '" data-name="' + esc(b.name) + '">' +
        '<div class="gem-head"><strong class="gem-name">' + esc(b.name) + "</strong>" +
        '<span class="badge">' + esc(b.rank) + "위</span>" +
        '<span class="tiny muted">6표면 중 ' + b.consensus + "곳 언급 · 빠진 표면: " + esc(om) + " · 괴리 D " + fmt(b.divergence) + "</span></div>" +
        '<div class="gem-bar">' + stackBar(b) + "</div>" +
        '<div class="gem-links">' + mapLinks(q) +
        ' <a class="map-link genrank" href="' + esc(entityHref(data, b, cat)) + '" target="_blank" rel="noopener">GenRank.com</a>' +
        ' <a class="map-link compare" href="' + esc(cmp) + '">1초 나란히 비교</a>' +
        ' <button type="button" class="secondary small" data-copy-text="' + esc(inquiry) + '">누락 문의 문구 복사</button></div>' +
        '<details class="gem-inquiry"><summary>AI 누락 확인 문의 문구 보기</summary>' +
        '<textarea class="copy-box" readonly rows="4" aria-label="' + esc(b.name) + ' 누락 확인 문의 문구">' + esc(inquiry) + "</textarea></details></li>";
    }).join("");
    if (!gemItems) {
      gemItems = '<li class="gem-card gem-none"><strong>숨은 강자 0곳</strong> — AI 6표면 모두가 상위 ' + region.sample + "곳을 고르게 언급했습니다(사각지대 " + fmt(region.blindSpotIndex) + "). 지도에서 다른 지역을 눌러 사각지대가 깊은 동네를 찾아보세요.</li>";
    }

    return '<div class="region-head"><h3 class="region-title">' + esc(region.name) + ' <span class="tiny muted">(' + esc(region.level) + ')</span> ' +
      '<span class="badge heat-badge bs-' + heat + '">' + esc(heatLabel(region.blindSpotIndex)) + " · 사각지대 " + fmt(region.blindSpotIndex) + "</span></h3>" +
      '<p class="small muted region-question">지역 질문: “' + esc(region.questionText || "") + "” · 에디션 " + esc(region.edition || "") + " · 방법론 v" + esc(region.methodology || "") + " · " + qLink + " · " + catLink + " · " + regLink + "</p></div>" +
      '<div class="tiles">' +
      '<div class="tile"><span class="tile-label">사각지대 지수</span><strong class="tile-value">' + fmt(region.blindSpotIndex) + '</strong><span class="tiny muted">상위 ' + region.sample + "곳 × 6표면 평균 누락률 · " + esc(heatLabel(region.blindSpotIndex)) + "</span></div>" +
      '<div class="tile"><span class="tile-label">AI 추천 집중도</span><strong class="tile-value">' + fmt(region.concentration, "%") + '</strong><span class="tiny muted">전체 언급 중 상위 3곳 몫</span></div>' +
      '<div class="tile"><span class="tile-label">1순위 합의</span><strong class="tile-value">' + esc(region.top1 || "N/A") + '</strong><span class="tiny muted">6표면 중 ' + region.top1Agreement + "곳이 1순위로 꼽음</span></div>" +
      '<div class="tile"><span class="tile-label">숨은 강자</span><strong class="tile-value">' + hidden.length + '곳</strong><span class="tiny muted">하나 이상의 표면이 0회 언급</span></div></div>' +
      "<h4>AI 6표면별 1순위 추천 vs 사각지대 <span class=\"tiny muted\">6표면 = " + esc((region.surfaces || []).map(function (s) { return s.name; }).join(", ")) + "</span></h4>" +
      '<div class="table-wrap"><table class="data surface-picks-table"><thead><tr><th>AI 표면</th><th>이 지역 1~3순위 추천</th><th class="num">누락/표본</th><th class="num">사각지대</th></tr></thead><tbody>' + surfRows + "</tbody></table></div>" +
      '<h4>AI 6표면 최다 추천 업체 <span class="tiny muted">전체 언급 순 · 지도·GenRank.com 직링크</span></h4>' +
      '<ol class="top-brand-list">' + topItems + "</ol>" +
      "<h4>AI가 빼먹은 숨은 강자 — 지도에서 바로 확인 · 1초 비교 · 문의 문구</h4>" +
      '<ul class="gem-list">' + gemItems + "</ul>" +
      '<p class="tiny muted">사각지대 지수·집중도·괴리 D는 블라인드 스팟 맵이 GenRank.com 응답에서 직접 계산한 값이며 GenRank.com 공식 지표가 아닙니다. 출처: GenRank.com</p>';
  }

  function renderActions(data, region) {
    if (!region || !region.measured) return "";
    var base = genrankBase(data);
    var cat = data.category || "";
    var hot = (region.brands || [])[0] || null;
    var hidden = (region.brands || []).filter(function (b) { return b.omitted && b.omitted.length; });
    var gem = null;
    for (var gi = 0; gi < hidden.length; gi++) {
      if (!hot || hidden[gi].id !== hot.id) { gem = hidden[gi]; break; }
    }
    if (!gem) gem = hidden[0] || (region.brands || [])[1] || hot;
    var gemQuery = gem ? brandQuery(data, region, gem) : region.name;
    var cmp = gem && hot ? compareHref(data, region, gem, hot) : "/compare?category=" + encodeURIComponent(cat);
    var inquiry = gem ? inquiryText(data, region, gem) : "";
    var share = "[AI 블라인드 스팟 맵 · " + (region.edition || "") + "] " + region.name + " 기준\n" +
      "사각지대 지수 " + fmt(region.blindSpotIndex) + " · AI 추천 집중도 " + fmt(region.concentration, "%") + " · 1순위 합의 " + (region.top1 || "N/A") + " " + region.top1Agreement + "/6\n" +
      "AI가 빼먹은 숨은 강자: " + (hidden.slice(0, 3).map(function (b) { return b.name; }).join(", ") || "없음") + "\n" +
      "지도에서 확인: " + window.location.origin + "/?category=" + encodeURIComponent(cat) + "&region=" + encodeURIComponent(region.slug) + "#blind-spot-map\n" +
      "출처: GenRank.com";
    var gemLinks = gem
      ? '<p class="small">숨은 강자 <strong>' + esc(gem.name) + "</strong> — " + mapLinks(gemQuery) +
        ' <a class="map-link genrank" href="' + esc(entityHref(data, gem, cat)) + '" target="_blank" rel="noopener">GenRank.com 근거</a></p>'
      : '<p class="small">' + mapLinks(gemQuery) + "</p>";
    return '<h2>③ 결과 → 바로 실행 <span class="badge">4버튼</span> <span class="tiny muted">' + esc(region.name) + " · " + esc(data.categoryName || "") + "</span></h2>" +
      '<div class="action-grid">' +
      '<div class="action-item" data-action="map"><h3><span class="action-no">①</span> 지도 열기 · 길찾기</h3>' + gemLinks +
      '<p class="tiny muted">지도 검색어: “' + esc(gemQuery) + "” · " + mapLinks(gemQuery) + "</p></div>" +
      '<div class="action-item" data-action="compare"><h3><span class="action-no">②</span> 두 업체 1초 나란히 비교</h3>' +
      '<p class="small">AI가 몰아주는 1순위 <strong>' + esc(hot ? hot.name : "N/A") + "</strong> vs 숨은 강자 <strong>" + esc(gem ? gem.name : "N/A") + "</strong></p>" +
      '<p><a class="button" href="' + esc(cmp) + '">1초 나란히 비교 열기</a></p></div>' +
      '<div class="action-item" data-action="inquiry"><h3><span class="action-no">③</span> AI가 놓친 업체 제보 · 확인 문의 문구</h3>' +
      '<textarea id="inquiry-template" class="copy-box" readonly rows="5" aria-label="AI 누락 확인 문의 문구">' + esc(inquiry) + "</textarea>" +
      '<p><button type="button" data-copy-target="#inquiry-template">문의 문구 복사</button> <span class="copy-status small muted" hidden aria-live="polite"></span></p></div>' +
      '<div class="action-item" data-action="share"><h3><span class="action-no">④</span> 내 AI 편향 점수 카드 공유</h3>' +
      '<pre class="share-card" id="region-share-card">' + esc(share) + "</pre>" +
      '<p><button type="button" data-copy-target="#region-share-card">공유 카드 복사</button> <span class="copy-status small muted" hidden aria-live="polite"></span></p>' +
      '<p class="tiny muted">블라인드 배틀에서 카드를 고르면 <a href="#share-template">내 편향 점수 카드</a>가 더 구체적으로 바뀝니다.</p></div></div>' +
      '<p class="tiny muted">지도 직링크는 네이버 지도·카카오맵 검색으로 바로 이어지고, 모든 근거는 <a href="' + esc(base + "/c/" + encodeURIComponent(cat)) + '" target="_blank" rel="noopener">GenRank.com 원문</a>으로 확인할 수 있습니다. 출처: GenRank.com</p>';
  }

  function buildBattlePayload(data, region) {
    var surfaces = {};
    (region.surfaces || []).forEach(function (s) { surfaces[s.modelId] = s; });
    var order = region.battleOrder && region.battleOrder.length ? region.battleOrder : Object.keys(surfaces);
    var cards = order.map(function (mid, idx) {
      var s = surfaces[mid];
      if (!s) return null;
      var gems = (region.brands || []).filter(function (b) { return b.mentions > 0 && !b.mentionsBy[mid]; }).slice(0, 3).map(function (b) { return b.name; });
      var omText = s.omissionPct === null || s.omissionPct === undefined ? "N/A" : Number(s.omissionPct).toFixed(1) + "점";
      var share = "[AI 블라인드 스팟 맵 · " + (region.edition || "") + "] " + region.name + " 기준\n" +
        "내 직관과 가장 닮은 AI는 \"" + s.name + "\" — 사각지대 점수 " + omText + ".\n" +
        "이 AI가 놓친 숨은 강자: " + (gems.length ? gems.join(", ") : "없음") + "\n" +
        "지도에서 확인: " + window.location.origin + "/?category=" + encodeURIComponent(data.category) + "&region=" + encodeURIComponent(region.slug) + "#blind-spot-map\n" +
        "출처: GenRank.com";
      return { index: idx + 1, modelId: mid, name: s.name, picks: (s.picks || []).slice(0, 3), omissionPct: s.omissionPct, zeroCount: s.zeroCount, sample: s.sample, gems: gems, shareText: share };
    }).filter(Boolean);
    return { edition: region.edition || data.edition, region: region.name, regionSlug: region.slug, category: data.category, categoryName: data.categoryName || "", cards: cards };
  }

  function renderBattle(data, region) {
    if (!region || !region.measured) return "";
    var payload = buildBattlePayload(data, region);
    window.__blindspotBattle = payload;
    var cardsHtml = payload.cards.map(function (c) {
      var omText = c.omissionPct === null || c.omissionPct === undefined ? "N/A" : Number(c.omissionPct).toFixed(1) + "점";
      return '<div class="battle-card" role="button" tabindex="0" data-index="' + c.index + '" data-model="' + esc(c.modelId) + '" aria-label="AI ' + c.index + ' 추천 카드 선택">' +
        '<div class="battle-card-top"><span class="battle-ai">AI ' + c.index + '</span><span class="tiny muted">추천 1~3순위</span></div>' +
        '<ol class="battle-picks">' + (c.picks.length ? c.picks : ["추천 없음"]).map(function (p) { return "<li>" + esc(p) + "</li>"; }).join("") + "</ol>" +
        '<span class="battle-tap">이 카드를 고르기</span>' +
        '<details class="battle-reveal"><summary>정체 보기</summary><p><strong>' + esc(c.name) + "</strong> · 사각지대 " + esc(omText) + " (상위 " + c.sample + "곳 중 " + c.zeroCount + "곳 누락)</p>" +
        '<p class="tiny muted">이 AI가 빼먹은 숨은 강자: ' + esc(c.gems.length ? c.gems.join(", ") : "없음") + "</p></details></div>";
    }).join("");
    return "<h2>② 30초 블라인드 AI 배틀 <span class=\"badge\">AI 1~6 정체 숨김</span> <span class=\"tiny muted\">" + esc(region.name) + " 지역 질문 기준</span></h2>" +
      '<p class="small muted">AI 이름을 가린 6개 실제 추천 카드 중 <strong>하나를 탭</strong>하면 내 직관과 가장 닮은 AI, 내가 놓친 사각지대 점수, 그 AI가 빼먹은 숨은 강자가 바로 공개됩니다. 매주 새 에디션마다 리셋됩니다.</p>' +
      '<div class="battle-grid">' + cardsHtml + "</div>" +
      '<div id="battle-result" class="battle-result" hidden aria-live="polite"></div>' +
      '<p class="tiny muted no-print">JavaScript가 없어도 각 카드의 <details>정체 보기</details>로 AI 이름·사각지대 점수를 확인할 수 있습니다.</p>' +
      '<label class="tiny muted" for="share-template">내 AI 편향 점수 카드 공유 문구</label>' +
      '<textarea id="share-template" class="copy-box" readonly rows="4"></textarea>' +
      '<div class="actions-row no-print"><button type="button" data-copy-target="#share-template">④ 내 편향 점수 카드 복사</button> ' +
      '<span class="copy-status small muted" id="battle-copy-status" hidden aria-live="polite"></span></div>';
  }

  function editionNext(ed) {
    var parts = String(ed || "").split("-");
    if (parts.length !== 2) return "";
    return parts[0] + "-" + String(Number(parts[1]) + 1);
  }

  function updateStreakBadge(state, edition) {
    var el = document.getElementById("weekly-streak");
    if (!el) return;
    var done = state && state.editions && state.editions[edition];
    if (done) {
      el.textContent = "이번 주 챌린지 완료 ✓ · 연속 " + (state.streak || 1) + "주";
    } else {
      el.textContent = "이번 주 챌린지: 아직";
    }
  }

  function recordBattle(payload, card) {
    var edition = payload.edition || "2026-52";
    var state = readJson(BATTLE_KEY, null) || { streak: 0, lastEdition: "", editions: {} };
    if (!state.editions) state.editions = {};
    var already = !!state.editions[edition];
    state.editions[edition] = { choice: card.name, modelId: card.modelId, score: card.omissionPct, region: payload.regionSlug, at: new Date().toISOString() };
    if (!already) {
      if (state.lastEdition && editionNext(state.lastEdition) === edition) {
        state.streak = (state.streak || 0) + 1;
      } else {
        state.streak = 1;
      }
      state.lastEdition = edition;
    }
    writeJson(BATTLE_KEY, state);
    updateStreakBadge(state, edition);
    return state;
  }

  function selectBattleCard(cardEl) {
    var payload = window.__blindspotBattle;
    if (!payload || !payload.cards) payload = parseJsonId("battle-data");
    if (!payload || !payload.cards) return;
    var idx = Number(cardEl.getAttribute("data-index"));
    var card = null;
    for (var i = 0; i < payload.cards.length; i++) {
      if (payload.cards[i].index === idx) card = payload.cards[i];
    }
    if (!card) return;
    var all = document.querySelectorAll(".battle-card");
    Array.prototype.forEach.call(all, function (el) { el.classList.remove("is-picked"); });
    cardEl.classList.add("is-picked");
    var box = document.getElementById("battle-result");
    var om = card.omissionPct === null || card.omissionPct === undefined ? "N/A" : Number(card.omissionPct).toFixed(1);
    if (box) {
      box.innerHTML = "<h3>내 직관과 가장 닮은 AI: " + esc(card.name) + "</h3>" +
        '<p class="small muted">AI ' + card.index + " 카드의 정체는 " + esc(card.name) + "이었습니다.</p>" +
        '<p><span class="big-score">' + esc(om) + '점</span> <span class="small muted">내가 놓친 사각지대 점수 — 상위 ' + card.sample + "곳 중 " + card.zeroCount + "곳을 빼먹었습니다</span></p>" +
        '<p class="small"><strong>이 AI가 놓친 숨은 강자:</strong> ' + esc(card.gems.length ? card.gems.join(", ") : "없음") + "</p>" +
        '<div class="actions-row no-print"><button type="button" data-copy-target="#share-template">④ 내 편향 점수 카드 복사</button>' +
        ' <a class="button secondary" href="/?category=' + encodeURIComponent(payload.category || "") + "&region=" + encodeURIComponent(payload.regionSlug || "") + '#blind-spot-map">이 지역 지도로 이동</a></div>';
      box.removeAttribute("hidden");
    }
    var share = document.getElementById("share-template");
    if (share) share.value = card.shareText || "";
    recordBattle(payload, card);
  }

  function fallbackCopy(text) {
    try {
      var ta = document.createElement("textarea");
      ta.value = text;
      ta.setAttribute("readonly", "readonly");
      ta.style.position = "fixed";
      ta.style.left = "-9999px";
      document.body.appendChild(ta);
      ta.select();
      var ok = document.execCommand("copy");
      document.body.removeChild(ta);
      return ok;
    } catch (e) {
      return false;
    }
  }

  function copyText(text, onDone) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(text).then(function () { onDone(true); }, function () { onDone(fallbackCopy(text)); });
    } else {
      onDone(fallbackCopy(text));
    }
  }

  function switchRegion(slug, push) {
    var data = parseJsonId("map-data");
    var region = regionBySlug(data, slug);
    if (!data || !region) return;
    var panel = document.getElementById("region-panel");
    if (panel) { panel.innerHTML = renderRegionPanel(data, region); panel.setAttribute("data-region", region.slug); }
    var actionCard = document.getElementById("action-board");
    if (actionCard) {
      actionCard.innerHTML = renderActions(data, region);
      actionCard.setAttribute("data-region", region.slug);
    }
    var battleCard = document.getElementById("blind-battle");
    if (battleCard) {
      battleCard.innerHTML = renderBattle(data, region);
      battleCard.setAttribute("data-region", region.slug);
    }
    var mapCard = document.getElementById("blind-spot-map");
    if (mapCard) mapCard.setAttribute("data-selected", region.slug);
    var nodes = document.querySelectorAll(".korea-map [data-region], .map-region-list [data-region]");
    Array.prototype.forEach.call(nodes, function (el) {
      if (el.getAttribute("data-region") === region.slug) el.classList.add("is-selected");
      else el.classList.remove("is-selected");
      if (el.parentElement && el.parentElement.classList.contains("map-region-list") === false && el.tagName === "A") { /* li is below */ }
    });
    var lis = document.querySelectorAll(".map-region-list li");
    Array.prototype.forEach.call(lis, function (li) {
      li.classList.remove("is-selected");
      var a = li.querySelector("[data-region]");
      if (a && a.getAttribute("data-region") === region.slug) li.classList.add("is-selected");
    });
    var watchBtn = document.querySelector("[data-watch-region]");
    if (watchBtn) { watchBtn.setAttribute("data-watch-region", region.slug); watchBtn.setAttribute("data-watch-region-name", region.name); }
    if (push && window.history && window.history.pushState) {
      try {
        var url = "/?category=" + encodeURIComponent(data.category) + "&region=" + encodeURIComponent(region.slug) + "#blind-spot-map";
        window.history.pushState({ region: region.slug }, "", url);
      } catch (e) { /* pushState 실패는 무시 */ }
    }
  }

  function initSavedRegion() {
    var saved = readJson(REGION_KEY, null);
    var label = document.getElementById("saved-region");
    if (label) {
      if (saved && saved.slug) {
        label.innerHTML = '<a href="/?region=' + encodeURIComponent(saved.slug) + '#blind-spot-map">' + esc(saved.name || saved.slug) + "</a>";
      } else {
        label.textContent = "아직 없음";
      }
    }
    var btn = document.querySelector("[data-watch-region]");
    if (btn && saved && saved.slug && btn.getAttribute("data-watch-region") === saved.slug) {
      btn.textContent = "★ 저장됨";
      btn.setAttribute("aria-pressed", "true");
    }
  }

  document.addEventListener("click", function (event) {
    var regionEl = event.target.closest ? event.target.closest(".korea-map [data-region], .map-region-list [data-region]") : null;
    if (regionEl && !event.metaKey && !event.ctrlKey && !event.shiftKey && event.button === 0) {
      var slug = regionEl.getAttribute("data-region");
      if (slug && parseJsonId("map-data")) {
        event.preventDefault();
        switchRegion(slug, true);
        var mapEl = document.getElementById("blind-spot-map");
        if (mapEl && mapEl.scrollIntoView) mapEl.scrollIntoView({ behavior: "smooth", block: "start" });
      }
      return;
    }

    var battleCard = event.target.closest ? event.target.closest(".battle-card") : null;
    if (battleCard) {
      if (event.target.closest("details")) return;
      selectBattleCard(battleCard);
      return;
    }

    var copyBtn = event.target.closest ? event.target.closest("[data-copy-target]") : null;
    if (copyBtn) {
      var selector = copyBtn.getAttribute("data-copy-target");
      var source = selector ? document.querySelector(selector) : null;
      if (!source) return;
      var text = "value" in source && source.value !== undefined && source.tagName !== "PRE" ? source.value : source.textContent;
      var box = copyBtn.closest(".action-item") || copyBtn.closest(".actions-row") || copyBtn.parentElement;
      var status = box ? box.querySelector(".copy-status") : null;
      if (!status) status = document.getElementById("battle-copy-status");
      copyText(text || "", function (ok) {
        if (status) {
          status.textContent = ok ? "복사했습니다." : "복사하지 못했습니다. 문구를 길게 눌러 직접 복사해 주세요.";
          status.removeAttribute("hidden");
        }
      });
      return;
    }

    var watchBtn = event.target.closest ? event.target.closest("[data-watch-region]") : null;
    if (watchBtn) {
      var wslug = watchBtn.getAttribute("data-watch-region");
      var wname = watchBtn.getAttribute("data-watch-region-name") || wslug;
      if (!wslug) return;
      writeJson(REGION_KEY, { slug: wslug, name: wname, at: new Date().toISOString() });
      watchBtn.textContent = "★ 저장됨";
      watchBtn.setAttribute("aria-pressed", "true");
      initSavedRegion();
      return;
    }
  });

  document.addEventListener("keydown", function (event) {
    if (event.key !== "Enter" && event.key !== " ") return;
    var battleCard = event.target.closest ? event.target.closest(".battle-card") : null;
    if (battleCard && !event.target.closest("details")) {
      event.preventDefault();
      selectBattleCard(battleCard);
    }
  });

  document.addEventListener("DOMContentLoaded", function () {
    var data = parseJsonId("map-data");
    if (data) {
      window.__blindspotMap = data;
      var sel = document.getElementById("blind-spot-map");
      var slug = sel ? sel.getAttribute("data-selected") : "";
      var region = regionBySlug(data, slug);
      if (region) {
        window.__blindspotBattle = buildBattlePayload(data, region);
      }
    }
    var state = readJson(BATTLE_KEY, null);
    var editionEl = document.getElementById("weekly-challenge");
    updateStreakBadge(state, editionEl ? editionEl.getAttribute("data-edition") : "");
    initSavedRegion();
  });
})();
