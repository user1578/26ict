# AgentArts 配置备份

2026-12-10 从西南-贵阳一的 AgentArts 控制台导出，保留原生 JSONL 结构。账号标识、鉴权字段、模型服务键、私有对象路径及带签名的下载链接均已清理。模型身份标识已在两个包中按相同映射替换。节点、连线、入参、出参及版本引用通过本地结构校验。

| 文件 | 内容 |
| --- | --- |
| [TravelGuard_Main.jsonl](TravelGuard_Main.jsonl) | 总控和五条已引用工作流。规划链和 `WF_Plan` 为 `v0.2.3-ab`，`WF_Replan` 为 `v0.2.5-ab`，预算和核验为 `v0.2.0-batch`。总控导出记录无独立发布版本字段。 |
| [TravelGuard_workflows.jsonl](TravelGuard_workflows.jsonl) | 六条工作流的单独备份，包含总控当前尚未引用的 `WF_IntentRouter`。文件含平台同时导出的草稿和依赖版本。 |

多城 `v0.2.6-ab` 的脱敏原生总控导出包、工作流绑定、独立探针、模拟输入及回滚摘要见发布目录： [v0.2.6-ab 发布与恢复说明](../releases/v0.2.6-ab/README.md) · [v0.2.6-ab TravelGuard_Main.jsonl](../releases/v0.2.6-ab/TravelGuard_Main.jsonl)。

先在独立测试空间通过「智能体管理 → 多智能体 → 导入」选择总控包，用「工作流 → 导入 AgentArts 工作流」按需恢复缺少的工作流。两个文件包含重合的依赖，导入时核对资源名称和版本，避免覆盖已有同名配置。依据导入结果重新绑定模型、模型供应商和鉴权，核对规划链及重规划链的子工作流版本。正式运行时、渠道、模型计费状态、入站 Key 和调测记录需在控制台单独管理。本轮完成了导出和本地结构校验，云端回导验收由 A 端接手。[多智能体管理](https://support.huaweicloud.com/lowcode-agentarts/agentarts_05_0284.html) · [工作流导入导出](https://support.huaweicloud.com/lowcode-agentarts/agentarts_05_0058.html)
