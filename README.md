# CS Tactical Lens · Dust2 爆弹前兆台

面向 CS2 战术分析的开源研究工作台，**聚焦单一可验证问题**：
从 2026 年 6 站顶级 Tier-1 线下赛（含**科隆 Major + 新加坡 Major** 双 Major）的 **98 场不重复 `de_dust2` 对局**（2,103 回合、46,632 颗道具）中，提取互斥的 **爆弹大类与内部变体**，并检验 **严格防泄露的前置窗口（`[t_exec - 28s, t_exec - 8s)`，提前 8 秒截断）** 内哪些动作真正能区分对手要打 A 还是打 B，或预示即将爆弹。

- **在线演示（GitHub Pages 静态版）**：https://eastiro.github.io/cs-tactical-lens/ （由 `gh-pages` 分支托管，含全部 98 场索引、全战队/目标 `tell-visual` 雷达叠加及 106 个代表性 4 Hz 证据回放；完整 2,103 回合回放见下方本地运行。）

---

## 核心设计（为什么值得看）

1. **互斥 7 大类，消灭碎片与重复**：
   - **5 大包点爆弹类型**（每回合事件仅归入一类，0 重复、0 小样本大类）：`A 大小夹击 (399)`、`中路夹 B (285)`、`A 小爆弹 (190)`、`B 洞爆弹 (180)`、`A 大爆弹 (86)`。
   - **2 个剥离的控图类**（不计入爆弹）：`默认控中 / 探测 (1,005)`、`抢 A 大控图 (101，剥离过点烟+蓝车火)`。
   - 点开任意大类后可按 **常见变体** 下钻筛选雷达投掷→落点弧线与回放回合，并保留 Top 6 原始烟火组合。
2. **双层防泄露（Anti-Leakage）**：
   - **时间隔离带**：前置观察窗为 `[t_exec - 28s, t_exec - 8s)`，在爆弹落地前强制留出 **8 秒隔离区**，防止飞行中闪光/烟雾与进点移动泄露。
   - **空间黑名单**：彻底剔除 `B包点闪`、`B洞烟`、`B门烟`、`沙袋火`、`蓝车火`、`A包点闪` 等执行区近点道具以及包点/B门/A斜坡站位，仅保留匪家、中路、B1、A大外/A小楼梯等前置区域。
3. **7 类真实结局拆解（100% 合计，告别模糊“没爆弹”）**：
   - 默认提供 **`真爆弹去向 A : B`**（98 场平时比例 **`59 : 41`**，避免 2–3% 低基准率误导）与 **`全部触发 100% 去向`** 双模式。
   - 每条信号拆出 7 个真实 CS2 结局：`道具爆 A` / `慢摸干拉 A` / `道具爆 B` / `慢摸干拉 B` / `28s 后爆弹` / `控图交火结束` / `保枪超时`。
   - 默认折叠出现频率 `≥35%` 的高频默认动作（如 `B二 ≥ 2 人`、`中路有人`、`全起局`），主表只突出真正有区分度的前置动作。
4. **可直接在图上验证 + 修复真实解析 Bug**：
   - 点选任意前兆信号即可在右侧 `de_dust2` 雷达上对比 **命中局 TP vs 误报局 FP** 的真实 `[t-28s, t-8s)` T 方站位与前置道具弧线，并一键跳进 4 Hz 回放（双色标出 `前置` 与 `隔离` 区间）。
   - 修复了 `awpy 2.0.2` 在 `de_dust2` 上 `rounds.bomb_site` 全标为 `B` 的 Bug，改为直接用 `bomb_events.parquet` 下包坐标（`x > 0 → A`、`x < 0 → B`）重算。
5. **100×+ 轻量化数据流水线**：
   - 64-tick 原始 `.dem`（单场 360–790 MB）解析降采样为 **4 Hz Zstd Parquet（单场约 1 MB）**，98 场共仅 **`98.6 MB`**；边下载、边对齐简称（如 `FLC → Falcons`、`BCG → BC.Game`）、边删原始 `.dem`；支持通过 Google Colab 免费云端加速解压解析 RAR5 大包（[colab_singapore_dust2.ipynb](scripts/colab_singapore_dust2.ipynb)）。

---

## 98 场核心发现（2026 年 6 站 Tier-1 线下赛 · 含双 Major）

| 前置信号（`[t-28s, t-8s)`） | 类别 | 提升（相对基准） | 真爆弹 A : B | 全部触发真实去向摘要 |
|---|---|---:|---:|---|
| `A大拐角烟 + B二 ≥ 2 人（疑似佯攻）` | 组合习惯 | **8.70×** (`n=36`) | **10 : 90** | 爆B 50.0% + 摸B 13.9%（**63.9%** 打进 B） |
| `B二/洞外前置集结 ≥ 3 人` | 前置站位 | **3.62×** (`n=1,149`) | **3 : 97** | 爆B 20.8% + 摸B 31.3%（**52.1%** 打进 B） |
| `前8–28s 匪家A大拐角烟` | 前置道具 | **2.63×** (`n=119`) | **47 : 53** | 相比平时 `59 : 41` 明显偏 B；爆B 15.1% + 摸B 10.9% |

