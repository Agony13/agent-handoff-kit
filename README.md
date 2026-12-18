# Agent Handoff Kit

[![PyPI](https://img.shields.io/pypi/v/agent-handoff-tools.svg)](https://pypi.org/project/agent-handoff-tools/) [![Python](https://img.shields.io/pypi/pyversions/agent-handoff-tools.svg)](https://pypi.org/project/agent-handoff-tools/) [![CI](https://github.com/Agony13/agent-handoff-kit/actions/workflows/ci.yml/badge.svg)](https://github.com/Agony13/agent-handoff-kit/actions/workflows/ci.yml) [![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

![agent-handoff-kit scan / redact / diff demo](docs/assets/terminal-demo.png)

**Scan, redact, diff and convert agent memory / handoff files — zero dependencies.**

**扫描、脱敏、冲突检测、格式互转 Agent 记忆/交接文件——零依赖。**

[中文](#中文) · [English](#english)

---

## English

People now run several AI agents side by side (Muse, Codex, Cursor,
local harnesses…). Each keeps its own memory and handoff files, and moving
context between them usually means copy-pasting Markdown by hand — with
three recurring accidents:

1. **Secrets leak into shared files** — API keys, tokens, emails, phone
   numbers and server IPs end up in a memory file that gets committed or
   sent to another agent.
2. **Memories silently conflict** — two agents record different values for
   the same fact, and nobody notices until something breaks.
3. **Formats don't line up** — one tool wants Markdown, another JSON,
   a third a plain-text summary.

Agent Handoff Kit is a small, zero-dependency Python CLI for exactly
these three jobs.

### Install

```bash
pip install agent-handoff-tools   # or run from source:
PYTHONPATH=src python -m agent_handoff_kit --help
```

### Usage

```bash
# 1. Scan files or directories recursively for sensitive information (exit 1 if found)
agent-handoff-kit scan MEMORY.md
agent-handoff-kit scan CLAUDE.md AGENTS.md ./memory/
agent-handoff-kit scan MEMORY.md --json

# 2. Write a redacted copy before sharing / committing
agent-handoff-kit redact MEMORY.md -o MEMORY.redacted.md

# 3. Conflict-check two agents' memory files
agent-handoff-kit diff agent-a/MEMORY.md agent-b/MEMORY.md

# 4. Two-way or three-way merge with conflict markers (exit 1 on conflict)
agent-handoff-kit merge agent-a/MEMORY.md agent-b/MEMORY.md --base base.md -o MEMORY.md

# 5. Convert between Markdown memory, JSON and plain-text handoff
agent-handoff-kit convert MEMORY.md --to json -o memory.json
agent-handoff-kit convert memory.json --to markdown
agent-handoff-kit convert MEMORY.md --to text

# 6. Config files (basic subset): JSON <-> YAML <-> TOML
agent-handoff-kit config app.yaml --from yaml --to toml
```

Detected by `scan`: private keys, GitHub/OpenAI/Anthropic/Google/AWS/Slack tokens,
Slack/Discord/Feishu webhook URLs, bearer tokens, JWTs, `api_key = …` style
assignments, BTC/ETH/Nano (XNO) wallet addresses, emails, mainland-China mobile numbers,
IPv4 addresses and ID-card numbers. Findings include file/line/column and a
masked preview — the full secret is never printed.

### GitHub Action

Scan memory and handoff files in pull requests with zero extra setup:

```yaml
- uses: actions/checkout@v4
- uses: Agony13/agent-handoff-kit@v0.2.0
  with:
    paths: "MEMORY.md CLAUDE.md AGENTS.md docs/"
```

### Pre-commit hook

Scan staged memory and handoff files before a commit lands so secrets fail locally.
Assumes `agent-handoff-tools` is installed (`pip install agent-handoff-tools`) and targets
staged `MEMORY*` / `HANDOFF*` files (`.md`, `.txt`, `.json`). Notice `scan` reads one file at a
time (or `-` from stdin), so loop over staged paths.

Option A — `.pre-commit-config.yaml`:

```yaml
repos:
  - repo: local
    hooks:
      - id: agent-handoff-kit-scan
        name: Scan staged memory and handoff files
        entry: sh -c 'for f in "$@"; do agent-handoff-kit scan "$f" || exit 1; done' --
        language: system
        files: (^|/)(MEMORY|HANDOFF|memory|handoff)[^/]*\.(md|txt|json)$
```

Option B — plain `.git/hooks/pre-commit` (`chmod +x .git/hooks/pre-commit`), scanning staged
blob contents via `scan -`:

```sh
#!/usr/bin/env sh
staged=$(git diff --cached --name-only --diff-filter=ACM | grep -E '(^|/)(MEMORY|HANDOFF|memory|handoff)[^/]*\.(md|txt|json)$' || true)
for file in $staged; do
  git show ":$file" | agent-handoff-kit scan - || {
    echo "Blocked commit: sensitive information found in staged $file" >&2
    exit 1
  }
done
```

For an intentional emergency bypass after confirming no real secret is present, pass
`git commit --no-verify`.

### Roadmap

- [x] More detectors (webhook URLs, crypto addresses, Anthropic/Google/Slack tokens)
- [x] Recursive directory `scan` & reusable GitHub Action (`action.yml`)
- [x] Merge mode: two-way & three-way `--base` merge with conflict markers
- [ ] More cloud provider key detectors (Azure, GCP service accounts, Stripe)
- [ ] Config conversion: lists, deeper nesting, comments preservation

### License

MIT — see [LICENSE](LICENSE). Contributions welcome, see
[CONTRIBUTING.md](CONTRIBUTING.md).

---

## 中文

现在很多人同时用多个 AI Agent（Muse、Codex、Cursor、本地 harness……），
每个都有自己的记忆/交接文件，上下文搬运基本靠手工复制 Markdown，
于是反复出三类事故：

1. **密钥混进共享文件**——API key、token、邮箱、手机号、服务器 IP
   写进记忆文件，又被提交到仓库或发给别的 Agent；
2. **记忆悄悄冲突**——两个 Agent 对同一件事记了不同值，
   出事了才发现；
3. **格式对不齐**——一个要 Markdown、一个要 JSON、一个要纯文本摘要。

Agent Handoff Kit 就是干这三件事的零依赖 Python CLI。

### 安装

```bash
pip install agent-handoff-tools   # 或源码运行：
PYTHONPATH=src python -m agent_handoff_kit --help
```

### 用法

```bash
# 1. 扫描单个文件、多文件或整个目录中的敏感信息（有发现时退出码为 1）
agent-handoff-kit scan MEMORY.md
agent-handoff-kit scan CLAUDE.md AGENTS.md ./memory/
agent-handoff-kit scan MEMORY.md --json

# 2. 分享/提交前生成脱敏副本
agent-handoff-kit redact MEMORY.md -o MEMORY.redacted.md

# 3. 两个 Agent 的记忆文件冲突检测
agent-handoff-kit diff agent-a/MEMORY.md agent-b/MEMORY.md

# 4. 二方或三方合并记忆文件并标出冲突（有冲突时退出码为 1）
agent-handoff-kit merge agent-a/MEMORY.md agent-b/MEMORY.md --base base.md -o MEMORY.md

# 5. Markdown 记忆 ↔ JSON ↔ 纯文本交接摘要互转
agent-handoff-kit convert MEMORY.md --to json -o memory.json
agent-handoff-kit convert memory.json --to markdown
agent-handoff-kit convert MEMORY.md --to text

# 6. 配置文件互转（基础子集）：JSON ↔ YAML ↔ TOML
agent-handoff-kit config app.yaml --from yaml --to toml
```

`scan` 可检出：私钥、GitHub/OpenAI/Anthropic/Google/AWS/Slack token、
Slack/Discord/飞书 Webhook URL、Bearer token、JWT、`api_key = …` 式赋值、
BTC/ETH/Nano (XNO) 钱包地址、邮箱、中国大陆手机号、IPv4 地址、身份证号。报告含文件/行列号与打码预览，绝不打印完整密钥。

### GitHub Action

直接在 CI 中拦截带密钥的记忆或交接文件，无需额外安装依赖：

```yaml
- uses: actions/checkout@v4
- uses: Agony13/agent-handoff-kit@v0.2.0
  with:
    paths: "MEMORY.md CLAUDE.md AGENTS.md docs/"
```

### 提交前检查（Pre-commit Hook）

在提交前自动扫描暂存区中的记忆与交接文件，发现敏感信息即阻止提交。以下示例假设已安装
`agent-handoff-tools`（`pip install agent-handoff-tools`），默认检查 `MEMORY*` / `HANDOFF*`
（`.md` / `.txt` / `.json`）；由于 `scan` 每次接受单个文件路径或 `-`（标准输入），需要对暂存文件逐个检查。

方式 A — `.pre-commit-config.yaml`：

```yaml
repos:
  - repo: local
    hooks:
      - id: agent-handoff-kit-scan
        name: Scan staged memory and handoff files
        entry: sh -c 'for f in "$@"; do agent-handoff-kit scan "$f" || exit 1; done' --
        language: system
        files: (^|/)(MEMORY|HANDOFF|memory|handoff)[^/]*\.(md|txt|json)$
```

方式 B — 原生 `.git/hooks/pre-commit`（需 `chmod +x .git/hooks/pre-commit`），通过 `scan -` 直接检查暂存内容：

```sh
#!/usr/bin/env sh
staged=$(git diff --cached --name-only --diff-filter=ACM | grep -E '(^|/)(MEMORY|HANDOFF|memory|handoff)[^/]*\.(md|txt|json)$' || true)
for file in $staged; do
  git show ":$file" | agent-handoff-kit scan - || {
    echo "Blocked commit: sensitive information found in staged $file" >&2
    exit 1
  }
done
```

若确认无真实密钥且确需紧急跳过，可使用 `git commit --no-verify`。

### 路线图

- [x] 更多检测器（Webhook URL、加密地址、Anthropic/Google/Slack 密钥）
- [x] 目录递归 `scan` 与 GitHub Action（`action.yml`）
- [x] 二方 / 三方合并模式（`merge --base` 自动合并与冲突标记）
- [ ] 更多云厂商密钥检测（Azure、GCP Service Account、Stripe）
- [ ] 配置互转：列表、更深嵌套、注释保留

### 许可证

MIT，见 [LICENSE](LICENSE)。欢迎贡献，见 [CONTRIBUTING.md](CONTRIBUTING.md)。

## How this differs / 与同类工具的区别

Memory stores (e.g. Memorix) keep agent memory in a database; orchestrators (e.g. agent-orchestrator) schedule and coordinate multiple agents; handoff protocols (e.g. handoffkit) define structured state transfer between agents.

agent-handoff-kit does none of those. It works on the plain files agents already exchange — memory notes, handoff summaries, config files — and does three things only: scan them for secrets and PII, redact a safe copy, diff two versions for conflicting facts, and convert between Markdown / JSON / plain-text handoff formats (plus JSON/YAML/TOML config conversion). Zero dependencies, fully offline, files in and files out.

记忆存储类工具（如 Memorix）把 Agent 记忆放进数据库；编排类工具（如 agent-orchestrator）负责调度多个 Agent；交接协议类（如 handoffkit）定义结构化状态传递格式。agent-handoff-kit 三者都不做，只处理 Agent 之间已经在交换的纯文件，做脱敏扫描、冲突检测、格式互转。零依赖、完全离线、文件进文件出。只宣称已实测的检测器与格式，不夸大兼容性。


## Acknowledgments

Thanks to the [LINUX DO](https://linux.do) community.
