"""Command-line interface: scan / redact / diff / convert / config."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .config import parse_simple, render_simple
from .memory import diff_entries, find_duplicates, parse_entries, render
from .scanner import redact_text, scan_text


def _read(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def _write(path: str | None, text: str) -> None:
    if path:
        Path(path).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


def cmd_scan(args: argparse.Namespace) -> int:
    findings = scan_text(_read(args.file))
    if args.json:
        print(json.dumps([f.to_dict() for f in findings], ensure_ascii=False, indent=2))
    elif not findings:
        print("clean: no sensitive information found")
    else:
        for f in findings:
            print(f"{args.file}:{f.line}:{f.column}  {f.kind}  {f.masked()}")
        print(f"\n{len(findings)} finding(s). Run `redact` before sharing this file.")
    return 1 if findings else 0


def cmd_redact(args: argparse.Namespace) -> int:
    redacted, findings = redact_text(_read(args.file))
    _write(args.output, redacted)
    print(f"redacted {len(findings)} item(s)", file=sys.stderr)
    return 0


def cmd_diff(args: argparse.Namespace) -> int:
    text_a, text_b = _read(args.file_a), _read(args.file_b)
    report = diff_entries(parse_entries(text_a), parse_entries(text_b))
    report["duplicates_a"] = find_duplicates(text_a)
    report["duplicates_b"] = find_duplicates(text_b)
    if args.json:
        print(json.dumps(report, ensure_ascii=False, indent=2))
    else:
        for c in report["conflicts"]:
            print(f"CONFLICT {c['key']}\n  A: {c['a']}\n  B: {c['b']}")
        for k in report["only_in_a"]:
            print(f"only in A: {k}")
        for k in report["only_in_b"]:
            print(f"only in B: {k}")
        for k in report["duplicates_a"]:
            print(f"duplicate key in A: {k}")
        for k in report["duplicates_b"]:
            print(f"duplicate key in B: {k}")
        print(
            f"\n{len(report['conflicts'])} conflict(s), "
            f"{report['identical']} identical key(s)"
        )
    return 1 if report["conflicts"] else 0


def cmd_convert(args: argparse.Namespace) -> int:
    entries = parse_entries(_read(args.file), fmt=args.from_fmt)
    _write(args.output, render(entries, args.to_fmt))
    return 0


def cmd_config(args: argparse.Namespace) -> int:
    data = parse_simple(_read(args.file), args.from_fmt)
    _write(args.output, render_simple(data, args.to_fmt))
    return 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="agent-handoff-kit",
        description="Scan, redact, diff and convert agent memory / handoff files.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("scan", help="report sensitive information in a file")
    s.add_argument("file", help="file path, or - for stdin")
    s.add_argument("--json", action="store_true", help="machine-readable output")
    s.set_defaults(func=cmd_scan)

    r = sub.add_parser("redact", help="write a redacted copy of a file")
    r.add_argument("file")
    r.add_argument("-o", "--output", help="output path (default: stdout)")
    r.set_defaults(func=cmd_redact)

    d = sub.add_parser("diff", help="conflict-check two memory/handoff files")
    d.add_argument("file_a")
    d.add_argument("file_b")
    d.add_argument("--json", action="store_true")
    d.set_defaults(func=cmd_diff)

    c = sub.add_parser("convert", help="convert markdown <-> json <-> text")
    c.add_argument("file")
    c.add_argument("--from", dest="from_fmt", default="auto",
                   choices=["auto", "markdown", "json", "text"])
    c.add_argument("--to", dest="to_fmt", required=True,
                   choices=["markdown", "json", "text"])
    c.add_argument("-o", "--output")
    c.set_defaults(func=cmd_convert)

    g = sub.add_parser("config", help="convert config files: json <-> yaml <-> toml (basic)")
    g.add_argument("file")
    g.add_argument("--from", dest="from_fmt", required=True, choices=["json", "yaml", "toml"])
    g.add_argument("--to", dest="to_fmt", required=True, choices=["json", "yaml", "toml"])
    g.add_argument("-o", "--output")
    g.set_defaults(func=cmd_config)
    return p


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except (OSError, ValueError) as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
