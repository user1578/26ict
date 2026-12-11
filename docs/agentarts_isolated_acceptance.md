# TravelGuard AgentArts 隔离恢复与验收记录

日期为 2026-12-11（北京时间）。作业分支为 `hsh/integration-route-weather`，配置基线为 `19fca3881bf117b503ad55a63247a13a232cd882`。本轮沿用上一轮审计确认的备份、版本绑定和 `WF_Verify` 草稿差异。 [上一轮审计](agentarts_restore_checklist.md) · [项目交接](project_handoff.md) · [备份说明](../agentarts/exports/README.md)

## 隔离回导与模型鉴权

| 项目 | 本轮结果 |
| --- | --- |
| 可用隔离目标 | Playwright 登录西南-贵阳一后，多智能体列表只见 `TravelGuard_Main`，智能体管理可见控件中未找到独立工作空间的切换或创建入口。资源与订阅显示体验版。同一控制台切到华北-北京四时提示该区域暂不支持所选服务。华为云新版说明已下线团队空间功能，成员与权限文档说明以租户为资源隔离边界。当前访问范围内没有确认到可回导的独立目标。 |
| 回导资源 | 无新增回导对象。本轮在没有确认隔离边界的情况下保留正式空间上的全部资源。两个 JSONL 已实际解析并用于准备和离线验收，正式运行时保持原绑定。 |
| 创建与费用 | 现有体验版本身免费，关联云服务可能按使用量计费。当前没有可核实为免费且满足隔离要求的创建入口。可继续的条件是提供已开通 AgentArts 的测试租户，或已由管理员验证隔离边界的项目及其费用和授权。 |
| 免费模型额度 | `资源与订阅` 确认当前租户仍有免费模型试运行额度。找到测试目标后重新核对该目标的免费额度和可用模型。 |
| 模型配置 | 依据已审计的快照，`TravelGuard_Main` 控制器、`WF_Plan` 与 `WF_Replan` 的执行模型均为 `deepseek-v4.1-flash-1017`。控制器模型对象未显式带鉴权引用，两个 LLM 节点有引用。本轮通过 Playwright 在西南-贵阳一 MaaS 预置服务核实 `DeepSeek-V4.1-Flash-1017` 状态为「未开通」。脱敏包的供应商和凭据字段不能作为测试环境的可调用凭据。目标环境的模型绑定、实际出站及子流程是否正确继承凭据仍待验收。确定性预算、核验工作流不需要附加 LLM 调用。 |

