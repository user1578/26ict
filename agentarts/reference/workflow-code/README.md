# AgentArts 代码节点参考

这里保存了早期 AgentArts 编排使用或准备使用的代码节点，以及手工恢复时可用的武汉模拟输入。恢复前请在原工作空间核对当前代码、入参、出参和版本绑定。完整编排还需要云端提示词、节点连线、版本依赖、模型和鉴权配置。

| 文件 | 用途 |
| --- | --- |
| `WF_Budget.py`、`WF_Verify.py` | 早期预算、约束核验节点。`main` 读取 JSON 字符串 `query`，输出 `result_json`。两份同名模拟输入位于 `fixtures/`。 |
| `01_budget_request.py`、`02_verify_request.py`、`03_summary.py` | 早期规划链的预算入参转换、核验入参转换和摘要节点。 |
| `agentarts_candidate_screen.py` | 开发阶段的候选筛选节点草稿。`main` 接收 `context_json`，也可分别接收 `query` 和 `model_result`。云端实际启用情况待核对。 |
| `fixtures/WF_PlanPipeline-demo.json`、`fixtures/WF_Replan-demo.json` | 早期初始规划和双异常重规划的模拟输入。 |

本地独立执行预算、核验节点的两个样例均返回 `PASS`，预算余额为 220 元。候选筛选草稿和上级目录中的契约 1.0 参考测试使用不同数据格式。交接入口见[项目交接](../../../docs/project_handoff.md)。
