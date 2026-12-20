# 公网演示用种子数据库

`experiment_seed.db` 是从本地真实实验数据库复制并筛选得到的只读种子：

- 仅保留 `origin='experiment'`、`variant='v2_full'` 的 20 次真实 DeepSeek 运行（run #28–#47、#52）；
- 仅保留这 20 次运行对应的 20 条作者人工评分；
- 保留 20 个案例和 77 个知识库分块；
- 不包含 `.env`、API Key、应用运行记录或其他变体运行。

用途：Render 实例首次启动时，`/review` 页面可以直接看到报告 4.6 节所述的 20 个 v2_full 输出和作者评分。新产生的公网运行写入容器内 SQLite；Render 免费实例重建时可能重置为新种子。

来源：`data/cpp_code_doctor.db`（真实实验聚合库）；生成步骤见会话记录/`scripts/`。
