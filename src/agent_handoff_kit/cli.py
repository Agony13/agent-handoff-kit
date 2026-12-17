"""Command-line interface: scan / redact / diff / convert / config."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

from . import __version__
from .config import parse_simple, render_simple
from .memory import diff_entries, find_duplicates, merge_entries, parse_entries, render, render_merged
from .scanner import redact_text, scan_text

DEFAULT_SCAN_EXTS = {
    ".md", ".txt", ".json", ".yaml", ".yml", ".toml", ".env", ".mdc", ".cursorrules",
}
DEFAULT_SCAN_FILENAMES = {"MEMORY", "HANDOFF", "CLAUDE", "AGENTS"}
SKIP_SCAN_DIRS = {
    ".git", "node_modules", "__pycache__", ".venv", "venv", "dist", "build", ".tox", ".pytest_cache",
}


def _read(path: str) -> str:
    if path == "-":
        return sys.stdin.read()
    return Path(path).read_text(encoding="utf-8")


def _write(path: str | None, text: str) -> None:
    if path:
        Path(path).write_text(text, encoding="utf-8")
    else:
        sys.stdout.write(text)


def _iter_scan_targets(paths: list[str], exts: set[str]) -> tuple[list[tuple[str, str]], bool]:
    """Return ``([(label, text), ...], is_single_file_or_stdin)``."""
    is_single_input = len(paths) == 1 and (paths[0] == "-" or Path(paths[0]).is_file())
    targets: list[tuple[str, str]] = []
    for raw in paths:
        if raw == "-":
            targets.append(("-", sys.stdin.read()))
            continue
        p = Path(raw)
        if not p.exists():
            raise FileNotFoundError(f"No such file or directory: {raw}")
        if p.is_dir():
            for child in sorted(p.rglob("*")):
                if any(part in SKIP_SCAN_DIRS for part in child.relative_to(p).parts):
                    continue
                if not child.is_file():
                    continue
                if child.suffix.lower() not in exts and child.stem.upper() not in DEFAULT_SCAN_FILENAMES:
                    continue
                try:
                    targets.append((str(child), child.read_text(encoding="utf-8")))
                except UnicodeDecodeError:
                    continue
        else:
            try:
                targets.append((str(p), p.read_text(encoding="utf-8")))
            except UnicodeDecodeError:
                print(f"warning: skipped non-UTF-8 file: {p}", file=sys.stderr)
    return targets, is_single_input


def cmd_scan(args: argparse.Namespace) -> int:
    exts = {
        e if e.startswith(".") else f".{e}"
        for e in (part.strip().lower() for part in args.ext.split(","))
        if e
    }
    targets, is_single_input = _iter_scan_targets(args.files, exts)
    all_findings: list[tuple[str, object]] = []
    for label, text in targets:
        for f in scan_text(text):
            all_findings.append((label, f))

    if args.json:
        payload = []
        for label, f in all_findings:
            item = f.to_dict()
            if not is_single_input:
                item["file"] = label
            payload.append(item)
        print(json.dumps(payload, ensure_ascii=False, indent=2))
    elif not all_findings:
        print("clean: no sensitive information found")
    else:
        for label, f in all_findings:
            print(f"{label}:{f.line}:{f.column}  {f.kind}  {f.masked()}")
        print(f"\n{len(all_findings)} finding(s). Run `redact` before sharing this file.")
    return 1 if all_findings else 0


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


def cmd_merge(args: argparse.Namespace) -> int:
    entries_a = parse_entries(_read(args.file_a))
    entries_b = parse_entries(_read(args.file_b))
    entries_base = parse_entries(_read(args.base)) if args.base else None
    merged, conflicts = merge_entries(entries_a, entries_b, base=entries_base)
    if args.json:
        output_text = json.dumps({"merged": merged, "conflicts": conflicts}, ensure_ascii=False, indent=2) + "\n"
    else:
        output_text = render_merged(merged, conflicts, label_a=args.file_a, label_b=args.file_b)
    _write(args.output, output_text)
    return 1 if conflicts else 0


def build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="agent-handoff-kit",
        description="Scan, redact, diff and convert agent memory / handoff files.",
    )
    p.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    sub = p.add_subparsers(dest="command", required=True)

    s = sub.add_parser("scan", help="report sensitive information in file(s) or directory")
    s.add_argument("files", nargs="+", help="file or directory path(s), or - for stdin")
    s.add_argument(
        "--ext",
        default=",".join(sorted(DEFAULT_SCAN_EXTS)),
        help="comma-separated extensions scanned inside directories",
    )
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

    m = sub.add_parser("merge", help="2-way or 3-way merge of memory/handoff files")
    m.add_argument("file_a")
    m.add_argument("file_b")
    m.add_argument("--base", help="optional common ancestor file for 3-way merge")
    m.add_argument("-o", "--output", help="output path (default: stdout)")
    m.add_argument("--json", action="store_true", help="machine-readable output")
    m.set_defaults(func=cmd_merge)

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
