<div align="center">

[English](README.md) &nbsp;|&nbsp; **简体中文**

# `html-deck-to-pdf` · 一稿过

**用 Agent 最擅长的方式，让你的汇报一稿过。**

*核心纯 Python 标准库零依赖 · 一键导出 `print-169.css` · 锁定精确 `1440×810 pt`（16:9）满版 · Poppler 逐页版式体检 · 中英字体按实字裁剪离线嵌入 · `chrome-headless-shell` 零闪 Dock · 自带 `SKILL.md`。*

[![CI](https://github.com/supereric918/html-deck-to-pdf/actions/workflows/ci.yml/badge.svg)](https://github.com/supereric918/html-deck-to-pdf/actions/workflows/ci.yml)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![Zero Core Dependencies](https://img.shields.io/badge/core%20deps-zero%20(stdlib)-brightgreen.svg)](pyproject.toml)
[![License: MIT](https://img.shields.io/badge/license-MIT-black.svg)](LICENSE)

<br>

<img src="assets/hero-zh.jpg" alt="一稿过 · html-deck-to-pdf — 用 Agent 最擅长的方式，让你的汇报一稿过" width="900">

<br><br>

<img src="assets/demo-zh.gif" alt="一稿过动态演示：锁定 1440x810 pt 精确 16:9 满版、Poppler 逐页体检与中文字体离线裁剪" width="900">

</div>

---

**AI 天生比做 PPT 更擅长写 HTML/CSS**——想用 AI 做出真正有高级设计感的商业汇报、产品方案和对外演示稿，最好的路径就是先让 AI 生成 HTML 幻灯片，再转成离线 PDF 交付。

但这个最顺手的工作流，往往在最后按下“打印成 PDF”那一刻原地翻车：

- 只写 `@page { size: landscape }`，浏览器直接退回 A4/Letter 出纸，16:9 画面缩水到 **79.6%**，底下留出一条刺眼的死白空带。
- 裸写 `@media (max-width: 860px)`，打印时被纸宽直接触发，桌面多栏版面秒变手机单列。
- 断网或在移动热点上导出 PDF，Google Fonts 当场回退系统字体，发给客户的成稿和屏幕上完全两样。
- macOS 直接调 `Google Chrome.app --headless`，每渲一次 LaunchServices 就往 Dock 插拔一次图标，截图 16 张 Dock 闪 16 次。

**`html-deck-to-pdf`** 专门打通「AI 写 HTML → 交付高清离线 PDF」这最后一公里，把一整串真实返工收进一条命令行：**静态自检 → 确定性无头渲染 → 尺寸与着墨量测 → Poppler 版式体检 → Google Fonts 按字裁剪离线化**。

<p align="center">
  <img src="assets/before-after-zh.jpg" width="900" alt="三联递进对比：AI 直出 .pptx vs HTML 浏览器直接打印 vs html-deck-to-pdf 一稿过精确 16:9 满版离线 PDF" />
</p>

---

## 三条打印铁律

几乎所有 HTML 提案打印翻车，根因都在下面三条。`html-deck-to-pdf check` 会在启动浏览器之前直接揪出来：

| 铁律 | 翻车写法 | 标准写法（16:9 满版） |
| --- | --- | --- |
| **1. `@page` 必须显式定尺** | `@page { size: landscape; }` | `@page { size: 1920px 1080px; margin: 0; }`（等价 `pt`/`mm`/`in` 均可） |
| **2. 严禁用 JS 动态改 `@page`** | 拿 `window.innerWidth` 拼打印尺寸 | CSS 里把尺寸锁死，渲染时固定 `--window-size=1920,1080` |
| **3. 移动端断点限定 `screen`** | `@media (max-width: 860px) { ... }` | `@media screen and (max-width: 860px) { ... }` |

不想手写打印覆盖样式？一条命令导出内置 `print-169.css`，放进 HTML 最后一个 `<style>` 块即可：

```bash
html-deck-to-pdf init-css print-169.css
```

---

## 30 秒开箱实测

> **不会敲命令行？直接把下面这句话发给你的 Claude Code / Cursor / Antigravity / OpenCode：**  
> `请阅读 https://github.com/supereric918/html-deck-to-pdf，帮我装好工具并装载 SKILL.md，以后把我生成的 HTML 演示稿统一导出成 16:9 满版离线 PDF 并过完版式体检。`

> **装完立刻试这 1 句话（30 秒看成品）：**  
> 直接对 AI 说：`用 HTML 帮我做一份 5 页的季度汇报演示稿，然后用 html-deck-to-pdf 导出 16:9 满版离线 PDF 并跑完版式体检交给我` —— 你拿到的是零白边、零裁切、发到客户电脑断网也不掉字体的成品 PDF。

环境要求：**Python 3.10+**。核心 CLI 仅依赖 Python 标准库。

### 方式一：一行试用（支持直接从 GitHub 运行；PyPI 发包计划中）

```bash
# 免全局安装直接试用（需 uv）
uvx --from "git+https://github.com/supereric918/html-deck-to-pdf.git" \
  html-deck-to-pdf check path/to/deck.html

# 或用 pipx 隔离安装
pipx install "git+https://github.com/supereric918/html-deck-to-pdf.git"

# 可选：带 PyMuPDF 开启逐页尺寸、页数与着墨率核验
pipx install "html-deck-to-pdf[verify] @ git+https://github.com/supereric918/html-deck-to-pdf.git"
```

### 方式二：克隆仓库直接跑自带示例

```bash
git clone https://github.com/supereric918/html-deck-to-pdf.git
cd html-deck-to-pdf
python3 -m venv .venv
source .venv/bin/activate
python3 -m pip install --upgrade pip
pip install -e .          # 如需 PyMuPDF 核验，改用 pip install -e ".[verify]"

# 1. 静态自检内置 3 页 16:9 示例提案（无需浏览器）
html-deck-to-pdf check examples/demo-deck.html

# 2. 渲染成精确 1920×1080（1440×810 pt）满版 PDF，并同步跑一次断网对比
html-deck-to-pdf render examples/demo-deck.html --out demo-deck.pdf --offline-check

# 3. 跑 Poppler 版式体检（发现任何问题时 --strict 返回退出码 1）
html-deck-to-pdf lint demo-deck.pdf --strict

# 4. 在你自己的含 Google Fonts 提案上执行按字裁剪本地化
#    （examples/demo-deck.html 无外链 Google Fonts，执行时会安全提示无需处理）
html-deck-to-pdf localize-fonts path/to/deck.html --dry-run
html-deck-to-pdf localize-fonts path/to/deck.html --in-place --backup
```

> **macOS 提示**：系统自带 `/usr/bin/python3` 为 Python 3.9（`pip 21.2.4`），不支持 Python 3.10+ 与 PEP 660 可编辑安装（`pip install -e .`）。请使用 Python 3.10+（例如 `python3.12 -m venv .venv` 或 `uv`）并先升级 `pip`。

未安装 `[verify]`（`pymupdf`）时执行 `render examples/demo-deck.html --out demo-deck.pdf --offline-check` 的实测输出片段：

```text
[Static check: demo-deck.html]
  ✓ @page locks a 16:9 canvas (1920px x 1080px)
  ✓ @media print block present
  ✓ Detected 3 slide(s) (via class="slide")

[Render]
  ✓ demo-deck.pdf (0.34 MB)

[Verify: demo-deck.pdf]
  ⚠ PyMuPDF is not installed; skipping PDF geometry/ink checks. Install with `pip install "html-deck-to-pdf[verify] @ git+https://github.com/supereric918/html-deck-to-pdf.git"` (or `pip install pymupdf`).

[Offline check]
  ⚠ Skipping page-count/ink diff (PyMuPDF is not installed). Online 354,895 B vs offline 354,895 B (identical byte size). Install `pymupdf` for full comparison.

PASS (partial: page-count/ink checks skipped — install [verify] extra)
```

同时支持 `python -m html_deck_to_pdf ...` 直接运行。

---

## 四道质量闸门

### 1. 静态自检（`check` / `render --check-only`）
- 校验 `@page` 的 16:9 比例，支持 `px`、`pt`、`mm`、`cm`、`in`（混用单位也会先换算成 `pt` 再算比例，容差 ±0.4%）
- 拦下缺失 `@media print` 与裸写 `@media (max-width: ...)` 的断点
- 检出 `<script>` 内动态改写 `@page` 的危险写法
- 列出所有外链域名，提醒离线打印回退风险
- 检查本地静态资源（CSS / JS / 图片 / 字体）是否真实存在
- 自动识别 `class="slide"` / `"frame"` / `"s"` 幻灯片数量，用于核对最终 PDF 页数

### 2. 无头渲染与逐页量测（`render`）
- 固定 `--window-size=1920,1080` 与独立临时 profile，不碰你正在用的浏览器窗口
- `--offline-check` 额外用 `--host-resolver-rules=MAP * ~NOTFOUND` 模拟断网渲染，直接对比页数与最低着墨率
- 安装 `[verify]`（`pymupdf`）后自动逐页核验 16:9 尺寸、总页数及着墨率（< 1% 判为空白页）

### 3. Poppler 版式体检（`lint`，依赖 `pdftotext`）

| 规则 | 精准捕获 |
| --- | --- |
| `RATIO` | 页面比例偏离 16:9（容差 1%） |
| `EDGE` | 文字越界或贴死页边（四边安全边距 < 1.2%） |
| `PAGENUM` | 同页页眉/页脚带出现 ≥ 2 个等于页码的数字 |
| `BASELINE` | 内页标题顶边相对多数页基线跳动 > 1.2%（启发式提示，请目检确认） |
| `TINY` | 词高中位数过小（540pt 页高时 < 7pt） |
| `SPARSE` | 近乎空白页（词数 < 5） |
| `NOTEXT` | 整份无文字层的图片版 PDF（仅保留 `RATIO` 判定） |

随时跑内置合成样本自测：`html-deck-to-pdf lint --selftest`。

### 4. 字体字符集裁剪本地化（`localize-fonts`）
- 解析 Google Fonts `css2` 链接（自动解码 HTML 里的 `&amp;` 多字体族转义）
- 提取文档正文实际用到的 Unicode 码点（同步解码 `&mdash;`、`&copy;` 等 HTML 实体）
- 只下载命中 `unicode-range` 的 `.woff2` 分片并生成本地 `fonts.css`，体积大幅瘦身
- 默认安全输出 `<文件名>.localized.html`，绝不静默覆盖原稿；传 `--in-place --backup` 可原地改写并自动生成不覆写的 `.bak` 副本

---

## 跨平台无头浏览器与 macOS 零 Dock 跳动

自动探测优先级：

1. 显式传入 `--chrome <路径>`
2. 环境变量 `CHROME_BIN`
3. `chrome-headless-shell`（`~/.local/bin/chrome-headless-shell` 或 `PATH`）
4. 系统已装的 Chromium / Google Chrome / Microsoft Edge（覆盖 macOS / Linux / Windows）

> **macOS 零 Dock 闪动要点：**
> 直接用 `Google Chrome.app --headless` 仍会向 LaunchServices 注册前台实例，每导出一页 Dock 就会插拔一次图标。换用官方纯无头内核 `chrome-headless-shell` 后 **Dock 闪动 0 次**，渲染像素完全一致。
>
> **避坑提醒：** 手动存放 `chrome-headless-shell` 时，**千万别把运行时目录也命名为 `chrome-headless-shell`**；目录名和可执行文件同名会让 LaunchServices 把整个目录当 app 包注册，Dock 照样闪。

`lint` 所需 Poppler 安装方式：
- **macOS**：`brew install poppler`
- **Ubuntu/Debian**：`sudo apt install poppler-utils`
- **Windows**：`winget install oschwartz10612.Poppler`

---

## 完整 CLI 参数速查

全局参数：`--version`（查看当前版本号）。

| 子命令 | 参数 / 选项 | 默认值 | 说明 |
| --- | --- | --- | --- |
| `render` | `html...` | 必填 | 一个或多个 HTML 幻灯片路径 |
| | `--out <路径>` | `<文件名>.pdf` | 输出 PDF 路径（仅限单个输入文件） |
| | `--outdir <目录>` | 源文件目录 | 批量渲染输出目录 |
| | `--check-only` | 关闭 | 仅跑静态自检，不启动浏览器 |
| | `--offline-check` | 关闭 | 额外执行断网渲染并对比页数与着墨率 |
| | `--chrome <路径>` | 自动探测 | 显式指定 `chrome-headless-shell` / Chromium / Chrome / Edge |
| | `--budget-ms <整数>` | `20000` | Chromium 虚拟时间预算（毫秒） |
| | `--timeout <整数>` | `180` | 单份渲染超时时间（秒） |
| | `--strict-warnings` | 关闭 | 将静态自检警告也视为失败 |
| `check` | `html...` | 必填 | `render --check-only` 的快捷别名（无需浏览器） |
| | `--strict-warnings` | 关闭 | 将静态自检警告也视为失败 |
| `lint` | `[pdf]` | 可选 | 待体检 PDF 路径（未使用 `--selftest` 时必填） |
| | `--json` | 关闭 | 以 JSON 格式输出体检结果 |
| | `--strict` | 关闭 | 发现任何版式问题即返回退出码 `1` |
| | `--selftest` | 关闭 | 运行内置合成 PDF 自检 |
| `localize-fonts` | `html` | 必填 | 待处理 HTML 幻灯片路径 |
| | `--dir <目录>` | `assets/fonts` | `.woff2` 分片与 `fonts.css` 输出目录 |
| | `--dry-run` | 关闭 | 仅统计命中分片数量，不实际下载 |
| | `--keep-all` | 关闭 | 下载全部分片（跳过按字裁剪） |
| | `--in-place` | 关闭 | 原地改写源 HTML（与 `--out` 互斥） |
| | `--backup` | 关闭 | 生成不覆写的 `.bak` 备份（需搭配 `--in-place`） |
| | `--out <路径>` | `<文件名>.localized.html` | 将改写后的 HTML 写入指定路径 |
| `init-css` | `[dest]` | `print-169.css` | 导出内置 16:9 满版打印样式表 |
| | `--force` | 关闭 | 目标文件已存在时允许覆盖 |

---

## 作为 AI Agent 技能直接装载

把仓库根目录的 [`SKILL.md`](SKILL.md) 放进 Claude Code、OpenCode、Cursor 或 Antigravity 的技能目录，Agent 写完 HTML 提案就会自动遵守三条铁律，并依次跑通 `check` → `render` → `lint --strict`：

```bash
# 全局安装（Claude Code / OpenCode / 兼容技能目录的工具）
mkdir -p ~/.claude/skills/html-deck-to-pdf && cp SKILL.md ~/.claude/skills/html-deck-to-pdf/SKILL.md

# 或仅在当前项目启用
mkdir -p .claude/skills/html-deck-to-pdf && cp SKILL.md .claude/skills/html-deck-to-pdf/SKILL.md
```

---

## 与常见导出方式的对比

| 维度 | 让 AI 直接生成 `.pptx` | 浏览器手动 `Cmd+P` 存 PDF | 通用 Puppeteer 脚本 | **`html-deck-to-pdf`** |
|---|---|---|---|---|
| **视觉与排版上限** | 模板僵硬、图文常重叠 | 保留 HTML 设计感，但分页缩水 | 需自己踩坑写 `@page` 与字体逻辑 | **充分发挥 AI 写 HTML 的视觉上限 + 像素级 16:9 满版** |
| **分页与满版精度** | 受客户端字库影响易错位 | 默认退回 A4 留 20.3% 死白边 | 无自动版式核验 | **锁死 `1440×810 pt` 满版 + 逐页着墨/截断/重叠体检** |
| **中文字体离线还原** | 发给对方常缺字体变宋体 | 断网导出直接丢失在线字体 | 需手工处理字库体积 | **按演示稿实际出现的汉字自动裁剪并本地化嵌入** |
| **依赖与桌面体验** | 依赖 Office/WPS | 手工点按无法自动化 | 重型 Node 依赖、易闪 Dock | **核心纯 Python 标准库 + `chrome-headless-shell` 零闪 Dock** |

---

## 常见问题（FAQ）

**为什么用 AI 做高级感汇报材料，推荐先做 HTML 再转 PDF，直接出 `.pptx` 行不行？**  
大模型对 HTML/CSS 的版式、网格、配色和 SVG 图表控制力远强于操作 PowerPoint XML 坐标。用 HTML 生成设计稿再用 `html-deck-to-pdf` 锁定 16:9 离线 PDF，成稿质感通常高出一个量级。

**为什么 Chrome 打印 16:9 的 HTML 幻灯片，底部总会多出一截白边？**  
只写 `@page { size: landscape }` 时，Chromium 会回退到默认 A4/Letter 横向纸张比例，把 16:9 内容压到 79.6% 页高。必须显式锁死 `@page { size: 1920px 1080px; margin: 0; }`（本工具的 `check` 和 `init-css` 会自动检查并生成）。

**发给客户或老板的 PDF，怎么保证对方断网打开也不掉中文字体？**  
运行内置的字体裁剪命令，只把幻灯片实际用到的汉字和西文字符切出来打包进本地字库再渲染 PDF，既把几十 MB 的完整中文字库压到极小，又能确保离线打开像素级还原。

**在 macOS 上自动化导出 PDF 怎么避免 Chrome 图标在 Dock 里疯狂跳动？**  
`html-deck-to-pdf` 会自动优先调用 `chrome-headless-shell` 而非 `Google Chrome.app`，后台静默渲染零弹窗、零 Dock 跳动。

---

## 点颗 Star 支持一下

如果 `html-deck-to-pdf` 帮你省掉了一次深夜打印返工，**欢迎点亮右上角 ⭐ Star**，让更多做演示稿和写 Agent 的朋友少踩这三个坑！

---

## 赛博大表哥（supereric918）开源系列

**[关注赛博大表哥（@supereric918）](https://github.com/supereric918)** 获取后续开源更新 · 作者：**赛博大表哥 · SuperEric**（全网同名 · `supereric918@gmail.com`）· MIT License

### Wave 1（已发布）
| 仓库 | 中文名与定位 |
| --- | --- |
| [**html-deck-to-pdf**](https://github.com/supereric918/html-deck-to-pdf/blob/main/README.zh-CN.md) | **一稿过** · 16:9 HTML 提案满版 PDF 渲染、Poppler 逐页体检与中英字体裁剪 |
| [**visual-qa**](https://github.com/supereric918/visual-qa/blob/main/README.zh-CN.md) | **眼见为实** · ~2.5 秒四视口网页视觉走查拼图与 9 项 DOM/光学硬伤验收 |
| [**mcp-http-gateway**](https://github.com/supereric918/mcp-http-gateway/blob/main/README.zh-CN.md) | **MCP 中枢** · 零依赖 `stdio` → HTTP 共享网关，按需唤醒、闲时 0 MB 休眠 |
| [**nomos**](https://github.com/supereric918/nomos/blob/main/README.zh-CN.md) | **约法** · 给 Agent 的 ~9 KB 运行协议：8 条红线、CTO 叫停门与自动建档 |
| [**amber**](https://github.com/supereric918/amber/blob/main/README.zh-CN.md) | **琥珀** · 多 Agent 共享记忆与资产中枢（PostgreSQL 17 + pgvector），数据库层防篡改 · `AGPL-3.0 + Commercial` |

### 下一站预告
**`bbridge`** · `camera-tuner` · `quota-widget` · `mic-pause` · `macos-cu`

---

## 开源协议

[MIT](LICENSE) © 2026-2027 赛博大表哥 · SuperEric
