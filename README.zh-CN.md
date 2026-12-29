<p align="center"><img src="docs/pickoss.svg" width="100%" alt="PickOSS 开源优选"></p>

<p align="center"><a href="README.md">English</a> · <strong>简体中文</strong> · <a href="https://github.com/liu865033503/pickoss/releases/latest">下载</a> · <a href="docs/cli.md">命令行指南</a></p>

# PickOSS · 开源优选

**别重复造轮子，找到最合适的那个。**

用中文说出你要做什么，PickOSS 会在 GitHub 上找开源工具，逐项核对功能、平台和许可证，给出推荐理由与原始证据。它也能搜索 Agent Skill 和 MCP 服务。

PickOSS 是一个 Codex Skill。配套的 Python 脚本只用标准库，无需配置 GitHub 令牌或单独的模型 API 密钥。

## 安装

任选一种方式安装。最简单的方法是把下面这句话发给 Codex。

```text
$skill-installer 请安装 https://github.com/liu865033503/pickoss/tree/main/skills/pickoss
```

如果已安装 Node.js，也可以在终端通过 [skills CLI](https://skills.sh/docs/cli) 全局安装。

```sh
npx skills add liu865033503/pickoss --skill pickoss -a codex --global --copy
```

该命令会把技能复制到 `~/.agents/skills/pickoss`。升级时沿用原安装方式即可。若切换方式，请先把旧版移到技能目录之外备份，以免重复加载。

需要包含图标和 MIT 许可证的完整发布包，可以直接[下载技能包](https://github.com/liu865033503/pickoss/releases/latest/download/pickoss-skill.zip)，解压后把整个 `pickoss` 文件夹放进 `$CODEX_HOME/skills`。默认路径应为 `~/.codex/skills/pickoss/SKILL.md`。实时搜索需要 Python 3.9 或更高版本和网络连接。装好后新开一个 Codex 会话。

**在技能市场查看** · [skills.sh](https://skills.sh/liu865033503/pickoss/pickoss) · [Skillstore](https://skillstore.io/zh-hans/skills/liu865033503-pickoss) · [askill](https://askill.sh/skills/gh/liu865033503/pickoss/@pickoss) · [AgentSkill.sh](https://agentskill.sh/@liu865033503/pickoss)

## 试一次

```text
$pickoss 我想在 Windows 上看漫画。找几个 GitHub 至少 1000 星的开源阅读器，
要能直接打开 CBZ 和 CBR 文件，还要能把相邻两页并排显示。
最多推荐 3 个，给出每项功能的证据，没查到的地方请标明。
```

有些转换器同时提到 CBZ、CBR 和双页，但它们会把双页扫描图切成单页。你需要的是阅读时左右并排显示。PickOSS 会核对这个区别，再决定是否推荐。

## 它会帮你核查什么

| 你关心的问题 | 核查方式 |
| --- | --- |
| 能完成我的任务吗？ | 追踪输入、实际操作和输出，确认所需功能能在同一版本中使用。 |
| 我的设备能用吗？ | 查平台支持、安装包、额外依赖、付费限制和部署方式。 |
| 能否复用这个项目？ | 查看许可证和具体功能所属模块，标明用途限制或授权不明的地方。 |
| 排名前几项都不合适怎么办？ | 说明淘汰原因，按顺序往后核查。没有足够证据就少推荐。 |

只说“高星”时，默认从 1,000 星开始找并说明假设。你可以直接指定其他门槛，也可以要求优先考虑本地运行、中文界面或维护活跃度。

## 离线演示

如果已下载仓库源码，在仓库根目录运行下面的命令。

```sh
python3 skills/pickoss/scripts/review.py examples/packet.json examples/answers.json --count 1
```

示例使用[虚构的候选项目](examples/packet.json)和[预先写好的复核结果](examples/answers.json)。第一项只能管理漫画文件，第二项满足阅读要求。结果中的 `gaps` 会保留第一项的淘汰原因，`results` 列出从原第 2 名递补的阅读器。全程无需联网。

## 按你的优先级选

> “我想在 Windows 上看 CBZ 漫画，最希望能离线，其次是免安装。”

v4 会先核查所有硬条件，再按你说的顺序比较本批合格项目。需要预先下载资源的工具会说明设置步骤。只证实了免安装、没证实能离线的工具可以留作备选。没选出项目时，结果会区分“本批全部不符”和“资料还不够”。

[运行离线对比示例](docs/cli.md#compare) · [查看示例判断](examples/preferences-answers.json)

## 直接复用、组合集成、二次开发，还是自主开发？

> “我们已有 Linux 定时任务，想把二进制事件日志生成 PDF 图表，数据不能外传。应该怎么做？”

假设一款工具能把日志导出成 CSV，另一款能读 CSV 并画图。PickOSS 会核对两端的列名、编码和时区，再把这套组合与直接使用成品、扩展现有项目、从头开发逐一比较。证据足够时给出一条首选路线，说明还要做什么、投入和维护风险，并附来源。检索失败时会列出待核实的问题。

[运行离线决策示例](docs/cli.md#decisions) · [查看四条路线的判断](examples/routes-plan.json)

普通找工具仍返回简短推荐。v4.0 的复核文件可以继续使用。升级时请整体替换技能目录，以便同时安装决策指南和脚本。若要卸载手动安装的副本，把该目录移出技能目录后重开会话即可。

## 工作原理

1. AI 区分硬性要求和偏好，再把需求转成几组适合公开搜索的短词。
2. `pickoss.py` 检索 GitHub，整理仓库信息和带行号的 README 片段。也可查询 skills.sh 和 MCP 注册表。
3. AI 阅读候选资料，必要时补查官方文档、源码、发布记录和许可证，为每条硬性要求记录依据。
4. `review.py` 检查证据编号、筛选门槛、复核顺序和资料快照。AI 据此解释取舍并给出原始链接。

功能是否真的符合需求由 AI 判断。脚本会检查外部链接格式，不会自动核验网页内容。资料核查和真机运行是两种不同的验证，结果中应明确区分。

## 隐私与限制

公开搜索词和仓库请求会发送给相应的公共服务，脚本不会自动脱敏。涉及内部项目时，先让 AI 展示准备发送的公开关键词，确认没有机密信息后再检索。仓库文字可能含有误导性指令，复核时只用作资料，并逐条对照原文。脚本不会把 `--must` 的条件文字发给检索服务。对话内容由你使用的 AI 客户端按其设置处理。遇到限流或缺证时会提示结果不完整。选型期间不会安装候选软件。

## 参与改进

在仓库根目录执行 `python3 -m unittest discover -s tests` 可运行离线测试。欢迎[提交问题](https://github.com/liu865033503/pickoss/issues)，尤其是漏选、误选和官方资料链接失效的例子。

[MIT 许可证](LICENSE) · [命令行指南](docs/cli.md) · [参与贡献](CONTRIBUTING.md) · [历史版本](https://github.com/liu865033503/pickoss/releases)
