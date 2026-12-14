# TravelGuard AgentArts 云端恢复执行手册

适用分支为 `hsh/integration-route-weather`，联调基线为 `c3560d947756cfeb826f8a6c66cb440264e83325`。执行人使用管理员确认的测试入口，并逐阶段记录证据。本手册的正式运行时部分只做评估。创建可能收费的资源、开通 DeepSeek 按量服务、充值、覆盖正式空间或变更正式运行时均需用户明确授权。 [管理员准入申请](agentarts_environment_access_request.md) · [验收证据模板](agentarts_acceptance_evidence_template.md) · [现有验收记录](agentarts_isolated_acceptance.md)

## 阶段 A｜环境确认

1. 取得管理员回执，按其入口确认区域、租户、项目、操作者和权限期限。验证测试账号可以读取测试资源，且导入、编辑、提交版本及调测权限只作用于测试目标。正式应用、运行时、模型凭据、后端和数据库均不属于测试范围。
2. 在测试租户「资源与订阅」记录免费模型试运行 Tokens 剩余、总量和时间。确认测试模型的供应商、准确型号、服务状态、试运行适用性和出站绑定责任人。若用已获准的免费替代模型，记录与计划上线模型的差异。控制台免费额度仅计入符合条件的试运行。 [资源与订阅](https://support.huaweicloud.com/resources-members-agentarts/agentarts_15_0011.html) · [免费模型与额度](https://support.huaweicloud.com/lowcode-agentarts/agentarts_05_0186.html)
3. 明确本轮范围。控制台验收需要真实试运行和可查看的节点轨迹。隔离 API 联调另需获准的测试运行时、入站认证以及隔离 B/C 环境。若需调用 B 工具，先核对工具目标、授权和隔离数据源。已有适用权限与凭据由管护人复用，仓库只留状态和脱敏引用。

**放行条件**为测试目标、隔离边界、权限、模型和免费额度均有当前证据。如果仅隔离 API 条件缺失，已获准的控制台阶段可继续。如果基础条件缺失，暂停云端写操作。需要付费时记录价格依据、费用上限、责任人和停止方式，取得用户授权后才使用该资源。

## 阶段 B｜资源恢复

1. 先盘点测试目标中的同名资源，再使用 `TravelGuard_Main.jsonl` 作首选恢复源。检查导入界面的目标及覆盖提示，记录主包拟导入的总控和五项版本依赖。已有发布内容和依赖一致时复用。遇到同名异构、版本不明或无法确认覆盖范围时，停止该次提交。 [主包](../agentarts/exports/TravelGuard_Main.jsonl) · [工作流导入说明](https://support.huaweicloud.com/lowcode-agentarts/agentarts_05_0058.html)
2. 用 `TravelGuard_workflows.jsonl` 补齐缺项，按下表处理这六条工作流。对于需要逐条补齐的资源，先恢复 `WF_Budget`、`WF_Verify` 和 `WF_Plan`，再恢复 `WF_PlanPipeline`、`WF_Replan`，最后检查总控目标版本。平台若无法选定单项或确认写入范围，暂停整包导入，由管理员确认支持的单项恢复方式。以主包正确的 `WF_Verify` 快照为准，跳过独立包第 1 行使用 `budget_one` 的草稿。 [独立工作流包](../agentarts/exports/TravelGuard_workflows.jsonl) · [备份说明](../agentarts/exports/README.md)

   | 资源 | 源版本与版本 ID | 核对项 |
   | --- | --- | --- |
   | `TravelGuard_Main` | `v0.2.5-ab` · `1796739489829` | 总控条目未携带独立发布版本标签，凭审计的发布图对照。只引用规划流水线和重规划。 |
   | `WF_PlanPipeline` | `v0.2.3-ab` · `1796723867991` | 引用规划、预算、核验的目标发布版本。 |
   | `WF_Plan` | `v0.2.3-ab` · `1796723063726` | 提供初始规划候选。输出进入规划流水线核验。 |
   | `WF_Replan` | `v0.2.5-ab` · `1796739060127` | 候选依次进入预算和核验，保留事件、付款和版本信息。 |
   | `WF_Budget` | `v0.2.0-batch` · `1796579998176` | 核对 `budget_one` 及候选标识对应关系。 |
   | `WF_Verify` | `v0.2.0-batch` · `1796578210605` | 核对 `verify_one`，代码 SHA-256 前缀 `60daea6d8c76`。 |
   | `WF_IntentRouter` | `v0.1.0-ab` · `1796727473723` | 仅在有独立验收需求时补齐，始终保持独立。 |

3. 核对所有目标资源 ID、版本 ID 和节点绑定。若 ID 重映射，按发布快照重新选择目标依赖，并记录源到目标的映射。确认草稿和发布图的输入、输出及连线符合预期。总控及两个生成节点不得直接输出未经预算和硬约束核验的推荐。 [调用关系和版本审计](agentarts_restore_checklist.md)
4. 在总控控制器、`WF_Plan` 和 `WF_Replan` 逐一核对模型供应商、型号、目标绑定及生效的出站鉴权。先选已获准的测试凭据引用，需要管理员权限时由管理员完成。只在已确认的隔离目标上提交测试发布版本，并再次查看发布快照的实际引用。确定性预算和核验节点无需追加模型。

**放行条件**为目标发布快照映射完整，正确的 `WF_Verify` 已绑定到两条业务链，总控只有两个入口，模型绑定已核对。遇到引用、模型或快照歧义时，保留现场并记录具体资源，复核后再运行受影响链路。

## 阶段 C｜业务验收

从已提交的准备数据逐个复制用例到测试控制台，保留 `data_mode=simulation`。本地固定提案结果用于核对确定性代码。真正运行在云端的模型即使用了模拟输入，也需留存脱敏输出、模型执行状态与节点轨迹。控制台与隔离 API 的执行结果分别记录。 [控制台输入](../tests/fixtures/agentarts_console_inputs.json) · [离线专项测试](../tests/test_agentarts_backup_acceptance.py)

| 场景 | 判定 |
| --- | --- |
| `plan_alternatives` | `intent=plan` 经 `TravelGuard_Main → WF_PlanPipeline → WF_Plan → WF_Budget → WF_Verify`。主推与备选各有候选 ID，独立核算，再独立核验。与本地提案相同的候选对应 `45.00`、`65.00` 元。其他模型提案按实际费用证据复算。 |
| `plan_screening` | 本地固定提案分别覆盖 `PASS`、超预算 `FAIL`、缺票价证据 `UNKNOWN`。核对各候选的预算和核验状态与 ID 一致。若模型先移除某一覆盖场景，在隔离云端单独调试对应节点补证，并保留总控真实链路轨迹。 |
| 返程硬约束 | 复制 `plan_alternatives` 用例，在临时副本中将 `constraints.return_deadline` 调到当日 `09:30:00+08:00`。对仍晚于截止的候选，预算通过也应因到站时间 `FAIL`。所有候选失败时主推为空，结果为 `no_feasible_plan`。 |
| `replan_single`、`replan_double` | `intent=replan` 经 `TravelGuard_Main → WF_Replan → WF_Budget → WF_Verify`。保留全部有效异常、未受影响和锁定活动、已付款、退款状态、基线正式版本及两种修订号。相同最小变更的费用差额分别为 `-50.00`、`-75.00` 元。根据证据复核实际差额，确认 `auto_submit=false`，B 端仍需独立复核并由用户明确确认。 |
| 双异常遗漏的补验 | 用固定提案故意遗漏第二起仍有效的事件，核对聚合结果 `needs_information`、候选为空。记录为实际使用的本地或云端节点补验方式。 |

若隔离 API 获准，分别核对 B 至 AgentArts 的入站认证和 AgentArts 至 MaaS 的出站结果。成功返回的有效 SSE/JSON 结果与模型节点轨迹均应存在。确认三个模型执行点输出有效，且原 `ModelArts.81002` 未在这些实际调用中复现。仅凭控制台成功无法判定此 API 问题已解决。如遇该错误，由凭据管护人核对 MaaS 收到的 `Authorization` 是否采用 Bearer 类型。证据只保留状态、错误码和脱敏轨迹。

若隔离 API 同时纳入三端验收，使用获准的隔离真实证据走 B/C，检查 `agentarts_connected=true`、`agentarts_status=validated` 和 `agentarts_option_id` 与 C 端来源一致。确认规则降级始终按规则来源展示，正式行程只能经过 B 的独立确定性核验和用户确认。 [业务契约](api_contract.md) · [MaaS 错误码](https://support.huaweicloud.com/model-call-maas/model-call-035.html)

**放行条件**为两条云端业务链及确定性筛选均有实际证据。缺失的模型节点、条件分支或 API 路径标为待验证，记录补验方式或解除条件。计划正式切换时，隔离 API 和 B/C 证据均须齐备。

## 阶段 D｜正式运行时升级评估

1. 记录当前正式运行时 `travelguard-ab-021` 的绑定。审计基线为 `v0.2.2-ab`，应用版本 ID 为 `1796713380520`。拟升级至 `v0.2.5-ab` 前，重新核对发布版本、每条依赖和正式模型配置。隔离环境用了不同模型时，需补验计划上线模型与已授权的出站配置。
2. 确认旧入站认证模式、渠道标识、Key 生效范围与轮换责任人，按平台配置与获准的探测结果判断是否复用。核对 FastAPI 的 `TRAVELGUARD_AGENTARTS_ENDPOINT`（HTTPS 协议和主机）、`TRAVELGUARD_AGENTARTS_RUNTIME_NAME`、`TRAVELGUARD_AGENTARTS_API_KEY`、`TRAVELGUARD_AGENTARTS_ENABLED` 与超时 `TRAVELGUARD_AGENTARTS_TIMEOUT_SECONDS`。只记录是否需更新和谁负责。 [FastAPI 环境模板](../backend/.env.example) · [部署与入站认证](https://support.huaweicloud.com/lowcode-agentarts/agentarts_05_0108.html)
3. 记录模型输入与输出 Tokens 费率、预计调用量与调用上限，并另核对运行时、凭据托管、日志、监控、链路和第三方工具的可能费用。明确在费用或错误达到约定阈值时停止流量的负责人，以及获准资源的停用和用量复核方式。 [AgentArts 计费概述](https://support.huaweicloud.com/price-agentarts/agentarts_08_0002.html)
4. 形成回滚方案。触发条件包括出入站鉴权失败、依赖错误、候选解析失败、预算约束或历史保护异常。由授权负责人关闭 B 端 `TRAVELGUARD_AGENTARTS_ENABLED`，保留规则降级和用户确认。经授权后可恢复记录中的旧正式运行时版本和入站绑定。旧版曾出现出站异常，继续使用规则降级作为安全基线，直到获准的验证证明恢复正常。

**评估结论**填写「满足待审批」或「暂缓」，附阶段 C 证据、费用与回滚责任人。当前默认暂缓，待管理员确认隔离测试目标并取得全部所需证据。实际切换需要用户另行授权。
