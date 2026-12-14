# TravelGuard · 旅途智盾

> **面向自由行与小团队旅行的多事件约束感知与最小必要重规划 Agent 系统**  
> 华为 ICT 大赛创新赛参赛作品 · `Huawei Cloud AgentArts` + `ModelArts Studio (MaaS)` + `FastAPI` + `React 19`

[![Version](https://img.shields.io/badge/AgentArts-v0.2.6--ab-0f766e.svg)](agentarts/releases/v0.2.6-ab/README.md)
[![Backend Tests](https://img.shields.io/badge/Backend%20Tests-409%20Passed-2563eb.svg)](#测试与真实验收结果)
[![Contract Tests](https://img.shields.io/badge/Workflow%20Contracts-35%20Passed-2563eb.svg)](#测试与真实验收结果)
[![Frontend Tests](https://img.shields.io/badge/Frontend%20Tests-35%20Passed-2563eb.svg)](#测试与真实验收结果)
[![Deployment](https://img.shields.io/badge/Cloud%20Runtime-Huawei%20Cloud%20cn--southwest--2-d97706.svg)](#华为云技术应用)

---

## 目录

- [项目简介](#项目简介)
- [应用场景](#应用场景)
- [核心功能](#核心功能)
- [技术架构与核心流程](#技术架构与核心流程)
- [技术栈](#技术栈)
- [华为云技术应用](#华为云技术应用)
- [核心创新点](#核心创新点)
- [实际页面展示](#实际页面展示)
- [运行与复现方法](#运行与复现方法)
- [测试与真实验收结果](#测试与真实验收结果)
- [项目目录](#项目目录)
- [团队协作与参考文档](#团队协作与参考文档)

---

## 项目简介

**TravelGuard（旅途智盾）** 是一套针对自由行与 1–10 人小团队旅行场景设计的智能体决策与状态闭环系统。系统围绕**“智能体生成候选 + 确定性引擎硬约束复核 + 人工确认版本提交”**三层架构构建：

- **云端多 Agent 编排（成员 A / `agentarts/`）**：基于华为云 **AgentArts** 构建 `TravelGuard_Main` 总控与 `WF_PlanPipeline`、`WF_Replan`、`WF_Plan`、`WF_Budget`、`WF_Verify` 工作流，底层接入 **华为云 MaaS `DeepSeek-V4.1-Flash-1017`**，同时支持**单城行程**与**多城串联行程**的智能规划与异常重规划。
- **确定性核验与状态机后端（成员 B / `backend/`）**：基于 **FastAPI + SQLite** 实现高德地图路线与和风天气数据接入、整数分十进制预算账本、时间/步行/开放/预约/返程/历史锁定硬约束校验，以及版本与异常修订幂等事务。
- **实时决策交互前端（成员 C / `frontend/`）**：基于 **React 19 + TypeScript + Vite** 实现探索地图、多方案对比决策坞、路线脊柱时间轴、异常上报、历史版本对比抽屉，并通过 Vite 服务端开发代理安全注入 `X-Tool-Key`，不向浏览器暴露任何服务密钥。

> **运行状态与诚实边界声明**：  
> - **已完成真实云端联调**：华为云 AgentArts `v0.2.6-ab` 已部署至西南-贵阳一（`cn-southwest-2`）运行时 `travelguard-ab-021`，并完成单城与多城的真实 A/B/C 三端联调（含真实高德地图、和风天气及华为云 MaaS 调用）。  
> - **真实/模拟/离线严格区分**：联调中的突发中断（列车延误、景区闭馆）以显式标注的 `simulation` 模拟异常触发，仓库 `data/` 目录下武汉样例数据保持 `simulated / unverified`；系统不会把未核实证据（`UNKNOWN`）伪装为 `PASS`。  
> - **公网部署尚未完成**：当前前后端 Web 应用通过本机（`127.0.0.1`）及 Vite 开发代理运行与演示，尚未部署至公网域名与云端托管数据库。

---

## 应用场景

| 场景 | 典型痛点 | TravelGuard 应对机制 |
| --- | --- | --- |
| **行前多方案权衡** | 单纯文本攻略缺乏步行耗时估算、换乘成本、天气风险与预约规则校验 | 接入高德地图路线估算与和风 7 日逐日预报，生成「少步行 / 均衡 / 室内优先」可比候选并标注核验状态 |
| **多城跨城串联规划** | 多目的地行程容易出现跨城接驳冲突、整团预算超支或局部费用重复计入 | 支持 2–6 站串联、跨城铁路/公路接驳窗口校验与跨城/城内/整团其他费用分项账本 |
| **行中突发事件重规划** | 遇到列车晚点、景点临时闭馆或连续多起异常时，大模型容易推翻全盘计划或改动已付款项 | 绑定 `formal_version`、`event_revision`、`history_revision`，仅对受影响活动做**最小必要局部替换**，锁定已完成或已付款事实 |
| **弱证据/缺失数据防幻觉** | 传统 AI 常在缺少票价、开放时间或预报超出范围时臆测“可行” | 严格执行 `PASS / FAIL / UNKNOWN / NOT_APPLICABLE` 四态语义，存在 `UNKNOWN` 或 `FAIL` 时禁止提交正式版本 |

---

## 核心功能

1. **单城与多城 AI 行程规划**：支持 1–30 天行程配置、同行人数与预算设定、多交通方式筛选（公交地铁 / 步行 / 骑行 / 驾车），结合 AgentArts 候选筛选与后端二次核验输出「AgentArts 推荐 · 后端已复核」方案。
2. **多事件感知的最小必要重规划**：支持上报交通延误（`train_delay`）与景点关闭（`poi_closed`）事件，递增 `event_revision` 并自动使过时草案（`stale`）失效；重规划仅调整受影响城市或时段，保留未受影响城市的 `keep` 安排。
3. **确定性预算与硬约束引擎**：所有金额采用**整数分 / 十进制字符串**计算，严格执行 `保守支出 = 已付 + 计划 - 已到账退款`（待到账退款不抵扣），同步校验时间冲突、步行上限、开放时段、预约状态与返程截止时间。
4. **历史版本保护与追溯**：支持通过 `/api/trips/{trip_id}/locks` 锁定已完成或受保护活动，生成可追溯的 `V1 → V2 → …` 正式版本快照与确认审计记录（必须 `user_confirmed: true` 且 `validation.overall === "PASS"` 才允许落库）。
5. **只读周边食宿查询与离线演示模式**：提供基于高德周边搜索的每日住宿区域与餐饮候选建议（`/api/guide/nearby`），并支持 `?mode=mock` 纯内存武汉演示模式用于无密钥快速体验。

---

## 技术架构与核心流程

### 系统整体架构图

```mermaid
flowchart TB
    User["自由行旅客 / 大赛评审<br/>浏览器 (React 19 + TypeScript)"]

    subgraph LocalProxy["Web 前端与开发代理层 (frontend/)"]
        UI["首页 / 地图探索 / 行程控制台<br/>版本抽屉 · 决策对比 · 证据标识"]
        ViteProxy["Vite Server Proxy (/api/*)<br/>服务端注入 X-Tool-Key (不入浏览器)"]
        UI --> ViteProxy
    end

    subgraph Backend["FastAPI 业务与确定性核验后端 (backend/)"]
        API["REST API 路由<br/>/api/trips · /recommendations · /journeys · /guide"]
        Verify["确定性复核引擎<br/>时间/步行/开放/预约/返程/锁定检查"]
        Ledger["十进制预算账本<br/>paid + planned - received"]
        SQLite[("SQLite 状态库 (Schema v2)<br/>正式版本 · 草案 · 异常修订 · 幂等键")]
        API --> Verify --> Ledger --> SQLite
    end

    subgraph External["外部真实事实服务"]
        Amap["高德 Web 服务 API<br/>地点搜索 / 公交·步行·骑行·驾车路线"]
        QWeather["和风天气 Daily Forecast v1<br/>7 日逐日预报与风险阈值筛选"]
    end

    subgraph HuaweiCloud["华为云西南-贵阳一 (cn-southwest-2)"]
        Runtime["AgentArts 运行时 travelguard-ab-021<br/>版本 v0.2.6-ab · SSE 流式响应"]
        Main["TravelGuard_Main 多Agent控制器"]
        PlanPipe["WF_PlanPipeline<br/>单城规划链 / 多城筛选门控"]
        Replan["WF_Replan<br/>单城重规划链 / 多城局部重规划门控"]
        BudgetVerify["WF_Budget & WF_Verify<br/>v0.2.0-batch 确定性子工作流"]
        MaaS["华为云 MaaS<br/>DeepSeek-V4.1-Flash-1017"]

        Runtime --> Main
        Main -->|"intent=plan"| PlanPipe
        Main -->|"intent=replan"| Replan
        PlanPipe --> BudgetVerify
        Replan --> BudgetVerify
        Main -.->|"出站推理"| MaaS
        PlanPipe -.->|"候选生成"| MaaS
        Replan -.->|"调整提案"| MaaS
    end

    User --> UI
    ViteProxy -->|"HTTP + X-Tool-Key"| API
    API -->|"地点/路线/天气查询"| External
    API -->|"POST /runtimes/{name}/invocations (Bearer)"| Runtime
```

### 核心业务流程：多城规划 → 异常上报 → 最小必要重规划 → V2 确认

```mermaid
sequenceDiagram
    actor User as 用户 / 评审
    participant FE as React 前端
    participant BE as FastAPI 后端
    participant Cloud as 华为云 AgentArts (v0.2.6-ab)
    participant DB as SQLite 状态库

    User->>FE: 输入起点、多城站点、跨城交通与整团预算
    FE->>BE: POST /api/journeys/recommendations
    BE->>BE: 查询高德路线、和风天气与本地已核实规则，生成候选选项
    BE->>Cloud: POST /invocations (intent=plan, scope=journey, grounded_stops)
    Cloud-->>BE: 终态 SSE (travelguard.journey.plan.v1, 推荐 option_id)
    BE->>BE: 二次复核全程衔接、预算与硬约束
    BE-->>FE: 返回已复核方案 (agentarts_connected=true, status=validated)

    User->>FE: 确认保存正式行程 V1 并锁定首站活动
    FE->>BE: POST /api/trips & POST /api/trips/{id}/locks
    BE->>DB: 写入正式 V1、锁定活动 ID (history_revision=1)

    User->>FE: 上报突发异常 (如第 2 城景点闭馆)
    FE->>BE: PUT /api/trips/{id}/events/{event_id} (expected_event_revision)
    BE->>DB: 递增 event_revision，旧未提交草案置为 stale

    FE->>BE: POST /api/trips/{id}/journey/recommendations
    BE->>Cloud: POST /invocations (intent=replan, 未受影响城仅含 keep, 附带锁定与异常)
    Cloud-->>BE: 终态 SSE (travelguard.journey.replan.v1)
    BE->>BE: 复核局部替换与保护约束，生成可比草案
    FE-->>User: 展示「AgentArts 推荐 · 后端已复核」与局部变更差异

    User->>FE: 明确确认调整方案
    FE->>BE: POST /api/trips/{id}/drafts/{draft_id}/confirm (user_confirmed=true)
    BE->>DB: 事务校验 PASS + 修订号匹配 → 落库正式 V2，保留 V1 历史快照
```

---

## 技术栈

| 层级 | 技术与组件 | 版本 / 说明 |
| --- | --- | --- |
| **多智能体与大模型** | 华为云 AgentArts + ModelArts Studio (MaaS) | `v0.2.6-ab`（总控 + 5 条工作流）、`DeepSeek-V4.1-Flash-1017` |
| **前端界面** | React 19 + TypeScript + Vite | React `19.2.8`、TypeScript `~6.0.2`、Vite `8.3.0`、Vitest `5.0.5`、oxlint `1.81.0` |
| **后端服务** | Python + FastAPI + Pydantic + Uvicorn | Python `3.11`、FastAPI `>=0.115,<1`、Pydantic `>=2.7,<3`、httpx `>=0.27,<1` |
| **持久化与幂等** | SQLite（标准库 `sqlite3`） | Schema v2，`BEGIN IMMEDIATE` 事务锁，支持请求幂等键与版本修订校验 |
| **外部事实服务** | 高德 Web 服务 API + 和风天气 | 高德地点搜索/周边/路线规划（GCJ-02）；和风 Daily Forecast v1（7 日预报） |
| **端到端验收** | Playwright (`playwright-core`) | `1.64.1`，配合本地 Edge 完成桌面/移动端交互与三端联调证据采集 |

---

## 华为云技术应用

### 1. AgentArts 云端部署清单（西南-贵阳一 `cn-southwest-2`）

当前 `v0.2.6-ab` 已部署于运行时 **`travelguard-ab-021`**（回滚基线为 `v0.2.5-ab` 版本 `1796739489829`），实现如下分层编排：

| 应用 / 工作流名称 | `v0.2.6-ab` 发布版本 ID | 回滚基准版本 ID | 核心职责 |
| --- | --- | --- | --- |
| `TravelGuard_Main` | `1797250226670` | `1796739489829` (`v0.2.5-ab`) | 多 Agent 控制器：按顶层 `intent` 路由至唯一子工作流并启用 Terminal 透传原始 JSON |
| `WF_PlanPipeline` | `1797250061746` | `1796723867991` (`v0.2.3-ab`) | 规划流水线：通过代码节点 `检查行程契约` 分流单城与多城（`travelguard.plan.v1` / `travelguard.journey.plan.v1`） |
| `WF_Replan` | `1797250028696` | `1796739060127` (`v0.2.5-ab`) | 重规划流水线：保留有效异常、锁定活动与修订号，分流单城与多城局部重规划 |
| `WF_Plan` | `1796723063726` (`v0.2.3-ab`) | 同左 | 单城规划候选生成节点（调用 MaaS `DeepSeek-V4.1-Flash-1017`） |
| `WF_Budget` | `1796579998176` (`v0.2.0-batch`) | 同左 | 确定性预算工作流：整数分计算已付、计划费用与已到账退款 |
| `WF_Verify` | `1796578210605` (`v0.2.0-batch`) | 同左 | 确定性核验工作流：逐候选校验时间、预约、步行、返程硬约束 |

### 2. 云端运行时调用与 SSE 契约解析

- 后端 [agentarts_client.py](backend/app/agentarts_client.py) 通过 `POST /runtimes/{runtime_name}/invocations` 携带 `Authorization: Bearer` 入站密钥与独立追踪 ID 调用运行时。
- [agentarts_response.py](backend/app/agentarts_response.py) 严格解析华为云 AgentArts SSE 事件流（`task_start` → `workflow_start` → `message` → `workflow_end` → `task_terminated` → `task_end` → `end`），拒绝异常终止或未匹配当前 `request_id` 的响应。
- **脱敏原生备份与恢复**：仓库已保存脱敏后的 `v0.2.6-ab` 原生总控包 [agentarts/releases/v0.2.6-ab/TravelGuard_Main.jsonl](agentarts/releases/v0.2.6-ab/TravelGuard_Main.jsonl) 及 `v0.2.5-ab` 回滚备份 [agentarts/exports/TravelGuard_Main.jsonl](agentarts/exports/TravelGuard_Main.jsonl)，详见 [v0.2.6-ab 恢复说明](agentarts/releases/v0.2.6-ab/README.md) 与 [云端恢复执行手册](docs/agentarts_cloud_restore_runbook.md)。

---

## 核心创新点

1. **单图双态门控架构（`v0.2.6-ab`）**：在 `WF_PlanPipeline` 与 `WF_Replan` 入口新增共用 Python 3.9 代码节点 [journey_workflow.py](agentarts/journey_workflow.py)，同一工作流兼容单城 LLM 规划链与多城确定性组合筛选链，并通过 `build_journey_release.py` 生成可离线校验的探针包与 Manifest。
2. **多事件修订感知的最小必要重规划**：引入 `formal_version + event_revision + history_revision` 三重版本锁与 `locked_activity_ids` 历史活动锁定保护，面对交通延误与闭馆等多事件叠加时，未受影响站点保持 `keep`，只对受影响节点执行局部替换。
3. **AI 提案与确定性引擎双层防线（`UNKNOWN ≠ PASS`）**：AgentArts 不直接持有写库权限，所有 AI 候选必须经后端二次校验路线、预算（整数分）、开放规则与历史事实，且必须由用户明确触发 `user_confirmed: true` 才生成正式版本。
4. **真实/模拟/未核实边界透明化**：前端与后端将高德/和风真实数据、AgentArts 推荐标识、以及 `simulation` 模拟异常与 `unverified` 规则严格区分展示，杜绝幻觉式“全部通过”。

---

## 实际页面展示

> 以下截图均来自仓库真实联调与浏览器验收留档（保存于 [docs/screenshots/](docs/screenshots/)），未做任何后期伪造。

### 1. 首页与多城地图探索

| 首页主视觉（`/`） | 多城地图规划与路线脊柱（`/explore`） |
| :---: | :---: |
| ![首页主视觉](docs/screenshots/01-home.png) | ![多城地图探索](docs/screenshots/02-multi-city-explore.png) |
| 展示品牌入口、主题切换及「开始探索」主流程入口 | 基于自然资源部标准地图底图支持缩放、多站排序与跨城连线 |

### 2. 华为云 AgentArts 真实联调：AI 旅行规划

| 单城 AI 旅行规划（上海 → 杭州） | 多城 AI 旅行规划（杭州 · 南京两日串联） |
| :---: | :---: |
| ![单城 AI 旅行规划](docs/screenshots/03-ai-plan-single.png) | ![多城 AI 旅行规划](docs/screenshots/04-ai-plan-multi.png) |
| 真实调用 `WF_PlanPipeline` (`travelguard.plan.v1`)，页面显示「AgentArts 推荐 · 后端已复核」 | 真实调用 `WF_PlanPipeline` (`travelguard.journey.plan.v1`)，合并城内 ¥18.00 与跨城 ¥183.00 核验为 ¥201.00 |

### 3. 多城正式行程、异常重规划与 V1/V2 版本追溯

| 多城正式行程 V1（含跨城交通、预算与锁定活动） | 单城交通延误重规划（模拟异常） |
| :---: | :---: |
| ![多城正式行程 V1](docs/screenshots/06-multi-city-journey-v1.png) | ![单城交通延误重规划](docs/screenshots/05-ai-replan-single.png) |
| 保留上海→杭州→南京高铁班次费用、预算进度条与已锁定活动「杭州博物馆」 | 上报模拟交通延误后调用 `WF_Replan` (`travelguard.replan.v1`)，标注「模拟异常」并对比行程差 |

| 多城局部闭馆重规划草案（南京局部替换） | 正式版本 V2 与 V1/V2 历史版本对比 |
| :---: | :---: |
| ![多城局部闭馆重规划草案](docs/screenshots/07-multi-city-replan-draft.png) | ![V1/V2 历史版本对比](docs/screenshots/08-version-history-v1-v2.png) |
| 在模拟「六合图书馆闭馆」后保留杭州博物馆，仅将南京节点替换为「六合博物馆新馆」 | 用户确认后生成 V2 正式快照，历史版本抽屉完整保留 V1/V2 核验与费用审计记录 |

---

## 运行与复现方法

### 环境前置

- **Python**：`3.11`（见 [.python-version](.python-version)）
- **Node.js**：`24 LTS`（见 [.nvmrc](.nvmrc)）与 `npm`

> **部署边界提醒**：以下为本地开发与演示运行方式；项目当前尚未部署至公网生产环境，生产公网上线前仍需补充正式用户鉴权、HTTPS 反向代理与多租户隔离。

### 方式一：本地全栈联调启动（PowerShell）

1. **配置环境变量**：分别复制模板并按需填写本地临时工具密钥（后端与前端本地代理需一致）：
   - 后端模板：[backend/.env.example](backend/.env.example) → `backend/.env`：
     - 基础鉴权：`TRAVELGUARD_TOOL_API_KEY`（必填，与前端代理密钥一致）。
     - 外部事实与地点规则：`AMAP_API_KEY`（高德 Web 服务路线与地点估算）、`QWEATHER_API_HOST` / `QWEATHER_API_KEY`（和风天气逐日预报），以及 **`TRAVELGUARD_RULES_PATH`**（指向维护方提供的已核实地点开闭馆/预约/票价规则 JSON 文件）。**真实 AI 规划与重规划强依赖有效的地点规则证据**：未配置 `TRAVELGUARD_RULES_PATH` 或规则未核实（包括默认 `data/` 下的离线模拟数据）时，规则状态保持 `UNKNOWN`，不会进入真实 AgentArts 规划分支且禁止提交正式版本。
     - 华为云 AgentArts 联调开关：填写 `TRAVELGUARD_AGENTARTS_ENDPOINT`、`TRAVELGUARD_AGENTARTS_RUNTIME_NAME`、`TRAVELGUARD_AGENTARTS_API_KEY`；单城 AI 规划需开启 **`TRAVELGUARD_AGENTARTS_ENABLED=true`**，多城 AI 规划与局部重规划需同时开启 **`TRAVELGUARD_AGENTARTS_JOURNEY_ENABLED=true`**（联调模拟异常时可按需开启 `TRAVELGUARD_AGENTARTS_SIMULATION_ENABLED=true`；默认均为 `false`，关闭时自动降级为后端规则推荐）。
   - 前端模板：[frontend/.env.example](frontend/.env.example) → `frontend/.env`（配置 `TRAVELGUARD_API_BASE=http://127.0.0.1:8000` 与 `TRAVELGUARD_TOOL_KEY`）

2. **启动后端服务**（终端 1，仓库根目录执行）：
   ```powershell
   py -3.11 -m venv backend/.venv
   .\backend\.venv\Scripts\python.exe -m pip install -r backend/requirements-dev.txt
   $env:TRAVELGUARD_DB_PATH = Join-Path (Get-Location) '.cache/preview.local.sqlite3'
   .\backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
   ```

3. **启动前端服务**（终端 2，仓库根目录执行）：
   ```powershell
   Set-Location frontend
   npm ci
   npm run dev -- --host 127.0.0.1 --port 4173 --strictPort
   ```

4. **访问地址**：
   - 前端工作台：<http://127.0.0.1:4173/>
   - 后端健康检查：<http://127.0.0.1:8000/health>
   - FastAPI Swagger 文档：<http://127.0.0.1:8000/docs>

### 方式二：无密钥纯离线前端演示（Mock 模式）

若仅需快速浏览前端交互与武汉模拟行程（不依赖后端数据库与外部 API），启动前端后访问：
- <http://127.0.0.1:4173/?mode=mock>（或将 `frontend/.env` 中的 `VITE_TRAVELGUARD_MODE=mock` 取消注释）

---

## 测试与真实验收结果

### 1. 自动化离线测试与校验（2026-12-14 最新验收基线复跑）

所有离线测试均通过测试替身 / Fixture 执行，不产生云端调用费用：

| 测试模块 | 执行命令 | 实测结果 |
| --- | --- | --- |
| **后端业务与状态机测试** | `Set-Location backend; .\.venv\Scripts\python.exe -m pytest -q --basetemp=.pytest_cache/delivery-check` | **409 passed** |
| **工作流契约与备份验收** | `.\backend\.venv\Scripts\python.exe -m pytest -q tests/test_agentarts_journey_release.py tests/test_agentarts_backup_acceptance.py` | **35 passed, 4 subtests passed** |
| **意图路由单元测试** | `.\backend\.venv\Scripts\python.exe -m pytest -q agentarts/test_intent_router.py` | **14 passed** |
| **AgentArts 发布包一致性** | `.\backend\.venv\Scripts\python.exe agentarts/build_journey_release.py --check` | **退出码 0（校验通过）** |
| **前端单元测试** | `Set-Location frontend; npm test` | **6 files, 35 passed** |
| **前端 Lint 与生产构建** | `Set-Location frontend; npm run lint; npm run build` | **0 warnings/errors, tsc + vite build 通过** |

### 2. 华为云 AgentArts 真实三端联调记录（2026-12-14）

在西南-贵阳一运行时 `travelguard-ab-021`（`v0.2.6-ab`）上完成 4 次正式云端 SSE 调用与 Playwright 浏览器端到端验收：

| 调用序号 | 范围 & 意图 | 数据模式 | 云端工作流 & 契约 | 联调结果 |
| --- | --- | --- | --- | --- |
| `#1` | `journey` / `plan` | `real` | `WF_PlanPipeline` (`travelguard.journey.plan.v1`) | HTTP 200 终态 SSE，上海→杭州→南京核验总计 ¥201.00，保存 V1 并锁定首站 |
| `#2` | `journey` / `replan` | `simulation` | `WF_Replan` (`travelguard.journey.replan.v1`) | 模拟六合图书馆闭馆，局部替换为六合博物馆新馆，保留杭州活动与 V1 快照，确认保存 V2 |
| `#3` | `single` / `plan` | `real` | `WF_PlanPipeline` (`travelguard.plan.v1`) | HTTP 200 终态 SSE，生成 2 个可选方案并保存 V1 |
| `#4` | `single` / `replan` | `simulation` | `WF_Replan` (`travelguard.replan.v1`) | 模拟交通延误后生成局部调整草案，页面准确标注「AgentArts 推荐 · 模拟异常 · 后端已复核」 |

> 费用与用量边界观测：本轮联调共产生 4 次正式 AgentArts 调用；MaaS 当日监控累计 6 次模型请求（27,850 输入 Tokens / 16,359 输出 Tokens，按较高一档未命中缓存单价估算约 0.187 元），AgentArts 体验版剩余 `19.918 / 20 CU`。

---

## 项目目录

```text
TravelGuard/
├── agentarts/                      # 成员 A：AgentArts 多智能体编排、代码节点与脱敏备份
│   ├── exports/                    # v0.2.5-ab 脱敏回滚备份与导入说明
│   ├── releases/v0.2.6-ab/         # v0.2.6-ab 脱敏原生备份 (TravelGuard_Main.jsonl)、manifest、探针与恢复说明
│   ├── reference/                  # 早期工作流代码节点参考与夹具
│   ├── build_journey_release.py    # 离线探针与 Manifest 生成/校验脚本
│   ├── intent_router.py            # 意图路由原型
│   └── journey_workflow.py         # WF_PlanPipeline / WF_Replan 共用 Python 3.9 门控代码节点
├── backend/                        # 成员 B：FastAPI 业务后端、确定性核验与 SQLite 状态机
│   ├── app/                        # 核心 API、AgentArts 客户端/解析器、高德/和风适配器、预算/校验逻辑
│   ├── tests/                      # 409 项后端与生命周期自动化测试及 E2E 服务脚本
│   ├── .env.example                # 后端环境变量模板（不含真实密钥）
│   └── requirements*.txt           # Python 依赖清单
├── frontend/                       # 成员 C：React 19 + TypeScript + Vite 前端应用
│   ├── public/                     # 本地字体与旅游城市/景点/美食静态配图素材
│   ├── scripts/e2e-demo.mjs        # Playwright 端到端验收脚本
│   ├── src/                        # 页面视图、任务脊柱、决策对比坞、API 客户端与 Vitest 测试
│   └── .env.example                # 前端开发代理环境变量模板
├── data/                           # 武汉离线模拟数据（明确标注 simulated / unverified）
├── docs/                           # 接口契约、云端恢复手册、验收记录与展示截图
│   ├── screenshots/                # 真实三端联调与浏览器验收截图
│   ├── api_contract.md             # 前后端及 AgentArts 业务与工具接口契约
│   ├── agentarts_cloud_restore_runbook.md  # AgentArts 云端四阶段恢复手册
│   └── project_handoff.md          # 模块交接说明
└── tests/                          # 跨模块工作流契约与 AgentArts 备份离线验收测试（35 项）
```

---

## 团队协作与参考文档

- **三人模块分工**：成员 A 负责 `agentarts/`（AgentArts 多智能体工作流）；成员 B 负责 `backend/`（FastAPI 核验、适配器与状态持久化）；成员 C 负责 `frontend/`、`data/`、`tests/`（交互前端、旅游数据与端到端测试）。
- **核心文档索引**：
  - [API 与多城 AgentArts 契约](docs/api_contract.md)
  - [AgentArts v0.2.6-ab 发布与脱敏恢复说明](agentarts/releases/v0.2.6-ab/README.md)
  - [AgentArts 云端恢复执行手册](docs/agentarts_cloud_restore_runbook.md)
  - [AgentArts 版本绑定审计清单](docs/agentarts_restore_checklist.md)
  - [武汉离线模拟数据说明](data/README.md)
