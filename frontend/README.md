# TravelGuard · 旅途智盾

React 旅游网站包含风景首页 `/`、地图规划 `/explore`、旅行攻略与已保存行程 `/guide`。默认使用浅色主题。老链接 `/?trip=<id>` 仍可打开已保存行程。主题偏好和最近一趟已保存的旅行保存在浏览器，正式版本、历史锁定和预算记录由 FastAPI 管理。

## 本机运行

后端依赖和 `backend/.env` 见 [后端说明](../backend/README.md)。示例在原项目中启动隔离联调库，复用现有虚拟环境。

```powershell
# 在仓库根目录运行
New-Item -ItemType Directory -Force .cache | Out-Null
$env:TRAVELGUARD_DB_PATH = Join-Path (Get-Location) '.cache/preview.local.sqlite3'
backend\.venv\Scripts\python.exe -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

```powershell
# 在另一个终端运行
Set-Location frontend
npm run dev -- --host 127.0.0.1 --port 4173 --strictPort
```

打开 <http://127.0.0.1:4173/>。缺少依赖时先在 `frontend/` 运行 `npm ci`。`/api/health` 可以检查开发代理与后端的连通性。Vite 在服务端注入 `X-Tool-Key`。后端密钥、`TRAVELGUARD_TOOL_KEY` 和 `TRAVELGUARD_API_BASE` 都应保存在服务端配置中，`VITE_` 变量只用于非秘密的前端配置。

## 地图、攻略与版本

- `/api/guide/places?q=…` 调用高德地点提示和地址解析。省区可用于地图定位，规划使用城市、区县或具体地点。可缩放、拖动、恢复全国视图或查看全程，保留标准地图 GS(2016)2923 号及完整图幅入口。地图飞线表示地点顺序，攻略内另列高德交通参考。底图由[自然资源部标准地图服务系统](http://bzdt.ch.mnr.gov.cn/browse.html?picId=4o28b0625501ad13015501ad2bfc0135)发布，本地文件取自[完整图幅镜像](https://www.sochina.com/zh/geo/)。
- `/api/recommendations` 和 `/api/trips/{id}/recommendations` 生成规则候选。路线、天气、费用及开放与预约信息各自标明来源和核实状态。通过核验的方案可以保存，其余可继续比较。进度提示对应实际地点搜索、路线查询或保存请求。
- `/api/journeys/recommendations` 接收按顺序排列的 2 至 6 个目的地及各站天数。用户可补充跨城时间和全团费用，可选回到出发地。未填抵达时间时预留跨城日，已填跨城费用和其他费用各扣一次，剩余预算按停留天数分配。多城市候选供比较，正式版本和异常调整入口用于单城市行程。
- 单城和多城行程最长 30 天。和风逐日预报覆盖今天起 7 天，同一次规划按预报网格复用数据。预报之外仍可生成攻略，天气核验继续影响正式确认。
- `/api/guide/nearby` 按所选日期和景点查询附近餐饮、住宿及接驳交通。进入美食或住宿区域会查询当天附近地点。选择酒店位置会重算交通，价格、房态和营业时间仍需核对。小红书、美团和智行入口提供官网和可复制的搜索词。
- 上报变动前读取最新事件修订号。后端保存事件、生成候选验证结果并保护已锁定活动和已发生费用。候选通过必要核验后才写入新草案，确认时提交 `user_confirmed:true` 和修订信息。跨浏览器可以打开正式行程链接，继续规划需要原浏览器里的查询上下文。
- `?mode=mock` 提供纯内存的武汉演示行程。端到端测试中的独立服务也会明确标出演示事实。正式入口当前使用规则推荐，仓库里的 `WF_Replan` 是[离线适配原型](../docs/wf_replan_adapter_notes.md)。云端联调需要 A 交付可调用入口、认证方式与测试凭据，以及真实规划和重规划的输入输出契约。

## 图片和城市文案

| 目录 | 用途 |
| --- | --- |
| `public/images/banners/cities/`、`public/images/banners/regions/` | 城市头图和省区风景 |
| `public/images/cards/sights/`、`public/images/cards/food/` | 景点和菜品配图 |
| `public/images/backgrounds/home/` | 首页通用风景 |

在 `src/lib/travelPhotos.ts` 登记图片、焦点和地点描述，再关联到城市、省区或景点。横幅的 `-compact.webp` 对应小屏，登记时填写实际宽度。城市没有合适头图时会优先显示注明拍摄范围的同省图片，地点归属不明时使用既有通用山水画。城市介绍、首页背景和精选目的地在 `src/lib/destinations.ts` 维护。保留图片原始署名和授权信息，公开素材在页脚列出来源。宋体标题字体为 Noto Serif SC 的本地子集，许可证见 `public/fonts/`。

## 验证

```powershell
npm run build
npm run lint
npm test
npm run e2e
```

E2E 使用本机 Edge 和独立 SQLite 库验证三页跳转、地图缩放和拖动、多城顺序、30 天攻略、住宿重算、异常和版本管理。脚本随后访问正常本机服务验证真实地点、天气和路线。可通过 `E2E_URL` 指定本地网址，`E2E_SHOTS` 指定截图目录，`EDGE_PATH` 指定 Edge。`E2E_SKIP_LIVE=1` 只跑隔离流程。设置 `E2E_RECORDING` 为 MP4 路径可用本机 FFmpeg 录制隔离多城流程。截图默认保存在被 Git 忽略的 `.cache/integration/screenshots/`。
