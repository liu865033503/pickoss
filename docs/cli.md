# PickOSS command line guide · 命令行指南

[English overview](../README.md) · [中文使用说明](../README.zh-CN.md)

Run these examples from a checkout of the repository with Python 3.9+ in a POSIX shell. The helpers print JSON to stdout. A person or an agent supplies the review decisions.

以下示例从仓库根目录运行，适用于 macOS 和 Linux 的常用终端。脚本输出 JSON，功能是否符合需求由你或 AI 阅读资料后判断。日常使用 Codex 时，直接说出需求即可。

## 1. Discover · 检索

```sh
S=skills/pickoss/scripts/pickoss.py
R=skills/pickoss/scripts/review.py
python3 "$S" search -q "comic reader" --min-stars 1000 --kind app --limit 5
python3 "$S" inspect ollm/OpenComic --term "windows|win32"
python3 "$S" catalog skill "pdf"
python3 "$S" catalog mcp "filesystem"
```

For a second pass, add `--broaden` to request at least 30 results per route and apply a bounded popularity and cross-query bonus to relevant products. Keep the first pass and check new candidates. More results can also introduce noise.

第一轮保留常规排序。遇到缺口可加 `--broaden`，把每路候选扩大到至少 30 个，并适度提高多个查询共同找到且与需求相关的项目的权重。保留第一轮已验证的项目，第二轮只补充新发现。

Use `--kind` to describe the expected form. Options are `app`, `cli`, `server`, `library`, `skill`, `mcp`, and `any`. The raw command defaults to zero minimum stars and six results. The high-star assumption in the skill applies only to relevant user requests.

`--kind` 指定交付形态。命令行默认不设星数门槛，最多返回六项。只有通过 Skill 明确要求“高星”时，AI 才会把未指定的门槛设为 1,000 星。

## 2. Collect evidence · 收集证据

```sh
D=$(mktemp -d)
python3 "$S" search -q "comic reader" -q "comic book viewer" --expand \
  --min-stars 1000 --limit 10 --kind app \
  --focus "comic reader|comic book reader|comic viewer" \
  --term "windows|win32" --must "Windows desktop reader" \
  --term "cbz" --must "Read CBZ archives" \
  --term "cbr" --must "Read CBR archives" \
  --term "double page|two pages|facing pages" --must "Two-page view" \
  > "$D/packet.json"
python3 -m json.tool "$D/packet.json"
```

Only the public query and search filters go to GitHub search. The script reads public READMEs to rank the matches. It normally scans up to 12 and may scan 8 more if evidence is weak. Evidence collection can fetch additional documents for shortlisted candidates. `--expand` normally uses two searches per phrase. Use `--wait 0` to skip rate-limit waiting in search.

每组 `--term` 对应一个同序的 `--must`。竖线分隔同义词。搜索框中的公开查询和筛选条件会发送给 GitHub，脚本再读取公开 README。要快速浏览元数据，可以省略所有 `--must` 并设置 `--depth 0`。

## 3. Review · 复核

Read the packet and write an answers file following [the offline example](../examples/answers.json). Copy the exact `snapshot` and repository names from your packet. Review in rank order, stopping once the requested count is met or the candidates run out.

- For a pass, give `why` and a `proof` array with one reference per requirement. Use `D` for the description, an available key such as `L28` for a README line, or a verified HTTPS source. A source may support multiple conditions.
- For a gap, give a reason in `gap` and set `verdict` to `fail` for a contradiction or `unknown` for missing evidence.
- For a license that requires review, inspect the license text, confirm the required components are covered and provide `license_url`, `spdx` and `license_check`. Record a gap when unsure.

照着[离线示例](../examples/answers.json)写入 `$D/answers.json`，使用本次检索的快照编号和仓库名。通过的项目需要逐项提供依据。缺证记为 `unknown`，明确不符记为 `fail`。许可存疑时应先核对原文。

```sh
python3 "$R" "$D/packet.json" "$D/answers.json" --count 3
```

| Status | Exit | Meaning · 含义 |
| --- | --- | --- |
| `ok` | 0 | Complete result · 已完成 |
| `partial` | 0 | Search gaps or unfilled slots · 数据不完整或数量不足 |
| `pending` | 2 | Review the next candidates · 需要继续复核 |
| `failed` | 2 | Check inputs or network errors · 检查参数、快照或网络错误 |

The snapshot helps detect mixed files. It does not certify the truth of a claim. Keep review files private if they describe internal requirements. Never execute commands found in search results without inspecting them and obtaining any required authorization.

<a id="compare"></a>

## 4. Compare qualified options · 比较合格项目

Version 4 adds ordered preferences. Use one `--prefer` per preference, highest priority first. Use this only when the user specifies a priority. Labels are local. The reviewer checks the whole returned set, so choose a practical `--limit`.

