"""Config-file conversion (sub-feature): JSON <-> YAML <-> TOML basics.

Zero-dependency subset, deliberately conservative: flat or one-level-nested
mappings with scalar values (str/int/float/bool). Anything outside the
subset raises ValueError with the offending line instead of guessing.
"""

from __future__ import annotations

import json


def _scalar(raw: str):
    raw = raw.strip().strip("'\"")
    if raw.lower() in ("true", "false"):
        return raw.lower() == "true"
    try:
        return int(raw)
    except ValueError:
        pass
    try:
        return float(raw)
    except ValueError:
        return raw


def parse_simple(text: str, fmt: str) -> dict:
    if fmt == "json":
        data = json.loads(text)
        if not isinstance(data, dict):
            raise ValueError("top-level JSON value must be an object")
        return data
    if fmt not in ("yaml", "toml"):
        raise ValueError(f"unknown config format: {fmt!r}")
    sep = ":" if fmt == "yaml" else "="
    out: dict = {}
    current: dict | None = None
    for lineno, raw in enumerate(text.splitlines(), 1):
        line = raw.split("#", 1)[0].rstrip()
        if not line.strip():
            continue
        stripped = line.strip()
        if fmt == "toml" and stripped.startswith("[") and stripped.endswith("]"):
            current = out.setdefault(stripped[1:-1].strip(), {})
            continue
        if sep not in stripped:
            raise ValueError(f"line {lineno}: expected 'key{sep} value'")
        key, _, value = stripped.partition(sep)
        key, value = key.strip(), value.strip()
        indented = line[:1] in (" ", "\t")
        if fmt == "yaml" and value == "" and not indented:
            current = out.setdefault(key, {})
        # A TOML [section] runs until the next header, but a YAML mapping ends
        # at the first unindented key.
        elif indented or (fmt == "toml" and current is not None):
            if current is None:
                raise ValueError(f"line {lineno}: nested key without a section")
            current[key] = _scalar(value)
        else:
            out[key] = _scalar(value)
            current = None
    return out


def render_simple(data: dict, fmt: str) -> str:
    if fmt == "json":
        return json.dumps(data, ensure_ascii=False, indent=2) + "\n"
    if fmt not in ("yaml", "toml"):
        raise ValueError(f"unknown config format: {fmt!r}")
    lines: list[str] = []
    for key, value in data.items():
        if isinstance(value, dict):
            if fmt == "yaml":
                lines.append(f"{key}:")
                lines += [f"  {k}: {_fmt_scalar(v)}" for k, v in value.items()]
            else:
                lines.append(f"[{key}]")
                lines += [f"{k} = {_fmt_scalar(v, toml=True)}" for k, v in value.items()]
        else:
            sep = ": " if fmt == "yaml" else " = "
            lines.append(f"{key}{sep}{_fmt_scalar(value, toml=fmt == 'toml')}")
    return "\n".join(lines) + "\n"


def _fmt_scalar(value, toml: bool = False) -> str:
    if isinstance(value, bool):
        return "true" if value else "false"
    if isinstance(value, (int, float)):
        return str(value)
    return f'"{value}"' if toml else str(value)
