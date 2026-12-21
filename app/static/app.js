/* C++ 代码医生 · front-end (vanilla JS, no build step) */
(() => {
  "use strict";

  const CATEGORY_ORDER = [
    "编译与语法",
    "数据类型与表达式",
    "流程控制",
    "函数与递归",
    "数组指针与内存",
    "结构体与位运算",
    "STL与字符串",
  ];
  const DIFFICULTY_ORDER = ["入门", "进阶", "挑战"];
  const STORAGE_KEY = "cpp-code-doctor-draft-v1";
  const ICONS = {
    star: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4.5 14.7 10l6 .9-4.35 4.25 1.03 6L12 18.3l-5.38 2.85 1.03-6L3.3 10.9l6-.9L12 4.5Z" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linejoin="round"/></svg>',
    starFill: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M12 4.5 14.7 10l6 .9-4.35 4.25 1.03 6L12 18.3l-5.38 2.85 1.03-6L3.3 10.9l6-.9L12 4.5Z" fill="currentColor" stroke="currentColor" stroke-width="1.2" stroke-linejoin="round"/></svg>',
    copy: '<svg viewBox="0 0 24 24" aria-hidden="true"><rect x="8" y="8" width="11" height="12" rx="2" fill="none" stroke="currentColor" stroke-width="1.7"/><path d="M16 8V6a2 2 0 0 0-2-2H6a2 2 0 0 0-2 2v9a2 2 0 0 0 2 2h2" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round"/></svg>',
    arrow: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 12h13M13 6l6 6-6 6" fill="none" stroke="currentColor" stroke-width="1.9" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    refresh: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M20 11a8 8 0 0 0-14.7-4M4 5v5h5M4 13a8 8 0 0 0 14.7 4M20 19v-5h-5" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    check: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="m5 12.5 4.2 4.2L19 7" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"/></svg>',
    book: '<svg viewBox="0 0 24 24" aria-hidden="true"><path d="M5 4h11a3 3 0 0 1 3 3v13H8a3 3 0 0 1-3-3V4Zm0 13a3 3 0 0 1 3-3h11" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round"/></svg>',
  };

  const state = {
    health: null,
    cases: [],
    activeCaseId: "",
    result: null,
    resultStarred: false,
    activeResultTab: "diff",
    activeCaseFilter: "全部",
    activeRunFilter: "all",
    runs: [],
    loading: false,
    loadingStarted: 0,
    loadingTimer: null,
    emptyResultHTML: "",
    toastTimer: null,
    draftTimer: null,
    readOnly: false,
  };

  const $ = (sel, root = document) => root.querySelector(sel);
  const $$ = (sel, root = document) => Array.from(root.querySelectorAll(sel));

  const dom = {};
  function cacheDom() {
    dom.tabs = $$(".tab-panel");
    dom.navBtns = $$(".nav-btn");
    dom.healthPill = $("#status-pill");
    dom.healthText = $("#status-text");
    dom.caseSelect = $("#case-select");
    dom.loadCaseBtn = $("#load-case-btn");
    dom.randomCaseBtn = $("#random-case-btn");
    dom.codeInput = $("#code-input");
    dom.gutter = $("#editor-gutter");
    dom.editorCaseLabel = $("#editor-case-label");
    dom.descInput = $("#description-input");
    dom.errorInput = $("#error-input");
    dom.analyzeBtn = $("#analyze-btn");
    dom.analyzeLabel = $(".btn-label", dom.analyzeBtn);
    dom.clearBtn = $("#clear-btn");
    dom.resultBody = $("#result-body");
    dom.resultTag = $("#result-tag");
    dom.caseGrid = $("#case-grid");
    dom.caseFilters = $("#case-filters");
    dom.runList = $("#run-list");
    dom.runFilters = $("#run-filters");
    dom.refreshRunsBtn = $("#refresh-runs-btn");
    dom.statCases = $("#stat-cases");
    dom.statKb = $("#stat-kb");
    dom.caseCountInline = $("#case-count-inline");
    dom.toast = $("#toast");
    dom.reviewLink = $("#review-link");
    dom.readonlyBanner = $("#readonly-banner");
  }

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) node.className = className;
    if (text !== undefined && text !== null) node.textContent = String(text);
    return node;
  }

  function appendIcon(node, name, className) {
    const span = el("span", className || "icon");
    span.innerHTML = ICONS[name] || "";
    node.appendChild(span);
    return span;
  }

  async function api(path, options = {}) {
    const headers = { Accept: "application/json", ...(options.headers || {}) };
    if (options.body && typeof options.body === "string") headers["Content-Type"] = "application/json";
    let resp;
    try {
      resp = await fetch(path, { ...options, headers });
    } catch (e) {
      const err = new Error("无法连接到服务，请检查服务是否正在运行。");
      err.status = 0;
      throw err;
    }
    let data = null;
    try {
      data = await resp.json();
    } catch (e) {
      data = null;
    }
    if (!resp.ok) {
      const err = new Error((data && data.error) || `请求失败（HTTP ${resp.status}）`);
      err.status = resp.status;
      err.detail = (data && data.detail) || "";
      throw err;
    }
    return data;
  }

  /* ---------------- toast ---------------- */
  function showToast(message, isError = false) {
    if (!dom.toast) return;
    dom.toast.textContent = message;
    dom.toast.classList.toggle("is-error", !!isError);
    dom.toast.classList.add("is-show");
    if (state.toastTimer) clearTimeout(state.toastTimer);
    state.toastTimer = setTimeout(() => dom.toast.classList.remove("is-show"), 2600);
  }

  /* ---------------- health / status ---------------- */
  async function loadHealth() {
    try {
      const data = await api("/api/health");
      state.health = data;
      state.readOnly = !!data.read_only;
      document.body.classList.toggle("is-readonly", state.readOnly);
      if (dom.readonlyBanner) dom.readonlyBanner.hidden = !state.readOnly;
      if (state.readOnly) {
        if (dom.codeInput) dom.codeInput.readOnly = true;
        if (dom.descInput) dom.descInput.readOnly = true;
        if (dom.errorInput) dom.errorInput.readOnly = true;
        if (dom.analyzeBtn) dom.analyzeBtn.disabled = true;
        if (dom.analyzeLabel) dom.analyzeLabel.textContent = "只读演示";
      }
      const llm = data.llm || {};
      if (!dom.healthPill) return;
      dom.healthPill.classList.remove("is-ready", "is-warn", "is-down");
      if (data.read_only) {
        dom.healthPill.classList.add("is-warn");
        dom.healthText.textContent = "只读演示";
        dom.healthPill.title = "公网只读模式：代码执行与写入已关闭，可查看案例、实验输出与评分";
      } else if (llm.mock) {
        dom.healthPill.classList.add("is-warn");
        dom.healthText.textContent = "演示模式";
        dom.healthPill.title = "LLM_MOCK=1，当前不调用真实 DeepSeek，不用于实验数据";
      } else if (llm.configured) {
        dom.healthPill.classList.add("is-ready");
        dom.healthText.textContent = "DeepSeek 就绪";
        dom.healthPill.title = `${llm.provider || "deepseek"} · ${llm.model || ""}`;
      } else {
        dom.healthPill.classList.add("is-warn");
        dom.healthText.textContent = "未配置 API Key";
        dom.healthPill.title = "请在 .env 中设置 DEEPSEEK_API_KEY 后重启服务";
      }
      const counts = data.counts || {};
      if (dom.statCases) dom.statCases.textContent = counts.cases || "—";
      if (dom.statKb) dom.statKb.textContent = counts.kb_docs || "—";
      if (dom.reviewLink && data.review_enabled === false) dom.reviewLink.style.display = "none";
      if (counts.cases && dom.caseCountInline) dom.caseCountInline.textContent = counts.cases;
    } catch (e) {
      if (dom.healthPill) {
        dom.healthPill.classList.remove("is-ready", "is-warn");
        dom.healthPill.classList.add("is-down");
        dom.healthText.textContent = "服务未连接";
      }
    }
  }

  /* ---------------- cases ---------------- */
  async function loadCases() {
    try {
      const data = await api("/api/cases");
      state.cases = data.cases || [];
      populateCaseSelect();
      renderCaseFilters();
      renderCaseGrid();
      if (dom.statCases) dom.statCases.textContent = state.cases.length || "—";
      if (dom.caseCountInline) dom.caseCountInline.textContent = state.cases.length || "—";
    } catch (e) {
      if (dom.caseGrid) {
        dom.caseGrid.innerHTML = "";
        dom.caseGrid.appendChild(el("div", "empty-block", "案例库载入失败：" + e.message));
      }
    }
  }

  function populateCaseSelect() {
    if (!dom.caseSelect) return;
    const current = state.activeCaseId || dom.caseSelect.value || "";
    dom.caseSelect.innerHTML = "";
    const free = el("option", "", "自由代码（不选案例）");
    free.value = "";
    dom.caseSelect.appendChild(free);
    const groups = new Map();
    for (const c of state.cases) {
      const key = c.category || "其他";
      if (!groups.has(key)) groups.set(key, []);
      groups.get(key).push(c);
    }
    const ordered = CATEGORY_ORDER.filter((k) => groups.has(k)).concat(Array.from(groups.keys()).filter((k) => !CATEGORY_ORDER.includes(k)));
    for (const cat of ordered) {
      const og = document.createElement("optgroup");
      og.label = cat;
      for (const c of groups.get(cat)) {
        const opt = document.createElement("option");
        opt.value = c.id;
        opt.textContent = `${c.id} · ${c.title}`;
        og.appendChild(opt);
      }
      dom.caseSelect.appendChild(og);
    }
    dom.caseSelect.value = current;
  }

  function renderCaseFilters() {
    if (!dom.caseFilters) return;
    const present = Array.from(new Set(state.cases.map((c) => c.category)));
    const filters = ["全部", ...CATEGORY_ORDER.filter((c) => present.includes(c)), ...present.filter((c) => !CATEGORY_ORDER.includes(c))];
    dom.caseFilters.innerHTML = "";
    for (const f of filters) {
      const btn = el("button", "filter-chip" + (state.activeCaseFilter === f ? " is-active" : ""), f);
      btn.type = "button";
      btn.addEventListener("click", () => {
        state.activeCaseFilter = f;
        renderCaseFilters();
        renderCaseGrid();
      });
      dom.caseFilters.appendChild(btn);
    }
  }

  function renderCaseGrid() {
    if (!dom.caseGrid) return;
    dom.caseGrid.innerHTML = "";
    let list = state.cases;
    if (state.activeCaseFilter !== "全部") list = list.filter((c) => c.category === state.activeCaseFilter);
    if (!list.length) {
      dom.caseGrid.appendChild(el("div", "empty-block", "这个类别下暂时没有案例。"));
      return;
    }
    const frag = document.createDocumentFragment();
    list.forEach((c, idx) => {
      const card = el("article", "case-card");
      card.style.animationDelay = `${Math.min(idx * 24, 240)}ms`;
      const top = el("div", "case-card-top");
      top.appendChild(el("span", "case-index", c.id));
      top.appendChild(el("span", "case-cat", c.category));
      top.appendChild(el("span", "case-diff d-" + (c.difficulty || ""), c.difficulty || "未分级"));
      card.appendChild(top);
      card.appendChild(el("h3", "", c.title));
      card.appendChild(el("p", "", c.description));
      const tags = el("div", "case-tags");
      (c.focus_knowledge || []).slice(0, 3).forEach((t) => tags.appendChild(el("span", "case-tag", t)));
      card.appendChild(tags);
      const foot = el("div", "case-card-foot");
      foot.appendChild(el("span", "case-tests", `${c.tests_count || 0} 个自动测试`));
      const btn = el("button", "btn ghost small", "载入诊断");
      btn.type = "button";
      btn.addEventListener("click", () => loadCase(c.id, { switchTab: true }));
      foot.appendChild(btn);
      card.appendChild(foot);
      frag.appendChild(card);
    });
    dom.caseGrid.appendChild(frag);
  }

  /* ---------------- editor / draft ---------------- */
  function updateGutter() {
    if (!dom.codeInput || !dom.gutter) return;
    const count = Math.max(1, dom.codeInput.value.split("\n").length);
    let out = "";
    for (let i = 1; i <= count; i++) out += i + (i === count ? "" : "\n");
    dom.gutter.textContent = out;
    dom.gutter.scrollTop = dom.codeInput.scrollTop;
  }

  function setCaseLabel(caseId) {
    if (dom.editorCaseLabel) dom.editorCaseLabel.textContent = caseId ? `案例 ${caseId}` : "自由代码";
  }

  function updateCaseSelect(caseId) {
    if (!dom.caseSelect) return;
    dom.caseSelect.value = caseId || "";
    if (dom.caseSelect.value !== (caseId || "")) dom.caseSelect.value = "";
  }

  function saveDraft() {
    if (state.draftTimer) clearTimeout(state.draftTimer);
    state.draftTimer = setTimeout(() => {
      try {
        localStorage.setItem(
          STORAGE_KEY,
          JSON.stringify({
            code: dom.codeInput.value,
            description: dom.descInput.value,
            error: dom.errorInput.value,
            caseId: state.activeCaseId,
            savedAt: Date.now(),
          })
        );
      } catch (e) {
        /* ignore storage quota / privacy mode */
      }
    }, 220);
  }

  function restoreDraft() {
    try {
      const raw = localStorage.getItem(STORAGE_KEY);
      if (!raw) return false;
      const d = JSON.parse(raw);
      if (!d || typeof d.code !== "string") return false;
      state.activeCaseId = d.caseId || "";
      dom.codeInput.value = d.code;
      dom.descInput.value = d.description || "";
      dom.errorInput.value = d.error || "";
      updateCaseSelect(state.activeCaseId);
      setCaseLabel(state.activeCaseId);
      updateGutter();
      return !!d.code.trim();
    } catch (e) {
      return false;
    }
  }

  function resetResult() {
    state.result = null;
    state.resultStarred = false;
    if (dom.resultBody) dom.resultBody.innerHTML = state.emptyResultHTML;
    if (dom.resultTag) dom.resultTag.textContent = "等待输入";
  }

  /* ---------------- case loading ---------------- */
  function loadCase(caseId, opts = {}) {
    const c = state.cases.find((x) => x.id === caseId);
    if (!c) {
      showToast("未找到该案例", true);
      return;
    }
    state.activeCaseId = c.id;
    dom.codeInput.value = c.buggy_code || "";
    dom.descInput.value = c.description || "";
    dom.errorInput.value = "";
    updateCaseSelect(c.id);
    setCaseLabel(c.id);
    updateGutter();
    resetResult();
    saveDraft();
    if (opts.switchTab !== false) setTab("workbench");
    if (opts.scroll !== false) window.scrollTo({ top: 0, behavior: "smooth" });
    if (!opts.silent) showToast(`已载入案例 ${c.id}：${c.title}`);
    dom.codeInput.focus({ preventScroll: true });
  }

  function loadRandomCase() {
    if (!state.cases.length) return;
    const others = state.cases.filter((c) => c.id !== state.activeCaseId);
    const pool = others.length ? others : state.cases;
    const pick = pool[Math.floor(Math.random() * pool.length)];
    loadCase(pick.id, { switchTab: true });
  }

  function clearEditor() {
    state.activeCaseId = "";
    dom.codeInput.value = "";
    dom.descInput.value = "";
    dom.errorInput.value = "";
    updateCaseSelect("");
    setCaseLabel("");
    updateGutter();
    resetResult();
    saveDraft();
    dom.codeInput.focus();
    showToast("已清空输入");
  }

  /* ---------------- result rendering ---------------- */
  function fmtMs(ms) {
    const n = Number(ms || 0);
    if (n < 1000) return `${n} ms`;
    return `${(n / 1000).toFixed(n < 10000 ? 1 : 0)} s`;
  }

  function fmtDate(value) {
    if (!value) return "";
    const d = new Date(value);
    if (Number.isNaN(d.getTime())) return String(value);
    return d.toLocaleString("zh-CN", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
  }

  function testSummary(obj) {
    const r = obj || {};
    if (r.compiled === undefined) return { text: "未运行", cls: "plain" };
    if (!r.compiled) return { text: "编译失败", cls: "fail" };
    if (!r.tests_total) return { text: "编译通过 · 无测试", cls: "ok" };
    if (r.tests_passed >= r.tests_total) return { text: `测试 ${r.tests_passed}/${r.tests_total}`, cls: "ok" };
    return { text: `测试 ${r.tests_passed}/${r.tests_total}`, cls: "warn" };
  }

  function renderLoading() {
    if (!dom.resultBody) return;
    dom.resultBody.innerHTML = "";
    const wrap = el("div", "loading-state");
    const head = el("div", "loading-head");
    head.appendChild(el("div", "spinner"));
    const ht = el("div");
    ht.appendChild(el("h3", "", "正在诊断…"));
    ht.appendChild(el("p", "", "编译原始代码 → 检索知识库 → 请求 DeepSeek → 验证修复"));
    head.appendChild(ht);
    const elapsed = el("span", "loading-elapsed", "0s");
    head.appendChild(elapsed);
    wrap.appendChild(head);
    for (const cls of ["line w80", "line w60", "line w80"]) wrap.appendChild(el("div", "skeleton " + cls));
    wrap.appendChild(el("div", "skeleton block"));
    wrap.appendChild(el("div", "skeleton line w60"));
    wrap.appendChild(el("div", "loading-note", "通常需要 20–60 秒。若代码包含编译错误或需要多轮修复，时间会稍长；请不要关闭页面。"));
    dom.resultBody.appendChild(wrap);
    const started = Date.now();
    const timer = setInterval(() => {
      const sec = Math.round((Date.now() - started) / 1000);
      if (elapsed) elapsed.textContent = `${sec}s`;
    }, 500);
    state.loadingTimer = timer;
  }

  function renderError(message, status, detail) {
    if (!dom.resultBody) return;
    dom.resultBody.innerHTML = "";
    const box = el("div", "error-box");
    box.appendChild(el("div", "error-icon", "!"));
    const content = el("div");
    content.appendChild(el("h3", "", status === 503 ? "服务暂不可用" : "诊断没有完成"));
    content.appendChild(el("p", "", message || "请稍后重试。"));
    if (status === 503 || /API Key/i.test(message || "")) {
      const p = el("p", "", "请在项目根目录 .env 中设置 DEEPSEEK_API_KEY 并重启服务；如果使用 DeepSeek 官方 API，请确认账户余额与网络。");
      content.appendChild(p);
    }
    if (detail) {
      const details = document.createElement("details");
      details.className = "error-detail";
      const summary = document.createElement("summary");
      summary.textContent = "查看技术细节";
      details.appendChild(summary);
      const pre = document.createElement("pre");
      pre.textContent = String(detail).slice(0, 1200);
      details.appendChild(pre);
      content.appendChild(details);
    }
    box.appendChild(content);
    dom.resultBody.appendChild(box);
  }

  function buildBadge(text, cls) {
    return el("span", "badge " + (cls || "plain"), text);
  }

  function buildSourceList(sources) {
    if (!sources || !sources.length) return null;
    const wrap = el("div", "sources");
    const details = document.createElement("details");
    const summary = document.createElement("summary");
    summary.textContent = `知识库依据 · 命中 ${sources.length} 个片段`;
    details.appendChild(summary);
    for (const s of sources) {
      const item = el("div", "source-item");
      const head = el("div", "si-head");
      head.appendChild(el("span", "", `《${s.title || s.doc || "知识文档"}》 · ${s.section || "概述"}`));
      head.appendChild(el("span", "si-score", `匹配 ${Number(s.score || 0).toFixed(2)}`));
      if (s.tags && s.tags.length) head.appendChild(el("span", "si-tags", s.tags.slice(0, 4).join(" / ")));
      item.appendChild(head);
      item.appendChild(el("p", "", s.content || ""));
      details.appendChild(item);
    }
    wrap.appendChild(details);
    return wrap;
  }

  function buildTestCard(test, index) {
    const passed = !!test.passed;
    const card = el("div", "test-card " + (passed ? "pass" : "fail"));
    const head = el("div", "test-head");
    head.appendChild(el("span", "", test.name || `测试 ${index + 1}`));
    const status = el("span", "t-status", passed ? "通过" : (test.timed_out ? "超时" : "未通过"));
    head.appendChild(status);
    card.appendChild(head);
    const body = el("div", "test-body");
    const rows = [
      ["输入", test.stdin === "" ? "（无输入）" : test.stdin],
      ["期望输出", test.expected_stdout === "" ? "（空）" : test.expected_stdout],
      ["实际输出", test.actual_stdout === "" ? "（空）" : test.actual_stdout],
    ];
    if (test.stderr) rows.push(["stderr", test.stderr]);
    for (const [label, val] of rows) {
      const row = el("div", "test-field");
      row.appendChild(el("span", "tf-label", label));
      const pre = document.createElement("pre");
      pre.textContent = val;
      row.appendChild(pre);
      body.appendChild(row);
    }
    card.appendChild(body);
    return card;
  }

  function renderResult(result, opts = {}) {
    if (!result || !dom.resultBody) return;
    state.result = result;
    state.resultStarred = !!opts.starred;
    const final = result.final || {};
    const original = result.original || {};
    const sources = result.sources || [];
    const diffStats = result.diff_stats || {};
    const hasChanges = (diffStats.changed || 0) > 0;
    if (!state.activeResultTab || opts.resetTab) state.activeResultTab = hasChanges ? "diff" : "code";

    dom.resultBody.innerHTML = "";
    if (dom.resultTag) dom.resultTag.textContent = final.compiled ? "诊断完成" : "仍有问题";

    // Head
    const head = el("div", "result-head");
    const titleWrap = el("div", "result-title");
    titleWrap.appendChild(el("div", "result-kicker", result.case_id ? `CASE ${result.case_id} · DIAGNOSIS` : "FREE CODE · DIAGNOSIS"));
    titleWrap.appendChild(el("h3", "", result.title || "代码诊断"));
    head.appendChild(titleWrap);
    const badges = el("div", "result-badges");
    badges.appendChild(buildBadge(final.compiled ? "编译通过" : "编译失败", final.compiled ? "ok" : "fail"));
    if (final.tests_total > 0) {
      const allPass = final.compiled && final.tests_passed >= final.tests_total;
      badges.appendChild(buildBadge(`测试 ${final.tests_passed}/${final.tests_total}`, allPass ? "ok" : "warn"));
    } else {
      badges.appendChild(buildBadge("无自动测试", "plain"));
    }
    if (result.repair_attempts > 0) badges.appendChild(buildBadge(`自动修复 ${result.repair_attempts} 次`, "info"));
    badges.appendChild(buildBadge(`用时 ${fmtMs(result.latency_ms)}`, "plain"));
    badges.appendChild(buildBadge(result.model === "mock" ? "演示模式" : "DeepSeek", result.model === "mock" ? "warn" : "info"));
    head.appendChild(badges);
    dom.resultBody.appendChild(head);

    // Diagnosis
    const dx = el("div", "diagnosis-box");
    const dxLabel = el("div", "dx-label");
    dxLabel.innerHTML = ICONS.check + "<span>诊断结论</span>";
    dx.appendChild(dxLabel);
    dx.appendChild(el("p", "", result.diagnosis || "模型未返回诊断文本。"));
    dom.resultBody.appendChild(dx);

    // Tabs
    const tabs = el("div", "result-tabs");
    const tabDefs = [
      { id: "diff", label: "修改对比", count: diffStats.changed || 0 },
      { id: "code", label: "修复后代码" },
      { id: "explain", label: "知识讲解", count: (result.knowledge_points || []).length },
      { id: "tests", label: "测试结果", count: final.tests_total || 0 },
    ];
    const tabButtons = {};
    for (const t of tabDefs) {
      const btn = el("button", "result-tab" + (state.activeResultTab === t.id ? " is-active" : ""), t.label);
      btn.type = "button";
      if (t.count !== undefined) btn.appendChild(el("span", "count", t.count));
      btn.addEventListener("click", () => {
        state.activeResultTab = t.id;
        Object.entries(tabButtons).forEach(([id, b]) => b.classList.toggle("is-active", id === t.id));
        renderResultTab(result);
      });
      tabButtons[t.id] = btn;
      tabs.appendChild(btn);
    }
    dom.resultBody.appendChild(tabs);
    const content = el("div", "result-tab-content");
    content.id = "result-tab-content";
    dom.resultBody.appendChild(content);
    renderResultTab(result);

    // Actions
    const actions = el("div", "result-actions");
    if (result.run_id) {
      const starBtn = el("button", "btn ghost small star-btn" + (state.resultStarred ? " is-starred" : ""));
      starBtn.type = "button";
      starBtn.dataset.action = "star";
      starBtn.innerHTML = (state.resultStarred ? ICONS.starFill : ICONS.star) + `<span>${state.resultStarred ? "已加入错题本" : "加入错题本"}</span>`;
      starBtn.addEventListener("click", () => toggleResultStar(starBtn));
      actions.appendChild(starBtn);
    }
    const copyBtn = el("button", "btn ghost small");
    copyBtn.type = "button";
    copyBtn.innerHTML = ICONS.copy + "<span>复制修复代码</span>";
    copyBtn.addEventListener("click", () => copyText(result.fixed_code || "", "修复后的代码已复制"));
    actions.appendChild(copyBtn);
    const spacer = el("span", "spacer");
    actions.appendChild(spacer);
    const again = el("button", "btn ghost small");
    again.type = "button";
    again.innerHTML = ICONS.refresh + "<span>重新诊断</span>";
    again.addEventListener("click", () => runAnalysis());
    actions.appendChild(again);
    dom.resultBody.appendChild(actions);

    // Foot
    const foot = el("div", "result-foot");
    const footItems = [
      ["方案", result.variant_label || result.variant || "—"],
      ["提示词", result.prompt_version || "—"],
      ["模型", result.model || "—"],
      ["Token", result.tokens ? `${result.tokens.input || 0} in / ${result.tokens.output || 0} out` : "—"],
      ["记录", result.run_id ? `#${result.run_id}` : "未保存"],
    ];
    for (const [k, v] of footItems) foot.appendChild(el("span", "", `${k}：${v}`));
    dom.resultBody.appendChild(foot);
  }

  function renderResultTab(result) {
    const content = $("#result-tab-content");
    if (!content) return;
    content.innerHTML = "";
    const tab = state.activeResultTab;
    const stats = result.diff_stats || {};
    if (tab === "diff") {
      const rows = result.diff || [];
      if (!rows.length || !(stats.changed > 0)) {
        content.appendChild(el("div", "diff-empty", result.final && result.final.compiled ? "修复后的代码与原代码一致，没有产生修改。" : "模型没有给出可应用的代码修改。"));
        return;
      }
      const bar = el("div", "diff-toolbar");
      const sum = el("div", "diff-summary");
      sum.innerHTML = `新增 <b class="add">+${stats.added || 0}</b> 行，删除 <b class="del">−${stats.removed || 0}</b> 行 · 相似度 ${Math.round((stats.similarity || 0) * 100)}%`;
      bar.appendChild(sum);
      content.appendChild(bar);
      const view = el("div", "diff-view");
      for (const row of rows) {
        const line = el("div", "diff-row " + row.type);
        line.appendChild(el("span", "diff-no", row.old_no ? String(row.old_no) : ""));
        line.appendChild(el("span", "diff-no", row.new_no ? String(row.new_no) : ""));
        line.appendChild(el("span", "diff-sign", row.type === "add" ? "+" : row.type === "remove" ? "−" : " "));
        line.appendChild(el("span", "diff-text", row.text));
        view.appendChild(line);
      }
      content.appendChild(view);
      return;
    }
    if (tab === "code") {
      const view = el("div", "code-view");
      const chead = el("div", "code-view-head");
      chead.appendChild(el("span", "", "fixed_code.cpp · 修复后的完整代码"));
      const copy = el("button", "btn tiny ghost", "复制");
      copy.type = "button";
      copy.style.color = "#b9d3cb";
      copy.style.borderColor = "rgba(185,211,203,.25)";
      copy.addEventListener("click", () => copyText(result.fixed_code || "", "修复后的代码已复制"));
      chead.appendChild(copy);
      view.appendChild(chead);
      const pre = document.createElement("pre");
      pre.textContent = result.fixed_code || "（模型未返回代码）";
      view.appendChild(pre);
      content.appendChild(view);
      return;
    }
    if (tab === "explain") {
      const section = el("div", "explain-section");
      section.appendChild(el("h4", "", "知识点讲解"));
      section.appendChild(el("div", "prose", result.explanation || "本次未生成讲解。"));
      content.appendChild(section);
      const kps = result.knowledge_points || [];
      if (kps.length) {
        const chips = el("div", "point-chips");
        kps.forEach((k) => chips.appendChild(el("span", "point-chip", k)));
        content.appendChild(chips);
      }
      const practice = result.practice || {};
      if (practice.question) {
        const pc = el("div", "practice-card");
        pc.appendChild(el("div", "pc-label", "同类练习"));
        pc.appendChild(el("p", "", practice.question));
        if (practice.hint) pc.appendChild(el("p", "hint", "提示：" + practice.hint));
        content.appendChild(pc);
      }
      const src = buildSourceList(result.sources || []);
      if (src) content.appendChild(src);
      else content.appendChild(el("div", "diff-empty", "本次没有命中知识库片段。"));
      return;
    }
    if (tab === "tests") {
      const original = result.original || {};
      const final = result.final || {};
      const overview = el("div", "test-overview");
      const oCard = el("div", "test-overview-card");
      oCard.appendChild(el("div", "to-label", "原始代码"));
      const oVal = el("div", "to-value " + (original.compiled ? (original.tests_passed === original.tests_total ? "ok" : "fail") : "fail"), original.compiled ? (original.tests_total ? `${original.tests_passed}/${original.tests_total} 通过` : "编译通过") : "编译失败");
      oCard.appendChild(oVal);
      oCard.appendChild(el("div", "to-meta", original.compiled ? `编译 ${fmtMs(original.compile_time_ms)} · 运行 ${fmtMs(original.run_time_ms)}` : "请查看编译器输出"));
      overview.appendChild(oCard);
      const fCard = el("div", "test-overview-card");
      fCard.appendChild(el("div", "to-label", "修复后代码"));
      const fAll = final.compiled && (!final.tests_total || final.tests_passed >= final.tests_total);
      const fVal = el("div", "to-value " + (fAll ? "ok" : "fail"), final.compiled ? (final.tests_total ? `${final.tests_passed}/${final.tests_total} 通过` : "编译通过") : "编译失败");
      fCard.appendChild(fVal);
      fCard.appendChild(el("div", "to-meta", `编译 ${fmtMs(final.compile_time_ms)} · 运行 ${fmtMs(final.run_time_ms)}` + (result.repair_attempts ? ` · 修复 ${result.repair_attempts} 次` : "")));
      overview.appendChild(fCard);
      content.appendChild(overview);

      const finalTests = final.tests || [];
      if (!final.tests_total) {
        content.appendChild(el("div", "diff-empty", "本次没有提供自动测试用例，仅完成编译检查。"));
      } else {
        const testHeading = el("div", "explain-section");
        testHeading.appendChild(el("h4", "", "修复后代码的测试结果"));
        content.appendChild(testHeading);
        const list = el("div", "test-list");
        finalTests.forEach((t, i) => list.appendChild(buildTestCard(t, i)));
        content.appendChild(list);
      }
      if (original.compiled && original.tests && original.tests.length) {
        const details = document.createElement("details");
        details.className = "compile-details";
        const summary = document.createElement("summary");
        summary.textContent = `原始代码的测试结果（${original.tests_passed}/${original.tests_total} 通过）`;
        details.appendChild(summary);
        const list = el("div", "test-list");
        list.style.padding = "10px 11px";
        original.tests.forEach((t, i) => list.appendChild(buildTestCard(t, i)));
        details.appendChild(list);
        content.appendChild(details);
      }
      const compileBlocks = [
        ["原始代码编译输出", original.compile_output],
        ["修复后代码编译输出", final.compile_output],
      ];
      const cwrap = el("div", "compile-details");
      for (const [label, text] of compileBlocks) {
        if (!text) continue;
        const details = document.createElement("details");
        const summary = document.createElement("summary");
        summary.textContent = label;
        details.appendChild(summary);
        const pre = document.createElement("pre");
        pre.textContent = text;
        details.appendChild(pre);
        cwrap.appendChild(details);
      }
      if (cwrap.childNodes.length) content.appendChild(cwrap);
      return;
    }
  }

  async function toggleResultStar(btn) {
    if (!state.result || !state.result.run_id) return;
    try {
      const data = await api(`/api/runs/${state.result.run_id}/star`, {
        method: "POST",
        body: JSON.stringify({ starred: !state.resultStarred }),
      });
      state.resultStarred = !!data.starred;
      if (btn) {
        btn.classList.toggle("is-starred", state.resultStarred);
        btn.innerHTML = (state.resultStarred ? ICONS.starFill : ICONS.star) + `<span>${state.resultStarred ? "已加入错题本" : "加入错题本"}</span>`;
      }
      const local = state.runs.find((r) => r.id === state.result.run_id);
      if (local) local.starred = state.resultStarred;
      showToast(state.resultStarred ? "已加入错题本" : "已从错题本移除");
    } catch (e) {
      showToast(e.message || "操作失败", true);
    }
  }

  async function copyText(text, okMsg) {
    try {
      await navigator.clipboard.writeText(text);
      showToast(okMsg || "已复制");
    } catch (e) {
      try {
        const ta = document.createElement("textarea");
        ta.value = text;
        ta.style.position = "fixed";
        ta.style.opacity = "0";
        document.body.appendChild(ta);
        ta.select();
        document.execCommand("copy");
        ta.remove();
        showToast(okMsg || "已复制");
      } catch (err) {
        showToast("复制失败，请手动选择代码", true);
      }
    }
  }

  /* ---------------- analysis ---------------- */
  function setLoadingUi(loading) {
    state.loading = loading;
    if (dom.analyzeBtn) {
      dom.analyzeBtn.disabled = loading || state.readOnly;
      if (state.readOnly) {
        dom.analyzeLabel.textContent = "只读演示";
      } else {
        dom.analyzeLabel.textContent = loading ? "诊断中…" : "开始诊断";
      }
    }
    if (loading) {
      if (state.loadingTimer) clearInterval(state.loadingTimer);
      if (dom.resultTag) dom.resultTag.textContent = "诊断中";
      renderLoading();
    } else if (state.loadingTimer) {
      clearInterval(state.loadingTimer);
      state.loadingTimer = null;
    }
  }

  async function runAnalysis() {
    if (state.readOnly) {
      showToast("当前为只读演示：线上代码执行与写入已关闭。", true);
      return;
    }
    if (state.loading) return;
    const code = dom.codeInput.value || "";
    if (!code.trim()) {
      showToast("请先输入 C++ 代码，或载入一个案例。", true);
      dom.codeInput.focus();
      return;
    }
    if (code.length > 16000) {
      showToast("代码过长（最多 16000 字符），请精简后再试。", true);
      return;
    }
    setTab("workbench", { scroll: false });
    setLoadingUi(true);
    try {
      const data = await api("/api/analyze", {
        method: "POST",
        body: JSON.stringify({
          code,
          case_id: state.activeCaseId || null,
          description: dom.descInput.value || "",
          error_text: dom.errorInput.value || "",
        }),
      });
      state.result = data.result;
      state.resultStarred = false;
      state.activeResultTab = (data.result.diff_stats && data.result.diff_stats.changed > 0) ? "diff" : "code";
      state.loading = false;
      if (state.loadingTimer) {
        clearInterval(state.loadingTimer);
        state.loadingTimer = null;
      }
      if (dom.analyzeBtn) {
        dom.analyzeBtn.disabled = false;
        dom.analyzeLabel.textContent = "开始诊断";
      }
      renderResult(data.result, { resetTab: true });
      showToast(data.result.final && data.result.final.compiled ? "诊断完成" : "已完成诊断，但仍需查看失败项");
      // Refresh mistake list lazily next time the tab is opened.
    } catch (e) {
      setLoadingUi(false);
      if (dom.resultTag) dom.resultTag.textContent = "诊断失败";
      renderError(e.message || "诊断失败", e.status, e.detail);
      showToast(e.message || "诊断失败", true);
    }
  }

  /* ---------------- runs / mistake book ---------------- */
  async function loadRuns() {
    if (!dom.runList) return;
    try {
      const data = await api("/api/runs?origin=app&limit=100");
      state.runs = data.runs || [];
      renderRuns();
    } catch (e) {
      dom.runList.innerHTML = "";
      dom.runList.appendChild(el("div", "empty-block", "学习记录载入失败：" + e.message));
    }
  }

  function runFailed(run) {
    if (!run.compiled) return true;
    if (run.tests_total > 0 && run.tests_passed < run.tests_total) return true;
    return false;
  }

  function renderRuns() {
    if (!dom.runList) return;
    let list = state.runs.slice();
    if (state.activeRunFilter === "starred") list = list.filter((r) => r.starred);
    if (state.activeRunFilter === "failed") list = list.filter(runFailed);
    dom.runList.innerHTML = "";
    if (!list.length) {
      const msg = state.activeRunFilter === "starred" ? "还没有收藏任何错题。在诊断结果中点击“加入错题本”即可收藏。" : "还没有诊断记录。完成一次诊断后，这里会自动保存。";
      dom.runList.appendChild(el("div", "empty-block", msg));
      return;
    }
    for (const run of list) {
      const card = el("article", "run-card");
      const dot = el("span", "run-status-dot " + (runFailed(run) ? "fail" : "ok"));
      card.appendChild(dot);
      const main = el("div", "run-card-main");
      const top = el("div", "run-card-top");
      top.appendChild(el("h3", "", run.title || "自由代码诊断"));
      top.appendChild(el("span", "case-cat", run.case_id || "自由代码"));
      if (runFailed(run)) top.appendChild(el("span", "badge fail", run.compiled ? `测试 ${run.tests_passed}/${run.tests_total}` : "编译失败"));
      else top.appendChild(el("span", "badge ok", run.tests_total ? `测试 ${run.tests_passed}/${run.tests_total}` : "编译通过"));
      main.appendChild(top);
      const summary = (run.summary && run.summary.diagnosis) || "";
      main.appendChild(el("p", "run-excerpt", summary || "（无诊断摘要）"));
      const meta = el("div", "run-meta");
      meta.appendChild(el("span", "", fmtDate(run.created_at)));
      meta.appendChild(el("span", "", `#${run.id}`));
      if (run.latency_ms) meta.appendChild(el("span", "", fmtMs(run.latency_ms)));
      if (run.origin === "experiment") meta.appendChild(el("span", "", "实验记录"));
      main.appendChild(meta);
      card.appendChild(main);
      const actions = el("div", "run-actions");
      const star = el("button", "icon-btn" + (run.starred ? " is-starred" : ""));
      star.type = "button";
      star.title = run.starred ? "取消收藏" : "加入错题本";
      star.setAttribute("aria-label", star.title);
      star.innerHTML = run.starred ? ICONS.starFill : ICONS.star;
      star.addEventListener("click", async () => {
        try {
          const data = await api(`/api/runs/${run.id}/star`, { method: "POST", body: JSON.stringify({ starred: !run.starred }) });
          run.starred = !!data.starred;
          renderRuns();
          if (state.result && state.result.run_id === run.id) {
            state.resultStarred = run.starred;
          }
          showToast(run.starred ? "已加入错题本" : "已从错题本移除");
        } catch (e) {
          showToast(e.message || "操作失败", true);
        }
      });
      actions.appendChild(star);
      const view = el("button", "btn ghost tiny", "查看");
      view.type = "button";
      view.addEventListener("click", () => openRun(run.id));
      actions.appendChild(view);
      card.appendChild(actions);
      dom.runList.appendChild(card);
    }
  }

  async function openRun(runId) {
    try {
      const data = await api(`/api/runs/${runId}`);
      const run = data.run;
      const result = run.result || {};
      state.activeCaseId = run.case_id || "";
      state.resultStarred = !!run.starred;
      dom.codeInput.value = run.code || "";
      dom.descInput.value = result.description || "";
      dom.errorInput.value = run.error_text || "";
      updateCaseSelect(state.activeCaseId);
      setCaseLabel(state.activeCaseId);
      updateGutter();
      state.activeResultTab = (result.diff_stats && result.diff_stats.changed > 0) ? "diff" : "code";
      state.result = result;
      setTab("workbench");
      renderResult(result, { starred: run.starred, resetTab: true });
      window.scrollTo({ top: 0, behavior: "smooth" });
      showToast("已打开历史诊断记录");
    } catch (e) {
      showToast(e.message || "打开记录失败", true);
    }
  }

  /* ---------------- tabs / init ---------------- */
  function setTab(tab, opts = {}) {
    if (!["workbench", "cases", "mistakes"].includes(tab)) tab = "workbench";
    dom.tabs.forEach((p) => p.classList.toggle("is-active", p.dataset.panel === tab));
    dom.navBtns.forEach((b) => b.classList.toggle("is-active", b.dataset.tab === tab));
    if (window.location.hash !== "#" + tab) {
      history.replaceState(null, "", "#" + tab);
    }
    if (tab === "cases") renderCaseGrid();
    if (tab === "mistakes") loadRuns();
    if (opts.scroll !== false) window.scrollTo({ top: 0, behavior: "smooth" });
    if (tab === "workbench" && dom.codeInput) {
      // Do not steal focus on programmatic tab switch; user can click editor.
    }
  }

  function bindEvents() {
    dom.navBtns.forEach((btn) => {
      btn.addEventListener("click", () => setTab(btn.dataset.tab));
    });
    const brand = $("#brand-link");
    if (brand) {
      brand.addEventListener("click", (e) => {
        e.preventDefault();
        setTab("workbench");
        window.scrollTo({ top: 0, behavior: "smooth" });
      });
    }
    if (dom.caseSelect) {
      dom.caseSelect.addEventListener("change", () => {
        const id = dom.caseSelect.value;
        if (id) {
          loadCase(id, { switchTab: false, scroll: false, silent: true });
        } else {
          state.activeCaseId = "";
          setCaseLabel("");
          saveDraft();
        }
      });
    }
    if (dom.loadCaseBtn) {
      dom.loadCaseBtn.addEventListener("click", () => {
        if (!dom.caseSelect.value) {
          showToast("请先选择一个案例，或直接在编辑器中粘贴代码。", true);
          return;
        }
        loadCase(dom.caseSelect.value, { switchTab: false, scroll: false });
      });
    }
    if (dom.randomCaseBtn) dom.randomCaseBtn.addEventListener("click", loadRandomCase);
    if (dom.analyzeBtn) dom.analyzeBtn.addEventListener("click", runAnalysis);
    if (dom.clearBtn) dom.clearBtn.addEventListener("click", clearEditor);
    if (dom.codeInput) {
      dom.codeInput.addEventListener("input", () => {
        updateGutter();
        saveDraft();
      });
      dom.codeInput.addEventListener("scroll", () => {
        if (dom.gutter) dom.gutter.scrollTop = dom.codeInput.scrollTop;
      });
      dom.codeInput.addEventListener("keydown", (e) => {
        if (e.key === "Tab") {
          e.preventDefault();
          const start = dom.codeInput.selectionStart;
          const end = dom.codeInput.selectionEnd;
          const val = dom.codeInput.value;
          dom.codeInput.value = val.slice(0, start) + "    " + val.slice(end);
          dom.codeInput.selectionStart = dom.codeInput.selectionEnd = start + 4;
          updateGutter();
          saveDraft();
        }
      });
    }
    if (dom.descInput) dom.descInput.addEventListener("input", saveDraft);
    if (dom.errorInput) dom.errorInput.addEventListener("input", saveDraft);
    if (dom.runFilters) {
      dom.runFilters.addEventListener("click", (e) => {
        const btn = e.target.closest("[data-run-filter]");
        if (!btn) return;
        state.activeRunFilter = btn.dataset.runFilter;
        $$("[data-run-filter]", dom.runFilters).forEach((b) => b.classList.toggle("is-active", b === btn));
        renderRuns();
      });
    }
    if (dom.refreshRunsBtn) dom.refreshRunsBtn.addEventListener("click", loadRuns);
    window.addEventListener("hashchange", () => {
      const tab = window.location.hash.replace("#", "") || "workbench";
      setTab(tab, { scroll: false });
    });
  }

  async function init() {
    cacheDom();
    state.emptyResultHTML = dom.resultBody ? dom.resultBody.innerHTML : "";
    bindEvents();
    await Promise.all([loadHealth(), loadCases()]);
    const params = new URLSearchParams(window.location.search);
    const caseParam = params.get("case");
    let restored = false;
    if (caseParam && state.cases.some((c) => c.id === caseParam)) {
      loadCase(caseParam, { switchTab: false, scroll: false, silent: true });
    } else {
      restored = restoreDraft();
      if (!restored && !dom.codeInput.value.trim() && state.cases.length) {
        loadCase(state.cases[0].id, { switchTab: false, scroll: false, silent: true });
      }
    }
    const initialTab = (window.location.hash || "#workbench").replace("#", "");
    if (["workbench", "cases", "mistakes"].includes(initialTab)) {
      setTab(initialTab, { scroll: false });
    } else {
      setTab("workbench", { scroll: false });
    }
    updateGutter();
    // Optional demo/screenshot hook: /?case=cpp-01&autorun=1
    if (params.get("autorun") === "1") {
      setTimeout(() => runAnalysis(), 450);
    }
  }

  document.addEventListener("DOMContentLoaded", init);
})();
