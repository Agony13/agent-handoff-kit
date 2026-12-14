# Contributing

Thanks for helping! / 感谢参与！

## Ground rules

- **Zero runtime dependencies.** The CLI must run on a bare Python 3.10+.
- **Never commit real secrets or real memory files.** Examples and tests
  use fictional data only (`example.com`, `13800138000`, `203.0.113.0/24`).
- New detectors need a test with a fictional sample and a masked preview.

## Development

```bash
git clone https://github.com/Agony13/agent-handoff-kit
cd agent-handoff-kit
PYTHONPATH=src python -m unittest discover -s tests -v
PYTHONPATH=src python -m agent_handoff_kit scan examples/memory-a.md
```

## Pull requests

1. One change per PR; describe the problem it solves.
2. Tests must pass; add tests for new behaviour.
3. Update `CHANGELOG.md` under an "Unreleased" heading.

Issues and feature requests are welcome — especially new sensitive-data
patterns and real-world handoff formats from other agent tools.
