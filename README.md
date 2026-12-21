# C++ 代码医生

> 基于 C++ 知识的代码修改和学习助手 —— 《人工智能导论》课程设计

一个可访问的 Web 应用：粘贴 C++ 代码，系统先做**真实编译与测试**，再让 **DeepSeek** 结合 **C++ 课程知识库**进行诊断，给出**最小修改**、**知识点讲解**和**同类练习**，并把每次学习记录存入 SQLite。

## 当前状态（2026-12-20）

- 20 个 C++ 案例 / 62 个自动测试已通过验证；15 篇知识库文档 / 77 个分块。
- 真实实验完成：4 种方案 × 20 个案例 = **80 次真实 DeepSeek 调用**，编译/测试通过率均为 100%；自动修复实际触发 0 次（已用受控单元测试验证修复回路）。
- 人工评分完成：20 个 v2_full 输出 × 5 个维度，均为 5 分；报告已如实标注单一评估者与天花板效应。
- 课程设计报告（25 页）见 `report/`（不随本仓库公开）。
- 仓库包含 `data/seed/experiment_seed.db`（仅 20 条 v2_full 真实输出与作者评分，用于公网 `/review` 演示）；完整 80 次实验库、报告与 API Key 不入库。
- 公网部署：**Render 免费 Web Service + GitHub** 已上线：<https://cpp-code-doctor.onrender.com>（部署日期 2026-12-20）。
- **公开实例当前为只读演示**：关闭 `/api/analyze` 与所有写接口，Render 端不保存 DeepSeek API Key；保留 20 个案例、20 条 v2_full 真实实验输出和作者评分，`/review` 可只读复核。
- 仓库地址：<https://github.com/SFH-080530/cpp-code-doctor>。
- **安全说明（2026-12-21）**：原公开执行版把访客 C++ 程序与 Web 服务放在同一容器并注入真实 DeepSeek Key，存在经进程环境变量读取密钥的风险；已暂停服务、移除 Render 端 Key、部署只读版并剥离编译子进程敏感环境变量。建议立即轮换旧 DeepSeek Key；恢复公开执行前必须迁移到独立沙箱/容器。详见 `docs/deployment.md`。

## 功能一览

- **真实编译与测试**：Windows 使用 MSVC，Linux/容器使用 g++；在临时目录编译运行，带超时、输出截断、高危 API 拦截。
- **知识库检索（RAG）**：15 篇原创 C++ 知识文档，按 `##` 分块，BM25 Top-5 检索，界面可追溯来源。
- **DeepSeek 诊断**：提示词 v2 要求行号定位、最小修改、教学结构、严格 JSON；默认 `deepseek-chat`。
- **自动修复闭环**：修复代码若编译/测试失败，把真实错误反馈给模型，最多 2 轮修复。
- **20 个 C++ 案例**：覆盖 7 类缺陷，每个案例 3–4 个自动测试；修复需通过全部测试。
- **学习记录与错题本**：SQLite 保存运行记录；支持收藏、历史查看、人工评分。
- **人工评估页** `/review`：作者对 20 个最终输出按 5 个维度评分，写入 SQLite。
- **实验分析**：`scripts/run_experiments.py` + `scripts/analyze_results.py` 生成 v1/v2 对比、消融指标与 CSV/JSON。
- **报告**：按附件2模板撰写，含系统设计、实验、AIGC 说明和参考文献（见 `report/`）。

## 快速开始（Windows 本地）

1. 确认已安装 Visual Studio 的“使用 C++ 的桌面开发”工作负载（提供 `cl.exe`）。本项目在 Visual Studio 18 Community / MSVC 14.51 上验证。
2. 复制环境文件并填入 DeepSeek API Key：

```powershell
Copy-Item .env.example .env
# 编辑 .env，把 DEEPSEEK_API_KEY= 后面填上你的 Key
```

3. 启动：

```powershell
python app/server.py
# 打开 http://127.0.0.1:8000
```

也可以用 Docker（Linux + g++）：

```powershell
docker build -t cpp-code-doctor .
docker run -p 8000:8000 --env-file .env -e APP_HOST=0.0.0.0 cpp-code-doctor
```

### Render 免费部署（已选择）

项目包含 `Dockerfile` 与 `render.yaml`。将仓库推到 GitHub 后，在 Render 创建 Web Service（Docker，Free），设置 `DEEPSEEK_API_KEY` 等环境变量即可。Render 免费实例 15 分钟无访问会休眠，冷启动约 30–90 秒；链接保持有效，SQLite 在重新部署时可能重置。

