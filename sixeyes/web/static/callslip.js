/* CallSlip v7 — 통화 기록(localStorage) · 재확인(Re-check) · 복사/인쇄
   - 이 파일은 이 브라우저 안에서만 동작한다. 외부 도메인으로 요청하지 않는다.
   - 저장 키: callslip.history.v1 (통화 이력) / callslip.draft.v1 (영수증 체크·메모 초안)
   - 재확인은 같은 출처의 /api/slips/{region}/{job}.json 만 호출한다. */
(function () {
  "use strict";

  var HISTORY_KEY = "callslip.history.v1";
  var DRAFT_KEY = "callslip.draft.v1";
  var MAX_ENTRIES = 60;

  function $(sel, root) { return (root || document).querySelector(sel); }
  function $all(sel, root) { return Array.prototype.slice.call((root || document).querySelectorAll(sel)); }

  function readJson(key, fallback) {
    try {
      var raw = window.localStorage.getItem(key);
      if (!raw) return fallback;
      var parsed = JSON.parse(raw);
      return parsed == null ? fallback : parsed;
    } catch (err) {
      return fallback;
    }
  }
  function writeJson(key, value) {
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
      return true;
    } catch (err) {
      return false;
    }
  }
  function loadHistory() {
    var data = readJson(HISTORY_KEY, []);
    return Array.isArray(data) ? data : [];
  }
  function saveHistory(list) {
    return writeJson(HISTORY_KEY, list.slice(0, MAX_ENTRIES));
  }
  function parseSlipData() {
    var el = document.getElementById("slip-data");
    if (!el) return null;
    try { return JSON.parse(el.textContent || "{}"); } catch (err) { return null; }
  }
  function pad2(n) { return (n < 10 ? "0" : "") + n; }
  function fmtKst(iso) {
    var d = iso ? new Date(iso) : new Date();
    if (isNaN(d.getTime())) return String(iso || "");
    // KST(UTC+9) 표시
    var k = new Date(d.getTime() + 9 * 3600 * 1000);
    return k.getUTCFullYear() + "-" + pad2(k.getUTCMonth() + 1) + "-" + pad2(k.getUTCDate()) + " " +
      pad2(k.getUTCHours()) + ":" + pad2(k.getUTCMinutes()) + " KST";
  }
  function fmtWon(value) {
    if (value === "" || value == null) return "";
    var n = Number(value);
    if (!isFinite(n) || n <= 0) return "";
    return n.toLocaleString("ko-KR") + "원";
  }
  var CALLED_LABEL = { connected: "연결됨", missed: "부재중", callback: "콜백 예약" };
  var MOOD_LABEL = { good: "만족", bad: "불만" };

  function callSummary(entry) {
    var parts = [];
    if (entry.called) parts.push("통화: " + (CALLED_LABEL[entry.called] || entry.called));
    if (entry.mood) parts.push("응대: " + (MOOD_LABEL[entry.mood] || entry.mood));
    var won = fmtWon(entry.quote);
    if (won) parts.push("견적: " + won);
    if (entry.recall) parts.push("재연락 필요");
    return parts.length ? parts.join(" · ") : "통화 결과 메모 없음";
  }

  function setStatus(el, text, ok) {
    if (!el) return;
    el.textContent = text;
    if (ok) { el.classList.add("is-ok"); } else { el.classList.remove("is-ok"); }
  }

  /* ---------- 영수증 페이지 ---------- */
  function formToDraft(slipNo) {
    var draft = { slipNo: slipNo, checks: {}, qMemos: {}, called: "", quote: "", mood: "", recall: false, memo: "" };
    $all("[data-q-check]").forEach(function (cb) { draft.checks[cb.getAttribute("data-q-check")] = !!cb.checked; });
    $all("[data-q-memo]").forEach(function (inp) { draft.qMemos[inp.getAttribute("data-q-memo")] = inp.value || ""; });
    var form = $("[data-call-form]");
    if (form) {
      var called = $('[data-field="called"]', form);
      var quote = $('[data-field="quote"]', form);
      var memo = $('[data-field="memo"]', form);
      var recall = $('[data-field="recall"]', form);
      var mood = $('[data-field="mood"]:checked', form);
      draft.called = called ? called.value : "";
      draft.quote = quote ? quote.value : "";
      draft.memo = memo ? memo.value : "";
      draft.recall = !!(recall && recall.checked);
      draft.mood = mood ? mood.value : "";
    }
    return draft;
  }

  function applyDraft(draft) {
    if (!draft) return;
    $all("[data-q-check]").forEach(function (cb) {
      var k = cb.getAttribute("data-q-check");
      cb.checked = !!(draft.checks && draft.checks[k]);
    });
    $all("[data-q-memo]").forEach(function (inp) {
      var k = inp.getAttribute("data-q-memo");
      inp.value = (draft.qMemos && draft.qMemos[k]) || "";
    });
    var form = $("[data-call-form]");
    if (!form) return;
    var called = $('[data-field="called"]', form);
    var quote = $('[data-field="quote"]', form);
    var memo = $('[data-field="memo"]', form);
    var recall = $('[data-field="recall"]', form);
    if (called) called.value = draft.called || "";
    if (quote) quote.value = draft.quote || "";
    if (memo) memo.value = draft.memo || "";
    if (recall) recall.checked = !!draft.recall;
    $all('input[name="mood"]', form).forEach(function (r) { r.checked = (r.value === draft.mood); });
  }

  function syncQuestionStamps() {
    // v8: 질문 체크박스를 체크하면 카드에 「확인됨」 도장이 찍힌다(CSS .q-item.is-checked .q-stamp).
    $all(".q-item").forEach(function (item) {
      var cb = $(".q-check", item);
      if (!cb) return;
      if (cb.checked) item.classList.add("is-checked");
      else item.classList.remove("is-checked");
    });
  }

  function latestEntryFor(slipNo) {
    var list = loadHistory();
    for (var i = 0; i < list.length; i += 1) {
      if (list[i].slipNo === slipNo) return list[i];
    }
    return null;
  }

  function initSlipPage(payload) {
    var slipNo = payload.slipNo;
    var drafts = readJson(DRAFT_KEY, {});
    if (drafts && drafts[slipNo]) {
      applyDraft(drafts[slipNo]);
    } else {
      var prev = latestEntryFor(slipNo);
      if (prev) applyDraft(prev);
    }
    var status = $("[data-save-status]");
    var form = $("[data-call-form]");
    function persistDraft() {
      var all = readJson(DRAFT_KEY, {});
      if (!all || typeof all !== "object") all = {};
      all[slipNo] = formToDraft(slipNo);
      writeJson(DRAFT_KEY, all);
    }
    if (form) {
      $all("input, select", form).forEach(function (el) { el.addEventListener("change", persistDraft); });
    }
    $all("[data-q-check], [data-q-memo]").forEach(function (el) {
      el.addEventListener("change", persistDraft);
      el.addEventListener("input", persistDraft);
    });
    $all("[data-q-check]").forEach(function (cb) {
      cb.addEventListener("change", syncQuestionStamps);
    });
    syncQuestionStamps();

    var saveBtn = $("[data-save-log]");
    if (saveBtn) {
      saveBtn.addEventListener("click", function () {
        var draft = formToDraft(slipNo);
        var nowIso = new Date().toISOString();
        var biz = payload.business || {};
        var entry = {
          id: slipNo + "|" + nowIso,
          slipNo: slipNo,
          region: payload.region.slug,
          regionName: payload.region.name,
          job: payload.job.key,
          jobLabel: payload.job.label,
          bizName: biz.name || "",
          bizSlug: biz.slug || "",
          edition: payload.edition,
          weekStart: payload.weekStart,
          consensus: biz.consensus,
          totalSurfaces: biz.totalSurfaces,
          meterBlocks: biz.meterBlocks,
          meterLine: biz.meterLine,
          stampCode: (biz.stamp && biz.stamp.code) || "",
          stampLabel: (biz.stamp && biz.stamp.label) || "",
          stampBracket: (biz.stamp && biz.stamp.bracket) || "",
          registryCode: (payload.registry && payload.registry.stampCode) || "",
          registryLabel: (payload.registry && payload.registry.stampLabel) || "",
          registryBracket: (payload.registry && payload.registry.stampBracket) || "",
          registryRegNo: (payload.registry && payload.registry.entry && payload.registry.entry.regNo) || "",
          registryQuery: payload.registryQuery || "",
          registryPhone: (payload.registry && payload.registry.phone) || "",
          savedAt: nowIso,
          called: draft.called,
          quote: draft.quote,
          mood: draft.mood,
          recall: draft.recall,
          memo: draft.memo,
          checks: draft.checks,
          qMemos: draft.qMemos,
          recheck: { state: "idle", text: "" }
        };
        var list = loadHistory();
        list.unshift(entry);
        var ok = saveHistory(list);
        if (!ok) {
          setStatus(status, "저장하지 못했습니다 — 이 브라우저에서 localStorage가 막혀 있을 수 있습니다.", false);
          return;
        }
        setStatus(status, "저장했습니다 — /slips 패드에서 다음 분기 재확인을 할 수 있습니다.", true);
        renderRecentHistory();
      });
    }
    var resetBtn = $("[data-reset-log]");
    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        if (!window.confirm("이 영수증의 체크·메모·통화 기록 입력을 비울까요? (저장된 이력은 /slips에 남습니다)")) return;
        $all("[data-q-check]").forEach(function (cb) { cb.checked = false; });
        $all("[data-q-memo]").forEach(function (inp) { inp.value = ""; });
        syncQuestionStamps();
        if (form) {
          $all("input, select", form).forEach(function (el) {
            if (el.type === "checkbox" || el.type === "radio") el.checked = false;
            else el.value = "";
          });
        }
        var all = readJson(DRAFT_KEY, {});
        if (all && typeof all === "object") { delete all[slipNo]; writeJson(DRAFT_KEY, all); }
        setStatus(status, "입력을 비웠습니다.", true);
      });
    }
  }

  /* ---------- 복사·인쇄 ---------- */
  function copyText(text) {
    if (navigator.clipboard && navigator.clipboard.writeText) {
      return navigator.clipboard.writeText(text);
    }
    return new Promise(function (resolve, reject) {
      try {
        var ta = document.createElement("textarea");
        ta.value = text;
        ta.setAttribute("readonly", "");
        ta.style.position = "fixed";
        ta.style.left = "-9999px";
        document.body.appendChild(ta);
        ta.select();
        var ok = document.execCommand("copy");
        document.body.removeChild(ta);
        if (ok) resolve(); else reject(new Error("copy failed"));
      } catch (err) { reject(err); }
    });
  }

  function bindCopyButtons() {
    $all("[data-copy-slip]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var targetId = btn.getAttribute("data-copy-slip");
        var el = document.getElementById(targetId);
        var text = el ? (el.textContent || "") : "";
        if (!text) return;
        var status = $("[data-save-status]");
        copyText(text).then(function () {
          btn.classList.add("is-copied");
          var old = btn.textContent;
          btn.textContent = "복사됨 ✓";
          setTimeout(function () { btn.classList.remove("is-copied"); btn.textContent = old; }, 1800);
          if (status) setStatus(status, "문구를 복사했습니다 — 업체·현장 단톡방에 붙여 넣으세요.", true);
        }).catch(function () {
          if (status) setStatus(status, "복사가 막혔습니다 — 영수증의 문구를 길게 눌러 직접 복사해 주세요.", false);
        });
      });
    });
  }

  function showCopyToast(text, ok) {
    var toast = $("[data-copy-toast]");
    if (!toast) return;
    toast.textContent = text || "";
    toast.classList.remove("is-ok", "is-err");
    if (text) toast.classList.add(ok ? "is-ok" : "is-err");
  }

  function flashLabel(btn, doneText) {
    var original = btn.getAttribute("data-original-label");
    if (original == null) {
      original = btn.textContent;
      btn.setAttribute("data-original-label", original);
    }
    btn.textContent = doneText || "복사됨 ✓";
    btn.classList.add("is-copied");
    if (btn._copyTimer) window.clearTimeout(btn._copyTimer);
    btn._copyTimer = window.setTimeout(function () {
      btn.textContent = original;
      btn.classList.remove("is-copied");
    }, 1800);
  }

  /* v8.4 — 1탭 공유 카드 + 문의 문구·검색어 복사 (navigator.clipboard.writeText + fallback textarea + 토스트) */
  function bindCopyTargets() {
    $all("[data-copy-target]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var targetId = btn.getAttribute("data-copy-target");
        var el = targetId ? document.getElementById(targetId) : null;
        var text = el ? (el.textContent || "") : "";
        if (!text) return;
        var done = btn.getAttribute("data-copy-done") || "복사했습니다.";
        copyText(text).then(function () {
          flashLabel(btn, "복사됨 ✓");
          showCopyToast(done, true);
        }).catch(function () {
          showCopyToast("복사가 막혔습니다 — 화면의 문구를 길게 눌러 직접 복사해 주세요.", false);
        });
      });
    });
    $all("[data-share-card]").forEach(function (btn) {
      btn.addEventListener("click", function () {
        var targetId = btn.getAttribute("data-share-target") || "share-card-text";
        var el = document.getElementById(targetId);
        var text = el ? (el.textContent || "") : "";
        if (!text) return;
        var done = btn.getAttribute("data-copy-done") || "공유 카드를 복사했습니다 — 카톡에 붙여 넣으세요.";
        copyText(text).then(function () {
          flashLabel(btn, "복사됨 ✓");
          showCopyToast(done, true);
          btn.setAttribute("data-share-state", "copied");
        }).catch(function () {
          showCopyToast("복사가 막혔습니다 — 영수증의 문구를 길게 눌러 직접 복사해 주세요.", false);
        });
      });
    });
  }

  function bindPrintButtons() {
    $all("[data-print]").forEach(function (btn) {
      btn.addEventListener("click", function () { window.print(); });
    });
  }

  /* ---------- 홈 패드: 최근 통화 기록 ---------- */
  function renderRecentHistory() {
    var box = $("[data-history-list]");
    if (!box) return;
    var limit = parseInt(box.getAttribute("data-history-limit") || "3", 10);
    var list = loadHistory();
    box.textContent = "";
    if (!list.length) {
      var p = document.createElement("p");
      p.className = "pad-empty";
      p.textContent = "아직 저장된 통화 기록이 없습니다. 영수증 ③에서 통화 결과를 저장하면 여기와 /slips 패드에 쌓이고, 다음 분기·다음 고장 때 새 AI 답변과 달라졌는지 재확인합니다.";
      box.appendChild(p);
      return;
    }
    var ul = document.createElement("ul");
    ul.className = "cand-list";
    list.slice(0, limit).forEach(function (entry) {
      var li = document.createElement("li");
      var a = document.createElement("a");
      a.className = "cand";
      a.href = "/slip/" + entry.region + "/" + entry.job + "?biz=" + encodeURIComponent(entry.bizSlug || "");
      var rank = document.createElement("span");
      rank.className = "cand-rank mono";
      rank.textContent = "↺";
      var name = document.createElement("span");
      name.className = "cand-name";
      name.textContent = entry.bizName || "(업체)";
      var meter = document.createElement("span");
      meter.className = "cand-meter mono";
      meter.textContent = (entry.regionName || "") + " · " + (entry.jobLabel || "") + " · " + (entry.registryRegNo || "명부 대조") + " · " + fmtKst(entry.savedAt);
      var badge = document.createElement("span");
      badge.className = "mini-stamp is-" + (entry.registryCode || "unverifiable");
      badge.textContent = (entry.recheck && entry.recheck.state === "changed") ? "달라짐!" : (entry.registryLabel || "저장됨");
      a.appendChild(rank); a.appendChild(name); a.appendChild(meter); a.appendChild(badge);
      li.appendChild(a);
      ul.appendChild(li);
    });
    box.appendChild(ul);
  }

  /* ---------- /slips 패드 ---------- */
  function recheckEntry(entry, rowEl) {
    var line = rowEl ? $('[data-f="recheck"]', rowEl) : null;
    if (line) { line.textContent = "현재 AI 답변을 다시 불러오는 중…"; line.setAttribute("data-recheck-state", "idle"); }
    var url = "/api/slips/" + encodeURIComponent(entry.region) + "/" + encodeURIComponent(entry.job) +
      ".json?biz=" + encodeURIComponent(entry.bizSlug || "") +
      (entry.registryQuery && entry.registryQuery !== entry.bizName ? "&bizname=" + encodeURIComponent(entry.registryQuery) : "");
    return window.fetch(url, { headers: { "Accept": "application/json" }, cache: "no-store" })
      .then(function (res) { if (!res.ok) throw new Error("http " + res.status); return res.json(); })
      .then(function (data) {
        var biz = data.business || {};
        var nowC = biz.consensus;
        var nowTotal = biz.totalSurfaces;
        var nowEdition = data.edition;
        var nowLabel = (biz.stamp && biz.stamp.label) || "";
        var changed = (nowEdition !== entry.edition) || (nowC !== entry.consensus);
        var text;
        if (changed) {
          text = "재확인 ! 달라짐 — " + entry.edition + " " + entry.consensus + "/" + entry.totalSurfaces +
            " → " + nowEdition + " " + nowC + "/" + nowTotal + " (" + nowLabel + ") · 영수증 다시 찍기";
        } else {
          text = "재확인 ✓ 변동 없음 — " + nowEdition + " · " + nowC + "/" + nowTotal + " 언급 그대로";
        }
        entry.recheck = { state: changed ? "changed" : "same", text: text, currentConsensus: nowC, currentEdition: nowEdition };
        var list = loadHistory();
        for (var i = 0; i < list.length; i += 1) {
          if (list[i].id === entry.id) { list[i].recheck = entry.recheck; break; }
        }
        saveHistory(list);
        if (line) {
          line.textContent = text;
          line.setAttribute("data-recheck-state", entry.recheck.state);
        }
        return entry.recheck;
      })
      .catch(function () {
        var text = "재확인 실패 — 잠시 후 다시 시도해 주세요. (같은 출처의 확인증 JSON만 읽습니다)";
        entry.recheck = { state: "error", text: text };
        if (line) { line.textContent = text; line.setAttribute("data-recheck-state", "error"); }
        return entry.recheck;
      });
  }

  function fillRow(row, entry) {
    function set(field, text) {
      var el = $('[data-f="' + field + '"]', row);
      if (el) el.textContent = text == null ? "" : String(text);
    }
    set("slipNo", entry.slipNo);
    set("savedAt", fmtKst(entry.savedAt) + " 저장");
    set("bizName", entry.bizName);
    set("regionName", entry.regionName + " ·");
    set("jobLabel", entry.jobLabel);
    set("edition", "[" + entry.edition + "]");
    set("meter", "명부: " + (entry.registryLabel || "대조 불가") + (entry.registryRegNo ? " · " + entry.registryRegNo : "") + (entry.registryPhone ? " · ☎ " + entry.registryPhone : "") + " · AI 언급 " + entry.consensus + "/" + entry.totalSurfaces + " (보조)");
    var stampEl = $('[data-f="stamp"]', row);
    if (stampEl) {
      stampEl.textContent = entry.registryBracket || ("[" + (entry.registryLabel || "") + "]") || entry.stampBracket || ("[" + (entry.stampLabel || "") + "]");
      stampEl.setAttribute("data-code", entry.registryCode || entry.stampCode || "split");
    }
    set("callSummary", callSummary(entry));
    set("memo", entry.memo ? "메모: " + entry.memo : "");
    var link = $('[data-f="slipLink"]', row);
    if (link) link.href = "/slip/" + entry.region + "/" + entry.job + "?biz=" + encodeURIComponent(entry.bizSlug || "");
    var recheck = $('[data-f="recheck"]', row);
    if (recheck) {
      var st = (entry.recheck && entry.recheck.state) || "idle";
      recheck.setAttribute("data-recheck-state", st);
      recheck.textContent = (entry.recheck && entry.recheck.text) ||
        "재확인 전 — ‘지금 재확인’을 누르면 현재 에디션의 같은 지역·항목·업체 AI 언급 수를 다시 계산합니다.";
    }
    row.setAttribute("data-entry-id", entry.id);
    row.setAttribute("data-region", entry.region);
    row.setAttribute("data-job", entry.job);
    row.setAttribute("data-biz", entry.bizSlug || "");
  }

  function bindRowActions(row, entry) {
    var one = $("[data-recheck-one]", row);
    if (one) one.addEventListener("click", function () { recheckEntry(entry, row); });
    var del = $("[data-delete-one]", row);
    if (del) {
      del.addEventListener("click", function () {
        if (!window.confirm(entry.slipNo + " 통화 기록을 이 브라우저에서 삭제할까요?")) return;
        var list = loadHistory().filter(function (e) { return e.id !== entry.id; });
        saveHistory(list);
        if (row.parentNode) row.parentNode.removeChild(row);
        var pad = $("[data-slips-pad]");
        if (pad && !$all("[data-history-row]", pad).length) {
          var empty = $("[data-history-empty]");
          if (empty) empty.hidden = false;
        }
        renderRecentHistory();
      });
    }
  }

  function renderSlipsPage() {
    var pad = $("[data-slips-pad]");
    if (!pad) return;
    var tpl = document.getElementById("history-row-template");
    var list = loadHistory();
    var empty = $("[data-history-empty]");
    $all("[data-history-row]", pad).forEach(function (n) { n.parentNode.removeChild(n); });
    if (empty) empty.hidden = list.length > 0;
    if (!tpl) return;
    list.forEach(function (entry) {
      var frag = tpl.content.cloneNode(true);
      var row = frag.querySelector("[data-history-row]");
      if (!row) return;
      fillRow(row, entry);
      bindRowActions(row, entry);
      pad.appendChild(frag);
    });
  }

  function initSlipsPage() {
    var status = $("[data-save-status]");
    var allBtn = $("[data-recheck-all]");
    if (allBtn) {
      allBtn.addEventListener("click", function () {
        var pad = $("[data-slips-pad]");
        if (!pad) return;
        var list = loadHistory();
        if (!list.length) { setStatus(status, "먼저 영수증에서 통화 기록을 저장해 주세요.", false); return; }
        setStatus(status, "저장된 " + list.length + "건을 현재 AI 답변으로 다시 확인합니다…", true);
        var rows = $all("[data-history-row]", pad);
        var jobs = list.map(function (entry) {
          var row = rows.filter(function (r) { return r.getAttribute("data-entry-id") === entry.id; })[0];
          return recheckEntry(entry, row);
        });
        Promise.all(jobs).then(function (results) {
          var changed = results.filter(function (r) { return r && r.state === "changed"; }).length;
          var failed = results.filter(function (r) { return r && r.state === "error"; }).length;
          var msg = "재확인 완료 — " + results.length + "건" + (changed ? " · 달라짐 " + changed + "건(영수증 다시 찍기)" : " · 달라짐 0건");
          if (failed) msg += " · 실패 " + failed + "건";
          setStatus(status, msg, changed === 0 && failed === 0);
          renderRecentHistory();
        });
      });
    }
    var clearBtn = $("[data-clear-history]");
    if (clearBtn) {
      clearBtn.addEventListener("click", function () {
        if (!window.confirm("이 브라우저에 저장된 통화 이력(callslip.history.v1)을 모두 비울까요? 되돌릴 수 없습니다.")) return;
        saveHistory([]);
        renderSlipsPage();
        var empty = $("[data-history-empty]");
        if (empty) empty.hidden = false;
        setStatus(status, "통화 이력을 비웠습니다.", true);
        renderRecentHistory();
      });
    }
  }

  /* ---------- v8 registry: 지역·업종 드롭다운 즉시 전환 ---------- */
  function bindRegistryForm() {
    var form = $("[data-registry-form]");
    if (!form) return;
    $all("select[data-select]", form).forEach(function (sel) {
      sel.addEventListener("change", function () { form.submit(); });
    });
  }

  /* ---------- v9.0 ?simulate=slow 실제 상태 UI: 1.2초 뒤 "명부 대조 중… 보통 1~3초" 안내 ---------- */
  function initSimulateSlow() {
    var root = $("[data-simulate='slow']");
    if (!root) return;
    var textEl = $("[data-sim-slow-text]", root);
    var skeleton = $("[data-sim-skeleton]", root);
    if (!textEl) return;
    var finalText = textEl.textContent;
    textEl.textContent = "명부 대조 중…";
    if (skeleton) skeleton.hidden = false;
    window.setTimeout(function () {
      textEl.textContent = finalText || "명부 대조 중… 보통 1~3초 걸립니다";
      if (skeleton) skeleton.hidden = true;
    }, 1200);
  }

  /* ---------- v10.0 가상 두꺼비집(분전함) 차단기 체험 ---------- */
  var BREAKER_MUTE_KEY = "callslip.breaker.muted.v1";
  /* v11.0 — 결과 확인 뒤 다음 행동 3가지 저장 키(localStorage 전용, 외부 전송 없음) */
  var COMPARE_KEY = "callslip.compare.v1";
  var CALLCHECK_KEY = "callslip.callcheck.v1";
  var SNAPSHOT_KEY = "callslip.snapshot.v1";
  var COMPARE_MAX = 4;
  var brkAudio = { ctx: null, muted: false };

  function loadBreakerMuted() {
    try { return window.localStorage.getItem(BREAKER_MUTE_KEY) === "1"; } catch (err) { return false; }
  }
  function saveBreakerMuted(muted) {
    try { window.localStorage.setItem(BREAKER_MUTE_KEY, muted ? "1" : "0"); } catch (err) {}
  }
  function breakerAudioCtx() {
    var AC = window.AudioContext || window.webkitAudioContext;
    if (!AC) return null;
    if (!brkAudio.ctx) {
      try { brkAudio.ctx = new AC(); } catch (err) { brkAudio.ctx = null; return null; }
    }
    if (brkAudio.ctx.state === "suspended") {
      try { brkAudio.ctx.resume(); } catch (err) {}
    }
    return brkAudio.ctx;
  }
  /* Web Audio 합성 '틱!' — 외부 오디오 파일 0 · 사용자 클릭 뒤에만 재생 */
  function playBreakerTick(kind) {
    if (brkAudio.muted) return;
    var ctx = breakerAudioCtx();
    if (!ctx) return;
    try {
      var now = ctx.currentTime;
      var cfg = kind === "trip"
        ? { type: "square", f0: 150, f1: 55, dur: 0.16, vol: 0.24 }
        : (kind === "main"
          ? { type: "square", f0: 240, f1: 80, dur: 0.11, vol: 0.2 }
          : { type: "square", f0: 560, f1: 300, dur: 0.045, vol: 0.08 });
      var osc = ctx.createOscillator();
      var gain = ctx.createGain();
      osc.type = cfg.type;
      osc.frequency.setValueAtTime(cfg.f0, now);
      if (osc.frequency.exponentialRampToValueAtTime) {
        osc.frequency.exponentialRampToValueAtTime(Math.max(cfg.f1, 1), now + cfg.dur);
      }
      gain.gain.setValueAtTime(cfg.vol, now);
      if (gain.gain.exponentialRampToValueAtTime) {
        gain.gain.exponentialRampToValueAtTime(0.0001, now + cfg.dur);
      }
      osc.connect(gain);
      gain.connect(ctx.destination);
      osc.start(now);
      osc.stop(now + cfg.dur + 0.02);
    } catch (err) { /* 오디오가 막힌 브라우저에서도 체험은 그대로 동작 */ }
  }

  function initBreaker() {
    var root = document.querySelector("[data-breaker-root]");
    if (!root) return;
    var data = null;
    var dataEl = document.getElementById("cs-breaker-data");
    if (dataEl) {
      try { data = JSON.parse(dataEl.textContent || "{}"); } catch (err) { data = null; }
    }
    if (!data || !data.available) return;
    var items = [];
    (data.regions || []).forEach(function (reg) {
      (reg.items || []).forEach(function (it) { items[it.idx] = it; });
    });
    var nextApi = null;
    var slots = $all("[data-breaker-item]", root);
    var mainBtn = $("[data-breaker-main]", root);
    var mainState = $("[data-breaker-main-state]", root);
    var muteBtn = $("[data-breaker-mute]", root);
    var hintEl = $("[data-breaker-hint]", root);
    var resultEl = $("[data-breaker-result]", root);
    var ratioEl = $("[data-breaker-ratio]", root);
    var subEl = $("[data-breaker-sub]", root);
    var sublineEl = $("[data-breaker-subline]", root);
    var cardEl = $("[data-breaker-card]", root);
    var tabs = $all("[data-breaker-city]", root);
    var rows = $all("[data-breaker-row]", root);
    var timers = [];
    var state = "idle";
    var view = "all";
    var defaultHint = hintEl ? hintEl.textContent : "";
    var defaultHintHtml = defaultHint;

    brkAudio.muted = loadBreakerMuted();
    syncMuteUi();

    function fmtPct(v) {
      return (typeof v === "number" && isFinite(v)) ? v.toFixed(1) + "%" : "—";
    }
    function regionOf(slug) {
      var found = null;
      (data.regions || []).forEach(function (r) { if (r.slug === slug) found = r; });
      return found;
    }
    function syncMuteUi() {
      if (!muteBtn) return;
      muteBtn.setAttribute("aria-pressed", brkAudio.muted ? "true" : "false");
      muteBtn.textContent = brkAudio.muted ? "음소거됨" : "소리 켜짐";
      muteBtn.setAttribute("aria-label", brkAudio.muted ? "틱 효과음 음소거됨 — 누르면 소리 켜기" : "틱 효과음 소리 켜짐 — 누르면 음소거");
    }
    function slotAria(item, st) {
      var base = item ? (item.shortName + " " + item.rank + "번 칸 " + item.name + " — ") : "";
      if (st === "off") return base + "차단기 내림. 메인 스위치를 올리면 결과가 표시됩니다";
      if (st === "on") return base + "차단기 켜짐";
      if (st === "confirmed") return base + data.confirmedLabel;
      if (st === "tripped") return base + data.unconfirmedLabel + ". 눌러서 근거 보기";
      return base;
    }
    function setSlot(slot, st) {
      slot.setAttribute("data-state", st);
      var tag = $("[data-breaker-tag]", slot);
      var item = items[parseInt(slot.getAttribute("data-brk-idx"), 10)];
      if (tag) {
        if (st === "off") tag.textContent = item ? String(item.rank) : "";
        else if (st === "on") tag.textContent = "ON";
        else if (st === "confirmed") tag.textContent = "확인";
        else if (st === "tripped") tag.textContent = "틱!";
      }
      slot.setAttribute("aria-pressed", (st === "on" || st === "confirmed") ? "true" : "false");
      slot.setAttribute("aria-label", slotAria(item, st));
    }
    function clearTimers() {
      timers.forEach(function (t) { window.clearTimeout(t); });
      timers = [];
    }
    function setBig(ratio, sub, label, subline) {
      if (ratioEl) ratioEl.textContent = ratio;
      if (subEl) subEl.textContent = sub;
      if (resultEl) resultEl.setAttribute("data-breaker-label", label || "");
      if (sublineEl) sublineEl.textContent = subline || "";
      if (hintEl) hintEl.hidden = true;
    }
    function updateBigForView() {
      var reg = view === "all" ? null : regionOf(view);
      if (reg) {
        setBig(reg.ratioText, "(" + reg.unconfirmedCount + "/" + reg.aiCount + " · " + fmtPct(reg.unconfirmedPct) + ")",
          reg.ratioLabel,
          reg.shortName + " " + reg.aiCount + "곳 — 명부 확인 " + reg.confirmedCount + "곳 · " + data.unconfirmedLabel + " " + reg.unconfirmedCount + "곳");
      } else {
        setBig(data.ratioText, "(" + data.unconfirmedCount + "/" + data.totalCount + " · " + fmtPct(data.unconfirmedPct) + ")",
          data.ratioLabel,
          "틱! " + data.unconfirmedCount + "칸이 떨어졌습니다 · 떨어진 칸을 눌러 근거를 보세요");
      }
    }
    function resetAll() {
      clearTimers();
      state = "idle";
      root.setAttribute("data-state", "idle");
      slots.forEach(function (s) { setSlot(s, "off"); s.setAttribute("aria-expanded", "false"); });
      if (hintEl) hintEl.hidden = false;
      if (resultEl) resultEl.hidden = true;
      if (sublineEl) { sublineEl.hidden = true; sublineEl.textContent = ""; }
      if (cardEl) cardEl.hidden = true;
      if (mainBtn) {
        mainBtn.setAttribute("aria-pressed", "false");
        mainBtn.setAttribute("aria-label", "메인 차단기 스위치 올리기");
      }
      if (mainState) mainState.textContent = "OFF";
    }
    function runSequence() {
      clearTimers();
      state = "running";
      root.setAttribute("data-state", "running");
      if (mainBtn) {
        mainBtn.setAttribute("aria-pressed", "true");
        mainBtn.setAttribute("aria-label", "메인 차단기 스위치 내려서 리셋");
      }
      if (mainState) mainState.textContent = "ON";
      if (hintEl) hintEl.hidden = true;
      if (resultEl) resultEl.hidden = true;
      if (sublineEl) sublineEl.hidden = true;
      if (cardEl) cardEl.hidden = true;
      playBreakerTick("main");
      var step = 60;
      slots.forEach(function (s, i) {
        timers.push(window.setTimeout(function () {
          setSlot(s, "on");
          playBreakerTick("tick");
        }, 80 + i * step));
      });
      var tripStart = 80 + slots.length * step + 240;
      var tripped = slots.filter(function (s) { return s.getAttribute("data-brk-tripped") === "1"; });
      tripped.forEach(function (s, j) {
        timers.push(window.setTimeout(function () {
          setSlot(s, "tripped");
          playBreakerTick("trip");
        }, tripStart + j * 110));
      });
      var finish = tripStart + tripped.length * 110 + 160;
      timers.push(window.setTimeout(function () {
        slots.forEach(function (s) {
          if (s.getAttribute("data-brk-tripped") !== "1") setSlot(s, "confirmed");
        });
        state = "tripped";
        root.setAttribute("data-state", "tripped");
        if (resultEl) resultEl.hidden = false;
        if (sublineEl) sublineEl.hidden = false;
        updateBigForView();
      }, finish));
    }

    function el(tag, cls, text) {
      var node = document.createElement(tag);
      if (cls) node.className = cls;
      if (text != null) node.textContent = text;
      return node;
    }
    function openCard(item, slot) {
      if (!cardEl) return;
      var stamp = $("[data-card-stamp]", cardEl);
      var nameEl = $("[data-card-name]", cardEl);
      var metaEl = $("[data-card-meta]", cardEl);
      var reasonLabel = $("[data-card-reason-label]", cardEl);
      var reasonEl = $("[data-card-reason]", cardEl);
      var linksEl = $("[data-card-links]", cardEl);
      var qEl = $("[data-card-question]", cardEl);
      if (stamp) {
        stamp.textContent = item.confirmed ? data.confirmedLabel : data.unconfirmedLabel;
        stamp.setAttribute("data-confirmed", item.confirmed ? "1" : "0");
      }
      // v11.0 — 근거 카드 최상단: 업체별 개별 페이지(/b/) · GenRank(/e/) 직링크
      var localLink = $("[data-card-local-link]", cardEl);
      if (localLink) {
        if (item.localUrl) {
          localLink.hidden = false;
          localLink.setAttribute("href", item.localUrl);
          localLink.setAttribute("data-href", item.localUrl);
        } else { localLink.hidden = true; }
      }
      var eLink = $("[data-card-e-link]", cardEl);
      if (eLink) {
        if (item.entityUrl) {
          eLink.hidden = false;
          eLink.setAttribute("href", item.entityUrl);
          eLink.setAttribute("data-href", item.entityUrl);
        } else { eLink.hidden = true; }
      }
      if (nameEl) nameEl.textContent = item.name;
      if (metaEl) {
        metaEl.textContent = item.regionName + " · " + (item.rawStampLabel || item.stampLabel)
          + (item.regNo ? " · 등록번호 " + item.regNo : "") + (item.asOf ? " · 기준일 " + item.asOf : "");
      }
      if (reasonLabel) reasonLabel.textContent = item.confirmed ? "명부 확인 근거" : "명부 미확인 근거";
      if (reasonEl) {
        while (reasonEl.firstChild) reasonEl.removeChild(reasonEl.firstChild);
        reasonEl.appendChild(el("span", null, item.reason));
        if (item.confirmed && item.matchBasis) reasonEl.appendChild(el("span", null, " (" + item.matchBasis + ")"));
        if (item.confirmed && item.address) reasonEl.appendChild(el("span", null, " 소재지: " + item.address));
        if (item.candidates && item.candidates.length) {
          var ul = el("ul", "brk-card-cands");
          item.candidates.forEach(function (c) {
            ul.appendChild(el("li", null, "타 지역 동일 상호 후보: " + (c.name || "") + (c.regNo ? " · " + c.regNo : "") + (c.address ? " · " + c.address : "")));
          });
          reasonEl.appendChild(ul);
        }
      }
      if (linksEl) {
        while (linksEl.firstChild) linksEl.removeChild(linksEl.firstChild);
        if (item.entityUrl) {
          var a1 = el("a", "brk-card-link", "GenRank /e/ 원문 ↗");
          a1.setAttribute("href", item.entityUrl);
          a1.setAttribute("target", "_blank");
          a1.setAttribute("rel", "noopener");
          a1.setAttribute("data-card-link", "genrank");
          linksEl.appendChild(a1);
        }
        var a2 = el("a", "brk-card-link", item.officialLabel || "data.go.kr 등록 명부 ↗");
        a2.setAttribute("href", item.officialUrl);
        a2.setAttribute("target", "_blank");
        a2.setAttribute("rel", "noopener");
        a2.setAttribute("data-card-link", "data-go-kr");
        linksEl.appendChild(a2);
      }
      if (qEl) {
        while (qEl.firstChild) qEl.removeChild(qEl.firstChild);
        qEl.appendChild(el("span", "brk-card-qtext", item.inquiryText));
        var copyBtn = el("button", "brk-card-copy", "전화 첫 질문 복사");
        copyBtn.setAttribute("type", "button");
        copyBtn.setAttribute("data-card-copy", "1");
        copyBtn.addEventListener("click", function () {
          copyText(item.inquiryText).then(function () {
            copyBtn.textContent = "복사됨 ✓";
            window.setTimeout(function () { copyBtn.textContent = "전화 첫 질문 복사"; }, 1800);
          }).catch(function () {
            copyBtn.textContent = "복사 실패 — 길게 눌러 복사";
          });
        });
        qEl.appendChild(copyBtn);
      }
      cardEl.hidden = false;
      cardEl.setAttribute("data-brk-idx", String(item.idx));
      cardEl.setAttribute("data-card-confirmed", item.confirmed ? "1" : "0");
      if (nextApi && nextApi.syncCard) nextApi.syncCard();
      slots.forEach(function (s) { s.setAttribute("aria-expanded", s === slot ? "true" : "false"); });
      try { cardEl.focus({ preventScroll: true }); } catch (err) { try { cardEl.focus(); } catch (err2) {} }
      try { if (cardEl.scrollIntoView) cardEl.scrollIntoView({ block: "nearest" }); } catch (err3) {}
    }
    function applyView(nextView) {
      view = nextView || "all";
      root.setAttribute("data-view", view);
      tabs.forEach(function (t) {
        t.setAttribute("aria-selected", t.getAttribute("data-breaker-city") === view ? "true" : "false");
      });
      rows.forEach(function (r) {
        var on = view !== "all" && r.getAttribute("data-breaker-row") === view;
        if (on) r.classList.add("is-active"); else r.classList.remove("is-active");
      });
      if (state === "tripped") updateBigForView();
      else if (hintEl) {
        var reg = view === "all" ? null : regionOf(view);
        hintEl.textContent = reg
          ? (reg.shortName + " " + reg.aiCount + "곳 — 메인 스위치를 올려 확인")
          : defaultHintHtml;
      }
      if (cardEl) cardEl.hidden = true;
    }

    slots.forEach(function (slot) {
      slot.setAttribute("aria-expanded", "false");
      slot.addEventListener("click", function () {
        if (state !== "tripped") return;
        var idx = parseInt(slot.getAttribute("data-brk-idx"), 10);
        var item = items[idx];
        if (item) openCard(item, slot);
      });
    });
    tabs.forEach(function (tab) {
      tab.addEventListener("click", function () {
        applyView(tab.getAttribute("data-breaker-city") || "all");
      });
    });
    if (mainBtn) {
      mainBtn.addEventListener("click", function () {
        if (state === "running") return;
        if (state === "tripped") { resetAll(); return; }
        runSequence();
      });
    }
    if (muteBtn) {
      muteBtn.addEventListener("click", function () {
        brkAudio.muted = !brkAudio.muted;
        saveBreakerMuted(brkAudio.muted);
        syncMuteUi();
        if (!brkAudio.muted) playBreakerTick("tick");
      });
    }
    var closeBtn = $("[data-breaker-card-close]", root);
    if (closeBtn) {
      closeBtn.addEventListener("click", function () {
        if (cardEl) cardEl.hidden = true;
        slots.forEach(function (s) { s.setAttribute("aria-expanded", "false"); });
      });
    }
    nextApi = initBreakerNext(root, data, items);
  }

  /* ---------- v11.0 — 차단기 결과 뒤 다음 행동 3가지 ----------
     ① 업체 비교함(localStorage · 최대 4곳) ② 전화 확인 체크리스트(localStorage)
     ③ 다음 주 변화 알림 — 측정 주 스냅샷(localStorage) · /api/recheck.ics · /api/changes.xml */
  function initBreakerNext(root, data, items) {
    var byIdx = {};
    (data.regions || []).forEach(function (reg) {
      (reg.items || []).forEach(function (it) { it._city = reg.shortName; byIdx[it.idx] = it; });
    });

    /* ① 비교함 */
    var compare = readJson(COMPARE_KEY, []);
    if (!Array.isArray(compare)) compare = [];
    compare = compare.filter(function (v) { return typeof v === "number" && byIdx[v]; }).slice(0, COMPARE_MAX);
    var countEl = $("[data-compare-count]", root);
    var chipsEl = $("[data-compare-chips]", root);
    var panelEl = $("[data-compare-panel]", root);
    var openBtn = $("[data-compare-open]", root);
    var copyBtn = $("[data-compare-copy]", root);
    var clearBtn = $("[data-compare-clear]", root);
    var statusEl = $("[data-compare-status]", root);
    var cardEl2 = $("[data-breaker-card]", root);
    var cardAddBtn = $("[data-card-compare-add]", root);
    var addBtns = $all("[data-compare-add]", root);

    function has(idx) { return compare.indexOf(idx) !== -1; }
    function setCompareStatus(msg, ok) { if (statusEl) { statusEl.textContent = msg || ""; statusEl.classList.toggle("is-ok", !!ok); } }
    function cardIdx() { return cardEl2 && !cardEl2.hidden ? parseInt(cardEl2.getAttribute("data-brk-idx") || "-1", 10) : -1; }
    function syncCard() {
      if (!cardAddBtn) return;
      var i = cardIdx();
      if (i < 0 || !byIdx[i]) { cardAddBtn.disabled = true; return; }
      cardAddBtn.disabled = false;
      cardAddBtn.setAttribute("aria-pressed", has(i) ? "true" : "false");
      cardAddBtn.textContent = has(i) ? "비교함에서 빼기" : "비교함 담기";
    }
    function compareText() {
      var lines = ["[CallSlip 업체 비교] 측정 주 " + data.edition + " · GenRank.com × data.go.kr 전기공사업 등록 명부"];
      compare.forEach(function (idx, i) {
        var it = byIdx[idx];
        lines.push((i + 1) + ". " + it.shortName + " " + it.rank + "위 " + it.name + " — " + it.stampLabel +
          (it.regNo ? " · 등록번호 " + it.regNo : " · 등록번호 미확인") + " · 기준일 " + (it.asOf || "-"));
        lines.push("   근거: " + it.reason);
        if (it.localUrl) lines.push("   상세: " + it.localUrl);
        if (it.entityUrl) lines.push("   GenRank: " + it.entityUrl);
      });
      lines.push("확인 기준: " + (data.checkBasis || ""));
      lines.push(data.safeNotice + " · 출처 " + data.sourceLine);
      return lines.join("\n");
    }
    function renderComparePanel() {
      if (!panelEl) return;
      while (panelEl.firstChild) panelEl.removeChild(panelEl.firstChild);
      if (!compare.length) { panelEl.hidden = true; return; }
      var head = document.createElement("p");
      head.className = "brk-cmp-head mono";
      head.textContent = "측정 주 " + data.edition + " · " + compare.length + "곳 나란히 비교";
      panelEl.appendChild(head);
      compare.forEach(function (idx) {
        var it = byIdx[idx];
        var card = document.createElement("article");
        card.className = "brk-cmp-card";
        card.setAttribute("data-compare-card", String(idx));
        var h = document.createElement("h4");
        h.className = "brk-cmp-name";
        h.textContent = it.shortName + " " + it.rank + "위 · " + it.name;
        card.appendChild(h);
        var st = document.createElement("p");
        st.className = "brk-cmp-stamp" + (it.confirmed ? "" : " is-red");
        st.textContent = it.stampLabel + (it.regNo ? " · 등록번호 " + it.regNo : " · 등록번호 미확인") + " · 기준일 " + (it.asOf || "-");
        card.appendChild(st);
        var rs = document.createElement("p");
        rs.className = "brk-cmp-reason";
        rs.textContent = it.reason;
        card.appendChild(rs);
        var links = document.createElement("p");
        links.className = "brk-cmp-links";
        if (it.localUrl) {
          var a = document.createElement("a");
          a.className = "brk-cmp-link";
          a.setAttribute("href", it.localUrl);
          a.textContent = "상세 페이지 →";
          links.appendChild(a);
        }
        if (it.entityUrl) {
          var a2 = document.createElement("a");
          a2.className = "brk-cmp-link";
          a2.setAttribute("href", it.entityUrl);
          a2.setAttribute("target", "_blank");
          a2.setAttribute("rel", "noopener");
          a2.textContent = "GenRank /e/ ↗";
          links.appendChild(a2);
        }
        card.appendChild(links);
        panelEl.appendChild(card);
      });
    }
    function renderCompare() {
      if (countEl) countEl.textContent = String(compare.length);
      addBtns.forEach(function (b) {
        var idx = parseInt(b.getAttribute("data-compare-add"), 10);
        var on = has(idx);
        b.setAttribute("aria-pressed", on ? "true" : "false");
        if (b.classList.contains("brk-idx-add")) b.textContent = on ? "비교함에서 빼기" : "비교함 담기";
      });
      if (chipsEl) {
        while (chipsEl.firstChild) chipsEl.removeChild(chipsEl.firstChild);
        if (!compare.length) {
          var empty = document.createElement("li");
          empty.className = "brk-compare-empty";
          empty.setAttribute("data-compare-empty", "");
          empty.textContent = "아직 담은 업체가 없습니다 — 아래 24곳 목록에서 「비교함 담기」를 누르세요.";
          chipsEl.appendChild(empty);
        } else {
          compare.forEach(function (idx) {
            var it = byIdx[idx];
            var li = document.createElement("li");
            li.className = "brk-compare-chip";
            var span = document.createElement("span");
            span.textContent = it.shortName + " " + it.rank + "위 " + it.name;
            var rm = document.createElement("button");
            rm.type = "button";
            rm.className = "brk-chip-remove";
            rm.setAttribute("data-compare-remove", String(idx));
            rm.setAttribute("aria-label", it.name + " 비교함에서 빼기");
            rm.textContent = "빼기";
            rm.addEventListener("click", function () { toggleCompare(idx); });
            li.appendChild(span);
            li.appendChild(rm);
            chipsEl.appendChild(li);
          });
        }
      }
      if (openBtn) openBtn.disabled = compare.length === 0;
      if (copyBtn) copyBtn.disabled = compare.length === 0;
      if (clearBtn) clearBtn.disabled = compare.length === 0;
      if (panelEl && !panelEl.hidden) renderComparePanel();
    }
    function toggleCompare(idx) {
      if (isNaN(idx) || !byIdx[idx]) return;
      var i = compare.indexOf(idx);
      if (i >= 0) {
        compare.splice(i, 1);
        setCompareStatus(byIdx[idx].name + "을(를) 비교함에서 뺐습니다.", true);
      } else if (compare.length >= COMPARE_MAX) {
        setCompareStatus("비교함은 최대 " + COMPARE_MAX + "곳까지 담을 수 있습니다.", false);
        return;
      } else {
        compare.push(idx);
        setCompareStatus(byIdx[idx].name + "을(를) 비교함에 담았습니다.", true);
      }
      writeJson(COMPARE_KEY, compare);
      renderCompare();
      syncCard();
    }
    addBtns.forEach(function (b) {
      b.addEventListener("click", function () { toggleCompare(parseInt(b.getAttribute("data-compare-add"), 10)); });
    });
    if (cardAddBtn) cardAddBtn.addEventListener("click", function () { toggleCompare(cardIdx()); });
    if (openBtn) openBtn.addEventListener("click", function () {
      if (!panelEl) return;
      panelEl.hidden = !panelEl.hidden;
      openBtn.setAttribute("aria-expanded", panelEl.hidden ? "false" : "true");
      openBtn.textContent = panelEl.hidden ? "비교표 열기" : "비교표 닫기";
      if (!panelEl.hidden) renderComparePanel();
    });
    if (copyBtn) copyBtn.addEventListener("click", function () {
      if (!compare.length) return;
      copyText(compareText()).then(function () {
        setCompareStatus("비교 결과를 복사했습니다 — 메모·단톡방에 붙여 넣으세요.", true);
      }).catch(function () {
        setCompareStatus("복사가 막혔습니다 — 비교표를 길게 눌러 직접 복사해 주세요.", false);
      });
    });
    if (clearBtn) clearBtn.addEventListener("click", function () {
      compare = [];
      writeJson(COMPARE_KEY, compare);
      if (panelEl) { panelEl.hidden = true; while (panelEl.firstChild) panelEl.removeChild(panelEl.firstChild); }
      if (openBtn) { openBtn.setAttribute("aria-expanded", "false"); openBtn.textContent = "비교표 열기"; }
      setCompareStatus("비교함을 비웠습니다.", true);
      renderCompare();
      syncCard();
    });

    /* ② 전화 확인 체크리스트 */
    var boxes = $all("[data-callcheck]", root);
    var ckState = $("[data-callcheck-state]", root);
    var ckMsg = $("[data-callcheck-msg]", root);
    var ck = readJson(CALLCHECK_KEY, {});
    if (!ck || typeof ck !== "object") ck = {};
    function syncChecklist() {
      var done = 0;
      boxes.forEach(function (b) {
        var key = b.getAttribute("data-callcheck");
        b.checked = !!ck[key];
        if (b.checked) done += 1;
      });
      if (ckState) ckState.textContent = done + "/" + boxes.length;
      if (ckMsg && boxes.length && done === boxes.length) ckMsg.textContent = boxes.length + "항목 모두 확인 — 전화 전 준비 완료";
    }
    function checklistText() {
      var lines = ["[CallSlip 전화 확인 체크리스트] 측정 주 " + data.edition + " · GenRank.com × data.go.kr 전기공사업 등록 명부"];
      boxes.forEach(function (b) {
        lines.push((b.checked ? "[x] " : "[ ] ") + (b.parentElement ? (b.parentElement.textContent || "").trim() : b.getAttribute("data-callcheck")));
      });
      lines.push("전화 첫 질문: " + (data.phoneFirstLine || ""));
      lines.push("확인 기준: " + (data.checkBasis || ""));
      lines.push(data.safeNotice + " · 출처 " + data.sourceLine);
      return lines.join("\n");
    }
    boxes.forEach(function (b) {
      b.addEventListener("change", function () {
        ck[b.getAttribute("data-callcheck")] = !!b.checked;
        writeJson(CALLCHECK_KEY, ck);
        if (ckMsg) ckMsg.textContent = "";
        syncChecklist();
      });
    });
    var ckCopy = $("[data-callcheck-copy]", root);
    if (ckCopy) ckCopy.addEventListener("click", function () {
      copyText(checklistText()).then(function () {
        flashLabel(ckCopy, "복사됨 ✓");
        if (ckMsg) ckMsg.textContent = "체크리스트를 복사했습니다.";
      }).catch(function () { if (ckMsg) ckMsg.textContent = "복사가 막혔습니다 — 항목을 길게 눌러 직접 복사해 주세요."; });
    });
    var ckPrint = $("[data-callcheck-print]", root);
    if (ckPrint) ckPrint.addEventListener("click", function () { window.print(); });
    var ckReset = $("[data-callcheck-reset]", root);
    if (ckReset) ckReset.addEventListener("click", function () {
      ck = {};
      writeJson(CALLCHECK_KEY, ck);
      if (ckMsg) ckMsg.textContent = "체크리스트를 초기화했습니다.";
      syncChecklist();
    });

    /* ③ 다음 주 변화 알림 — 측정 주 스냅샷(localStorage) */
    var snapBtn = $("[data-snapshot-save]", root);
    var snapState = $("[data-snapshot-state]", root);
    var snap = readJson(SNAPSHOT_KEY, null);
    function statusesNow() {
      var o = {};
      Object.keys(byIdx).forEach(function (k) { o[k] = byIdx[k].stampCode; });
      return o;
    }
    function renderSnapshotState() {
      if (!snapState) return;
      if (!snap || !snap.edition) { snapState.hidden = true; return; }
      snapState.hidden = false;
      var prev = snap.statuses || {};
      var changed = [];
      Object.keys(byIdx).forEach(function (k) {
        var it = byIdx[k];
        if (prev[k] && prev[k] !== it.stampCode) {
          changed.push(it.name + " (" + (prev[k] === "confirmed" ? "등록 확인" : "명부 미확인") + " → " + (it.stampCode === "confirmed" ? "등록 확인" : "명부 미확인") + ")");
        }
      });
      var when = snap.savedAt ? fmtKst(snap.savedAt) : "";
      if (snap.edition === data.edition) {
        snapState.classList.remove("is-ok");
        snapState.textContent = "이 기기에 저장된 " + snap.edition + " 상태가 있습니다" + (when ? " (" + when + " 저장)" : "") + " — 내일 다시 열어 바뀐 곳을 확인하세요.";
      } else if (changed.length) {
        snapState.classList.add("is-ok");
        snapState.textContent = "지난 저장(" + snap.edition + ") 이후 바뀐 곳 " + changed.length + "곳: " + changed.join(", ");
      } else {
        snapState.classList.add("is-ok");
        snapState.textContent = "지난 저장(" + snap.edition + ") 이후 24곳 명부 확인 상태가 그대로입니다.";
      }
    }
    if (snapBtn) snapBtn.addEventListener("click", function () {
      snap = { edition: data.edition, savedAt: new Date().toISOString(), statuses: statusesNow() };
      var okSaved = writeJson(SNAPSHOT_KEY, snap);
      if (snapState) {
        snapState.hidden = false;
        snapState.classList.toggle("is-ok", okSaved);
        snapState.textContent = okSaved
          ? data.edition + " 상태 24곳을 이 기기에 저장했습니다 — 다음 방문 때 바뀐 곳을 보여 줍니다."
          : "이 브라우저에서는 저장(localStorage)이 막혀 있습니다.";
      }
      flashLabel(snapBtn, okSaved ? "저장됨 ✓" : "저장 실패");
    });

    renderCompare();
    syncChecklist();
    renderSnapshotState();
    return { syncCard: syncCard };
  }


  /* ---------- v12.0 「AI 추천 정전: 출처 플러그를 뽑아보세요」 ----------
     서버가 계산한 스냅샷 JSON(#cs-outage-data)을 읽어, 같은 식을 브라우저에서 다시 센다.
     - 플러그(출처 도메인)를 뽑으면 그 출처를 인용한 답이 빠진다.
     - 그 업체를 부른 답이 모두 빠지면 전구가 꺼진다(이번 주 답변 0회 전구는 처음부터 꺼짐).
     - 다시 누르면 복구. 카운터·도시별 상태·플러그 라벨이 즉시 갱신된다. 서버 호출 0회. */
  function initOutage() {
    var root = document.querySelector("[data-outage-root]");
    if (!root) return;
    var dataEl = document.getElementById("cs-outage-data");
    if (!dataEl) return;
    var data = null;
    try { data = JSON.parse(dataEl.textContent || "{}"); } catch (err) { return; }
    if (!data || !data.bulbs || !data.answers || !data.bulbs.length) return;

    var bulbs = data.bulbs;
    var answers = data.answers;
    var bulbByIdx = {};
    bulbs.forEach(function (b) { bulbByIdx[b.idx] = b; });
    var removed = {};          // domain -> true
    var selectedBulb = null;
    var drawer = root.querySelector("[data-outage-drawer]");
    var board = root.querySelector("[data-outage-board]");
    var noteEl = root.querySelector("[data-outage-note]");
    var defaultNote = noteEl ? noteEl.textContent : "";
    var resetBtn = root.querySelector("[data-outage-reset]");
    var removedEl = root.querySelector("[data-outage-removed]");
    var darkEl = root.querySelector("[data-outage-dark]");
    var plugCountEl = root.querySelector("[data-outage-plug-count]");
    var bulbsEls = $all("[data-bulb]", root);
    var plugEls = $all("[data-plug]", root);
    var bundleEls = $all("[data-bundle]", root);

    function removedDomains() { return Object.keys(removed).sort(); }
    function shortName(slug) {
      var b = null;
      bulbs.forEach(function (x) { if (x.region === slug && !b) b = x; });
      return b ? b.shortName : slug;
    }
    function compute() {
      var removedAnswers = {}, keptAnswers = {}, i;
      answers.forEach(function (a) {
        var hit = false;
        for (i = 0; i < a.domains.length; i += 1) {
          if (removed[a.domains[i]]) { hit = true; break; }
        }
        if (hit) removedAnswers[a.i] = true; else keptAnswers[a.i] = true;
      });
      var st = { bulbs: {}, regions: {}, lit: 0, off: 0, empty: 0, removedAnswers: removedAnswers, keptAnswers: keptAnswers, removedCount: 0, cityAllOff: [] };
      Object.keys(removedAnswers).forEach(function () { st.removedCount += 1; });
      data.regions.forEach(function (r) { st.regions[r.slug] = { lit: 0, off: 0, empty: 0, total: r.bulbs.length }; });
      bulbs.forEach(function (b) {
        var citing = b.citing || [];
        var kept = [], gone = [];
        citing.forEach(function (idx) { if (keptAnswers[idx]) kept.push(idx); else gone.push(idx); });
        var state = citing.length === 0 ? "empty" : (kept.length === 0 ? "off" : "on");
        st.bulbs[b.idx] = { state: state, citing: citing, kept: kept, gone: gone };
        var reg = st.regions[b.region];
        if (reg) {
          if (state === "on") reg.lit += 1;
          else if (state === "off") reg.off += 1;
          else reg.empty += 1;
        }
        if (state === "on") st.lit += 1;
        else if (state === "off") st.off += 1;
        else st.empty += 1;
      });
      Object.keys(st.regions).forEach(function (slug) {
        var r = st.regions[slug];
        if (r.total > 0 && r.off === r.total) st.cityAllOff.push(slug);
      });
      return st;
    }
    function bulbsCiting(domainsList) {
      var out = 0;
      bulbs.forEach(function (b) {
        var citing = b.citing || [];
        if (!citing.length) return;
        var allGone = citing.every(function (idx) {
          var a = answers[idx];
          if (!a) return false;
          for (var k = 0; k < a.domains.length; k += 1) {
            if (domainsList.indexOf(a.domains[k]) >= 0) return true;
          }
          return false;
        });
        if (allGone) out += 1;
      });
      return out;
    }
    function bulbLabel(b, state) {
      var citing = (b.citing || []).length;
      var base = b.shortName + " " + b.rank + "순위 " + b.name + " — ";
      if (state === "on") return base + "켜짐 · 답 " + citing + "개에서 불림. 눌러서 원문 보기";
      if (state === "off") return base + "꺼짐 · 이 업체를 부른 답 " + citing + "개가 모두 뽑힌 출처를 인용. 눌러서 확인";
      return base + "처음부터 꺼짐 · 이번 주 답변 0회. 눌러서 확인";
    }
    function setText(el, text) { if (el) el.textContent = text; }

    function render() {
      var st = compute();
      setText(plugCountEl, String(removedDomains().length));
      setText(removedEl, String(st.removedCount));
      setText(darkEl, String(st.off));
      bulbsEls.forEach(function (el) {
        var idx = parseInt(el.getAttribute("data-bulb"), 10);
        var b = bulbByIdx[idx];
        var s = st.bulbs[idx] ? st.bulbs[idx].state : "empty";
        el.setAttribute("data-state", s);
        var tag = el.querySelector("[data-bulb-tag]");
        var citing = b ? (b.citing || []).length : 0;
        if (tag) tag.textContent = s === "on" ? String(citing) : (s === "off" ? "꺼짐" : "0회");
        if (b) el.setAttribute("aria-label", bulbLabel(b, s));
      });
      data.regions.forEach(function (r) {
        var el = root.querySelector('[data-city-stat="' + r.slug + '"]');
        var reg = st.regions[r.slug];
        if (!el || !reg) return;
        el.textContent = "켜짐 " + reg.lit + " / " + reg.total + (reg.off ? " · 꺼짐 " + reg.off : "") + (reg.empty ? " · 0회 " + reg.empty : "");
      });
      plugEls.forEach(function (el) {
        var dom = el.getAttribute("data-plug");
        var on = !!removed[dom];
        el.setAttribute("aria-pressed", on ? "true" : "false");
        var eff = el.querySelector(".og-plug-eff");
        var original = el.getAttribute("data-eff");
        if (!original) { original = eff ? eff.textContent : ""; el.setAttribute("data-eff", original); }
        if (eff) eff.textContent = on ? "뽑힘" : original;
      });
      bundleEls.forEach(function (el) {
        var key = el.getAttribute("data-bundle");
        var bundle = (data.bundles || []).filter(function (x) { return x.key === key; })[0];
        if (!bundle) return;
        var all = bundle.domains.length > 0 && bundle.domains.every(function (d) { return !!removed[d]; });
        el.setAttribute("aria-pressed", all ? "true" : "false");
      });
      if (resetBtn) resetBtn.hidden = removedDomains().length === 0;
      if (noteEl) {
        var doms = removedDomains();
        if (!doms.length) {
          noteEl.textContent = defaultNote;
        } else {
          var total = data.counts.initiallyLit;
          var pieces = [doms.join(" + ") + " 플러그를 뽑았습니다 — 답 " + st.removedCount + "개가 빠져 켜져 있던 " + total + "곳 중 " + st.off + "곳이 꺼졌습니다."];
          if (st.cityAllOff.length) {
            pieces.push(st.cityAllOff.map(shortName).join("·") + " " + st.regions[st.cityAllOff[0]].total + "곳이 모두 꺼졌습니다.");
          }
          if (!st.off) pieces.push(data.copy.plugZero + ".");
          noteEl.textContent = pieces.join(" ");
        }
      }
      if (selectedBulb !== null) fillDrawer(selectedBulb, st);
      return st;
    }

    function answerArticle(a, st) {
      var isRemoved = !!st.removedAnswers[a.i];
      var hitDoms = a.domains.filter(function (d) { return !!removed[d]; });
      var cites = (a.citations || []).slice(0, 6).map(function (c) {
        if (!c.url) return null;
        return '<a class="og-cite" href="' + escAttr(c.url) + '" target="_blank" rel="noopener">' + escText(c.domain) + "</a>";
      }).filter(Boolean).join("");
      var metaBits = ["이 답이 인용한 출처 " + a.domains.length + "개"];
      if (a.domains.length) metaBits.push(a.domains.slice(0, 4).join(" · ") + (a.domains.length > 4 ? " 외 " + (a.domains.length - 4) : ""));
      if (isRemoved && hitDoms.length) metaBits.push("뽑은 출처 " + hitDoms.join(" · ") + " 를 인용해 빠짐");
      var art = document.createElement("article");
      art.className = "og-answer";
      art.setAttribute("data-state", isRemoved ? "removed" : "kept");
      art.setAttribute("data-answer-index", String(a.i));
      art.innerHTML =
        '<header class="og-answer-head"><span class="og-answer-model">' + escText(a.modelName) + " · " + escText(a.shortName) + "</span>" +
        '<span class="og-answer-badge">' + (isRemoved ? "빠짐" : "유지") + "</span></header>" +
        '<p class="og-answer-meta">' + escText(metaBits.join(" · ")) + "</p>" +
        '<p class="og-answer-text">' + escText(a.text) + "</p>" +
        '<p class="og-answer-cites">' + cites + "</p>";
      return art;
    }
    function fillDrawer(idx, st) {
      if (!drawer) return;
      var b = bulbByIdx[idx];
      if (!b) return;
      var s = st.bulbs[idx] || { state: "empty", citing: [], kept: [], gone: [] };
      var kicker = drawer.querySelector("[data-drawer-kicker]");
      var title = drawer.querySelector("[data-drawer-title]");
      var status = drawer.querySelector("[data-drawer-status]");
      var answersEl = drawer.querySelector("[data-drawer-answers]");
      var linksEl = drawer.querySelector("[data-drawer-links]");
      setText(kicker, b.shortName + " · 4주 언급 " + b.rank + "순위 · AI 답변 " + (b.citing || []).length + "개에서 불림");
      setText(title, b.name);
      var statusText;
      if (s.state === "empty") {
        statusText = "이번 주 AI 답변 " + data.counts.answers + "개 중 이 업체를 부른 답이 0개입니다 — 4주 합산 " + b.mentions4w + "회(4주 시도 " + b.trials4w + "회)로 4주 명단(전구)에는 남아 있어 처음부터 꺼진 상태입니다.";
      } else if (s.state === "off") {
        statusText = "꺼짐 — 이 업체를 부른 답 " + s.citing.length + "개가 모두 뽑힌 출처를 인용했습니다. 플러그를 다시 꽂으면 이 전구도 다시 켜집니다.";
      } else {
        statusText = "켜짐 — 이 업체를 부른 답 " + s.citing.length + "개 중 " + s.kept.length + "개가 남아 있습니다.";
      }
      setText(status, statusText);
      if (answersEl) {
        answersEl.innerHTML = "";
        if (!s.citing.length) {
          var p = document.createElement("p");
          p.className = "og-answer-meta";
          p.textContent = "이 업체를 부른 이번 주 답변이 없어 원문을 보여 줄 답변이 없습니다.";
          answersEl.appendChild(p);
        } else {
          s.citing.forEach(function (i) {
            var a = null;
            answers.forEach(function (x) { if (x.i === i) a = x; });
            if (a) answersEl.appendChild(answerArticle(a, st));
          });
        }
      }
      if (linksEl) {
        var localHref = b.localUrl || "";
        var externalHref = b.entityUrl || "";
        linksEl.innerHTML =
          (localHref ? '<a href="' + escAttr(localHref) + '" data-drawer-local>업체별 확인 페이지</a>' : "") +
          (externalHref ? '<a href="' + escAttr(externalHref) + '" target="_blank" rel="noopener" data-drawer-genrank>GenRank.com 원문 ↗</a>' : "") +
          '<a href="/api/outage.json">이 계산 내려받기</a>';
      }
    }
    function escText(value) {
      return String(value == null ? "" : value).replace(/[&<>"']/g, function (c) {
        return ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c];
      });
    }
    function escAttr(value) { return escText(value); }

    function openDrawer(idx) {
      var st = render();
      selectedBulb = idx;
      bulbsEls.forEach(function (el) {
        el.setAttribute("aria-pressed", parseInt(el.getAttribute("data-bulb"), 10) === idx ? "true" : "false");
      });
      fillDrawer(idx, st);
      if (drawer) {
        drawer.hidden = false;
        var closeBtn = drawer.querySelector("[data-drawer-close]");
        if (closeBtn && closeBtn.focus) closeBtn.focus();
      }
    }
    function closeDrawer() {
      selectedBulb = null;
      if (drawer) drawer.hidden = true;
      bulbsEls.forEach(function (el) { el.setAttribute("aria-pressed", "false"); });
    }

    bulbsEls.forEach(function (el) {
      el.addEventListener("click", function () {
        var idx = parseInt(el.getAttribute("data-bulb"), 10);
        if (selectedBulb === idx && drawer && !drawer.hidden) { closeDrawer(); return; }
        openDrawer(idx);
      });
    });
    plugEls.forEach(function (el) {
      el.addEventListener("click", function () {
        var dom = el.getAttribute("data-plug");
        if (!dom) return;
        if (removed[dom]) delete removed[dom]; else removed[dom] = true;
        root.setAttribute("data-removed", removedDomains().join(","));
        render();
      });
    });
    bundleEls.forEach(function (el) {
      el.addEventListener("click", function () {
        var key = el.getAttribute("data-bundle");
        var bundle = (data.bundles || []).filter(function (x) { return x.key === key; })[0];
        if (!bundle) return;
        var all = bundle.domains.every(function (d) { return !!removed[d]; });
        bundle.domains.forEach(function (d) { if (all) delete removed[d]; else removed[d] = true; });
        root.setAttribute("data-removed", removedDomains().join(","));
        render();
      });
    });
    if (resetBtn) {
      resetBtn.addEventListener("click", function () {
        removed = {};
        root.setAttribute("data-removed", "");
        render();
        resetBtn.hidden = true;
      });
    }
    if (drawer) {
      var closeBtn = drawer.querySelector("[data-drawer-close]");
      if (closeBtn) closeBtn.addEventListener("click", closeDrawer);
      document.addEventListener("keydown", function (ev) {
        if (ev.key === "Escape" && drawer && !drawer.hidden) closeDrawer();
      });
    }
    if (board) board.addEventListener("keydown", function (ev) {
      if (ev.key !== "ArrowRight" && ev.key !== "ArrowLeft") return;
      var idxs = bulbsEls.map(function (el) { return parseInt(el.getAttribute("data-bulb"), 10); });
      var at = idxs.indexOf(selectedBulb);
      if (at < 0) return;
      var next = idxs[(at + (ev.key === "ArrowRight" ? 1 : -1) + idxs.length) % idxs.length];
      openDrawer(next);
      var el = root.querySelector('[data-bulb="' + next + '"]');
      if (el && el.focus) el.focus();
    });

    render();
    root.setAttribute("data-outage-ready", "1");
    window.__callslipOutage = { render: render, open: openDrawer, close: closeDrawer };
  }

  /* ---------- 시작 ---------- */
  function init() {
    bindCopyButtons();
    bindCopyTargets();
    bindPrintButtons();
    bindRegistryForm();
    initSimulateSlow();
    initBreaker();
    initOutage();
    var payload = parseSlipData();
    if (payload) initSlipPage(payload);
    initSlipsPage();
    renderRecentHistory();
    renderSlipsPage();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  /* 테스트/검수를 위한 최소 노출 */
  window.CallSlip = {
    HISTORY_KEY: HISTORY_KEY,
    DRAFT_KEY: DRAFT_KEY,
    loadHistory: loadHistory,
    recheckEntry: recheckEntry,
    copyText: copyText,
    showCopyToast: showCopyToast,
    outageState: function () {
      var root = document.querySelector("[data-outage-root]");
      if (!root) return null;
      var drawer = document.querySelector("[data-outage-drawer]");
      var counts = {
        plugs: document.querySelectorAll('[data-plug][aria-pressed="true"]').length,
        removed: 0, dark: 0, lit: 0, empty: 0
      };
      var removedEl = document.querySelector("[data-outage-removed]");
      var darkEl = document.querySelector("[data-outage-dark]");
      counts.removed = removedEl ? parseInt(removedEl.textContent, 10) : null;
      counts.dark = darkEl ? parseInt(darkEl.textContent, 10) : null;
      document.querySelectorAll("[data-bulb]").forEach(function (el) {
        var s = el.getAttribute("data-state");
        if (s === "on") counts.lit += 1;
        else if (s === "off") counts.darkBulbs = (counts.darkBulbs || 0) + 1;
        else counts.empty += 1;
      });
      var d = document.querySelector('[data-city-stat="daejeon"]');
      return {
        ready: root.getAttribute("data-outage-ready") === "1",
        removedDomains: (root.getAttribute("data-removed") || "").split(",").filter(Boolean),
        removedAnswers: counts.removed,
        darkNew: counts.dark,
        darkBulbs: counts.darkBulbs || 0,
        lit: counts.lit,
        empty: counts.empty,
        bulbs: document.querySelectorAll("[data-bulb]").length,
        plugs: document.querySelectorAll("[data-plug]").length,
        bundles: document.querySelectorAll("[data-bundle]").length,
        daejeon: d ? d.textContent : null,
        note: (document.querySelector("[data-outage-note]") || {}).textContent || "",
        drawerOpen: !!(drawer && !drawer.hidden),
        drawerTitle: drawer && !drawer.hidden ? ((drawer.querySelector("[data-drawer-title]") || {}).textContent || "") : "",
        drawerAnswers: drawer ? drawer.querySelectorAll("[data-answer-index]").length : 0,
        drawerRemovedAnswers: drawer ? drawer.querySelectorAll('[data-answer-index][data-state="removed"]').length : 0,
        resetVisible: !!(document.querySelector("[data-outage-reset]") && !document.querySelector("[data-outage-reset]").hidden),
        inlineJsonBytes: (function () { var el = document.getElementById("cs-outage-data"); return el ? el.textContent.length : 0; })()
      };
    },
    breakerState: function () {
      var root = document.querySelector("[data-breaker-root]");
      if (!root) return null;
      var res = document.querySelector("[data-breaker-result]");
      var card = document.querySelector("[data-breaker-card]");
      return {
        state: root.getAttribute("data-state"),
        view: root.getAttribute("data-view"),
        muted: brkAudio.muted,
        audioCreated: !!brkAudio.ctx,
        audioSupported: !!(window.AudioContext || window.webkitAudioContext),
        off: root.querySelectorAll('[data-breaker-item][data-state="off"]').length,
        on: root.querySelectorAll('[data-breaker-item][data-state="on"]').length,
        confirmed: root.querySelectorAll('[data-breaker-item][data-state="confirmed"]').length,
        tripped: root.querySelectorAll('[data-breaker-item][data-state="tripped"]').length,
        cardOpen: !!(card && !card.hidden),
        cardName: card && !card.hidden ? (card.querySelector("[data-card-name]") || {}).textContent || "" : "",
        resultLabel: res ? res.getAttribute("data-breaker-label") : null,
        resultHidden: res ? !!res.hidden : null,
        visibleSlots: root.querySelectorAll("[data-breaker-item]").length
          ? Array.prototype.filter.call(root.querySelectorAll("[data-breaker-item]"), function (s) { return s.offsetParent !== null; }).length
          : 0,
        compareCount: root.querySelectorAll("[data-compare-add][aria-pressed='true']").length,
        compareOpen: !!document.querySelector("[data-compare-panel]:not([hidden])"),
        callcheckCount: root.querySelectorAll("[data-callcheck]:checked").length,
        snapshotSaved: !!readJson(SNAPSHOT_KEY, null)
      };
    }
  };
})();
