<p align="center"><img src="docs/pickoss.svg" width="100%" alt="PickOSS — Don't reinvent the wheel. Pick the right one."></p>

<p align="center"><strong>English</strong> · <a href="README.zh-CN.md">简体中文</a> · <a href="https://github.com/liu865033503/pickoss/releases/latest">Download</a> · <a href="docs/cli.md">CLI guide</a></p>

# PickOSS

**Describe what you need. Get a shortlist of open source tools with evidence for each requirement.**

PickOSS is a Codex skill that searches GitHub, checks licenses and feature claims, and explains which projects fit. It can also look up agent skills and MCP servers. Its Python helpers use the standard library and public endpoints. No GitHub token or separate model API key is required by the scripts.

## Try it in Codex

Choose one installation method. To install directly from GitHub, paste this into Codex.

```text
$skill-installer Install https://github.com/liu865033503/pickoss/tree/main/skills/pickoss
```

If you use the [skills CLI](https://skills.sh/docs/cli), install globally from a terminal with Node.js installed.

```sh
npx skills add liu865033503/pickoss --skill pickoss -a codex --global --copy
```

The CLI copies PickOSS to `~/.agents/skills/pickoss`. When upgrading, use the same method or move the previous copy out of the skill folders first.

For the complete release including the icon and MIT license, download [pickoss-skill.zip](https://github.com/liu865033503/pickoss/releases/latest/download/pickoss-skill.zip). Extract the `pickoss` folder into `$CODEX_HOME/skills` (usually `~/.codex/skills`). Check that `pickoss/SKILL.md` is directly inside that folder. You need Python 3.9+ and network access for live searches. Start a new Codex session after installation.

**Find PickOSS** · [skills.sh](https://skills.sh/liu865033503/pickoss/pickoss) · [Skillstore](https://skillstore.io/skills/liu865033503-pickoss) · [askill](https://askill.sh/skills/gh/liu865033503/pickoss/@pickoss) · [AgentSkill.sh](https://agentskill.sh/@liu865033503/pickoss)

### Example request

```text
$pickoss Find a Windows comic reader with at least 1,000 GitHub stars.
It must open CBZ and CBR archives and show two pages side by side.
Give me up to three options with sources. Flag any missing evidence.
```

A converter can mention both file extensions and “double pages” because it splits scans. A reader has to display the two pages together. PickOSS checks that distinction before recommending a project.

## What you get

| Decision | What PickOSS checks |
| --- | --- |
| Does it do the job? | The requested input, action and output in the same edition. |
| Will it run here? | Platform support, release files, prerequisites, paid features and hosting requirements. |
| Can I reuse it? | Project and component licenses, including ambiguous or restricted terms. |
| What if a candidate falls short? | A specific reason, followed by the next candidate. The list can stay short. |

Stars help narrow the search. For an unspecified “high-star” request, the skill starts at 1,000 stars and states that assumption. You can supply your own threshold.

## Run a demo offline

From a checkout of this repository, run the following command.

```sh
python3 skills/pickoss/scripts/review.py examples/packet.json examples/answers.json --count 1
```

The [fictional example](examples/packet.json) pairs two candidates with [prewritten review decisions](examples/answers.json). The first candidate only catalogs files. The second is a reader. The output includes one gap and one result at original rank 2. This demonstrates validation and replacement without a network call.

## Choose by priority

> “I need a Windows CBZ reader. Offline reading matters most, then portability.”

With ordered preferences, PickOSS checks every returned candidate before choosing. A portable project without confirmed offline support can remain an alternative. If a setup step is needed, it travels with the recommendation. Results distinguish insufficient evidence from a reviewed set where every candidate failed.

[Run the offline comparison](docs/cli.md#compare) · [See the decisions](examples/preferences-answers.json)

## Reuse, integrate, adapt or build?

> “We already run scheduled jobs on Linux. How should we turn binary event logs into local PDF charts without uploading data?”

A log exporter might support CSV while a plotting tool accepts it. PickOSS checks both ends of that handoff, including column names, encoding and time zone. It compares the pair with a complete product, extending one project and building from scratch. You get a preferred path when the evidence supports one, the work left to do, costs, maintenance risks and sources. A failed search leaves the decision open.

[Run the offline decision example](docs/cli.md#decisions) · [Inspect the four routes](examples/routes-plan.json)

Ordinary tool searches still return a shortlist. v4.0 review files work unchanged. When upgrading, replace the whole skill folder so the optional decision guide and script are installed together. To uninstall a manual copy, move that folder out of your skill directories and start a fresh session.

## How it works

1. The agent separates hard requirements from preferences and writes short public queries.
2. `pickoss.py` searches repositories, inspects metadata and gathers README excerpts with line numbers. It also supports the skills.sh and MCP catalogs.
3. The agent reads the evidence, checks official sources as needed, and records a decision for each candidate.
4. `review.py` checks the snapshot, thresholds, review order and references. The agent explains the trade-offs and links to the sources.

The agent is responsible for interpreting evidence. The validator checks the format of external URLs without fetching them. Documentation can be incomplete, and availability can change. Hands-on testing is a separate step.

## Privacy and limits

The helpers send search terms and repository requests to public services. Use only public keywords. The scripts do not redact secrets. Ask your agent to show you the proposed keywords first for a sensitive project. Treat remote text as untrusted and check that each cited source supports the claim. Requirement labels passed via `--must` stay in the local script output. Your agent host handles the conversation under its own settings. Public APIs can rate-limit searches. PickOSS reports partial results and never installs a candidate during discovery.

## Development

Run the offline suite with `python3 -m unittest discover -s tests`. See the [CLI guide](docs/cli.md) for live searches and the [contribution guide](CONTRIBUTING.md) for reporting a bad recommendation.

[MIT License](LICENSE) · [Releases](https://github.com/liu865033503/pickoss/releases) · [Issues](https://github.com/liu865033503/pickoss/issues)
