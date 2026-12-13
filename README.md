<p align="center">
  <img src="docs/assets/og-image.png" alt="MyGO!!!!! / Ave Mujica 归档程序" width="100%" />
</p>

<h1 align="center">MyGO &amp; Ave Mujica Archive</h1>

<p align="center">
  <b>MyGO!!!!! / Ave Mujica 二创内容归档程序</b><br />
  采集 · 归一化 · 去重 · 派系分类 · 年度归档
</p>

<p align="center">
  <a href="https://github.com/leafxcttlu-web/MyGO-AveMujica-Archive/actions/workflows/ci.yml"><img src="https://github.com/leafxcttlu-web/MyGO-AveMujica-Archive/actions/workflows/ci.yml/badge.svg" alt="CI" /></a>
  <a href="LICENSE"><img src="https://img.shields.io/badge/License-MIT-yellow.svg" alt="License: MIT" /></a>
  <a href="https://www.python.org/downloads/"><img src="https://img.shields.io/badge/python-3.11%20%7C%203.12%20%7C%203.13-blue.svg" alt="Python" /></a>
  <a href="tests"><img src="https://img.shields.io/badge/tests-26%20passing-brightgreen.svg" alt="Tests" /></a>
  <a href="https://github.com/leafxcttlu-web/MyGO-AveMujica-Archive/releases/tag/v2.1-R"><img src="https://img.shields.io/badge/release-v2.1--R-0fc0af" alt="Release v2.1-R" /></a>
  <a href="https://leafxcttlu-web.github.io/MyGO-AveMujica-Archive/"><img src="https://img.shields.io/badge/homepage-%E5%9C%A8%E7%BA%BF%E9%A2%84%E8%A7%88-ff72b6" alt="Homepage" /></a>
</p>

<p align="center">
  <a href="#它解决什么问题">它解决什么</a> ·
  <a href="#30-秒上手">30 秒上手</a> ·
  <a href="#相关性证据制本项目的核心">证据制</a> ·
  <a href="#17-派系分类体系">17 派系</a> ·
  <a href="#文档">文档</a> ·
  <a href="#关于作者">作者</a>
</p>

> 面向 BanG Dream!「MyGO!!!!! / Ave Mujica」企划的**二创内容采集 · 归一化 · 去重 · 派系分类 · 年度归档**一体化程序。

A one-stop pipeline that searches, normalizes, deduplicates, classifies and archives
fan-created works for the *MyGO!!!!! / Ave Mujica* project across Bilibili, Pixiv and
LOFTER exports, then outputs per-year Excel workbooks split into 17 fan-work categories.

---

## 目录

