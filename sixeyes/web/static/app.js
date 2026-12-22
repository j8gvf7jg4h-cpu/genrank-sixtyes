// 여섯눈 — 대장(localStorage) 저장·목록·주간 재검 한 줄·링크 복사.
// 서버에 개인정보를 보내지 않는다. 이 기기의 브라우저 저장소만 쓴다.
(function () {
  "use strict";

  var STORAGE_KEY = "sixeyes.docket.v1";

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
    }
  });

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

    renderDocket();
  });
})();
