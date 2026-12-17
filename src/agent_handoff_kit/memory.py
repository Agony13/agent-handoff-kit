"""Parse agent memory / handoff files into key-value entries and diff them.

Supported input shapes (all plain text, zero dependencies):

* Markdown memory: ``- key: value`` bullets, ``## Section`` headings,
  and ``key: value`` lines.
* JSON object: ``{"key": "value", ...}`` (nested objects are flattened
  with dotted keys).
* Plain-text handoff summary: ``key = value`` or ``key: value`` lines.

The canonical in-memory form is an ordered ``dict[str, str]`` so entries
can be diffed for conflicts and converted between formats losslessly
enough for handoff purposes.
"""

from __future__ import annotations

import json
import re

_KV = re.compile(r"^\s*(?:[-*]\s*)?([^:#=\n][^:=#\n]{0,120}?)\s*[:=]\s*(.+?)\s*$")
_HEADING = re.compile(r"^\s{0,3}#{1,6}\s+(.+?)\s*$")


def _flatten(obj: object, prefix: str, out: dict[str, str]) -> None:
    if isinstance(obj, dict):
        for k, v in obj.items():
            _flatten(v, f"{prefix}.{k}" if prefix else str(k), out)
    elif isinstance(obj, list):
        out[prefix] = "; ".join(str(x) for x in obj)
    else:
        out[prefix] = "" if obj is None else str(obj)


def parse_entries(text: str, fmt: str = "auto") -> dict[str, str]:
    """Parse *text* into ordered key-value entries.

    ``fmt`` is one of ``auto``, ``markdown``, ``json``, ``text``.
    Duplicate keys keep the last value; use :func:`find_duplicates`
    on the raw text if you need to detect them.
    """
    if fmt == "auto":
        fmt = "json" if text.lstrip().startswith(("{", "[")) else "markdown"
    if fmt == "json":
        data = json.loads(text)
        out: dict[str, str] = {}
        _flatten(data, "", out)
        return out
    entries: dict[str, str] = {}
    section = ""
    for raw in text.splitlines():
        line = raw.strip()
        if not line:
            continue
        heading = _HEADING.match(raw)
        if heading:
            section = heading.group(1).strip()
            continue
        m = _KV.match(raw)
        if not m:
            continue
        key, value = m.group(1).strip(), m.group(2).strip()
        if section and fmt == "markdown":
            key = f"{section} / {key}"
        entries[key] = value
    return entries


def find_duplicates(text: str) -> list[str]:
    """Keys that appear more than once in a markdown/text memory file."""
    seen: dict[str, int] = {}
    section = ""
    for raw in text.splitlines():
        heading = _HEADING.match(raw)
        if heading:
            section = heading.group(1).strip()
            continue
        m = _KV.match(raw)
        if not m:
            continue
        key = m.group(1).strip()
        if section:
            key = f"{section} / {key}"
        seen[key] = seen.get(key, 0) + 1
    return sorted(k for k, n in seen.items() if n > 1)


def diff_entries(a: dict[str, str], b: dict[str, str]) -> dict:
    """Conflict report between two parsed memory files.

    * ``conflicts``: same key, different value (needs a human decision).
    * ``only_in_a`` / ``only_in_b``: keys present on one side only.
    * ``identical``: count of keys with equal values.
    """
    conflicts = [
        {"key": k, "a": a[k], "b": b[k]}
        for k in a.keys() & b.keys()
        if a[k] != b[k]
    ]
    conflicts.sort(key=lambda c: c["key"])
    return {
        "conflicts": conflicts,
        "only_in_a": sorted(a.keys() - b.keys()),
        "only_in_b": sorted(b.keys() - a.keys()),
        "identical": sum(1 for k in a.keys() & b.keys() if a[k] == b[k]),
    }


def render(entries: dict[str, str], fmt: str) -> str:
    """Render entries as ``markdown``, ``json`` or plain ``text``."""
    if fmt == "json":
        return json.dumps(entries, ensure_ascii=False, indent=2) + "\n"
    if fmt == "text":
        lines = ["Handoff summary", "=" * 15, ""]
        lines += [f"{k} = {v}" for k, v in entries.items()]
        return "\n".join(lines) + "\n"
    if fmt == "markdown":
        lines = ["# Agent memory", ""]
        current_section = None
        for key, value in entries.items():
            if " / " in key:
                section, short = key.split(" / ", 1)
                if section != current_section:
                    lines += [f"## {section}", ""]
                    current_section = section
                lines.append(f"- {short}: {value}")
            else:
                lines.append(f"- {key}: {value}")
        return "\n".join(lines) + "\n"
    raise ValueError(f"unknown format: {fmt!r} (expected markdown, json or text)")


def merge_entries(
    a: dict[str, str],
    b: dict[str, str],
    base: dict[str, str] | None = None,
) -> tuple[dict[str, str], list[dict[str, str]]]:
    """Merge two parsed memory dicts (2-way or 3-way with *base*).

    Returns ``(merged_entries, conflicts)``. Conflicting keys are omitted from
    ``merged_entries`` and returned in ``conflicts`` for explicit resolution.
    """
    ordered_keys: list[str] = []
    seen: set[str] = set()
    for source in (base or {}, a, b):
        for k in source:
            if k not in seen:
                seen.add(k)
                ordered_keys.append(k)

    merged: dict[str, str] = {}
    conflicts: list[dict[str, str]] = []
    _missing = object()

    for k in ordered_keys:
        va = a.get(k, _missing)
        vb = b.get(k, _missing)
        if base is None:
            if va is _missing:
                merged[k] = str(vb)
            elif vb is _missing or va == vb:
                merged[k] = str(va)
            else:
                conflicts.append({"key": k, "a": str(va), "b": str(vb)})
            continue

        vbase = base.get(k, _missing)
        if va == vb:
            if va is not _missing:
                merged[k] = str(va)
        elif va == vbase:
            if vb is not _missing:
                merged[k] = str(vb)
        elif vb == vbase:
            if va is not _missing:
                merged[k] = str(va)
        else:
            conflicts.append({
                "key": k,
                "base": None if vbase is _missing else str(vbase),
                "a": None if va is _missing else str(va),
                "b": None if vb is _missing else str(vb),
            })

    return merged, conflicts


def render_merged(
    merged: dict[str, str],
    conflicts: list[dict[str, str]],
    label_a: str = "A",
    label_b: str = "B",
) -> str:
    """Render merged memory entries and any conflict markers as Markdown."""
    base_text = render(merged, "markdown") if merged else "# Agent memory\n"
    if not conflicts:
        return base_text
    lines = [base_text.rstrip(), "", "## Conflicts", ""]
    for c in conflicts:
        key = c["key"]
        lines.append(f"<<<<<<< {label_a}")
        if c.get("a") is not None:
            lines.append(f"- {key}: {c['a']}")
        else:
            lines.append(f"- {key}: <deleted>")
        lines.append("=======")
        if c.get("b") is not None:
            lines.append(f"- {key}: {c['b']}")
        else:
            lines.append(f"- {key}: <deleted>")
        lines.append(f">>>>>>> {label_b}")
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"
