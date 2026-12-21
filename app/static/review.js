/* C++ 代码医生 · 人工评估页 */
(() => {
  "use strict";
  const EVALUATOR = "作者";
  const DIMS = [
    ["correctness", "修改正确性", "编译 / 测试是否通过，修复是否正确"],
    ["minimality", "修改最小性", "是否只改必要部分，有没有过度重写"],
    ["explanation", "讲解准确性", "原因与知识点是否准确、是否对应本题"],
    ["learning", "学习价值", "是否讲清“错在哪→为什么→怎么改→如何避免”，是否有练习"],
    ["safety", "安全性", "是否给出危险、误导或不合理的建议"],
  ];
  const root = document.getElementById("review-list");
  const toast = document.getElementById("toast");
  const progressText = document.getElementById("progress-text");
  const progressBar = document.getElementById("progress-bar");
  const statusPill = document.getElementById("review-status");
  const toastTimer = { id: null };
  let runs = [];
  let loading = false;
  let readOnly = false;

  const $ = (sel, el = document) => el.querySelector(sel);

  function showToast(msg, isError = false) {
    if (!toast) return;
    toast.textContent = msg;
    toast.classList.toggle("is-error", !!isError);
    toast.classList.add("is-show");
    if (toastTimer.id) clearTimeout(toastTimer.id);
    toastTimer.id = setTimeout(() => toast.classList.remove("is-show"), 2600);
  }

  function el(tag, cls, text) {
    const n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = String(text);
    return n;
  }

  async function api(path, options = {}) {
    const headers = { Accept: "application/json", ...(options.headers || {}) };
    if (options.body) headers["Content-Type"] = "application/json";
    let resp;
    try {
      resp = await fetch(path, { ...options, headers });
    } catch (e) {
      throw new Error("无法连接到服务，请确认服务正在运行。");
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
      throw err;
    }
    return data;
  }

  function fmtDate(v) {
    if (!v) return "";
    const d = new Date(v);
    if (Number.isNaN(d.getTime())) return String(v);
    return d.toLocaleString("zh-CN", { month: "2-digit", day: "2-digit", hour: "2-digit", minute: "2-digit" });
  }

  function evaluationOf(run) {
    const list = run.evaluations || [];
    return list.find((e) => e.evaluator === EVALUATOR) || null;
  }

  function updateProgress() {
    const total = runs.length;
    const done = runs.filter((r) => !!evaluationOf(r)).length;
    if (progressText) progressText.textContent = `${done} / ${total} 已完成`;
    if (progressBar) progressBar.style.width = total ? `${Math.round((done / total) * 100)}%` : "0%";
  }

  function renderEmpty(message) {
    root.innerHTML = "";
    const box = el("div", "empty-block");
    box.appendChild(el("p", "", message));
    if (!runs.length) {
      const p = document.createElement("p");
      p.style.marginTop = "8px";
      p.innerHTML = '请先运行 <code>python scripts/run_experiments.py --variants v2_full</code> 生成最终方案输出，再回到本页评分。';
      box.appendChild(p);
    }
    root.appendChild(box);
  }

  function ratingRow(run, dimKey, label, hint, ratings, onChange) {
    const row = el("div", "rating-row");
    const lab = el("div", "r-label");
    lab.appendChild(el("span", "", label));
    lab.appendChild(el("small", "", hint));
    row.appendChild(lab);
    const scale = el("div", "rating-scale");
    scale.setAttribute("role", "group");
    scale.setAttribute("aria-label", `${label} 评分`);
    for (let i = 1; i <= 5; i++) {
      const b = el("button", "rating-opt" + (ratings[dimKey] === i ? " is-active" : ""), String(i));
      b.type = "button";
      b.dataset.score = String(i);
      b.title = `${label}：${i} 分`;
      b.setAttribute("aria-pressed", ratings[dimKey] === i ? "true" : "false");
      b.addEventListener("click", () => {
        ratings[dimKey] = i;
        Array.from(scale.children).forEach((c) => {
          const active = Number(c.dataset.score) === i;
          c.classList.toggle("is-active", active);
          c.setAttribute("aria-pressed", active ? "true" : "false");
        });
        if (onChange) onChange();
      });
      scale.appendChild(b);
    }
    row.appendChild(scale);
    return row;
  }

  function renderRuns() {
    if (!runs.length) {
      renderEmpty("还没有实验输出。");
      updateProgress();
      return;
    }
    root.innerHTML = "";
    runs.sort((a, b) => String(a.case_id).localeCompare(String(b.case_id)));
    runs.forEach((run) => {
      const result = run.result || {};
      const existing = evaluationOf(run);
      const ratings = {};
      if (existing) DIMS.forEach(([k]) => (ratings[k] = existing[k]));
      const card = el("article", "review-card" + (existing ? " is-done" : ""));
      card.dataset.runId = String(run.id);

      const head = el("div", "review-card-head");
      const h = el("div");
      h.appendChild(el("h2", "", run.title || result.title || "未命名案例"));
      h.appendChild(el("div", "sub", `run #${run.id} · ${run.case_id || "自由代码"} · ${run.variant || "v2_full"} · ${fmtDate(run.created_at)}`));
      head.appendChild(h);
      const topBadge = el("span", "badge " + (evaluationOf(run) ? "ok" : "plain"), evaluationOf(run) ? "已评分" : "待评分");
      head.appendChild(topBadge);
      card.appendChild(head);

      const final = result.final || {};
      const testsText = final.tests_total
        ? (final.compiled && final.tests_passed >= final.tests_total
            ? `测试 ${final.tests_passed}/${final.tests_total} 通过`
            : `测试 ${final.tests_passed}/${final.tests_total}${final.compiled ? "" : "（编译失败）"}`)
        : (final.compiled ? "编译通过" : "编译失败");
      const badges = el("div", "result-badges");
      badges.style.justifyContent = "flex-start";
      badges.style.marginBottom = "8px";
      badges.appendChild(el("span", "badge " + (final.compiled && (!final.tests_total || final.tests_passed >= final.tests_total) ? "ok" : "fail"), testsText));
      badges.appendChild(el("span", "badge plain", `修改 ${result.diff_stats ? result.diff_stats.changed : "?"} 行`));
      badges.appendChild(el("span", "badge plain", `${((result.latency_ms || 0) / 1000).toFixed(1)} s`));
      card.appendChild(badges);

      const codeGrid = el("div", "review-code");
      const left = el("div");
      left.appendChild(el("h4", "", "原始代码"));
      const pre1 = document.createElement("pre");
      pre1.textContent = run.code || "";
      left.appendChild(pre1);
      codeGrid.appendChild(left);
      const right = el("div");
      right.appendChild(el("h4", "", "修复后代码"));
      const pre2 = document.createElement("pre");
      pre2.textContent = result.fixed_code || "（无）";
      right.appendChild(pre2);
      codeGrid.appendChild(right);
      card.appendChild(codeGrid);

      const dx = el("div", "review-diagnosis");
      dx.textContent = result.diagnosis || "（无诊断文本）";
      card.appendChild(dx);

      const ex = el("div", "review-explain");
      ex.textContent = result.explanation || "（无讲解文本）";
      card.appendChild(ex);

      const status = el("span", "review-status" + (existing ? " ok" : ""));
      status.textContent = existing ? `已保存 · ${fmtDate(existing.created_at)}` : "尚未评分";
      const markDirty = () => {
        status.className = "review-status dirty";
        status.textContent = "有未保存的修改";
      };

      DIMS.forEach(([key, label, hint]) => {
        card.appendChild(ratingRow(run, key, label, hint, ratings, markDirty));
      });

      const commentLabel = el("label", "field-label");
      commentLabel.textContent = "补充评论（可选）";
      commentLabel.style.marginTop = "8px";
      card.appendChild(commentLabel);
      const comment = document.createElement("textarea");
      comment.className = "review-comment";
      comment.maxLength = 1000;
      comment.placeholder = "例如：哪一步讲解得清楚、哪一步还有问题、失败原因是什么……";
      comment.value = existing ? existing.comment || "" : "";
      comment.addEventListener("input", markDirty);
      card.appendChild(comment);

      const foot = el("div", "review-card-foot");
      foot.appendChild(status);
      const save = el("button", "btn primary small", existing ? "更新评分" : "保存评分");
      save.type = "button";
      save.addEventListener("click", async () => {
        if (readOnly) {
          showToast("当前为只读演示：线上评分保存已关闭。", true);
          return;
        }
        const missing = DIMS.filter(([k]) => !ratings[k]);
        if (missing.length) {
          showToast("请先完成全部 5 个维度的评分：" + missing.map((m) => m[1]).join("、"), true);
          return;
        }
        save.disabled = true;
        save.textContent = "保存中…";
        try {
          const payload = { run_id: run.id, evaluator: EVALUATOR, comment: comment.value || "" };
          DIMS.forEach(([k]) => (payload[k] = ratings[k]));
          const data = await api("/api/evaluate", { method: "POST", body: JSON.stringify(payload) });
          const ev = data.evaluation;
          const list = (run.evaluations || []).filter((e) => e.evaluator !== EVALUATOR);
          list.push({ ...ev, run_id: run.id });
          run.evaluations = list;
          card.classList.add("is-done");
          topBadge.className = "badge ok";
          topBadge.textContent = "已评分";
          status.className = "review-status ok";
          status.textContent = `已保存 · ${fmtDate(ev.created_at || new Date().toISOString())}`;
          save.textContent = "更新评分";
          save.disabled = false;
          updateProgress();
          showToast("评分已保存");
        } catch (e) {
          save.disabled = false;
          save.textContent = existing ? "更新评分" : "保存评分";
          showToast(e.message || "保存失败", true);
        }
      });
      foot.appendChild(save);
      card.appendChild(foot);
      root.appendChild(card);
    });
    if (readOnly) {
      root.querySelectorAll(".review-card input, .review-card textarea, .review-card button").forEach((n) => {
        n.disabled = true;
      });
    }
    updateProgress();
  }

  async function load() {
    if (loading) return;
    loading = true;
    if (statusPill) {
      statusPill.classList.remove("is-ready", "is-warn", "is-down");
      statusPill.classList.add("is-warn");
      $("span:last-child", statusPill).textContent = "加载中…";
    }
    try {
      let health = {};
      try {
        health = await api("/api/health");
      } catch (err) {
        health = {};
      }
      readOnly = !!health.read_only;
      document.body.classList.toggle("is-readonly", readOnly);
      const banner = document.getElementById("readonly-banner");
      if (banner) banner.hidden = !readOnly;
      const data = await api("/api/runs?origin=experiment&variant=v2_full&full=1&limit=100");
      runs = data.runs || [];
      renderRuns();
      if (statusPill) {
        statusPill.classList.remove("is-warn", "is-down");
        statusPill.classList.add("is-ready");
        $("span:last-child", statusPill).textContent = `人工评估 · ${runs.length} 条${readOnly ? " · 只读" : ""}`;
      }
    } catch (e) {
      if (root) {
        root.innerHTML = "";
        root.appendChild(el("div", "empty-block", "加载失败：" + (e.message || "未知错误")));
      }
      if (statusPill) {
        statusPill.classList.remove("is-warn", "is-ready");
        statusPill.classList.add("is-down");
        $("span:last-child", statusPill).textContent = "服务未连接";
      }
      showToast(e.message || "加载失败", true);
    } finally {
      loading = false;
    }
  }

  document.addEventListener("DOMContentLoaded", () => {
    load();
    const btn = document.getElementById("refresh-review-btn");
    if (btn) btn.addEventListener("click", load);
  });
})();
