# TravelGuard 本地联调

这个入口演示 C 的网页发起请求、B 的 API 调用 AgentArts 接入层、B 复核并把结果交给网页。使用两组固定的武汉模拟输入。页面会显示「本地样例回放」或「AgentArts 云端调用」，并标注输入为模拟数据。

## 本地启动

在仓库根目录准备 Python 环境。

```powershell
python -m venv .venv
& .venv/Scripts/python.exe -m pip install -r backend/requirements.txt
```

在第一个 PowerShell 窗口启动后端。下方认证值和 SQLite 文件仅用于本机联调。

```powershell
$env:TRAVELGUARD_TOOL_API_KEY = 'travelguard-local-integration'
$env:TRAVELGUARD_DB_PATH = "$PWD/travelguard-integration.local.sqlite3"
$env:TRAVELGUARD_AGENTARTS_MODE = 'fixture'
& .venv/Scripts/python.exe -m uvicorn integration.app:app --host 127.0.0.1 --port 8011
```

在第二个 PowerShell 窗口从仓库根目录启动前端。

```powershell
cd frontend
npm ci
$env:TRAVELGUARD_TOOL_KEY = 'travelguard-local-integration'
$env:TRAVELGUARD_API_BASE = 'http://127.0.0.1:8011'
npm run dev -- --host 127.0.0.1 --port 5174 --strictPort
```

打开 [武汉联调页](http://127.0.0.1:5174/?agentarts=demo)。点「跑初始行程」会复算 80 元费用、220 元余额和 16:10 到站。点「跑双异常重规划」会显示 V1、E1/E2 和待补资料。两个联调接口都是只读操作。

## 云端联调

取得部署、费用及鉴权授权后，使用 AgentArts 控制台的「调用路径」。在后端启动环境中配置 `TRAVELGUARD_AGENTARTS_MODE=cloud`、`TRAVELGUARD_AGENTARTS_URL` 和 `TRAVELGUARD_AGENTARTS_API_KEY`，然后用相同的两个按钮测试。`TRAVELGUARD_AGENTARTS_API_KEY` 使用后端的 AgentArts API 调用凭证。华为云端单独配置可供 API 调用的模型。

真实调用需要用实际部署响应核对流式事件和最终 JSON。业务接入还需要把现有行程和有效异常换成每次调用的输入、为可行的应急候选补齐路线及费用证据，以及接到现有的草案和人工确认接口。

## 验证

```powershell
& .venv/Scripts/python.exe -m unittest integration.test_integration
```