- [它解决什么问题](#它解决什么问题)
- [30 秒上手](#30-秒上手)
- [你能得到什么](#你能得到什么)
- [工作原理](#工作原理)
- [17 派系分类体系](#17-派系分类体系)
- [相关性证据制（本项目的核心）](#相关性证据制本项目的核心)
- [支持的输入格式](#支持的输入格式)
- [命令行参数](#命令行参数)
- [配置项](#配置项)
- [项目结构](#项目结构)
- [测试](#测试)
- [使用边界与合规声明](#使用边界与合规声明)
- [常见问答](#常见问答)
- [文档](#文档)
- [关于作者](#关于作者)
- [致谢](#致谢)
- [许可证](#许可证)

---

## 它解决什么问题

想系统整理一个企划的二创作品，会撞上四堵墙：

| 痛点 | 具体表现 | 本项目的做法 |
| --- | --- | --- |
| **搜不全** | 站内搜索按热度排序，翻不到历史内容 | 按「关键词 × 自然月窗口 × 发布时间排序」切分任务，逐月逐页抓取 |
| **噪声大** | `MyGO` 会命中《My Heart Will Go On》翻唱，`祥子` 会命中《骆驼祥子》 | 两级关联证据制，自动把撞名内容判为「无关」并剔除 |
| **对不齐** | 手工表格列名中英文混杂、时间格式不一、同一作品多处重复 | 中英文列名统一映射 + 时区归一 + 三级去重键 |
| **分不开** | 二创形式繁多，靠人工逐条打标签成本极高 | 可配置的 17 派系关键词规则 + 优先级 + 排除词，并保留判定依据供人工复核 |

**定位说明**：自动分类只做初筛，结果需要人工复核。本项目不承诺覆盖全站内容，
它做的是「把可复现的采集与整理流程固化下来」，而不是「给出权威全量清单」。

---

## 30 秒上手

需要 Python 3.11 或更高版本（3.13 / 3.15 亦可，取决于依赖兼容性）。

```bash
# 1. 建虚拟环境
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate

# 2. 装依赖
pip install -r requirements.txt              # 核心（分类 + 归档）
pip install -r requirements-bilibili.txt     # 需要 B 站采集时再加装

# 3. 先小范围试跑（强烈建议，别一上来就跑全年）
python main.py --start 2023-07-01 --end 2023-07-03 --platforms bilibili

# 4. 看结果
ls output/2023/
```

如果你手上**已经有一份历史表格**（Excel / CSV / JSON），不需要重新采集，直接导入：

```bash
python main.py --platforms "" --import-file your_export.csv
```

默认会**保留表格里已有的分类**（包括你手工修正过的结果）。想按当前规则全部重算：

```bash
python main.py --platforms "" --import-file output/all_records.json --reprocess
```

---

## 你能得到什么

一次运行会在 `output/` 下产出：

```
output/
├── 全平台总数据库.xlsx          # 跨年总表（仅收录判定有关联的记录）
├── all_records.json             # 全量记录，含 23 个溯源字段，可回灌
├── 年度统计.json                # 各年份 × 各派系条数汇总
├── 2022/
│   ├── 01_MAD派.xlsx
│   ├── 02_填词派.xlsx
│   ├── ...                      # 共 17 个派系表
│   ├── 17_其他.xlsx
│   ├── 重点-二创文学艺术六派.xlsx  # MAD/填词/二创/分析/剧场/手书
│   ├── 本年度全部相关.xlsx
│   └── 年度总结.xlsx            # 七个板块的年度汇总
├── 2023/ ... 2026/
└── 未知年份/
    └── 未知年份待核验.xlsx       # 缺失或异常时间（如 1970）单独落此
```

交付表格固定 **6 列、总宽约 166 字符**，不再无限拉宽：

`标题(46)` · `BV号/作品ID(14)` · `精确时间(18)` · `作者(16)` · `标签（派系+CP范围）(28)` · `大体内容(44)`

表头加粗填色、首行冻结、自动筛选已开启，Excel 双击打开即可筛选。
需要完整溯源列时用 `--reprocess` 重新导出，`all_records.json` 里始终是全字段。

---

## 工作原理

```
 采集 / 导入                         归一化                      输出
┌────────────────┐   ┌───────────────────────────┐   ┌──────────────────────┐
│ Bilibili 搜索   │   │ 中英文列名统一映射          │   │ 按年份分目录          │
│ Pixiv API      │──▶│ 时间 → Asia/Shanghai ISO   │──▶│ 17 派系 xlsx          │
│ LOFTER 导入     │   │ HTML 实体解码 / 非法字符清洗 │   │ 重点六派 / 全部相关    │
│ 历史表格 CSV/JSON│   │ 关键词打分分类 + 相关性判定  │   │ 年度总结（7 板块）     │
└────────────────┘   │ 三级去重 + 互补字段合并      │   │ all_records.json     │
                     └───────────────────────────┘   └──────────────────────┘
```

关键设计：

1. **月窗口切分**：搜索接口按发布时间排序，只抓首页会漏掉历史月份。程序把日期区间切成
   自然月窗口，每个「关键词 × 窗口」独立翻页，窗口右端为**下一月 1 日**，保证月末当天整天不丢。
2. **断点续跑**：每个窗口边翻边原子写检查点（`cache/bilibili/*.json`）。中断后重跑自动
   从失败页继续，已完成的窗口直接标记 `cached` 跳过。
3. **窗口状态落盘**：`logs/window_status.csv` 逐任务记录 `complete / truncated / failed / cached`，
   一眼看出哪些区间没抓完。
4. **三级去重键**：优先 `平台 + 作品ID`（ID 大写归一），其次 `平台 + 链接`，
   最后退回 `标题 + 作者 + 时间`。同 ID 多来源记录按**证据强度**择优保留，并互补缺失字段。
5. **人工优先**：`manual_category` 列（人工分类编号）永远压过机器判定。

详细说明见 [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md)。

---

## 17 派系分类体系

分类规则全部写在 [`taxonomy.json`](taxonomy.json) 里，**改配置即可改体系，无需动代码**。
每条规则含 `keywords`（命中词）、`exclude_keywords`（排除词）、`priority`（优先级）。

| 编号 | 派系 | 归属大类 | 一句话定义 |
| --- | --- | --- | --- |
| 01 | MAD派 | 二创文学艺术 | 用歌曲与原作品画面剪辑，抒发或误导，表达对角色的情感共鸣 |
| 02 | 填词派 | 二创文学艺术 | 依靠填词或创作歌曲，抒发、强调并分析角色情感 |
| 03 | 二创派 | 二创文学艺术 | 集大成者：视觉小说、连接文本的视频，以及纯文本作品 |
| 04 | 分析派 | 二创文学艺术 | 基于原作、官方衍生、线下采访做剧情/人物/心理分析 |
| 05 | 剧场派 | 二创文学艺术 | 原作片段 + 文本 + AI 配音的独立叙事演出，与二创派有本质区别 |
| 06 | 手书派 | 二创文学艺术 | 以绘画、动作、建模重点突出对某角色的喜爱或宣传 |
| 07 | 中之人派 | 官方衍生 | 声优线上/线下活动的切片、剪辑、考据 |
| 08 | 线下派 | 官方衍生 | 官方线下演唱会、演出的切片与剪辑 |
| 09 | 演奏派 | 官方衍生 | 爱好者基于官方音乐的演奏、扒谱、改编 |
| 10 | meme派 | 娱乐 | 梗图、表情包、鬼畜、抽象剪辑 |
| 11 | 扣后感派 | 娱乐 | 文案 + 角色配音，含搞笑、感人、猎奇、迷惑文本 |
| 12 | AI翻唱派 | 娱乐 | 仅用 AI 配音翻唱其他歌曲，不改歌词，与填词派本质不同 |
| 13 | COS派 | 娱乐 | 角色扮演、返图、棚拍 |
| 14 | 音游派 | 游戏 | BanG Dream / Phigros / Arcaea / OurNotes / maimai 等谱面与打歌 |
| 15 | 其他游戏派 | 游戏 | 以企划为题材的其他游戏实况、Mod、配音、联动 |
| 16 | 咕嘎派 | 游戏 | 用 AI 或 GMod 创作的无厘头小视频 |
| 17 | 其他 | — | 未命中前 16 类，待人工复核 |

完整关键词表与判定细节：[docs/TAXONOMY.md](docs/TAXONOMY.md)

---

## 相关性证据制（本项目的核心）

关键词搜索必然撞名。本项目把「是否真的和企划有关」做成**可解释的分级判定**：
`relation_evidence()` **只读标题 / 简介 / 正文 / 标签，搜索词本身不算证据**。

| 等级 | 输出值 | 判据 | 示例 |
| --- | --- | --- | --- |
| L1 | **强** | 企划唯一指向词：作品名、乐队名、角色全名 | `【一問一答】立希編` |
| L2 | **中** | CP 简称 / 罗马音 / 单字角色名，需与其他线索共现 | `少儿街舞作品 Ansy Millianex` |
| 泛用词 | **无关** | 只命中泛用词白名单，自动剔除 | `My Heart Will Go On 翻唱`、`骆驼祥子` |
| 无证据 | **弱** | 仅由搜索词带入，企划内无任何证据 | `Sumimi 助眠频道` |
| 无线索 | **存疑** | 既无来源线索也无任何命中 | — |

**派系表与总数据库只收录 `相关性 ∈ {强, 中}`**，被剔除的条数在 `年度总结.xlsx` 中明示。

一个实现细节值得记下来：Python `re` 里 `\w` 包含中日韩字符，`\bmygo\b` 对
`mygo第一话` **不匹配**、对 `my goal` 又可能误判。因此本项目一律改用显式环视
`(?<![a-z0-9])mygo(?![a-z0-9])`——只排斥相邻英文数字，允许紧邻中文。

2022 全年实测：444 个「关键词 × 月」任务全部完成、失败 0，去重后 1839 条，其中判定有关联
322 条、弱关联 1020 条、无关 497 条。撞名噪声占多数属**预期现象**，不是采集缺陷。

---

## 支持的输入格式

`load_records()` 按扩展名自动识别，中英文列名都能映射：

| 格式 | 说明 |
| --- | --- |
| `.csv` / `.tsv` | 支持 UTF-8 与 UTF-8-BOM（Excel 导出的带 BOM 文件可直接读） |
| `.json` | 支持顶层数组，或 `{"items": [...]}` 结构 |
| `.xlsx` / `.xlsm` | 首行为表头 |

可识别的列名别名（节选，完整见 `archive_core.py` 的 `ALIASES`）：

| 标准字段 | 可接受的表头 |
| --- | --- |
| `title` | `标题`、`作品标题`、`视频名字`、`稿件标题`、`illust_title` |
| `item_id` | `BV号`、`作品ID`、`bv号`、`illust_id`、`post_id`、`稿件ID` |
| `published_at` | `发布时间`、`精确时间`、`创建时间`、`发布日期`、`create_date` |
| `author` | `作者`、`发布者`、`作者名称`、`UP主` |
| `description` | `简介`、`描述`、`大体内容`、`内容摘要`、`正文摘要` |
| `manual_category` | `人工分类编号`、`人工指定分类` |

`examples/import_sample.csv` 是一份可直接跑通的导入样例。

---

## 命令行参数

```
python main.py [options]
```

| 参数 | 默认 | 说明 |
| --- | --- | --- |
| `--config PATH` | `config.json` | 配置文件路径 |
| `--start YYYY-MM-DD` | 取自配置 | 起始发布日期（含当天） |
| `--end YYYY-MM-DD` | 取自配置 | 结束发布日期（含当天） |
| `--platforms LIST` | `bilibili,pixiv,lofter` | 启用的平台；传 `""` 表示只做导入与归档 |
| `--import-file PATH` | 无 | 导入历史表格，可重复传多个 |
| `--reprocess` | 关闭 | 忽略已有分类，按当前规则全部重算 |

其他脚本：

```bash
# B 站增量抓取（按天切窗 + 自动二分 + 标签硬过滤 + 断点续跑）
# 只认【视频标签】命中企划词，绝不用标题命中代替
python tools/inc_fetch.py 2026-11-29 2026-12-11 inc.csv

# 回归测试
python -m unittest discover -s tests -t .
```

---

## 配置项

`config.json` 全部字段：

| 字段 | 示例 | 说明 |
| --- | --- | --- |
| `start_date` / `end_date` | `2022-01-01` | 默认日期区间，可被命令行覆盖 |
| `output_dir` | `output` | 归档输出目录 |
| `timezone` | `Asia/Shanghai` | 时间窗口与归一化所用时区 |
| `keywords` | 37 个词条 | 搜索词，同时作为来源线索记录，**不作为关联证据** |
| `request_interval_min` / `_max` | `3.0` / `6.0` | 相邻请求的随机间隔秒数 |
| `bilibili_max_pages_per_window` | `50` | 单窗口最大翻页数，超出标记 `truncated` 下次续采 |
| `retry_delays` | `[5, 15, 45]` | 失败重试退避秒数 |
| `pixiv_enabled` | `false` | 是否启用 Pixiv 采集 |
| `pixiv_refresh_token_env` | `PIXIV_REFRESH_TOKEN` | 读取 token 的**环境变量名**（程序不保存 token） |
| `lofter_import_dir` | `imports/lofter` | LOFTER 自行导出文件的存放目录 |

> 凭据一律走环境变量，配置文件与代码里不含任何 token、cookie 或账号信息。

---

## 项目结构

```
.
├── main.py                    # CLI 入口：参数解析、日志、流程编排
├── archive_core.py            # 核心：列名映射、归一化、分类、相关性、去重、导出
├── taxonomy.json              # 17 派系规则（可自定义）
├── config.json                # 默认配置
├── requirements.txt           # 核心依赖
├── requirements-bilibili.txt  # + B 站采集
├── requirements-pixiv.txt     # + Pixiv 采集
├── collectors/
│   ├── bilibili.py            # 月窗口切分、翻页、缓存续跑、限频、失败记录
│   ├── pixiv.py               # Pixiv 标签搜索（需自备 refresh token）
│   └── lofter_import.py       # LOFTER 自行导出文件导入
├── tools/
│   └── inc_fetch.py           # 增量抓取（按天切窗 + 标签硬过滤）
├── tests/
│   ├── test_core.py           # 21 项归一化 / 分类 / 去重 / 导出回归测试
│   └── test_bilibili.py       # 5 项时间窗口与断点续采测试
├── examples/
│   └── import_sample.csv      # 导入格式样例（演示用，非真实统计）
├── docs/
│   ├── ARCHITECTURE.md        # 模块职责与数据流
│   ├── TAXONOMY.md            # 分类规则全表
│   ├── OUTPUT-FORMAT.md       # 输出文件与字段字典
│   └── CHANGELOG.md           # 2.0 → 2.1 版本演进
├── .github/
│   ├── workflows/ci.yml       # 3.11 / 3.12 / 3.13 自动跑测试
│   └── ISSUE_TEMPLATE/        # 缺陷 / 误判样本 / 功能建议模板
├── docs/
│   ├── index.html             # 项目主页（GitHub Pages 源）
│   └── assets/og-image.png    # 分享卡片与 README 横幅
├── SECURITY.md                # 安全问题上报方式
├── CODE_OF_CONDUCT.md         # 社区行为准则
├── CONTRIBUTING.md            # 贡献方式（改规则、加测试、安全边界）
├── .gitignore                 # 抓取数据、输出表格、凭据一律不入库
├── .gitattributes             # 统一 LF，避免跨平台 diff 噪音
└── LICENSE                    # MIT
```

---

## 测试

```bash
python -m unittest discover -s tests -t . -v
```

26 项回归测试全部**离线运行**（B 站采集器用替身函数打桩，不联网），覆盖：

- 中文表头能正确分类（曾出现整批落到「其他」的致命 bug）
- 导出文件回灌保留年份与人工分类
- `manual_category` 优先级
- 异常时间（1970）不进入年度表
- BV 号大小写归一去重、同 ID 多源互补合并
- 二创派同系列按发布时间排序
- 咕嘎派与 `GMod` 的边界、音游派与「邦多利企划介绍」的边界
- 否定语境（`不是爱素`）不打 CP 标签
- Excel 非法控制字符自动清洗
- 单日窗口可用、窗口右边界包含月末整天、失败页可从下一页续采

CI 在 Python 3.11 / 3.12 / 3.13 上自动执行，见 `.github/workflows/ci.yml`。

---

## 使用边界与合规声明

请在遵守目标平台服务条款与法律法规的前提下使用本项目。

- **不绕过任何访问控制**：不破解验证码、不绕过风控、不 circumvent 平台限制。
- **B 站依赖为非官方封装**：`bilibili-api-python` 属第三方库，仓库已于 2026-07-06 归档停止维护，
  接口随时可能变化。程序会把失败任务写入 `logs/failed.csv`，不承诺匿名搜索零失败。
  **该依赖采用 GPL-3.0-or-later 许可**，若你再分发或并入闭源项目，请先自行核对许可兼容性。
- **凭据不外置**：Pixiv 需用户自己的 refresh token，仅通过环境变量读取；LOFTER 走自行导出文件导入。
- **默认限速**：B 站相邻请求间隔 3–6 秒随机；增量工具 `tools/inc_fetch.py` 为 0.7 秒并带限流指数退避，
  连续限流会主动放弃该时间窗并记录日志，不硬撞风控。
- **不做全量承诺**：搜索接口返回的是关键词匹配结果，覆盖度受平台搜索能力限制。
  本工具产出的是「可复现的初筛档案」，不是企划全量清单。
- **尊重创作者**：归档结果仅用于个人研究与整理，请保留原作者与原始链接，
  二次分发时尊重各作品自身的授权声明。

---

## 常见问答

**跑完发现派系表是空的？**
先看 `年度总结.xlsx` 的关联强度分布。若大量落在「弱 / 无关」，说明命中内容多为关键词撞名，
属正常结果；若要放宽收录口径，把 `archive_core.py` 里的 `RELATED=('强','中')` 改成含「弱」。

**报 `ModuleNotFoundError: No module named 'bilibili_api'`？**
机器上有多个 Python，`python` 指向了没装库的那个。Windows 用启动器指定版本确认：
`py -3.13 -c "import bilibili_api; print(bilibili_api.__file__)"`，后续命令统一用同一个解释器。

**中途断了要重头跑吗？**
不用。`cache/bilibili/` 已写入的检查点会自动跳过，未完成的窗口从失败页继续。

**换了分类规则，老数据能重算吗？**
能，且不用重新采集：`python main.py --platforms "" --import-file output/all_records.json --reprocess`。
注意 `manual_category` 有值时仍优先，人工修正不会被覆盖。

**想加一个新派系？**
编辑 `taxonomy.json` 增加一项（`id` 顺延、填 `keywords` / `exclude_keywords` / `priority`），
无需改代码。改完建议跑一遍 `--reprocess` 验证分布变化。

**2024 年之后的数据为什么更准？**
按「标签含 mygo」通道抓来的历史表带有平台真实标签，标签覆盖率接近 100%，
分类依据远强于纯关键词通道；2022–2023 主要靠标题与简介推断。

---

## 文档

| 文档 | 内容 |
| --- | --- |
| [项目主页](https://leafxcttlu-web.github.io/MyGO-AveMujica-Archive/) | 单文件介绍页（源码 `docs/index.html`，开 Pages 后可在线访问） |
| [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) | 模块职责、数据流、关键实现决策 |
| [docs/TAXONOMY.md](docs/TAXONOMY.md) | 17 派系完整关键词表、打分与优先级规则 |
| [docs/OUTPUT-FORMAT.md](docs/OUTPUT-FORMAT.md) | 输出文件清单、23 个字段字典、年度总结板块说明 |
| [docs/CHANGELOG.md](docs/CHANGELOG.md) | 2.0 → 2.1 → 2.1-R 的问题与修复记录 |
| [CONTRIBUTING.md](CONTRIBUTING.md) | 贡献方式与提交前检查 |
| [SECURITY.md](SECURITY.md) | 安全问题如何私下上报、凭据处理边界 |
| [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md) | 社区行为准则 |
| [CHANGELOG（docs）](docs/CHANGELOG.md) | 版本演进记录 |
| [Release v2.1-R](https://github.com/leafxcttlu-web/MyGO-AveMujica-Archive/releases/tag/v2.1-R) | 首个公开发布版本，含源码压缩包 |

---

## 关于作者

| | |
| --- | --- |
| **制作人** | **Leafyezi** ｜ GitHub [@leafxcttlu-web](https://github.com/leafxcttlu-web) |
| **项目起源** | 个人追番整理需求驱动的自用工具，2026 年整理为可复现的开源版本 |
| **设计取向** | 宁可少收，不可错收 —— 分类结果必须能追溯到证据，拒绝「看起来像就算」 |
| **反馈渠道** | 问题走 [Issue](https://github.com/leafxcttlu-web/MyGO-AveMujica-Archive/issues)；误判样本请附 BV 号与期望派系，这类反馈对本项目最有价值 |

> 本人为独立开发者。本项目与 BanG Dream! 企划方、Bilibili、Pixiv、LOFTER
> 及任何版权方**无隶属、无授权关系**；所有作品版权归原作者与企划方所有，
> 程序只做本地整理，不做搬运与再分发。

---

## 致谢

- [bilibili-api-python](https://github.com/Nemo2011/bilibili-api) —— 非官方 B 站接口封装（GPL-3.0-or-later），本项目经它获取搜索与标签数据。
- [openpyxl](https://openpyxl.readthedocs.io/) —— xlsx 读写，支撑六列定宽导出与年度总结表。
- 提供误判样本、中文表头样例和断点续跑反馈的使用者 —— 你们的案例直接塑造了证据制规则。

---

## 许可证

[MIT](LICENSE) © 2026 Leafyezi

本项目自身采用 MIT 许可。若安装并分发 `bilibili-api-python`（GPL-3.0-or-later），
请按该库的许可要求处理整体分发方案，责任由再分发方自行承担。
