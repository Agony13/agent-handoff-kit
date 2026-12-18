# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/); versions
follow [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added
- Nano (XNO) wallet addresses (`nano_address`): `nano_` and legacy `xrb_` forms.

## [0.2.0] - 2026-12-17

### Added
- **Multi-file & recursive directory `scan`**: `agent-handoff-kit scan` now accepts multiple files or directories (`--ext` filter, skipping `.git`, `node_modules`, `.venv`, etc.), while preserving single-file `--json` output compatibility.
- **2-way & 3-way `merge` command**: `agent-handoff-kit merge file_a file_b [--base base.md] [-o out.md] [--json]` combines non-conflicting changes and emits standard `<<<<<<<` / `=======` / `>>>>>>>` conflict markers (exit `1` on conflicts).
- **New secret & PII detectors**:
  - Slack / Discord / Feishu webhook URLs (`slack_webhook`, `discord_webhook`, `feishu_webhook`, thanks `@ShashankS1011` in PR #7, Closes #2).
  - BTC (legacy/P2SH/bech32) & ETH wallet addresses (`btc_address`, `eth_address`).
  - Anthropic API keys (`anthropic_key`), Google API keys (`google_api_key`), and Slack tokens (`slack_token`).
- **Composite GitHub Action (`action.yml`)**: Run `uses: Agony13/agent-handoff-kit@v0.2.0` directly in CI with zero PyPI install overhead.

## [0.1.0] - 2026-12-14

### Added
- `scan`: detect private keys, GitHub/OpenAI/AWS tokens, bearer tokens,
  JWTs, secret assignments, emails, CN mobile numbers, IPv4 addresses
  and CN ID-card numbers, with line/column and masked previews.
- `redact`: write a redacted copy of a memory/handoff file.
- `diff`: conflict detection between two memory files (same key,
  different value), one-sided keys and duplicate keys.
- `convert`: Markdown memory <-> JSON <-> plain-text handoff summary.
- `config`: basic JSON <-> YAML <-> TOML conversion (flat / one-level
  nested scalar mappings).
- Bilingual README (English / 中文), fictional examples, unittest suite.
