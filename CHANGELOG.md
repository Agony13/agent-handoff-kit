# Changelog

All notable changes to this project are documented here.
Format follows [Keep a Changelog](https://keepachangelog.com/); versions
follow [Semantic Versioning](https://semver.org/).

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
