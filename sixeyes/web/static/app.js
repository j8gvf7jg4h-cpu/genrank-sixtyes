// 여섯눈 — 대장(localStorage) 저장·목록·주간 재검 한 줄·링크 복사·관심 업체 워치리스트·패스포트 해시 재계산.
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