> 如果只是看界面，不调用真实模型，可临时设置 `LLM_MOCK=1`。**正式实验和报告数据必须关闭 mock。**

## 日常使用

- 打开首页，选择一个案例或粘贴代码，点击“开始诊断”。
- 结果包含：编译/测试证据、diff、修复后代码、知识讲解、知识库来源、测试明细。
- 点击“加入错题本”可收藏；在“错题本”页查看历史记录。
- 公开部署后，`/review` 页面用于作者人工评分。

## 实验流程

```powershell
# 1) 校验 20 个案例（参考修复必须全过，原始代码必须失败）
python scripts/check_cases.py

# 2) 运行真实实验（需要 DeepSeek API Key；LLM_MOCK 必须为 0）
python scripts/run_experiments.py --workers 2

# 3) 汇总指标（自动读取 SQLite，并合并人工评分）
python scripts/analyze_results.py

# 4) 生成图表与报告图片（在评分和实验完成后运行）
python scripts/make_charts.py
```

实验方案：

| 方案 | 说明 |
|---|---|
| `v1_full` | 初版提示词 v1 + 知识库 + 编译反馈，无自动修复 |
| `v2_full` | 最终版：提示词 v2 + 知识库 + 编译反馈 + 最多 2 轮自动修复 |
| `v2_no_rag` | 消融：去掉知识库，其余同 v2_full |
| `v2_no_tool` | 消融：去掉编译/测试反馈与自动修复，仅用知识库 |

## 人工评估

1. 运行 `scripts/run_experiments.py` 生成 v2_full 输出。
2. 打开 `/review`，对每个案例的 5 个维度打分（1–5）并填写评论。
3. 运行 `scripts/analyze_results.py` 汇总人工评分与自动指标。

> 人工评分由作者本人独立完成；报告会如实说明“单一评估者”的局限。AI 不参与打分。

## 目录结构

```
app/
  server.py        HTTP 服务与 API
  pipeline.py      分析编排（编译→检索→模型→验证→修复）
  compiler.py      MSVC/g++ 编译与测试工具
  kb.py            Markdown 分块 + BM25 检索
  llm.py           DeepSeek API 客户端
  prompts.py       提示词 v1/v2
  db.py            SQLite 数据层
  config.py        .env / 环境配置
  static/          前端页面（index.html / app.js / styles.css / review.*）
data/
  cases/           20 个案例与验证报告
  kb/              15 篇 C++ 知识文档
  eval/            实验指标、CSV、人工评分导出
  cpp_code_doctor.db（运行时生成）
scripts/
  check_cases.py
  run_experiments.py
  analyze_results.py
  make_charts.py / make_diagrams.py / screenshot.py
docs/
  MVP.md
  architecture.md
  deployment.md
  case_dataset_spec.md
  knowledge_base_plan.md
report/
  ...课程设计报告与图表
```

## 环境变量

详见 `.env.example`。关键项：

- `DEEPSEEK_API_KEY`：必填，DeepSeek 开放平台 Key；
- `DEEPSEEK_MODEL`：默认 `deepseek-chat`；
- `LLM_MOCK`：默认 `0`；只有界面联调时设为 `1`；
- `APP_HOST` / `APP_PORT`：本地默认 `127.0.0.1:8000`，容器默认 `0.0.0.0:8000`；
- `DAILY_LLM_LIMIT` / `MAX_REQUESTS_PER_MINUTE`：公开访问限流保护；
- `REVIEW_PAGE_ENABLED`：是否开放 `/review`。

## 安全与局限

- 当前原型通过临时目录、超时、输出限制和静态 API 扫描降低风险；生产级隔离建议使用独立容器/沙箱。
- 公开链接使用无登录 + 限流 + 每日额度；不要将 API Key 写入前端或仓库。
- 单文件 C++17、课程难度，不支持大型工程。
- BM25 为词法检索；可以扩展为向量/混合检索。
- 模型输出仍可能出错；系统以真实编译/测试结果、知识来源和自动修复闭环尽量降低风险，但不保证 100% 正确。

## 课程设计相关

- 指南：`附件1-人工智能导论-课程设计（大作业）指南.pptx`
- 报告模板：`reference/附件2-课程设计报告书.docx`
- 常见问题：`reference/附件4-课程设计报告书写存在的问题.docx`
- 详细设计：`docs/architecture.md`
- 部署说明：`docs/deployment.md`
- AIGC 使用情况：报告专章《AIGC工具辅助撰写报告说明》