恢复目标确认后，使用 [总控主包](../agentarts/exports/TravelGuard_Main.jsonl) 开始。只接受清单里的五个依赖版本，核对导入预览及目标 ID 与版本 ID 映射。以发布版 `WF_Verify v0.2.0-batch` 的 `verify_one` 代码为准，跳过独立包中的错误草稿。`WF_IntentRouter` 保留独立。测试链完整通过前不建立正式运行时或渠道。 [团队空间变更](https://support.huaweicloud.com/wtsnew-agentarts/index.html) · [资源隔离](https://support.huaweicloud.com/resources-members-agentarts/agentarts_15_0002.html) · [计费概述](https://support.huaweicloud.com/price-agentarts/agentarts_08_0002.html) · [资源与订阅](https://support.huaweicloud.com/resources-members-agentarts/agentarts_15_0011.html)

## 业务验收

本轮两条隔离云端链路均待执行。当前清单中的 `PASS`、`FAIL` 和 `UNKNOWN` 是本地执行备份中的确定性代码节点所得，模型提案由测试固定。项目保留了四份可以逐项复制到隔离控制台的模拟输入，没有生成云端响应或调用链记录。 [验收输入](../tests/fixtures/agentarts_console_inputs.json) · [离线验收](../tests/test_agentarts_backup_acceptance.py)

| 用例 | 已验证的本地结果 | 云端补验 |
| --- | --- | --- |
| `plan_alternatives` | 两个不同候选分别核算为 `45.00`、`65.00` 元，逐项核验 `PASS`，保留主推与备选。 | 总控只调规划链，依次见 `WF_Plan`、`WF_Budget` 和 `WF_Verify` 的实际调用。 |
| `plan_screening` | 三个候选分别为 `PASS`、超预算 `FAIL`、缺票价证据 `UNKNOWN`。逐候选 `option_id` 对齐。 | 若模型先筛掉违规候选，用单节点调试补证该候选触发 `FAIL`，并验证总控链路没有绕过筛选。 |
| 发车站到站硬约束 | 两份候选在预算通过的情况下因晚于到站截止而 `FAIL`，聚合为 `no_feasible_plan`，主推为空。 | 核对两份候选的独立返程检查均生效。 |
| `replan_single`、`replan_double` | 单闭馆和连续双闭馆分别保留对应全部有效事件、未受影响活动和锁定活动。已付款及两种退款状态保留，费用差额为 `-50.00`、`-75.00` 元。回显基线版本及两种修订号，`auto_submit=false`。 | 捕获总控、重规划、预算与核验实际轨迹，检查模型是否提出符合证据的最小变更。 |
| 双异常漏回显第二起 | 备份代码返回 `needs_information` 及空白候选数组。 | 验证两起异常都进入云端轨迹，遗漏一项时不产生正式候选。 |

继续云端验收时，从输入文件复制单个用例对象到测试总控，并记录测试应用/工作流版本、测试时间、脱敏输入输出、节点次序与候选逐项状态。不保存凭据、Cookie、账户标识或业务数据。控制台试运行能验证工作流行为，`ModelArts.81002` 正式出站修复还需要对获准的隔离运行时做独立验证。

## ModelArts.81002 与三端联调

`ModelArts.81002` 表示 MaaS 接收到的 `Authorization` 缺失或未使用 `Bearer` 格式。现有 B 端客户端已经对 **AgentArts 运行时入站**发送 `Authorization: Bearer`。旧正式故障发生在 **AgentArts 至 MaaS 的出站**。应在测试环境核对每个执行模型节点的供应商、出站凭据引用及最终请求标头类型。不要用入站 Key 替代模型 Key。由于隔离出站测试尚未执行，错误未确认解决。 [MaaS 错误码](https://support.huaweicloud.com/model-call-maas/model-call-035.html) · [B 端客户端](../backend/app/agentarts_client.py)

- B 端保持现有请求、解析和确认逻辑。对照备份中的 `travelguard.plan.v1` 与 `travelguard.replan.v1`，B 核对 `request_id`、工作流、证据模式及确认标志，重规划还核对正式版本、修订号、有效异常 ID、锁定活动、付款与退款。B 对合格候选再次确定性复核。模拟用例适用于控制台业务验收，正式 B 接口还需使用已授权的真实证据做 SSE/JSON 兼容性试验。 [后端接入](../backend/app/agentarts_planning.py) · [响应解析](../backend/app/agentarts_response.py)
- 单目的地前端沿用原来源标签位置。当前候选只有同时具备后端确认的连接状态、`validated` 状态和候选 ID 才显示为 AgentArts 推荐。执行失败、未配置、证据不足、待核验或无可用候选会显示规则来源。模拟结果保留演示标记，跨城规则规划保持原入口。未改 CSS、插图、动画、草案和正式确认逻辑。 [来源判断](../frontend/src/services/recommendations.ts) · [推荐面板](../frontend/src/components/RecommendationPanel.tsx)
- 本地复验通过前端 30 项测试、生产构建与 lint，后端与意图路由 388 项测试，导出备份专项 6 项测试。另用本地 Playwright 验证了演示、后端确认的 AgentArts 候选及规则降级三种页面状态，及切换候选后的来源变化。浏览器验收使用本地模拟响应，专项测试只执行两条链的确定性节点。

## 正式运行时切换条件

`travelguard-ab-021` 从 `v0.2.2-ab` 更新到 `v0.2.5-ab` 尚不满足条件。需先取得隔离回导记录、正确绑定 `WF_Verify` 等全部依赖、验证两个入口的真实轨迹及正式出站鉴权，并确认 B/C 全链路与权限。正式切换需要另行确认。

| 核对点 | 准备与验收 |
| --- | --- |
| 入站 API Key | 上一轮确认原运行时为 API Key 鉴权且已有 Key。若经批准对同一运行时更新版本，优先保留现有认证配置。是否可复用以更新后的渠道配置和授权探测为准。 |
| FastAPI 环境 | 原运行时名称可继续使用 `travelguard-ab-021`。按渠道核对 `TRAVELGUARD_AGENTARTS_ENDPOINT`、`TRAVELGUARD_AGENTARTS_RUNTIME_NAME` 和 `TRAVELGUARD_AGENTARTS_API_KEY`。端点或入站凭据发生变化才改对应环境项。正式联调开关为 `TRAVELGUARD_AGENTARTS_ENABLED`，保管和注入在后端。 |
| 费用和停止方式 | 免费 Tokens 适用于符合条件的控制台试运行。正式 API 的 MaaS 费用按输入、输出 Tokens 与当期费率核算，另确认日志、监控、链路、凭据托管和运行时资源。批准后先以少量调用验证，记录账单及停用方式。停止测试流量并停用批准开通的测试模型服务，核对测试资源和日志保留量。若无关闭操作，先停止调用并从账单确认用量。 |
| 回滚 | 若鉴权、候选解析、预算或历史保护异常，先关闭 B 的 AgentArts 开关，保留规则降级和用户确认。获准后将运行时改回已记录的 `v0.2.2-ab`，核对绑定和入站凭据，再按授权做小流量验证。旧版曾出现出站故障，回滚后仍以规则降级为安全基线。 |

当前待确认的是隔离目标和其配额。只有在可用免费模型不能满足已批准的验收范围时才需要单独申请付费模型权限。没有执行正式运行时更新、创建 Key、开通按量服务或充值。 [部署与入站鉴权](https://support.huaweicloud.com/lowcode-agentarts/agentarts_05_0108.html) · [免费模型额度](https://support.huaweicloud.com/lowcode-agentarts/agentarts_05_0186.html)
