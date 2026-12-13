# 参与贡献

先说清楚这个项目希望别人帮什么忙。它的核心难点不在代码结构，而在
**分类规则与关联判定的准确度**——所以提规则、提误判样本、补测试，
比提交新功能更有价值。

## 环境

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt -r requirements-bilibili.txt
```

只跑离线测试时，`requirements.txt` 即可，无需安装 `bilibili-api-python`。

## 测试

```bash
python -m unittest discover -s tests -t . -v
```

26 项测试全部离线运行，不联网、不写 `output/`。
**任何改动都必须让这条命令保持全绿**，CI 也只跑这一条。

新增行为时请一并补测试。最有用的测试形态是给一个 `Record` 字典，
断言 `classify()` / `relation_evidence()` / `identity()` 的输出，参考
`tests/test_core.py` 里现成的写法。

## 改分类规则

改 `taxonomy.json`，不要改 `archive_core.py` 里的分类逻辑。规则结构见
[docs/TAXONOMY.md](docs/TAXONOMY.md)。

改完请做两件事：

1. 跑测试，确认没有回归；
2. 拿一批你手头的真实标题/标签手工验证，在 PR 里贴出**改动前后的分类对比**。
   没有对比的调参 PR 很难判断是收敛还是过拟合。

如果发现某类误判，欢迎只开一个 issue 贴上「标题 / 平台原始标签 / 期望归类」三行，
这比你自己改规则更省时间，也更有帮助。

## 代码约定

- 只用标准库 + `requirements.txt` 里已有的三个依赖，不引入新框架。
- 平台差异**必须**封装在 `collectors/` 内部，不得向 `archive_core.py` 泄漏
  任何平台专属字段名。核心层只认 `Record` 字典。
- 所有写文件走「先写 `.tmp` 再 `os.replace`」的原子模式。
- 时间一律 `Asia/Shanghai` 且带时区偏移，禁止裸 `datetime.now()` 参与数据字段。
- 表格列定义只能改 `EXPORT_FIELDS` / `EXPORT_WIDTHS` 两处，且必须同步更新
  `docs/OUTPUT-FORMAT.md`。

## 提交

- 直接推分支到仓库即可，不必先开 issue 报备。
- Commit message 用祈使句说明「改了什么、为什么」，一行主题足够。
- PR 描述请包含：动机、影响的文件、测试是否全绿、以及（若改了判定逻辑）
  一组前后对比样本。
- 不要提交 `output/`、`cache/`、`logs/`、`imports/`、任何 `.xlsx` 与真实抓取数据。
  `.gitignore` 已覆盖，但请在 `git status` 里自己再看一眼。

## 安全边界（重要）

本项目会访问第三方平台。提 PR 时请务必确认：

- 不要把节流参数调低（`interval` / `max_pages` / 退避序列）并让它成为默认值；
  这不是优化，是给别人招封禁。
- 不要提交任何含 Cookie、`SESSDATA`、`PIXIV_REFRESH_TOKEN` 的文件、日志或截图。
  需要贴日志时先脱敏。
- 不要新增绕过平台 `robots.txt` 或接口风控的手段。本项目的立场是低频、
  个人研究用途，不是数据采集方案。