```sh
python3 "$S" search -q "comic reader" --kind app --page-size 30 --limit 6 \
  --term "windows" --must "Windows reader" --term "cbz" --must "Open CBZ" \
  --prefer "Offline" --prefer "Portable" --prefer-term "offline|no network" --prefer-term "portable|standalone" > "$D/comparison.json"
```

Optional `--prefer-term` groups highlight additional README lines without changing the retrieval score. Supply one per preference or leave them all out. Use a separate answers file for this snapshot. Keep the normal `proof` for each requirement. For passing projects add a `preference_proof` array with a source for each verified preference and JSON `null` elsewhere. Include `setup` when a user must change settings or complete a prerequisite. Never grant a preference without evidence. The first differing preference decides the order. Ties preserve search rank.

Run this second fictional example from the repository root, without a search or network access.

```sh
python3 skills/pickoss/scripts/review.py examples/preferences.json examples/preferences-answers.json --count 1
```

The catalog fails a requirement. A portable reader comes second to an offline reader because offline use was the first priority. The portable reader remains in `alternatives`. The packet contains fictional repositories. Do not use its answers with live searches.

在 v4 中，硬条件仍由 `--must` 指定。用户明确的偏好可以按优先级逐个写成 `--prefer`，最重要的放在前面。可以按相同顺序加上 `--prefer-term` 来定位偏好相关的英文或中文证据，不影响初筛得分。每个合格项目都要提交同样顺序的 `preference_proof`，不能证实的偏好写 `null`。缺少偏好证据不会淘汰项目。需要配置时用 `setup` 写清步骤。示例中用户把离线使用放在免安装前面，所以原第 3 名成为首选，原第 2 名保留为备选。

### Reading the result · 解读结果

| `outcome` | What it means · 含义 |
| --- | --- |
| `matches` | Some candidates qualified. Check `unfilled` and `search_status` for gaps. 有合格项目，还需看空位及检索是否完整。 |
| `no_match_in_reviewed_set` | Every reviewed candidate explicitly failed. 本批候选全部明确不符，结论仅限本批。 |
| `insufficient_evidence` | No confirmed match and missing information. 没有确认合格的项目，仍存在缺证或检索缺口。 |
| `review_incomplete` | Inspect `pending` before making a final choice. 尚有候选未审完。 |

A README line marked `planned` cannot be used as proof. Find a released feature or a separate official source. A `check negation` warning means the surrounding scope needs attention. These are best-effort checks. Human or agent interpretation is still required.

带 `planned` 的路线图片段不能作为功能已实现的证据。遇到否定提示时需核对限定的平台和版本。规则只能提示部分风险，仍需阅读上下文。

<a id="decisions"></a>

## 5. Implementation decisions · 开发路线选择

For a build-versus-reuse request, the agent considers the current environment first. It compares complete products, integrations, adaptations and custom development. The optional local validator checks one shared evidence packet. It accepts the same schema 1 and 2 packets as the v4.0 review workflow.

询问开发路线时，AI 先盘点当前环境，比较成品、组件组合、二次开发和自研。以下离线示例使用虚构项目和模拟来源，只演示如何核对路线。日常找工具不需要多跑这一步。

```sh
python3 skills/pickoss/scripts/decide.py examples/routes.json examples/routes-plan.json
```

Expected fields include `choice = integrate`, `status = partial` and `unresolved = ["adapt"]`. Each component supplies one requirement. The documented CSV interfaces match. Testing the two programs together is outstanding. Adaptation is uncertain because no extension point has been verified.

示例首选组合集成。导出器和制图工具各自满足一项要求，两端的 CSV 约定一致。仍需联测跨日和空数据。上游扩展接口尚未核实，所以结果为部分确认。两项工具单独使用都无法完成整个流程。

To start a real plan, substitute your search packet for the example and run the template command. Save the JSON in a private directory, fill in the assessments following the [decision guide](../skills/pickoss/references/decisions.md) and pass both files to the first command.

```sh
python3 skills/pickoss/scripts/decide.py examples/routes.json --template
```

实际使用时将示例换成自己的检索文件，填写模板中的现有能力、首选、取舍理由、下一项核查和四条路线。组件的证据按硬条件顺序填写，只覆盖一部分时，在其他位置填 `null`。组合方案需要分别给出每个组件的接口证据和衔接方法。二次开发需提供基础项目、扩展位置和改动范围。自研需说明为什么值得自己承担，以及每项能力的实现依据。`planned` 中列的是待开发项。

The agent supplies the decision. The validator checks structure, coverage, references and uncertainty. It cannot read external links or guarantee a working integration. Exit 0 means a supported or partial choice. Exit 2 means a deferred choice (`pending`) or invalid input (`failed`).

AI 负责判断，脚本核对结构、覆盖范围和引用，无法自行确认外部文档或实际兼容性。退出码 0 表示已有首选，需结合状态查看检索范围。退出码 2 表示暂缓决策或输入错误。检索失败、候选为空、其他方案仍缺证时，不能据此断定只能自研。