- 已解锁单队前兆（≥6 场）**14 支**：`Falcons (18)`、`Spirit (13)`、`Legacy (11)`、`Aurora (10)`、`MOUZ (10)`、`PARIVISION (9)`、`G2 (9)`、`BetBoom (9)`、`FURIA (8)`、`Vitality (8)`、`Natus Vincere (8)`、`9z (7)`、`The MongolZ (7)`、`FUT (6)`。
- B 区按比赛分组 5 折整体区分度（AUC）：**0.886**（基准率 `5.7%`，`326 / 5,673` 窗口）。

---

## 数据范围

- **`IEM Cologne Major 2026`（Jun）**：34 场
- **`PGL Major Singapore 2026`（Nov，Stage 3 + 淘汰赛）**：18 场
- **`IEM Rio 2026`（Apr）**：17 场
- **`PGL Bucharest 2026`（Apr）**：15 场
- **`CS Asia Championships 2026`（May）**：10 场
- **`PGL Astana 2026`（May）**：4 场
- **合计**：**98 场 / 2,103 回合 / 46,632 颗道具**（`missing_side_grenades: 0`）。
- 仓库不提交任何原始 `.dem` 或逐帧 CSV/Parquet（`.gitignore` 已屏蔽 `data/raw/`、`data/processed/`、`data/dust2_compact/`、`data/_tmp_demos/`）。

---

## 目录结构

```text
cs-demo-analyzer/
├─ src/dust2_executes/
│  ├─ catalog.py        # 雷达+Navmesh 核验锚点、变体折叠规则、防泄露黑白名单
│  └─ engine.py         # 爆弹大类划分、控图剥离、7类结局拆解、Lift/LOMO/分组AUC
├─ scripts/
│  ├─ ingest_dust2_corpus.py   # 本地去重转换 + 公开 HF 源流式解析（解析即删 .dem）
│  ├─ colab_singapore_dust2.ipynb  # Google Colab 免费云端解压解析模板
│  └─ build_dust2_index.py     # 构建预计算 JSON 索引（data/dust2_index/，约 8.2 MB）
├─ api/
│  ├─ main.py           # FastAPI 服务（/api/dust2/* 与静态前端托管）
│  └─ dust2_service.py  # 索引查询、/tell-visual 实时分布与 4 Hz 回放切片
├─ web/                 # React 19 + Vite 6 + Tailwind v4 + 原生 Canvas 雷达
│  ├─ public/favicon.svg
│  └─ src/components/
│     ├─ ExecuteLibrary.tsx   # 爆弹类型 + 变体下钻 + 弧线叠加
│     ├─ EarlyTellsView.tsx   # A:B 二选一 / 100% 7类结局条 / 高频默认折叠 / TP vs FP
│     ├─ TellMapCanvas.tsx    # 前 8–28s 站位散点与道具弧线雷达叠加
│     ├─ EvidenceReplay.tsx   # 4 Hz 证据回放（双色标出前置窗与 8s 隔离带）
│     └─ RadarCanvas.tsx      # 体积烟雾 / 三阶段蔓延燃烧瓶 / 闪光 / HE 炸焰
└─ tests/
   └─ test_dust2_executes.py  # 坐标、锚点、防泄露黑名单、控图剥离、Lift/LOMO 与 API 测试
```

---

## 本地运行与校验

```powershell
# 1. 转换本地去重语料为 4 Hz Parquet
python scripts/ingest_dust2_corpus.py local

# 2. （可选）从公开 HF 源增量拉取 2026 Tier-1 de_dust2 .dem（解析完即删）
python scripts/ingest_dust2_corpus.py fetch --source all

# 3. 构建预计算索引（98 场约 39 秒）
python scripts/build_dust2_index.py

# 4. 构建前端并启动服务
cd web
npm install
npm run build
cd ..
python -m uvicorn api.main:app --host 127.0.0.1 --port 8000
```

校验命令：

```powershell
ruff check api/main.py api/dust2_service.py src/dust2_executes scripts/ingest_dust2_corpus.py scripts/build_dust2_index.py tests/test_dust2_executes.py
python -m pytest -q tests/test_dust2_executes.py tests/test_api.py
cd web && npm run build
```

---

## 已知局限

- 单队样本目前 6–18 场，跨队共性已稳，但个别战队的独门套路仍需继续扩充样本（界面已标注 `小样本` 警告）。
- `positions.parquet` 不含 `z` 轴坐标，不做虚假的多层高度切换。
- 本项目仅做统计归因与复盘验证，不承诺实时局内绝对预测。
