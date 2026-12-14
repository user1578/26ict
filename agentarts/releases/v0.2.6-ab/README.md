# TravelGuard AgentArts v0.2.6-ab

本版本基于集成分支 `11c7197a8acbf32fd847fa364cccd4a6d41f0600` 和仓库内脱敏的 `v0.2.5-ab` 备份。总控按顶层 `intent` 路由一次，两条既有工作流根据 `scope` 和 `schema_version` 分流。单城沿用原有 `WF_Plan`、预算和核验节点。多城直接组合 B 提供的逐站日程，把候选 ID 交回 B。 [B 端契约](../../../docs/api_contract.md#多城-agentarts-契约与联调条件)

## 2026-12-14 华为云验收

西南-贵阳一区的现有运行时 `travelguard-ab-021` 部署了 `v0.2.6-ab`。两条子工作流在总控中均使用 Terminal。部署面板仍可选择回滚版本 `v0.2.5-ab`（`1796739489829`）。

| 应用 | `v0.2.6-ab` 版本 ID | 旧版本 ID |
| --- | --- | --- |
| `TravelGuard_Main` | `1797250226670` | `1796739489829` |
| `WF_PlanPipeline` | `1797250061746` | `1796723867991` |
| `WF_Replan` | `1797250028696` | `1796739060127` |

单城分支仍绑定 `WF_Plan`（`1796723063726`）、`WF_Budget`（`1796579998176`）和 `WF_Verify`（`1796578210605`）。原生导出的新版总控包包含上述绑定和两条子工作流（原始未脱敏导出包在本机留档，SHA-256 为 `1e4378772b4ef0c96fa73d2cd83fa2eaaf135c4f744aa625edaf54f092f64cee`）；其脱敏版已随本目录提交为 [TravelGuard_Main.jsonl](TravelGuard_Main.jsonl)（UTF-8 LF SHA-256 为 `21bd3d6e4b50e2dca6eeb2275c81bc86af006473fafe2cf31034299ebaf72be1`）。

Playwright 从 React 网页完成杭州与南京两日行程。初规划和南京局部重规划分别取得 `travelguard.journey.plan.v1` 和 `travelguard.journey.replan.v1` 终态 SSE，网页两次均显示「AgentArts 推荐 · 后端已复核」。在 V1 上标注模拟闭馆后，候选将六合图书馆替换为六合博物馆新馆。确认后保存 V2，杭州活动、锁定记录、跨城交通、费用和 V1 快照保留。全程核验金额为 201 元，其中跨城交通 183 元。车票按公布票价录入。已付款保护由后端生命周期测试覆盖。 [上海虹桥至杭州东](https://train.qunar.com/train/tickets/shanghaihongqiao-to-hangzhoudong/2026-12-17) · [杭州东至南京南](https://train.qunar.com/train/tickets/hangzhoudong-to-nanjingnan/2026-12-18) · [南京六合博物馆参观信息](https://www.njlh.gov.cn/hdjln/rdhyn/202603/t20260320_5809700.html)

杭州单城的真实初规划与模拟延误重规划也取得终态 SSE，初始方案保存 V1，调整以待确认草案展示。本轮共发起 4 次正式调用。MaaS 当日统计为 6 次模型请求、27,850 个输入 Token 和 16,359 个输出 Token，按较高一档的未命中缓存单价估算约 0.187 元。查询时体验版剩余 19.918 / 20 CU。调用记录、费用查询证据和验收截图保存在本机联调目录。 [MaaS 费率](https://support.huaweicloud.com/price-maas/price-maas-0002.html) · [AgentArts 计费](https://support.huaweicloud.com/price-agentarts/agentarts_08_0003.html)

| 文件 | 用途 |
| --- | --- |
| [TravelGuard_Main.jsonl](TravelGuard_Main.jsonl) | `v0.2.6-ab` 总控及五条已发布依赖工作流的脱敏原生导出包（含 `WF_PlanPipeline` `1797250061746`、`WF_Replan` `1797250028696`） |
| [manifest.json](manifest.json) | 总控和两条工作流的目标版本、节点绑定、`v0.2.5-ab` 原生回滚包 SHA-256 |
| [journey_workflow.py](../../journey_workflow.py) | 两条工作流共用的 Python 3.9 代码节点 |
| [TravelGuard_Journey_Probes.jsonl](TravelGuard_Journey_Probes.jsonl) | 两个采用 AgentArts 原生导出结构的工作流草案，用来在隔离空间单测代码节点和结束输出 |
| [旅程初规划输入](inputs/journey-plan.json) · [南京闭馆重规划输入](inputs/journey-replan.json) | 可直接复制到控制台 `query` 的模拟 JSON 输入，保留 `data_mode=simulation` |
| [v0.2.5-ab TravelGuard_Main.jsonl](../../exports/TravelGuard_Main.jsonl) · [TravelGuard_workflows.jsonl](../../exports/TravelGuard_workflows.jsonl) | 保留 `v0.2.5-ab` 原始总控和工作流发布依赖的脱敏回滚包 |

## 脱敏与恢复说明

- **脱敏清理项**：[TravelGuard_Main.jsonl](TravelGuard_Main.jsonl) 已清空租户标识（`domain_id`）、创建者账户与 ID（`creator`、`creator_id`、`created_by`、`updated_by`、`updater_id`）、OBS 内部路径（`dsl_path`、`ir_path`）、模型节点鉴权绑定（`auth_id`）及供应商凭据字段（`provider_auth_data`、`api_url`、`service_key`），并将模型身份标识按 `v0.2.5-ab` 脱敏包映射规则统一替换。
- **结构保留项**：完整保留 `TravelGuard_Main` 控制器提示词、子工作流调用节点、`WF_PlanPipeline` (`v0.2.6-ab`) 与 `WF_Replan` (`v0.2.6-ab`) 的完整 DSL 连线、共用代码节点 `检查行程契约`（与 `agentarts/journey_workflow.py` 一致），以及单城分支 `WF_Plan` (`v0.2.3-ab`)、`WF_Budget` (`v0.2.0-batch`)、`WF_Verify` (`v0.2.0-batch`)。
- **恢复与重新绑定步骤**：
  1. 在华为云 AgentArts 控制台（如新建隔离空间）通过「智能体管理 → 多智能体 → 导入」导入 [TravelGuard_Main.jsonl](TravelGuard_Main.jsonl)。
  2. 导入后在 `TravelGuard_Main` 控制器、`WF_Plan` 和 `WF_Replan` 的大模型节点中重新绑定已开通的 MaaS 模型（如 `deepseek-v4.1-flash-1017`）及出站鉴权凭据，核对 `WF_PlanPipeline`、`WF_Replan` 指向新空间对应的子工作流版本 ID。
  3. 部署运行时（如 `travelguard-ab-021`）并在渠道管理配置入站 `API Key` 后，再于后端 `backend/.env` 中配置 `TRAVELGUARD_AGENTARTS_ENDPOINT`、`TRAVELGUARD_AGENTARTS_RUNTIME_NAME`、`TRAVELGUARD_AGENTARTS_API_KEY` 与开关 `TRAVELGUARD_AGENTARTS_ENABLED=true`、`TRAVELGUARD_AGENTARTS_JOURNEY_ENABLED=true`。
  4. 如需仅在离线环境验证包结构与契约，运行下方「离线回放与恢复点」命令即可，不产生任何云端调用费用。

探针包使用独立资源名和 UUID，可用于隔离环境单独验证代码节点。完整业务链通过已绑定的总控部署验收，实际版本与备份记录见上文。官方导入界面的勾选覆盖会影响同名资源，导入前核对目标空间和预览。 [华为云工作流导入导出](https://support.huaweicloud.com/lowcode-agentarts/agentarts_05_0058.html)

## 隔离空间装配

1. 取得隔离资源操作授权后，按原生备份恢复或复制 `TravelGuard_Main`、`WF_PlanPipeline`、`WF_Replan` 及已绑定的 `WF_Plan`、`WF_Budget`、`WF_Verify`。保留使用 `verify_one` 的已发布核验版本，按目标空间实际 ID 重新绑定。探针可单独导入做节点回放，完整业务链沿用 `WF_PlanPipeline` 和 `WF_Replan` 这两个名称，供 B 识别结束事件。 [原生版恢复手册](../../../docs/agentarts_cloud_restore_runbook.md)
2. 在两条工作流原 `开始` 节点后添加 Python 代码节点 `检查行程契约`。输入 `query` 为开始节点的原始 String，`expected_intent` 是流程常量，初规划填 `plan`，重规划填 `replan`。输出 `route` 和 `result_json` 均为 String。使用清单指定的共用代码。 [华为云代码节点](https://support.huaweicloud.com/lowcode-agentarts/agentarts_05_0067.html)
3. 将原来的 `开始 → 单城首节点` 改为 `开始 → 检查行程契约 → 判断`。`IF route == single` 接回原有首节点，保留这条路径内部的输入映射和版本。`ELSE` 直接接 `汇聚行程结果`，由代码节点产生多城结果或 `needs_information`。原有单城末节点也接入汇聚。 [华为云条件路由](https://support.huaweicloud.com/lowcode-agentarts/agentarts_05_0327.html)
4. 配置变量聚合 String `Group1`，按顺序引用原单城末节点的 `result_json`、`检查行程契约.result_json`。将原结束节点的 `result` 指向 `Group1`，沿用 `{{result}}` 和原来的直接回复配置。从结束节点输出完整 JSON 字符串。 [华为云变量聚合](https://support.huaweicloud.com/lowcode-agentarts/agentarts_05_0085.html) · [华为云结束节点](https://support.huaweicloud.com/lowcode-agentarts/end_node.html)
5. 在隔离总控追加清单里的 `prompt_append`，保留两条路径的 Terminal 行为和原始 `query` 传递。两条子工作流在隔离空间各提交候选版本后，将总控绑定到取得的目标版本 ID，再提交隔离总控候选。记录源到目标的应用和版本映射，然后导出包含实际绑定的隔离总控及两个子工作流。 [版本及依赖基线](../../../docs/agentarts_restore_checklist.md)

## 离线回放与恢复点

从仓库根目录使用现有虚拟环境执行以下命令。

```powershell
.\backend\.venv\Scripts\python.exe agentarts/build_journey_release.py --check
.\backend\.venv\Scripts\python.exe -m pytest -q tests/test_agentarts_journey_release.py tests/test_agentarts_backup_acceptance.py
Push-Location backend
try { .\.venv\Scripts\python.exe -m pytest -q tests/test_journey_lifecycle.py } finally { Pop-Location }
```

初规划模拟输入的整团预算为 `565.00` 元，三段跨城费用与其他费用合计 `450.00` 元。代码先按整数分筛掉超预算组合，再按已知总费用、步行与交通耗时排序，保留最多三份。预期可选组合金额 `541.00`、`560.00`、`565.00` 元。响应只含可追溯的选项 ID，B 根据这些 ID 重新计算全程细节。

南京闭馆模拟应在所有候选保留杭州 `keep`，并回显正式版本 `1`、异常修订 `1`、历史修订 `2`、当前异常和锁定活动 ID。代码也用两城候选的活动窗口、来去接驳、闭馆或开始时间约束、保护活动一致性筛选。B 按正式快照做最终核验，用户明确确认后才写入新版。

原生回滚包按清单的 UTF-8 LF 文本摘要核对。为构建脚本加上 `--check --archive <新 ZIP 路径>` 可打包候选、回滚文件和输入。在隔离联调发现路由、终态 SSE 或候选契约不匹配时，暂停隔离 B 的多城开关并恢复隔离总控原有依赖版本，复验单城两条入口后重开测试。后续正式回切需要经批准的维护窗口和正式版本快照。

## 真实三端验收条件

先用模拟输入验证两条隔离工作流的路由、候选和终态 JSON，再用隔离运行时的已授权入站凭据、总控模型出站授权和真实 B 端证据验证 SSE。B 配置总开关和 `TRAVELGUARD_AGENTARTS_JOURNEY_ENABLED` 后，使用可核对的跨城时间和整团费用、实际开放预约与天气规则完成杭州、南京规划。南京异常以已核实来源登记，并在 C 页面核对 V1、局部草案、杭州活动及跨城费用、用户确认 V2 和历史版本。记录隔离版本 ID、两条调用轨迹和对应的 B 验证状态。 [发布调用](https://support.huaweicloud.com/api-agentarts/InvokeRuntime.html) · [响应事件](https://support.huaweicloud.com/api-agentarts/agentarts_07_0056.html)
