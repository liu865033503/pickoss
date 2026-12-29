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
