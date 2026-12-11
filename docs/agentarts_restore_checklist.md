# TravelGuard AgentArts 配置恢复与版本绑定审计

审计日期为 2026-12-10 至 2026-12-11（北京时间）。GitHub `hsh/integration-route-weather` 与桌面仓库均核对为 `19fca3881bf117b503ad55a63247a13a232cd882`。审计对象为西南-贵阳一 `cn-southwest-2` 的 `TravelGuard_Main`（`85301dae-98fb-4611-ae2f-b81cefe6d985`）及运行时 `travelguard-ab-021`。本轮执行文件解析、代码静态检查和控制台只读核对。 [GitHub 基线](https://github.com/user1578/26ict/commit/19fca3881bf117b503ad55a63247a13a232cd882) · [项目交接](project_handoff.md)

## 1. 备份结构与恢复候选

| JSONL | 解析结果 | 恢复用途 |
| --- | --- | --- |
| `TravelGuard_Main.jsonl` | 9 条记录。1 条总控、5 条指定版本工作流、2 条模型和 1 条供应商。总控记录没有 `release_version`，需用控制台版本历史与画布确认 `v0.2.5-ab`。 | 主恢复候选。它包含两条业务链的五个依赖版本和正确的已发布 `WF_Verify`。 |
| `TravelGuard_workflows.jsonl` | 12 条记录。6 条工作流应用级画布、3 条发布依赖版本、2 条模型和 1 条供应商。三条发布依赖是 `WF_Plan`、`WF_Budget`、`WF_Verify`。`WF_IntentRouter` 只有应用画布和 `last_version_id`，没有独立 `release_version`。 | 只用于定位缺项或单独恢复 Router。整包导入前必须逐项辨别应用级画布与发布版本。 |

两份文件共有 15 条画布记录。静态核对了 65 个节点、50 条连线和 61 个变量引用。每条画布独立检查节点 ID、起点可达性、边端点、环、引用的上游节点及其输出名，未发现重复 ID、重复边、断边或无法解析的画布变量引用。规划链和重规划链的显式子工作流版本 ID 均能在主包找到对应发布记录。两包共享五条工作流及同一模型供应商和两条模型记录。 [主包](../agentarts/exports/TravelGuard_Main.jsonl) · [工作流包](../agentarts/exports/TravelGuard_workflows.jsonl)

**恢复阻断项 `WF_Verify` 草稿。** 独立包第 1 行的应用级 `WF_Verify` 中，「代码」节点与 `WF_Budget` 第 10、12 行的预算代码逐字相同，入口是 `budget_one`，代码 SHA-256 前缀 `ac2b3e233479`。正确的核验代码入口是 `verify_one`，前缀 `60daea6d8c76`，位于主包第 2 行及独立包第 4 行的 `v0.2.0-batch`，版本 ID `1796578210605`。跳过错误草稿。隔离空间若只恢复出应用级画布，先核对或重建正确核验代码，再绑定两条业务链。其余四个重合工作流的应用级 DSL 和主包发布版 DSL 一致。导出元数据的 `status=published` 不能证明应用级画布等于已发布快照。

## 2. 依赖和变量绑定

```mermaid
flowchart TD
    Main["TravelGuard_Main · 预期 v0.2.5-ab"] -->|"intent=plan · 原始 JSON query"| Pipeline["WF_PlanPipeline · v0.2.3-ab"]
    Main -->|"intent=replan · 原始 JSON query"| Replan["WF_Replan · v0.2.5-ab"]
    Pipeline --> Plan["WF_Plan · v0.2.3-ab · 生成候选"]
    Plan --> PlanPrepare["规划 · 构造逐候选预算请求"]
    Replan --> ReplanPrepare["重规划 · 模型提案与历史快照校对"]
    PlanPrepare --> Budget["WF_Budget · v0.2.0-batch"]
    ReplanPrepare --> Budget
    Budget -->|"预算结果绑定到原候选，构造核验请求"| Verify["WF_Verify · v0.2.0-batch"]
    Verify --> End["各入口汇总候选 → FastAPI 最终复核 → 用户确认"]
    Router["WF_IntentRouter · v0.1.0-ab 参考 · 独立存档"]
```

| 画布 | 实际执行次序与数据契约 |
| --- | --- |
| `TravelGuard_Main` | 3 节点、2 连线。控制器按顶层 `intent` 选择两个子工作流，要求传原始 `query`，返回子流程 JSON，缺失或无法识别意图返回 `needs_information`。画布节点和控制器 `workflows[]` 中的版本引用一致。两枚子工作流 `query` 在静态画布上为空字面量，依赖控制器运行时赋值。`specify_workflow_order=false`、`max_iteration=9`、`global_intents=[]`，故「选对入口、只调用一次、透传 JSON」靠控制器提示词，须验收真实轨迹与无效意图用例。 |
| `WF_PlanPipeline` | 8 节点、7 连线。`开始.query → WF_Plan.query`。`代码`同时接收原请求和 `WF_Plan.response_content`，输出 `result_json`、`budget_query`。`WF_Budget` 读 `budget_query`。`代码_1` 接回上下文及 `budget_response`，输出 `result_json`、`verify_query`。`WF_Verify` 读 `verify_query`。`代码_2` 接上下文和 `verify_response`，把 `result_json` 交给结束节点。输出 `travelguard.plan.v1`，去重并最多保留 3 个候选，缺少合格候选时按证据输出 `needs_information` 或 `no_feasible_plan`。 |
| `WF_Plan` | 3 节点、2 连线。`开始.query → 大模型.query → 大模型.raw_output → 结束.result`。模型直连结束确实存在。两条当前总控引用均不直接调用该节点，它是 `WF_PlanPipeline` 的候选生成环节。避免错误地把它作为总控/渠道入口，否则会跳过两次筛选。 |
| `WF_Replan` | 8 节点、7 连线。`开始.query → 大模型.query`。`代码`接原 `query` 和模型 `raw_output`（映射成 `proposal`），结合正式快照、事件及锁定信息构造 `budget_query`。`WF_Budget → 代码_1 → WF_Verify → 代码_2 → 结束`。两次子流程回传 `response_content`，经 `budget_response`、`verify_response` 和 `context_json` 合并。结束读取最终 `result_json`，输出 `travelguard.replan.v1`，携带 `base_version`、`event_revision`、`history_revision`、`event_ids`、`locked_activity_ids`。该版本没有模型到结束的旁路。 |
| `WF_Budget` | 3 节点、2 连线。`开始.query → 代码.query → 代码.result_json → 结束.result`。支持 `travelguard.candidate_batch.v1` 的 `items[]`，最多 3 项。每项独立以整数分计算已付、计划费用和已到账退款，通过 `option_id`、`data_mode` 回传状态、费用完整性与余额。待到账退款不抵扣。 |
| `WF_Verify` | 正确发布版 3 节点、2 连线，端口同预算工作流。按候选分别检查时段、开放预约、独立路段/步行、固定活动和返程约束，并核对同一候选的费用结果。缺失证据或费用不完整返回 `UNKNOWN`，已知硬约束违例返回 `FAIL`，`FAIL` 优先。完整历史/授权与正式写入仍由 B 端核验。 |
| `WF_IntentRouter` | 3 节点、2 连线。开始声明 `query`、`messages`、`intents`、`sys`，代码只读 `messages` 和 `intents`，用最后一条用户消息的顶层 `intent` 匹配唯一工作流，`结束.outputs.intent_id` 引用代码结果。`response_template` 为空，接口验收应断言 `intent_id`，不以自然语言 `response_content` 作为判据。它不在总控图中。 |

两条外层链使用 `option_id` 与 `data_mode` 对齐每项预算和核验结果。重规划会跳过已有证据缺失的候选的后续筛选，聚合时维持 `UNKNOWN`，不以缺失的核验结果填 `PASS`。候选合格仍要求 `requires_backend_verification=true`、`requires_user_confirmation=true`、`auto_submit=false`。B 只接受与其证据候选匹配且再次通过预算与约束复核的结果。B 保持降级推荐、正式版本、事件修订、历史锁定和确认事务。 [B 端接入](../backend/app/agentarts_planning.py) · [接口与确认契约](api_contract.md)

重规划准备节点会在存在返程截止时使用 `station_arrival`，向核验节点传的 `return_completed_at` 为空。当前验收用例应明确采用到站截止。如业务要求完整返程结束，先单独明确语义和提供同站返程证据。规划链按地点及时间去重，重规划主要按模型输出顺序取最多三项并分别编号。验收时需核对重规划候选的实际行程差异，避免把不同 ID 的同一方案计为多个候选。

## 3. 云端现状与版本对应

通过 Chrome Playwright 打开智能体管理、各对象编排与版本历史、运行时详情和渠道 API 详情。以下结果来自页面与其加载的配置。逐个打开了总控和六条工作流的指定发布预览，七个快照的节点 ID、端口声明、变量引用和连线均与所选备份 DSL 一致。`已提交` 描述发布记录，画布可能有尚未提交的改动。 [控制台总控](https://console.huaweicloud.com/agentarts/?region=cn-southwest-2#/home/agent-center/app-flow/flow?id=85301dae-98fb-4611-ae2f-b81cefe6d985&type=multi)

| 资源 | 云端当前画布 | 云端选中发布版本 | 对照结论 |
| --- | --- | --- | --- |
| `TravelGuard_Main` | 存在，控制器连接 `WF_PlanPipeline` 和 `WF_Replan`。两个节点与内嵌列表的版本 ID 一致。 | `v0.2.5-ab` · `1796739489829` | **已存在且一致。** 当前画布和该发布快照均指向规划链 `v0.2.3-ab`、重规划 `v0.2.5-ab`，与备份图一致。正式运行时使用下表所列旧快照。 |
| `WF_PlanPipeline` | 存在，当前画布与选中的发布图摘要一致。 | `v0.2.3-ab` · `1796723867991` | **已存在且一致。** 依次调用 `WF_Plan 1796723063726`、`WF_Budget 1796579998176`、`WF_Verify 1796578210605`，没有绕过两个筛选节点的连线。 |
| `WF_Plan` | 存在，当前画布与选中的发布图摘要一致。 | `v0.2.3-ab` · `1796723063726` | **已存在且一致。** 作为规划链的中间生成器使用。出站仍须验证。 |
| `WF_Replan` | 存在，当前画布与选中的发布图摘要一致。 | `v0.2.5-ab` · `1796739060127` | **已存在且一致。** 先预算 `1796579998176`，再核验 `1796578210605`，汇总后结束。出站仍须验证。 |
| `WF_Budget` | 存在，代码指纹 `ac2b3e233479`。 | `v0.2.0-batch` · `1796579998176` | **已存在且一致。** 云端草稿、发布和备份的代码指纹一致。 |
| `WF_Verify` | 存在，界面提示「尚有未更新版本的修改」，代码指纹 `ac2b3e233479`。 | `v0.2.0-batch` · `1796578210605` | **草稿配置不一致，需要修复。** 云端草稿为预算代码，和独立包第 1 行相同。已发布快照及主包是正确核验代码 `60daea6d8c76`，两条最新业务链绑定的是正确快照。本轮保持原配置。 |
| `WF_IntentRouter` | 存在，独立画布，代码指纹 `7eb35c871623`。 | `v0.1.0-ab` · `1796727473723` | **已存在且一致，暂时不应接入。** 版本名称通过云端历史确认，云端草稿和发布摘要一致。 |
| `travelguard-ab-021` | 运行时显示「正常」/`READY`，运行时修订为 `v2`。 | 总控 `v0.2.2-ab` · `1796713380520` | **已存在但版本不同。** 运行时详情中的应用版本 ID 和总控渠道运行信息均映射到 `1796713380520`。`v2` 是运行时修订。 |

### 正式运行时与渠道

- `v0.2.2-ab` 历史快照仍将五个工作流同时暴露给控制器。它直接挂有 `WF_Plan v0.1.0-simulation`、`WF_Budget v0.1.0-simulation`、`WF_Verify v0.1.0-simulation`，同时绑定 `WF_PlanPipeline v0.2.0-ab`、`WF_Replan v0.2.1-ab`。这五个版本 ID 均在各自版本历史中。旧 `WF_Plan v0.1.0-simulation` 的发布预览证实「开始 → 大模型 → 结束」，LLM 鉴权引用为空。旧总控配置因此保有绕过完整筛选的直接路径。最新发布版的两条入口都经过预算和核验。此处记录的是配置可达性，本轮没有调用生产接口来推断真实流量走向。
- 正式快照所用的 `WF_Replan v0.2.1-ab` 自身仍串接预算和约束核验。旧版 LLM 配置含 `auth_id` 字段但值为空，`v0.2.5-ab` 对应字段有引用。现有证据不足以把上一轮 `ModelArts.81002` 唯一归因到该字段，出站问题需在获准的隔离调用中验证。
- `渠道管理 → API → 查看API` 可打开 API 详情。总控的额外分享渠道列表为空。运行信息及运行时详情确认已部署、有端点、入站鉴权为 `API Key 认证`，Key 已配置。报告仅记录状态，使用者从受控渠道取得值。`READY` 描述运行时资源状态，模型出站可用性和端到端业务仍待验收。
- `WF_Plan` 和 `WF_Replan` 当前 LLM 节点均选中 `deepseek-v4.1-flash-1017`，两者各有非空鉴权引用。控制器选中同一型号，画布模型对象未显式提供鉴权引用。AgentArts 模型目录有订阅记录。独立复查西南-贵阳一 MaaS「在线推理 → 预置服务」的 `DeepSeek-V4.1-Flash-1017` 行，服务状态为**未开通**。模型引用与订阅记录不能作为正式出站已启用的证明。当前正式发布验证需先取得费用授权，再在测试空间确认获准的模型服务和正确凭据。 [MaaS 预置服务控制台](https://console.huaweicloud.com/maas/?region=cn-southwest-2#/model-studio/deployment)

原空间六条工作流和总控均已找到，没有需要通过正式空间导入来补齐的对象。待修复项为 `WF_Verify` 草稿及生产切换前的准入验证。正式快照和旧版本保留用于追溯及回滚。

## 4. 回导清单与恢复顺序

| 目标 | 需要恢复 | 跳过重复或错误记录 |
| --- | --- | --- |
| 原工作空间 | 本轮未发现缺失对象。保留已发布快照与运行时。 | 总控、六条同名工作流、完整备份内的模型和供应商记录。单独处置 `WF_Verify` 草稿问题。 |
| 全新测试空间 | `TravelGuard_Main` 与五条锁定依赖，从主包恢复。目标模型和鉴权按授权重新绑定。 | 主包已带入的五条工作流及共享模型供应商。跳过错误的 `WF_Verify` 草稿。 |
| 已有部分对象的测试空间 | 只补缺失对象或缺失的正确发布版本。Router 仅在专项验收时单独处理。 | 已有且核对一致的对象。名字相同但版本或内容不一致时先保留并比较，避免覆盖。 |

1. 先核对目标空间、现有对象和版本，按名称、资源 ID、版本 ID 三项判重。同名对象或正确版本已在目标存在时使用现有对象，保持原有发布记录。原生产工作空间以本轮云端盘点为准，此清单用于独立测试空间。
2. 空测试空间优先选择主包。它包含总控和五条精确依赖；在平台导入预览中检查关联资源与重复项，有冲突先取消并逐项比对。若平台无法从总控包自动恢复依赖，分层补齐 `WF_Budget`、正确发布版 `WF_Verify`、`WF_Plan`，再恢复 `WF_PlanPipeline`、`WF_Replan`，最后恢复总控。独立包缺少 `WF_PlanPipeline` 和 `WF_Replan` 的独立发布记录，两个版本的来源以主包为准。版本 ID 若由目标空间重建，记录新旧映射并逐层重新选择正确版本。
3. 完成后核对 `WF_Verify` 实际运行代码为 `verify_one`。跳过独立包第 1 行的错误草稿，不使用整包覆盖方式补齐 `WF_IntentRouter`。仅在专门验证 Router 时从独立包选择它，保持未接入总控，正式恢复不依赖它。
4. 恢复后逐一核对模型、供应商和鉴权状态。先验证 A 端两条链及所有失败用例，再使用隔离行程从 B 核对接口、候选去重、证据来源、异常版本与用户确认。完成这些验证后再讨论正式运行时切换。 [工作流导入说明](https://support.huaweicloud.com/lowcode-agentarts/agentarts_05_0058.html) · [多智能体管理](https://support.huaweicloud.com/lowcode-agentarts/agentarts_05_0284.html)

### 模型和鉴权重新绑定

| 对象 | 人工处理 |
| --- | --- |
| `TravelGuard_Main` 控制器、`WF_Plan` 的 LLM、`WF_Replan` 的 LLM | 备份均指向 `deepseek-v4.1-flash-1017`，使用同一个脱敏模型标识。目标空间分别确认三个节点选择的是同一获准模型和相应 MaaS 出站鉴权，不能用备份标识推断已绑定。`WF_Plan` 的备份配置开启深度思考和流输出，最大输出 32768。`WF_Replan` 关闭两者，最大输出 4096。功能验收须检查长 JSON 无截断，禁止擅自开通按量。 |
| 工作流画布默认模型 | `WF_Replan` 的 `default_model` 是 `deepseek-v4-flash`，两份包没有对应模型资源记录。其余工作流的默认模型元数据为 `glm.5.2-arkts-spark`。它们和实际执行的 DeepSeek LLM 节点要分别核对。四条无 LLM 节点的工作流无需因此启用收费模型。若目标空间要求选择默认模型，先确认它影响的功能及费用。 |
| `华为云MaaS` 模型供应商和模型记录 | 两包中的模型身份标识均已替换，鉴权和服务信息已脱敏。优先使用测试空间现有获准资源，核对账户、区域、模型状态、授权与额度，按平台提示重绑。 |
| 运行时 API 和 FastAPI | 正式身份认证与渠道单独管理。只有获得下一阶段授权后才配置 `TRAVELGUARD_AGENTARTS_ENDPOINT`、`TRAVELGUARD_AGENTARTS_RUNTIME_NAME` 和 `TRAVELGUARD_AGENTARTS_API_KEY`，与控制台权威配置一致。模型出站凭据、运行时入站凭据和 B 端工具密钥是不同配置。 |

## 5. 隔离空间试运行用例

以下为后续验收用例，本轮均未发起。用 B 端当前请求契约构造数据，模拟数据明确标记为 `simulation`。有赖真实路线、预约和费用依据的验证使用相应授权下的隔离样本。

| 用例 | 核验点 |
| --- | --- |
| `plan` 三个独立候选 | 提供同一预算下可行、超预算、证据缺失三个候选。轨迹显示只进入规划链，三项 `option_id` 和 `data_mode` 独立匹配，分别为 `PASS`、`FAIL`、`UNKNOWN`。仅合格候选可以进入 B 的待确认列表。 |
| `plan` 重复、全失败和路段不足 | 重复行程做去重，遇已知时间冲突、超步行或返程截止为 `FAIL`。缺失独立路段或票价保持 `UNKNOWN`。全失败时规划链返回 `no_feasible_plan`，不推荐候选。 |
| `replan` 闭馆及交通中断 | 用同一正式快照、全部有效已核验异常和锁定活动。提供合格替代、不可行替代、证据不全三类结果，分别验证费用差额、历史未改变、不可行或缺证据的状态。轨迹含预算与核验两节点，模型输出不能直接作为最终结果。 |
| 候选响应丢失或错配 | 用受控响应模拟错 `option_id`、错 `data_mode`、重复结果及缺少预算/核验输出。对应候选必须停在 `UNKNOWN` 或 B 端降级。复验 `WF_Verify` 硬约束用例能产生独立的 `checks[]`，防止调用到预算草稿。 |
| 无效意图及正式提交保护 | 分别用缺失意图、错误值、非 JSON、冲突的重复字段检验总控没有调用错误分支。Router 如单独验证，断言匹配时唯一 `intent_id`、其余为 `1`。A 端只返回待核验候选。B 端测试无用户确认、旧版本/事件修订、锁定冲突被阻止，以及确认且复核通过后才生成正式版本。 |

## 6. 正式更新前的门槛与费用

- 独立空间回导通过。确认 `WF_Verify` 正确的发布代码、两条工作流的实际绑定版本、每条路径的端口与运行轨迹，并保存隔离验收证据。
- 确认 `deepseek-v4.1-flash-1017` 可用及出站鉴权有效。以授权过的真实证据小样本验证 API 和 SSE 载体、B 的候选匹配与复核以及 C 端实际来源显示。上一轮 `ModelArts.81002` 是问题记录，需在获准后验证是否消失。确认 `travelguard-ab-021` 当前版本、回滚目标、回滚步骤和入站 Key 的保管责任。
- 费用按地区、账号额度、模型费率和实际使用量核算。控制台试运行可用适用的免费模型额度，正式 API 调用不能使用赠送模型 Tokens。预算应按总控调用和每次请求选中的一个分支模型分别估计输入、输出 Tokens。误路由、控制器反复迭代、规划 32768 输出上限会扩大费用。预算与核验是确定性代码节点，通常不产生独立模型 Tokens，仍需核对平台资源用量。 [免费额度和正式调用](https://support.huaweicloud.com/lowcode-agentarts/agentarts_05_0186.html) · [MaaS 付费接入](https://support.huaweicloud.com/lowcode-agentarts/agentarts_05_0185.html)
- 例如 10 次规划和 10 次重规划，按各分支 LLM 每次调用一次、输出达到图中配置上限计算，分支输出上限合计为 `368,640` Tokens，另计输入、控制器、重试及观测。金额按实际输入与输出量分别乘所在区域当期费率，实际用量以账单为准。
- 额外资源关注运行时配额、API Key 的 DEW 托管、日志 LTS、指标 AOM、链路 APM，以及地图和天气供应商的调用配额。实际计费依账号订阅、监控开关与保留期，无当前费率和用量时不作固定金额估计。隔离测试前记录用量上限、是否自动扩容、停止和清理责任。 [AgentArts 计费说明](https://support.huaweicloud.com/price-agentarts/agentarts_08_0001.html) · [部署配置及关联计费](https://support.huaweicloud.com/lowcode-agentarts/agentarts_05_0108.html)

## 7. 结论

可以按主包优先、依赖由下至上的顺序在独立测试空间做受控恢复，避开 `WF_Verify` 草稿，保留 Router 独立。模型供应商、三个执行模型绑定和出站鉴权必须人工核对，运行时入站渠道与凭据单独配置。当前 DeepSeek 预置服务未开通，正式运行时从 `v0.2.2-ab` 更新到 `v0.2.5-ab` 的验收条件尚未满足。保留 `travelguard-ab-021` 的当前绑定，待独立空间回导、费用批准、出站鉴权及两条业务链验证后再作切换决定。
