# TravelGuard 项目交接

## 从哪里接手

- 从集成分支 [hsh/integration-route-weather](https://github.com/user1578/26ict/tree/hsh/integration-route-weather) 的最新提交继续。全新检出可运行 `git clone --branch hsh/integration-route-weather https://github.com/user1578/26ict.git TravelGuard`，已有检出可在该分支运行 `git pull --ff-only`，用 `git rev-parse HEAD` 读取完整 SHA。
- 业务基线为 `b3b090d13a393746a5599877bda05f8032ef7b05`，上一份交接基线为 `8d5836f23a6d0876b68eab17253b07494ceb0f87`。集成分支包含 B 端 FastAPI、C 端网页及 A 端路由辅助代码。`hsh/backend`（`cf18e72`）和 `cmx/frontend`（`e9202a1`）均已进入集成历史。
- 旅行图片及配套前端代码在 [hsh/frontend-travel-assets](https://github.com/user1578/26ict/tree/hsh/frontend-travel-assets)，分支 HEAD 为 `7eef90ec812982546bfdbc13eb0cc714da12a00a`。已核对 124 个素材索引项均有对应文件。要在集成版使用这套素材，从最新集成分支新建开发分支，再执行 `git cherry-pick 21ca1dffd4f447239883ddc456301ad0d283ead3`，即可带入图片、索引和配套视图。
- A 端路由实现和测试见 [agentarts/](../agentarts/)，早期预算、核验、规划辅助代码和模拟输入见 [代码节点参考](../agentarts/reference/workflow-code/README.md)。[契约 1.0 候选筛选用例](../agentarts/reference/test_screen_candidates.contract-v1.py.txt)缺少对应的 `screen_candidates.py`，以文本保留。B 端现行接口见 [API 契约](api_contract.md)，旧版重规划适配见 [适配说明](wf_replan_adapter_notes.md)。仓库 `data/` 用于模拟演示，真实核验需要独立证据。
- 早期武汉页面回放原型已从原开发基线存档到 [codex/agentarts-integration](https://github.com/user1578/26ict/tree/codex/agentarts-integration)，提交 `a0e1dc2bef771db06027fda78703abe48ff98126`。该分支供查阅固定样例和回放测试。正式三端联调从集成分支继续。

## 本地启动

使用 Python 3.11 和 Node.js 24。以下命令从仓库根目录运行，两个服务分开启动。已有虚拟环境及依赖可以复用。

1. 参照 [后端模板](../backend/.env.example) 和 [前端模板](../frontend/.env.example)，分别配置本机 backend/.env 和 frontend/.env。先关闭 `TRAVELGUARD_AGENTARTS_ENABLED`，即可用现有规则推荐验证本地链路。
2. 后端终端运行下列命令。默认 SQLite 路径为 backend/travelguard.local.sqlite3，联调可通过 `TRAVELGUARD_DB_PATH` 指向隔离库的绝对路径。

   ~~~powershell
   py -3.11 -m venv backend/.venv
   .\backend\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
   Set-Location backend
   .\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 8000
   ~~~

3. 前端终端启动 Vite。访问 [本机网页](http://127.0.0.1:4173/) 和 [FastAPI 文档](http://127.0.0.1:8000/docs)，通过 GET /api/health 检查网页代理与后端连通性。

   ~~~powershell
   Set-Location frontend
   npm ci
   npm run dev -- --host 127.0.0.1 --port 4173 --strictPort
   ~~~

## 凭据和部署配置

| 配置位置 | A 端接手时需准备的内容 |
| --- | --- |
| FastAPI 和 Vite 开发代理 | 生成 `TRAVELGUARD_TOOL_API_KEY`，Vite 服务端的 `TRAVELGUARD_TOOL_KEY` 使用同一值。`TRAVELGUARD_API_BASE` 本地填 `http://127.0.0.1:8000`。Vite 代注入 `X-Tool-Key`。 |
| FastAPI 外部数据 | 配置高德 Web 服务 `AMAP_API_KEY`、和风的 `QWEATHER_API_HOST`（仅域名）及 `QWEATHER_API_KEY`。如有维护中的地点规则，用 `TRAVELGUARD_RULES_PATH` 指向已核实的本地 JSON。 |
| AgentArts 控制台 | 取得西南-贵阳一（`cn-southwest-2`）原工作空间的访问权。核对总控及子工作流的模型节点和凭据绑定，MaaS 出站 Key 留在控制台的模型凭据中。 |
| FastAPI 正式调用 | 从运行时「渠道管理 → 查看 API」取得 HTTPS 服务地址，填入 `TRAVELGUARD_AGENTARTS_ENDPOINT`（仅域名和协议）。配置 `TRAVELGUARD_AGENTARTS_RUNTIME_NAME=travelguard-ab-021`、运行时入站 `TRAVELGUARD_AGENTARTS_API_KEY`，正式联调时才设 `TRAVELGUARD_AGENTARTS_ENABLED=true`。默认读取超时为 90 秒。 |

真实凭据和联调库保存在本机或团队批准的凭据存管中。`VITE_` 变量会进入浏览器，`VITE_TRAVELGUARD_MODE=mock` 仅用于明确标注的离线演示。

## AgentArts 版本与恢复

TravelGuard_Main 已提交私有版本 **v0.2.5-ab**，正式运行时 **travelguard-ab-021** 仍指向 **v0.2.2-ab**。DeepSeek-V4.1-Flash-1017 按量服务处于停用状态。

| 入口 | 已通过云端调测的调用链 |
| --- | --- |
| intent=plan | TravelGuard_Main → WF_PlanPipeline v0.2.3-ab → WF_Plan v0.2.3-ab → WF_Budget、WF_Verify |
| intent=replan | TravelGuard_Main → WF_Replan v0.2.5-ab → WF_Budget、WF_Verify，保留已锁定活动及版本信息 |

WF_Budget 和 WF_Verify 均为 v0.2.0-batch。总控当前按提示词识别明确意图，独立的 WF_IntentRouter v0.1.0-ab 尚未接入。恢复时核对总控只指向 WF_PlanPipeline 和 WF_Replan，并在两条运行轨迹确认预算、约束节点均执行。

控制台支持 JSONL 导出。前次尝试打开了六条工作流及总控的下载页，下载返回 `ERR_BLOCKED_BY_CLIENT`。本次 Playwright 访问被重定向到华为云登录页，导出仍待工作空间登录后办理。仓库已有部分代码节点和模拟输入。完整的总控提示词、节点连线及版本依赖仍需从原工作空间的发布版本恢复，或由 A 在「多智能体 → 导出」备份 `TravelGuard_Main`，在「工作流 → 导出」分别备份 `WF_PlanPipeline`、`WF_Plan`、`WF_Replan`、`WF_Budget`、`WF_Verify` 和 `WF_IntentRouter`。下载后检查凭据、临时链接和样本数据，在独立测试空间验证导入和版本绑定。同名导入可能覆盖已有配置，鉴权和模型绑定需重新核对。[多智能体导出说明](https://support.huaweicloud.com/lowcode-agentarts/agentarts_05_0284.html) · [工作流导出说明](https://support.huaweicloud.com/lowcode-agentarts/agentarts_05_0058.html)

## 验证结果和接手顺序

- 既有云端调测覆盖初始规划和闭馆重规划。两条轨迹均执行 `WF_Budget`、`WF_Verify`，B 端对调测样本的确定性复核均为 `PASS`。
- 2026-12-10 本地复验通过后端与 A 路由 388 项测试、前端 23 项测试、前端生产构建和 lint、离线原型 5 项测试。后端与 A 路由可在仓库根目录配置 `$env:PYTHONPATH = (Resolve-Path backend).Path`，用虚拟环境执行 `python -m pytest backend/tests agentarts/test_intent_router.py`。前端从 `frontend/` 执行 `npm test`、`npm run build` 和 `npm run lint`。
- Playwright 验证了首页图片、Vite 代理的 `/api/health` 和探索页跳转。仓库原有 `npm run e2e` 在首页轮播过渡完成前检查 `matrix3d`，本次触发断言失败。用临时脚本等待过渡完成后，本地模拟证据的 13 个检查阶段通过，含 V1、V2、V3 确认和刷新恢复。复现时先创建 `backend/.pytest_cache`，设置 `$env:E2E_SKIP_LIVE = '1'`，并在 `frontend/` 使用 `E2E_PYTHON` 指向本机虚拟环境的 Python。正式服务联调留待 A 端验收。
- 正式 v0.2.2-ab 曾验证入站鉴权和 SSE，子工作流外呼返回 ModelArts.81002。v0.2.5-ab 的正式候选、页面来源展示及历史保护仍待三端联调。当前 C 端把 `agentarts_connected` 声明为 `false`，推荐面板固定显示规则推荐。由 A、C 在联调时按 B 的实际来源字段更新展示。[推荐入口](../frontend/src/services/recommendations.ts) · [推荐面板](../frontend/src/components/RecommendationPanel.tsx)
- A 端先核对模型授权、额度和停止计费的方式，获得费用与部署授权后，再将现有运行时更新到 v0.2.5-ab 并验证出站鉴权。先验证单目的地初始规划的地图、天气、规则和费用证据，再验证异常重规划。
- 网页上报默认是未核验事件。联调时用隔离行程，按 [异常接口契约](api_contract.md) 和最新 `event_revision` 登记来自官方通告的事件，状态填 `source=reported`、`verification_status=verified`，`evidence_ref` 保留来源。
- 网页经 FastAPI 调用 `POST /api/recommendations` 与 `POST /api/trips/{trip_id}/recommendations`。成功证据包括云端正确工作流、预算与硬约束执行轨迹、B 返回 `agentarts_connected: true`、`agentarts_status: validated`、候选 `agentarts_option_id` 及前端实际展示。规则降级继续保留并按其来源记录。跨城推荐目前走规则。
- 验证后从既有草案接口走用户确认。B 仍负责独立预算与硬约束复核、历史锁定及版本冲突检查，只有 PASS 且用户明确确认才能提交正式版本。网站上线时，配置同源 `/api` 的服务端代理及访问控制，由代理注入工具密钥。部署与联调完成后，记录运行时版本、账单和资源状态。
