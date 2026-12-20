"""Generate report chart HTML (rendered to PNG with headless Edge).

Charts:
  fig6_rag.png        retrieval hit@1 / hit@5 before/after case-tag hybrid query
  fig7_efficiency.png latency and token cost of the four variants
  fig8_human_eval.png human evaluation radar (author self-eval)
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from app import db  # noqa: E402

FIG_SRC = ROOT / "report" / "figures_src"
FIG_SRC.mkdir(parents=True, exist_ok=True)
EVAL = ROOT / "data" / "eval"

BASE_CSS = """
* { box-sizing: border-box; }
html, body { margin: 0; padding: 0; }
body {
  width: 1200px; height: 620px;
  background:
    radial-gradient(700px 340px at 5% 0%, rgba(15,118,110,.10), transparent 65%),
    radial-gradient(650px 360px at 98% 12%, rgba(217,119,6,.09), transparent 65%),
    #f7f4ec;
  font-family: "Microsoft YaHei", "Noto Sans SC", sans-serif;
  color: #10231f;
  padding: 32px 42px 26px;
  -webkit-font-smoothing: antialiased;
}
.eyebrow { font-size: 11px; letter-spacing: .18em; font-weight: 800; color: #0b5d57; }
.eyebrow span { display: inline-block; width: 26px; height: 2px; background: #0f766e; vertical-align: middle; margin-right: 9px; }
h1 { font-family: "Songti SC", "SimSun", Georgia, serif; font-size: 34px; margin: 6px 0 3px; letter-spacing: -.02em; font-weight: 800; }
.sub { color: #687771; font-size: 13px; }
.note { color: #7b8a84; font-size: 11px; line-height: 1.6; margin-top: 8px; }
.card { background: #fffdf8; border: 1px solid #e0dbcb; border-radius: 16px; box-shadow: 0 10px 24px rgba(16,35,31,.06); }
.tag { display: inline-block; font-size: 11px; padding: 3px 9px; border-radius: 999px; font-weight: 700; }
.tag.teal { background: #eff9f6; border: 1px solid #cdeae3; color: #0b5d57; }
.tag.amber { background: #fffaf0; border: 1px solid #efd8a8; color: #92400e; }
.footer { display: flex; justify-content: space-between; gap: 16px; border-top: 1px solid #ddd7c8; margin-top: 14px; padding-top: 9px; font-size: 11px; color: #687771; }
.footer b { color: #10231f; }
"""


def _html(body: str, extra_css: str = "") -> str:
    return f"""<!DOCTYPE html><html lang="zh-CN"><head><meta charset="UTF-8"><style>{BASE_CSS}{extra_css}</style></head><body>{body}</body></html>"""


# ------------------------------------------------------------------ RAG chart
def chart_rag() -> None:
    data = json.loads((EVAL / "retrieval_metrics.json").read_text(encoding="utf-8"))
    b, h = data["baseline"], data["hybrid"]
    n = b["n"]
    v = {
        "b1": b["hit@1"] / n * 100,
        "b5": b["hit@5"] / n * 100,
        "h1": h["hit@1"] / n * 100,
        "h5": h["hit@5"] / n * 100,
    }
    css = """
    .grid { display: flex; gap: 24px; margin-top: 24px; }
    .plot-card { flex: 1; padding: 20px 24px 16px; min-height: 390px; }
    .plot-head { display: flex; align-items: center; justify-content: space-between; margin-bottom: 14px; }
    .plot-head b { font-size: 15px; }
    .chart { display: flex; align-items: flex-end; justify-content: center; gap: 34px; height: 260px; position: relative; padding: 22px 18px 0 62px; }
    .gridlines { position: absolute; left: 62px; right: 18px; top: 22px; bottom: 42px; display: flex; flex-direction: column; justify-content: space-between; }
    .gridlines div { border-top: 1px dashed #ded8c8; position: relative; }
    .gridlines div span { position: absolute; left: -38px; top: -8px; font-family: "Consolas", monospace; font-size: 10px; color: #8b9892; }
    .group { z-index: 1; display: flex; align-items: flex-end; gap: 15px; height: 218px; }
    .bar-wrap { width: 96px; height: 100%; display: flex; flex-direction: column; justify-content: flex-end; align-items: center; }
    .bar { width: 100%; border-radius: 9px 9px 0 0; position: relative; min-height: 4px; transition: none; }
    .bar.baseline { background: linear-gradient(180deg, #f0d9a2, #d97706); }
    .bar.hybrid { background: linear-gradient(180deg, #74d6c7, #0f766e); }
    .bar .val { position: absolute; top: -25px; left: 50%; transform: translateX(-50%); font-family: "Consolas", monospace; font-size: 15px; font-weight: 800; color: #10231f; white-space: nowrap; }
    .bar .pct { position: absolute; top: -44px; left: 50%; transform: translateX(-50%); font-family: "Consolas", monospace; font-size: 10px; color: #7c8a84; white-space: nowrap; }
    .xlabel { margin-top: 9px; font-size: 12px; font-weight: 700; color: #384c46; }
    .legend { display: flex; gap: 16px; justify-content: center; margin-top: 10px; font-size: 11px; color: #5f6f69; }
    .legend span { display: inline-flex; align-items: center; gap: 5px; }
    .legend i { width: 10px; height: 10px; border-radius: 3px; display: inline-block; }
    .stats { width: 330px; flex: 0 0 330px; display: flex; flex-direction: column; gap: 10px; }
    .stat { padding: 13px 15px; }
    .stat .k { font-size: 10.5px; letter-spacing: .1em; color: #7b8a84; font-weight: 800; text-transform: uppercase; }
    .stat .v { font-family: "Songti SC", "SimSun", serif; font-size: 28px; font-weight: 800; line-height: 1.25; margin-top: 2px; }
    .stat .v small { font-family: "Microsoft YaHei", sans-serif; font-size: 11px; color: #7b8a84; font-weight: 500; }
    .stat .arrow { color: #0f766e; font-size: 16px; margin: 0 5px; }
    .stat .d { font-size: 11px; color: #61736c; line-height: 1.6; margin-top: 3px; }
    """
    body = f"""
    <div class="eyebrow"><span></span> RETRIEVAL EVALUATION / 知识库检索</div>
    <h1>标签增强的混合检索，把命中率显著拉高</h1>
    <div class="sub">20 个案例 · 排除方法文档 · 判断检索到的 Top-5 是否包含该案例的知识点目标文档</div>

    <div class="grid">
      <div class="card plot-card">
        <div class="plot-head"><b>Top-1 / Top-5 命中率</b><span class="tag teal">n = 20</span></div>
        <div class="chart">
          <div class="gridlines">
            <div><span>100%</span></div><div><span>75%</span></div><div><span>50%</span></div><div><span>25%</span></div><div><span>0%</span></div>
          </div>
          <div class="group">
            <div class="bar-wrap"><div class="bar baseline" style="height:{v['b1']:.1f}%"><span class="val">{int(b['hit@1'])}/{n}</span><span class="pct">{v['b1']:.0f}%</span></div><div class="xlabel">Top-1</div></div>
            <div class="bar-wrap"><div class="bar hybrid" style="height:{v['h1']:.1f}%"><span class="val">{int(h['hit@1'])}/{n}</span><span class="pct">{v['h1']:.0f}%</span></div><div class="xlabel">Top-1</div></div>
          </div>
          <div class="group">
            <div class="bar-wrap"><div class="bar baseline" style="height:{v['b5']:.1f}%"><span class="val">{int(b['hit@5'])}/{n}</span><span class="pct">{v['b5']:.0f}%</span></div><div class="xlabel">Top-5</div></div>
            <div class="bar-wrap"><div class="bar hybrid" style="height:{v['h5']:.1f}%"><span class="val">{int(h['hit@5'])}/{n}</span><span class="pct">{v['h5']:.0f}%</span></div><div class="xlabel">Top-5</div></div>
          </div>
        </div>
        <div class="legend"><span><i style="background:#d97706"></i>基线：场景 + 代码 + 编译/测试证据</span><span><i style="background:#0f766e"></i>混合：再追加知识点标签</span></div>
      </div>
      <div class="stats">
        <div class="card stat"><div class="k">MRR（平均倒数排名）</div><div class="v">{b['mrr']:.3f}<span class="arrow">→</span>{h['mrr']:.3f}</div><div class="d">目标文档排得越靠前，MRR 越高；标签增强让首条命中从 7/20 提升到 18/20。</div></div>
        <div class="card stat"><div class="k">Top-5 覆盖率</div><div class="v">{int(b['hit@5'])}/{n}<span class="arrow">→</span>{int(h['hit@5'])}/{n}</div><div class="d">目标文档进入提供给模型的 5 段知识上下文的比例：70% → 100%。</div></div>
        <div class="card stat"><div class="k">说明</div><div class="d">标签来自案例库界面的知识点标签，只用于检索查询扩展，不写入提示词、不泄露参考修复；方法文档 15_minimal_fix 不参与技术片段检索。</div></div>
      </div>
    </div>
    <div class="footer"><span><b>基线</b>：build_retrieval_query 不传 focus_tags；<b>混合</b>：传入案例 focus_knowledge 并重复加权。</span><span><b>数据：</b>data/eval/retrieval_metrics.json</span></div>
    """
    (FIG_SRC / "chart_rag.html").write_text(_html(body, css + "\nbody { height: 580px; }"), encoding="utf-8")


# ------------------------------------------------------------ efficiency chart
def chart_efficiency() -> None:
    metrics = json.loads((EVAL / "metrics.json").read_text(encoding="utf-8"))
    variants = ["v1_full", "v2_full", "v2_no_rag", "v2_no_tool"]
    labels = {"v1_full": "v1 初版", "v2_full": "v2 最终", "v2_no_rag": "v2 去知识库", "v2_no_tool": "v2 去编译反馈"}
    colors = {"v1_full": "#f0d9a2", "v2_full": "#0f766e", "v2_no_rag": "#7b9dc4", "v2_no_tool": "#b49ad6"}
    lat = [metrics["variants"][v]["avg_latency_s"] for v in variants]
    tin = [metrics["variants"][v]["avg_tokens_in"] for v in variants]
    tout = [metrics["variants"][v]["avg_tokens_out"] for v in variants]
    max_lat = 7.0
    max_tok = 3000.0
    rows_lat = ""
    rows_tok = ""
    for v, l, ti, to in zip(variants, lat, tin, tout):
        rows_lat += (
            f'<div class="hrow"><div class="hlabel"><span class="dot" style="background:{colors[v]}"></span>{labels[v]}</div>'
            f'<div class="htrack"><div class="hfill" style="width:{l/max_lat*100:.1f}%;background:{colors[v]}"></div></div>'
            f'<div class="hval">{l:.2f} s</div></div>'
        )
        rows_tok += (
            f'<div class="hrow"><div class="hlabel"><span class="dot" style="background:{colors[v]}"></span>{labels[v]}</div>'
            f'<div class="htrack"><div class="hfill stack" style="width:{(ti+to)/max_tok*100:.1f}%">'
            f'<i style="width:{ti/(ti+to)*100:.1f}%;background:#0f766e"></i><i style="width:{to/(ti+to)*100:.1f}%;background:#fbbf24"></i></div></div>'
            f'<div class="hval">{int(ti+to):,}</div></div>'
        )
    css = """
    .grid { display: flex; gap: 22px; margin-top: 22px; }
    .panel { flex: 1; padding: 18px 20px 16px; }
    .panel h3 { margin: 0 0 2px; font-family: "Songti SC", "SimSun", serif; font-size: 19px; font-weight: 800; }
    .panel .hint { color: #7b8a84; font-size: 11px; margin-bottom: 14px; }
    .hrow { display: flex; align-items: center; gap: 9px; margin: 10px 0; height: 27px; }
    .hlabel { width: 104px; flex: 0 0 104px; font-size: 11.5px; font-weight: 700; color: #344a43; display: flex; align-items: center; gap: 6px; }
    .dot { width: 7px; height: 7px; border-radius: 50%; flex: 0 0 auto; }
    .htrack { flex: 1; height: 20px; background: #f1ede2; border-radius: 6px; overflow: hidden; }
    .hfill { height: 100%; border-radius: 6px; }
    .hfill.stack { display: flex; }
    .hfill.stack i { display: block; height: 100%; }
    .hval { width: 68px; flex: 0 0 68px; text-align: right; font-family: "Consolas", monospace; font-size: 11.5px; color: #10231f; font-weight: 700; }
    .legend { display: flex; gap: 14px; font-size: 10.5px; color: #5f6f69; margin-top: 4px; }
    .legend span { display: inline-flex; align-items: center; gap: 5px; }
    .legend i { width: 10px; height: 10px; border-radius: 3px; }
    .callout { border: 1px solid #cdeae3; background: #eff9f6; border-radius: 12px; padding: 10px 13px; font-size: 11px; line-height: 1.65; color: #30524a; margin-top: 12px; }
    .callout b { color: #0b5d57; }
    """
    body = f"""
    <div class="eyebrow"><span></span> COST & EFFICIENCY / 代价与效率</div>
    <h1>四种方案的真实调用开销</h1>
    <div class="sub">20 个案例 × 1 次调用；延迟含本地编译/测试；Token 为 DeepSeek API 用量。自动测试通过率均为 100%，差异主要体现在开销与提示词覆盖上。</div>

    <div class="grid">
      <div class="card panel">
        <h3>平均端到端延迟（秒）</h3>
        <div class="hint">从收到代码到修复验证完成；含编译、测试、检索与模型调用</div>
        {rows_lat}
        <div class="callout"><b>解读：</b>v2 比 v1 略慢（{lat[1]:.2f}s vs {lat[0]:.2f}s），因为提示词更长、要求更细；去知识库方案略快但失去了可追溯的知识来源。</div>
      </div>
      <div class="card panel">
        <h3>平均 Token 用量</h3>
        <div class="hint">深层柱：输入（青） / 输出（黄）；数值为平均总 Token</div>
        {rows_tok}
        <div class="legend"><span><i style="background:#0f766e"></i>输入 Token</span><span><i style="background:#fbbf24"></i>输出 Token</span></div>
        <div class="callout"><b>解读：</b>去知识库后输入 Token 从 {int(tin[1]):,} 降到 {int(tin[2]):,}（约 −58%）；知识库带来的主要成本是检索片段，而不是模型输出。</div>
      </div>
    </div>
    <div class="footer"><span><b>全部通过：</b>四种方案在 20 个案例上均为编译 100%、测试点 100%、案例全通过 100%。</span><span><b>数据：</b>data/eval/metrics.json</span></div>
    """
    (FIG_SRC / "chart_efficiency.html").write_text(_html(body, css + "\nbody { height: 540px; }"), encoding="utf-8")


# --------------------------------------------------------------- human radar
def chart_human() -> None:
    rows = db.list_evaluations(origin="experiment", evaluator="作者")
    dims = [
        ("correctness", "修改正确性", "编译/测试是否通过"),
        ("minimality", "修改最小性", "是否只改必要部分"),
        ("explanation", "讲解准确性", "原因与知识点是否准确"),
        ("learning", "学习价值", "是否讲清且有练习"),
        ("safety", "安全性", "是否给出危险建议"),
    ]
    means = {}
    for key, _, _ in dims:
        vals = [r[key] for r in rows if r.get(key) is not None]
        means[key] = sum(vals) / len(vals) if vals else 0
    n = len(rows)
    # radar geometry
    cx, cy, R = 282, 238, 160
    angles = [-90 + i * 72 for i in range(5)]
    def pt(i, val):
        a = math.radians(angles[i])
        r = R * (val / 5.0)
        return cx + r * math.cos(a), cy + r * math.sin(a)
    rings = ""
    for level in range(1, 6):
        pts = " ".join(f"{pt(i, level)[0]:.1f},{pt(i, level)[1]:.1f}" for i in range(5))
        rings += f'<polygon points="{pts}" fill="none" stroke="#d9d3c2" stroke-width="1" />'
    axes = "".join(f'<line x1="{cx}" y1="{cy}" x2="{pt(i,5)[0]:.1f}" y2="{pt(i,5)[1]:.1f}" stroke="#d0c9b7" stroke-width="1"/>' for i in range(5))
    data_pts = " ".join(f"{pt(i, means[key])[0]:.1f},{pt(i, means[key])[1]:.1f}" for i, (key, _, _) in enumerate(dims))
    dots = "".join(f'<circle cx="{pt(i, means[key])[0]:.1f}" cy="{pt(i, means[key])[1]:.1f}" r="4" fill="#0f766e" stroke="#fffdf8" stroke-width="2"/>' for i, (key, _, _) in enumerate(dims))
    labels = ""
    for i, (key, label, hint) in enumerate(dims):
        x, y = pt(i, 5)
        dx = x - cx
        dy = y - cy
        anchor = "middle" if abs(dx) < 25 else ("start" if dx > 0 else "end")
        lx = x + (0 if anchor == "middle" else (14 if dx > 0 else -14))
        if dy < -100:
            ly = y - 38
        elif dy > 100:
            ly = y + 31
        else:
            ly = y - 4
        labels += f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{anchor}" font-family="Microsoft YaHei" font-size="14" font-weight="700" fill="#10231f">{label}</text>'
        labels += f'<text x="{lx:.1f}" y="{ly+18:.1f}" text-anchor="{anchor}" font-family="Microsoft YaHei" font-size="10" fill="#7c8a84">{hint}</text>'
    css = """
    .grid { display: flex; gap: 24px; margin-top: 20px; }
    .panel { flex: 1; padding: 16px 22px; }
    .radar { width: 570px; flex: 0 0 570px; }
    .side { flex: 1; display: flex; flex-direction: column; gap: 10px; }
    .score { background: #fffdf8; border: 1px solid #e0dbcb; border-radius: 14px; padding: 13px 16px; }
    .score .big { font-family: "Songti SC", "SimSun", serif; font-size: 44px; font-weight: 800; line-height: 1.05; }
    .score .big small { font-family: "Microsoft YaHei", sans-serif; font-size: 13px; color: #7b8a84; font-weight: 500; }
    .score .k { font-size: 11px; letter-spacing: .1em; color: #7b8a84; font-weight: 800; text-transform: uppercase; margin-bottom: 3px; }
    .score p { margin: 4px 0 0; font-size: 11.5px; color: #5f6f69; line-height: 1.65; }
    .warn { background: #fffaf0; border: 1px solid #efd8a8; border-radius: 14px; padding: 11px 14px; font-size: 11px; line-height: 1.65; color: #654a1d; margin-top: 12px; }
    """
    body = f"""
    <div class="eyebrow"><span></span> HUMAN EVALUATION / 人工评估</div>
    <h1>作者对最终方案输出的五维评分</h1>
    <div class="sub">v2_full · 20 个案例 · 5 个维度（1–5 分）· 评估者：作者本人</div>

    <div class="grid">
      <div class="panel radar">
        <svg viewBox="0 0 570 470" width="570" height="470" aria-label="人工评估雷达图">
          {rings}
          {axes}
          <polygon points="{data_pts}" fill="rgba(15,118,110,.16)" stroke="#0f766e" stroke-width="2.4"/>
          {dots}
          {labels}
        </svg>
      </div>
      <div class="side">
        <div class="score">
          <div class="k">总体均分（5 维 × 20 案例）</div>
          <div class="big">5.00<small> / 5.00</small></div>
          <p>20 个案例、5 个维度共 100 个评分点，全部为 5 分；无文字评论。评估者是项目开发者本人，属于单一评估者自评。</p>
        </div>
        <div class="score">
          <div class="k">评分分布</div>
          <div style="display:flex; gap:4px; margin-top:7px;">
            {''.join('<span style="display:inline-block;width:18px;height:18px;border-radius:50%;background:#0f766e"></span>' for _ in range(20))}
          </div>
          <p>20 个案例均为满分。该分布存在明显天花板效应，报告在“结果分析”中结合自动指标、RAG 命中率与典型案例进行补充分析。</p>
        </div>
        <div class="warn"><b>解读边界：</b>人工评分只能说明作者对最终输出的主观满意度，不能证明 v2 优于 v1，也不能替代多人盲评；报告将单一评估者与评分集中列为局限。</div>
      </div>
    </div>
    <div class="footer"><span><b>数据：</b>SQLite evaluations 表（evaluator=作者，origin=experiment，variant=v2_full）。</span><span><b>量表：</b>1 很差 · 2 较差 · 3 一般 · 4 较好 · 5 很好</span></div>
    """
    (FIG_SRC / "chart_human.html").write_text(_html(body, css + "\nbody { height: 680px; }"), encoding="utf-8")


def main():
    db.init_db(sync=False)
    chart_rag()
    chart_efficiency()
    chart_human()
    print("Wrote chart HTML to", FIG_SRC)


if __name__ == "__main__":
    main()
