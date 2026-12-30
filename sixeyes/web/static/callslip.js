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

  /* ---------- 시작 ---------- */
  function init() {
    bindCopyButtons();
    bindCopyTargets();
    bindPrintButtons();
    bindRegistryForm();
    initSimulateSlow();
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
    showCopyToast: showCopyToast
  };
})();
